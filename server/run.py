"""Server entry: python -m server.run <port>  (binds 127.0.0.1 only)."""
import os
import sys

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def enable_demo():
    """Synthetic demo: separate data/projects folders + fixture-backed status (no personal data)."""
    os.environ["HOLOSMITH_DEMO"] = "1"
    os.environ["HOLOSMITH_DATA_DIR"] = os.path.join(HOME, "demo", "data")
    os.environ["HOLOSMITH_PROJECTS_DIR"] = os.path.join(HOME, "demo", "projects")


def main():
    if "--demo" in sys.argv:
        sys.argv.remove("--demo")
        enable_demo()
    import uvicorn
    from . import settings as S
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("HOLOSMITH_PORT", 47391))
    S.write_runtime(port=port, pid=os.getpid())
    uvicorn.run("server.app:app", host="127.0.0.1", port=port, log_level="info", ws="websockets")


if __name__ == "__main__":
    main()
