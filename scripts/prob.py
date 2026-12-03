import json, time, requests

HOME = "https://www.tmdn.org/tmview/"
URL = "https://www.tmdn.org/tmview/api/search/results?translate=true"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36")
HEADERS = {
    "Accept": "application/json",
    "Content-Type": "application/json; charset=utf-8",
    "Origin": "https://www.tmdn.org",
    "Referer": HOME,
    "User-Agent": UA,
}
BODY = {
    "page": "1", "pageSize": "30", "criteria": "C", "basicSearch": "nike",
    "newPage": True,
    "fields": ["ST13", "markImageURI", "tmName", "tmOffice", "applicationNumber",
               "applicationDate", "tradeMarkStatus", "niceClass", "applicantName"],
}

def show(label, r):
    print(f"\n== {label}: HTTP {r.status_code}, {len(r.content)} bytes, "
          f"{r.headers.get('content-type')}")
    print(r.text[:300])


r = requests.post(URL, headers=HEADERS, json=BODY, timeout=20)
show("A: no cookies", r)
time.sleep(3)


s = requests.Session()
s.headers["User-Agent"] = UA
s.get(HOME, timeout=20)
print("\ncookies received:", list(s.cookies.get_dict().keys()))
time.sleep(3)
r = s.post(URL, headers=HEADERS, json=BODY, timeout=20)
show("B: primed session", r)

if r.ok:
    json.dump(r.json(), open("sample.json", "w"), indent=2)
    print("\nsaved sample.json")