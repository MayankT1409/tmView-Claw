import json
import random
import time

import requests

import proxy
import tmview


def _resp(status, body):
    return {"statusCode": status,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False)}


def run_with_proxy(work, context=None):
    """Pick a random proxy; on failure retry ONCE on a different proxy.
    We don't retry on 429: if the site says slow down, we slow down."""
    pool = proxy.load_proxies()
    random.shuffle(pool)
    last = None
    for i, p in enumerate(pool[:2]):
        if i == 1:
            time.sleep(1)
            if context and context.get_remaining_time_in_millis() < 14000:
                break
        try:
            s = proxy.make_session(p)
            return work(s, proxy.egress_ip(s))
        except tmview.UpstreamError as e:
            if e.status == 429:
                raise
            last = e
        except requests.RequestException as e:
            last = e
    raise last or RuntimeError("no attempt made")


def handler(event, context):
    path = event.get("rawPath", "")
    qs = event.get("queryStringParameters") or {}
    try:
        if path.endswith("/health"):
            ip = run_with_proxy(lambda s, ip: ip, context)
            return _resp(200, {"status": "ok", "egress_ip": ip})

        if path.endswith("/search"):
            q = (qs.get("q") or "").strip()
            if not q or len(q) > 100:
                return _resp(400, {"error": "q is required (1-100 chars)"})
            try:
                page = int(qs.get("page", 1))
            except ValueError:
                return _resp(400, {"error": "page must be an integer"})
            if not 1 <= page <= tmview.MAX_PAGE:
                return _resp(400, {"error": f"page must be 1-{tmview.MAX_PAGE}"})
            body = run_with_proxy(lambda s, ip: tmview.search(s, q, page, ip), context)
            return _resp(200, body)

        return _resp(404, {"error": "not found"})
    except Exception as e:
        # generic message on purpose: never leak proxy host or credentials
        print("upstream failure:", type(e).__name__, str(e)[:200])
        return _resp(502, {"error": "upstream request failed"})