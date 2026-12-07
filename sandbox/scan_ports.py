import psutil

print("Scanning all listening ports on machine:")
for c in psutil.net_connections(kind='tcp'):
    if c.status == 'LISTEN':
        pname = "unknown"
        if c.pid:
            try:
                pname = psutil.Process(c.pid).name()
            except Exception:
                pass
        print(f"Port {c.laddr.port} (IP: {c.laddr.ip}) -> PID {c.pid} ({pname})")
