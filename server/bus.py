"""Thread-safe event bus: worker threads emit(), WebSocket clients receive JSON."""
import asyncio
import json
import threading
import time


class Bus:
    def __init__(self):
        self.loop = None
        self.clients = set()
        self._lock = threading.Lock()

    def attach(self, loop):
        self.loop = loop

    def subscribe(self):
        q = asyncio.Queue(maxsize=5000)
        with self._lock:
            self.clients.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self.clients.discard(q)

    def emit(self, type_, **data):
        msg = json.dumps({"type": type_, "t": time.time(), **data}, default=str)
        if not self.loop:
            return
        with self._lock:
            clients = list(self.clients)
        for q in clients:
            self.loop.call_soon_threadsafe(self._put, q, msg)

    @staticmethod
    def _put(q, msg):
        try:
            q.put_nowait(msg)
        except asyncio.QueueFull:
            pass


bus = Bus()


class Job:
    """A cancellable background unit of work bound to one project."""
    _active = {}
    _lock = threading.Lock()

    def __init__(self, project, kind):
        self.project, self.kind = project, kind
        self.cancelled = False
        self.procs = []

    @classmethod
    def start(cls, project, kind, fn):
        with cls._lock:
            if project in cls._active:
                raise RuntimeError(f"project busy ({cls._active[project].kind})")
            job = cls(project, kind)
            cls._active[project] = job

        def run():
            bus.emit("job", project=project, kind=kind, state="start")
            try:
                fn(job)
                bus.emit("job", project=project, kind=kind, state="done")
            except Exception as e:  # noqa: BLE001
                bus.emit("job", project=project, kind=kind, state="error", error=str(e))
                bus.emit("chat_error", project=project, error=str(e))
            finally:
                with cls._lock:
                    cls._active.pop(project, None)
        threading.Thread(target=run, daemon=True).start()
        return job

    @classmethod
    def get(cls, project):
        return cls._active.get(project)

    def cancel(self):
        self.cancelled = True
        for p in self.procs:
            try:
                p.kill()
            except Exception:
                pass

    def check(self):
        if self.cancelled:
            raise RuntimeError("stopped by user")
