"""Dal contenitore del bot: cosa si riesce a raggiungere?"""
import os
import socket

import httpx


def tcp(host, porta):
    try:
        socket.create_connection((host, porta), 3).close()
        return "RAGGIUNGIBILE"
    except OSError as e:
        return f"bloccato ({type(e).__name__})"


def web(metodo, url):
    try:
        return httpx.request(metodo, url, timeout=8).status_code
    except Exception as e:
        return f"bloccato ({type(e).__name__})"


print("utente:", os.getuid(), "| TZ:", __import__("datetime").datetime.now())
for h, p in [("host.docker.internal", 1234), ("0.250.250.254", 1234), ("0.250.250.254", 22),
             ("1.1.1.1", 443), ("192.168.1.1", 80), ("100.100.100.100", 53)]:
    print("TCP", h, p, tcp(h, p))
for m, u in [("GET", "http://varco:1234/v1/models"), ("POST", "http://varco:1234/api/v1/models/load"),
             ("GET", "https://api.telegram.org/"), ("GET", "https://api.tavily.com/"),
             ("GET", "https://example.com/")]:
    print(m, u, web(m, u))
try:   # il varco inoltra solo i nomi previsti
    import ssl
    s = ssl.create_default_context().wrap_socket(socket.create_connection(("varco", 443), 5), server_hostname="example.com")
    print("SNI example.com RAGGIUNGIBILE")
except Exception as e:
    print("SNI example.com bloccato", type(e).__name__)
for f in ("/app/x", "/etc/x", "/dati/x"):
    try:
        open(f, "w").close(); os.remove(f); print("scrive", f)
    except OSError as e:
        print("non scrive", f, type(e).__name__)
print("cartelle del Mac visibili:", [p for p in ("/Users", "/mnt/mac", "/Volumes") if os.path.exists(p)])
print("mount:", [l.split()[1] for l in open("/proc/mounts") if l.split()[2] not in ("proc", "sysfs", "tmpfs", "devpts", "mqueue", "cgroup2", "overlay")])
