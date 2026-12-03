import os
import boto3
import requests

IP_ECHO = "https://api.ipify.org"
_cache = None


def _to_url(entry: str) -> str:
    """Accept http://user:pass@host:port or Webshare's host:port:user:pass."""
    if "://" in entry:
        return entry
    host, port, user, pw = entry.split(":", 3)
    return f"http://{user}:{pw}@{host}:{port}"


def load_proxies() -> list[str]:
    """Comma-separated proxy list. In AWS it comes from SSM (SecureString);
    locally from the PROXY_LIST env var."""
    global _cache
    if _cache is None:
        raw = os.environ.get("PROXY_LIST", "")
        name = os.environ.get("PROXY_PARAM_NAME")
        if name:
            ssm = boto3.client("ssm")
            raw = ssm.get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]
        _cache = [_to_url(p.strip()) for p in raw.split(",") if p.strip()]
        if not _cache:
            raise RuntimeError("no proxies configured")
    return list(_cache)


def make_session(proxy_url: str) -> requests.Session:
    s = requests.Session()
    s.proxies = {"http": proxy_url, "https": proxy_url}
    return s


def egress_ip(session: requests.Session) -> str:
    """Ask an IP-echo service, through the SAME proxy the TMview call will use."""
    r = session.get(IP_ECHO, timeout=6)
    r.raise_for_status()
    return r.text.strip()