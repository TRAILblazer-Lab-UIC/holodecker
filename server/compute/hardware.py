"""Local hardware detection + recommendations (stdlib only, no heavy deps)."""
import ctypes
import importlib.util
import json
import os
import platform
import shutil
import subprocess

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _run(cmd, timeout=8):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def total_ram_gb():
    try:
        if os.name == "nt":
            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return round(m.ullTotalPhys / 2 ** 30, 1)
        if platform.system() == "Darwin":
            return round(int(_run(["sysctl", "-n", "hw.memsize"]).strip() or 0) / 2 ** 30, 1)
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal"):
                    return round(int(line.split()[1]) / 2 ** 20, 1)
    except Exception:
        pass
    return None


def nvidia_gpus():
    if not shutil.which("nvidia-smi"):
        return []
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"])
    gpus = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2:
            try:
                vram = round(float(parts[1]) / 1024, 1)
            except ValueError:
                vram = None          # unified-memory GPUs (e.g. GB10) report [N/A]
            gpus.append({"name": parts[0], "vram_gb": vram, "driver": parts[2] if len(parts) > 2 else None})
    return gpus


def detect():
    sysname, arch = platform.system(), platform.machine().lower()
    apple = sysname == "Darwin" and arch in ("arm64", "aarch64")
    ram = total_ram_gb()
    info = {
        "os": f"{sysname} {platform.release()}", "arch": arch, "cpu_cores": os.cpu_count(),
        "ram_gb": ram, "apple_silicon": apple,
        "chip": _run(["sysctl", "-n", "machdep.cpu.brand_string"]).strip() if sysname == "Darwin" else platform.processor(),
        "nvidia": nvidia_gpus(),
        "rocm": bool(shutil.which("rocm-smi")),
        "mlx_installed": importlib.util.find_spec("mlx") is not None,
        "mlx_lm_installed": importlib.util.find_spec("mlx_lm") is not None,
    }
    try:
        import onnxruntime as ort
        info["onnx_providers"] = ort.get_available_providers()
    except Exception:
        info["onnx_providers"] = []
    info["recommendations"] = recommend(info)
    return info


def recommend(h):
    """Plain-language suggestions for this machine."""
    recs = []
    gpu_mem = max([g["vram_gb"] or 0 for g in h["nvidia"]] + [0])
    unified = h["ram_gb"] if (h["apple_silicon"] or (h["nvidia"] and not gpu_mem)) else 0
    mem = max(gpu_mem, unified or 0)
    if h["apple_silicon"]:
        recs.append("Apple Silicon detected: use MLX for local models (pip install mlx-lm, then "
                    "`mlx_lm.server --model mlx-community/<model>`), or Ollama (Metal).")
        if (h["ram_gb"] or 0) >= 24:
            recs.append("Enough unified memory for TRELLIS.2 on MLX (trellis2-mlx): run the Holosmith "
                        "compute node on this Mac to generate figurines locally.")
    if h["nvidia"]:
        g = h["nvidia"][0]
        recs.append(f"NVIDIA GPU: {g['name']}" + (f" ({g['vram_gb']} GB)" if g["vram_gb"] else " (unified memory)"))
        if mem >= 24 and h["os"].startswith("Linux"):
            recs.append("Can run TRELLIS.2 (CUDA) via the Holosmith compute node.")
    if not mem:   # CPU only: judge by system RAM, and be honest about speed
        ram = h["ram_gb"] or 0
        if ram >= 16:
            recs.append(f"{ram:.0f} GB RAM, no GPU: small local models (<=8B) run on CPU but slowly; "
                        "CLI agents (Claude/Codex/Gemini) or a GPU compute node give much better results.")
        else:
            recs.append("Limited memory and no GPU: use a CLI agent or connect a remote compute node.")
    elif mem >= 64:
        recs.append("Local LLMs up to ~70-120B (quantised) fit: qwen3.6:35b, gpt-oss:120b.")
    elif mem >= 24:
        recs.append("Local LLMs up to ~30-35B (quantised): qwen3.6:35b (vision) is a good default.")
    elif mem >= 10:
        recs.append("Local LLMs up to ~8-14B: small vision models work for simple projects.")
    else:
        recs.append("Small GPU/unified memory: use a CLI agent or a remote compute node for best results.")
    if not h["nvidia"] and not h["apple_silicon"]:
        recs.append("No GPU detected: AI Sculpt and Image Relief work here; figurine generation "
                    "(TRELLIS.2) needs a GPU compute node (e.g. over Tailscale).")
    return recs


if __name__ == "__main__":
    print(json.dumps(detect(), indent=2))
