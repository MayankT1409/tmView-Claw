import json, sys
sys.path.insert("../src")
import app

for path, qs in [("/health", {}), ("/search", {"q": "nike", "page": "1"})]:
    r = app.handler({"rawPath": path, "queryStringParameters": qs}, None)
    print(path, r["statusCode"], r["body"][:300], "\n")