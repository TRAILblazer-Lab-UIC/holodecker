"""Thread-safe event bus: worker threads emit(), WebSocket clients receive JSON."""
import asyncio
import collections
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
        job = Job._active.get(data.get("project")) if data.get("project") else None
        if job:
            job.track(type_, data)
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


def kill_tree(p):
    """Kill a process and its children. npm installs CLIs as .cmd wrappers on Windows: killing only
    cmd.exe leaves the real agent running (and holding stdout), so the job would never end."""
    import os
    import signal
    import subprocess
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
        else:
            try:                               # only if the child leads its own group (never our own)
                pg = os.getpgid(p.pid)
                if pg != os.getpgid(0):
                    os.killpg(pg, signal.SIGKILL)
            except Exception:
                pass
        p.kill()
    except Exception:
        pass


class Interrupted(RuntimeError):
    """The user interrupted the job (Interrupt button / Esc). Sessions are kept."""


class Job:
    """A cancellable background unit of work bound to one project.

    `outcome` may be set by the work function ("paused", "interrupted"); otherwise done/error.
    `on_end` hooks run after every job (queue drain, auto-resume bookkeeping).
    """
    _active = {}
    _lock = threading.Lock()
    on_end = []

    def __init__(self, project, kind):
        self.project, self.kind = project, kind
        self.cancelled = False
        self.procs = []
        self.outcome = None
        self.started = time.time()
        self.tools = collections.deque(maxlen=8)
        self.stage, self.frac, self.provider, self.model = None, None, None, None

    @classmethod
    def start(cls, project, kind, fn, provider=None, model=None):
        with cls._lock:
            if project in cls._active:
                raise RuntimeError(f"project busy ({cls._active[project].kind})")
            job = cls(project, kind)
            job.provider, job.model = provider, model
            cls._active[project] = job

        def run():
            bus.emit("job", project=project, kind=kind, state="start", provider=provider, started=job.started)
            outcome, err = "done", None
            try:
                fn(job)
                outcome = job.outcome or "done"
            except Interrupted:
                outcome = "interrupted"
            except Exception as e:  # noqa: BLE001
                outcome, err = "error", str(e)
                if job.cancelled:
                    outcome, err = "interrupted", None
            finally:
                with cls._lock:
                    cls._active.pop(project, None)
            if outcome == "error":
                bus.emit("job", project=project, kind=kind, state="error", error=err)
                bus.emit("chat_error", project=project, error=err)
            else:
                bus.emit("job", project=project, kind=kind, state=outcome)
            for hook in list(cls.on_end):
                try:
                    hook(job, outcome)
                except Exception as e:  # noqa: BLE001
                    print("job end hook failed:", e, flush=True)
        threading.Thread(target=run, daemon=True).start()
        return job

    @classmethod
    def get(cls, project):
        return cls._active.get(project)

    def track(self, type_, data):
        if type_ == "chat_tool":
            self.tools.append({"t": time.time(), "text": data.get("text", "")})
        elif type_ == "build" and data.get("state") in ("start", "progress"):
            self.stage, self.frac = data.get("stage") or "starting", data.get("frac")
        elif type_ == "build":
            self.stage, self.frac = None, None
        elif type_ == "chat_meta":
            self.provider = data.get("provider") or self.provider
            self.model = data.get("model") or self.model

    def activity(self):
        return {"kind": self.kind, "started": self.started, "elapsed": round(time.time() - self.started),
                "provider": self.provider, "model": self.model, "tools": list(self.tools),
                "stage": self.stage, "frac": self.frac, "cancelled": self.cancelled}

    def cancel(self):
        self.cancelled = True
        for p in list(self.procs):
            kill_tree(p)

    def check(self):
        if self.cancelled:
            raise Interrupted("interrupted by user")
