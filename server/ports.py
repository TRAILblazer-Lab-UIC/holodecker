"""Pick a free localhost port: preferred -> scan range -> OS-assigned."""
import socket


def is_free(port, host="127.0.0.1"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # no SO_REUSEADDR: on Windows that would let us "share" a port in use
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def in_use_by_listener(port, host="127.0.0.1"):
    """True if something answers on the port (catches dual-bound Windows sockets)."""
    try:
        with socket.create_connection((host, port), timeout=0.3):
            return True
    except OSError:
        return False


def pick_port(preferred=47391, lo=47391, hi=47450):
    candidates = [preferred] + [p for p in range(lo, hi + 1) if p != preferred]
    for p in candidates:
        if is_free(p) and not in_use_by_listener(p):
            return p
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p
