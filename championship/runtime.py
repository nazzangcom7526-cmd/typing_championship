"""V0.6 local server lifecycle, shared by the desktop launcher and tests."""
import secrets
import socket
import threading
import time
from pathlib import Path

import uvicorn
from .storage import Store


def ipv4_addresses():
    addresses = {"127.0.0.1"}
    try:
        addresses.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(addresses, key=lambda a: (a != "127.0.0.1", a))


class Runtime:
    def __init__(self, create_app, data_dir):
        self.create_app = create_app
        self.data_dir = Path(data_dir)
        self.state = "stopped"
        self.error = ""
        self.admin_code = ""
        self.admin_url = ""
        self.urls = []
        self._thread = None
        self._stop = threading.Event()

    def start(self, port=8080, admin_port=8081, lan=False):
        if self._thread and self._thread.is_alive():
            raise RuntimeError("Server already active")
        self.error = self.admin_code = self.admin_url = ""
        self.urls = []
        self._stop.clear()
        self.state = "starting"
        self._thread = threading.Thread(
            target=self._run, args=(port, admin_port, lan), daemon=True
        )
        self._thread.start()

    def stop(self):
        if self.state in ("starting", "running"):
            self.state = "stopping"
            self._stop.set()

    def idle(self):
        return not self._thread or not self._thread.is_alive()

    def _run(self, port, admin_port, lan):
        sockets, servers, workers = [], [], []
        error = ""
        try:
            for address, number in (
                ("0.0.0.0" if lan else "127.0.0.1", port),
                ("127.0.0.1", admin_port),
            ):
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sockets.append(sock)
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                sock.bind((address, number))
                sock.listen(256)
            player_port, manager_port = [s.getsockname()[1] for s in sockets]
            self.data_dir.mkdir(parents=True, exist_ok=True)
            store = Store(self.data_dir / "championship.sqlite3")
            with store.connect(True) as c:
                c.execute("UPDATE tickets SET state='expired' WHERE state IN ('waiting','admitted')")
                c.execute("UPDATE attempts SET state='abandoned' WHERE state='running'")
            key = secrets.token_urlsafe(18)
            for role, sock in zip(("participant", "admin"), sockets):
                application = self.create_app(role, store, key if role == "admin" else None)
                server = uvicorn.Server(uvicorn.Config(
                    application, log_level="warning", access_log=False,
                    timeout_graceful_shutdown=10))
                servers.append(server)
                worker = threading.Thread(
                    target=server.run, kwargs={"sockets": [sock]}, daemon=True)
                workers.append(worker)
                worker.start()
            deadline = time.monotonic() + 20
            while not self._stop.is_set():
                if any(not w.is_alive() for w in workers):
                    raise RuntimeError("A server stopped before startup completed")
                if all(s.started for s in servers):
                    self.admin_code = key
                    self.admin_url = f"http://127.0.0.1:{manager_port}"
                    self.urls = [f"http://{a}:{player_port}" for a in
                                 (ipv4_addresses() if lan else ["127.0.0.1"])]
                    self.state = "running"
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("Server startup timed out")
                self._stop.wait(.1)
            while not self._stop.wait(.2):
                if any(not w.is_alive() for w in workers):
                    raise RuntimeError("A server exited unexpectedly")
        except BaseException as exc:
            error = str(exc) or type(exc).__name__
        finally:
            self.state = "stopping"
            for server in servers:
                server.should_exit = True
            for worker in workers:
                if worker.ident is not None:
                    worker.join()
            for sock in sockets:
                sock.close()
            self.admin_code = ""
            self.admin_url = ""
            self.urls = []
            self.error = error
            self.state = "error" if error else "stopped"
