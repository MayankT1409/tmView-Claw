import os
from datetime import datetime, timezone

import requests

SEARCH_URL = "https://www.tmdn.org/tmview/api/search/results?translate=true"
HOME_URL = "https://www.tmdn.org/tmview/"
DETAIL_URL = "https://www.tmdn.org/tmdsviewcdc/trademark/data/{st13}"
PAGE_SIZE = 30
MAX_PAGE = 100  # guardrail so nobody asks for page 99999

UA = os.environ.get(
    "TMVIEW_UA",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
)

HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json; charset=utf-8",
    "Origin": "https://www.tmdn.org",
    "Referer": HOME_URL,
    "User-Agent": UA,
}

# markImageURI is dropped on purpose: we don't return it, so we don't ask for it
FIELDS = ["ST13", "tmName", "tmOffice", "applicationNumber",
          "applicationDate", "tradeMarkStatus", "niceClass", "applicantName"]


class UpstreamError(Exception):
    """TMview returned something we can't use."""
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


def fetch_raw(session: requests.Session, q: str, page: int) -> dict:
    body = {"page": str(page), "pageSize": str(PAGE_SIZE), "criteria": "C",
            "basicSearch": q, "newPage": True, "fields": FIELDS}
    r = session.post(SEARCH_URL, headers=HEADERS, json=body, timeout=20)
    if r.status_code != 200:
        raise UpstreamError(f"TMview HTTP {r.status_code}", r.status_code)
    try:
        return r.json()
    except ValueError:
        raise UpstreamError("TMview returned non-JSON")


def _date(s):
    return s[:10] if s else None


def normalize_row(t: dict) -> dict:
    st13 = t.get("ST13")
    return {
        "name": t.get("tmName"),
        "office": t.get("tmOffice"),
        "status": t.get("tradeMarkStatus"),
        "application_number": t.get("applicationNumber"),
        "nice_classes": t.get("niceClass") or [],
        "applicant": "; ".join(t.get("applicantName") or []),
        "application_date": _date(t.get("applicationDate")),
        "st13": st13,
        "source_url": DETAIL_URL.format(st13=st13) if st13 else None,
    }


def search(session, q: str, page: int, egress_ip: str) -> dict:
    raw = fetch_raw(session, q, page)
    if "totalResults" not in raw or "tradeMarks" not in raw:
        raise UpstreamError(f"unexpected response keys: {list(raw)}")
    rows = [normalize_row(t) for t in raw["tradeMarks"]]
    return {
        "query": q,
        "page": page,
        "total_results": raw["totalResults"],
        "count": len(rows),
        "results": rows,
        "egress_ip": egress_ip,
        "fetched_live_at": datetime.now(timezone.utc).isoformat(),
    }