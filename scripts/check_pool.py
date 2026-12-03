import sys
sys.path.insert("../src")
import proxy

for i, p in enumerate(proxy.load_proxies(), 1):
    try:
        ip = proxy.egress_ip(proxy.make_session(p))
        print(f"proxy {i}: OK, exit IP {ip}")
    except Exception as e:
        msg = str(e).replace(p, "<proxy>")
        # also hide the host:port part if it still appears
        host_port = p.split("@")[-1]
        msg = msg.replace(host_port, "<host>")
        print(f"proxy {i}: FAILED ({type(e).__name__}): {msg[:200]}")