# Compute nodes: use a GPU or Mac from anywhere

A **Holosmith compute node** is a small service you run on a machine with good hardware (an NVIDIA
GPU box such as a DGX Spark / ASUS GX10, a gaming PC, or an Apple Silicon Mac). Any Holosmith app
on your Tailscale network (or LAN) can then use it for:

- **Image → 3D figurines** with TRELLIS.2: CUDA on Linux, or the MLX port on Apple Silicon;
- **LLMs**: it proxies the node's local Ollama (`/ollama`) and MLX/OpenAI-compatible server (`/openai`) on the same port.

Only one port is used: **47501**.

## 1. Install the node
On the machine that should share its compute (it needs Python 3.10+ and, for remote use, [Tailscale](https://tailscale.com)):

```bash
# Linux (NVIDIA) or macOS (Apple Silicon)
cd holosmith/node
bash install.sh --name "My GPU box"        # options: --no-gen3d  --lan  --stub  --no-service
```
```powershell
# Windows (shares Ollama / OpenAI-compatible LLMs; for TRELLIS.2 use WSL2 + install.sh)
cd holosmith\node
powershell -ExecutionPolicy Bypass -File install.ps1 -Name "My PC"
```

What the installer does:

| Hardware | Image → 3D backend | Notes |
|---|---|---|
| NVIDIA + Linux x86_64 | TRELLIS.2 (upstream) | needs conda (Miniforge) and a ≥24 GB GPU |
| NVIDIA GB10 / ARM64 (DGX Spark, ASUS GX10) | TRELLIS.2 community DGX build | first install ≈1-2 h (compiles FlashAttention) |
| Apple Silicon | TRELLIS.2 MLX port | ≥24 GB unified memory recommended |
| anything else | none | still shares LLMs; `--stub` gives a fake generator for testing |

The node also:
- installs itself as a user service (systemd `--user`, launchd, or a Windows scheduled task);
- binds to the machine's **Tailscale IP** (use `--lan` to listen on all interfaces);
- unloads the 3D model after 10 idle minutes so LLMs get the memory back;
- prints a **pairing string**:

```
holosmith://100.x.y.z:47501?token=…&name=My%20GPU%20box
```

## 2. Pair it in Holosmith
<p align="center"><img src="images/27-setup-nodes.png" alt="Setup: compute nodes, discovery and pairing" width="900"></p>

1. Open **⚙ Settings › Setup** and scroll to **3 · Compute nodes**.
2. **Option A: paste the pairing string.** Copy the `holosmith://…` line printed by the installer into the box (②) and click **Add node** (③).
3. **Option B: discover.**
   1. Click **Discover on Tailscale** (④). Holosmith probes your online Tailscale devices on port 47501 and lists the nodes it finds (⑤).
   2. Click **Add + pair…** next to one and paste its token (printed by the installer; or run `python node_server.py --pairing`, or read `node/data/token` on that machine).
4. The node appears in the table (①) with its health:
   - *online* + latency, hardware (OS, GPU / unified memory, Apple Silicon);
   - **image→3D backends** (e.g. `trellis2-cuda`, `trellis2-mlx`) and queue length.
5. If the node runs Ollama, a **"(node)" Ollama endpoint** is added automatically (**Settings › Open-source models**). Its models can be used from the composer like any other endpoint.
6. **Routing & image→3D defaults:**
   - keep **Auto** (first ready node), or pin a specific node;
   - set the default seed, sampling steps and max faces.
7. Click **Save setup**. The node also appears as a chip in the header (green = paired and online).

**Manage nodes:**
- **Token…** re-pairs or unpairs a node;
- **✕** removes it from Holosmith (the node keeps running);
- the header chip shows *3D ready* when a generator is available.

### Use it: a figurine from an image
1. **Projects › New project › From an image** › Output **3D figurine** › Method **TRELLIS.2** (or **Auto**) › **Create**.
2. Plan with the AI as usual, then approve. The agent runs `python hs.py generate`:
   1. the node returns a mesh (`model/assets/gen_001.glb`);
   2. the **trellis** template re-meshes it watertight, stands it on a base and orients it (adjust with the **rot_x / rot_z** sliders in **Params**).
3. Iterate: "add a name plate", "make the base round", "regenerate with another seed".

## Security
- Every endpoint except `/hello` (used for discovery) requires the token header.
- The token is created on the node (`node/data/token`) and stored on your computer only in `data/secrets.json`. Both are gitignored and never exported.
- To rotate it, delete `node/data/token` and restart the node, then re-pair.
- Prefer Tailscale ACLs to limit which devices may reach port 47501.

## Plugging in another generator
Point the node at any Python function with the same signature as the built-in backends:
```bash
export HS_GEN3D_ENTRY="my_module:image_to_mesh"   # (image_paths, params, out_path, progress) -> dict
```
Useful when a TRELLIS.2 fork exposes a different API, or to try other open models.

## Troubleshooting
- **Offline in Setup:** `curl http://<node>:47501/hello` from the app machine; check Tailscale and the service (`systemctl --user status holosmith-node`).
- **"pairing token rejected":** re-copy the token; it changes if `node/data/token` was deleted.
- **No image→3D backend:** run `python node_server.py` in the node folder to see why each backend is unavailable.
