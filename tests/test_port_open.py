"""端口可达性正例验证：python tests/test_port_open.py（需要访问 check-host.net）。"""
import os
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import netcheck  # noqa: E402


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("0.0.0.0", 0))
    srv.listen(8)
    port = srv.getsockname()[1]
    stop = False

    def accept_loop():
        srv.settimeout(0.5)
        while not stop:
            try:
                c, _ = srv.accept()
                c.close()
            except socket.timeout:
                pass
            except OSError:
                break

    threading.Thread(target=accept_loop, daemon=True).start()
    try:
        time.sleep(0.3)
        t = time.time()
        r = netcheck.port_test(port)
        print("listening on port", port, "| elapsed %.1fs" % (time.time() - t))
        print({k: v for k, v in r.items() if k != "nodes"})
        for n in r.get("nodes", []):
            print("  ", n)
        assert r["ok"], r
        if r["reachable"] > 0:
            print("POSITIVE CASE OK: external nodes could connect")
        else:
            print("NOTE: external nodes could not connect (this machine may be behind NAT) -> only negative path verified")
    finally:
        stop = True
        srv.close()


if __name__ == "__main__":
    main()
