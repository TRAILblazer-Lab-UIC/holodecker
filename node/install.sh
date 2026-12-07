#!/usr/bin/env bash
# Holosmith Compute Node installer (Linux incl. NVIDIA DGX Spark / ASUS GX10, and macOS Apple Silicon)
#
#   bash install.sh [--name "My GX10"] [--lan] [--no-gen3d] [--stub] [--no-service]
#
#  * creates node/.venv (or uses the TRELLIS.2 conda env when image->3D is installed)
#  * image->3D backend, auto-detected:
#       NVIDIA + Linux  -> TRELLIS.2 (CUDA). ARM64/GB10 uses the community DGX build.
#       Apple Silicon   -> TRELLIS.2 MLX port (trellis2-mlx)
#       otherwise       -> none (the node still shares Ollama/MLX LLMs)
#  * installs a user service (systemd --user on Linux, launchd on macOS) on port 47501
#  * prints a holosmith:// pairing string to paste into the app
#
# No secrets are stored in the repo. A Hugging Face token is only requested if model
# downloads require it, and is kept by huggingface-cli on this machine.
set -euo pipefail
cd "$(dirname "$0")"
NODE_DIR="$(pwd)"
NAME="$(hostname)"; LAN=0; GEN3D=1; STUB=0; SERVICE=1; PORT="${HS_NODE_PORT:-47501}"
# Pin these to a verified commit for reproducible installs:
TRELLIS_REPO_X86="https://github.com/microsoft/TRELLIS.2.git"
TRELLIS_REPO_DGX="https://github.com/raziel2001au/dgx-trellis2.git"
TRELLIS_REPO_MLX="https://github.com/gtrg55/trellis2-mlx.git"
while [[ $# -gt 0 ]]; do case "$1" in
  --name) NAME="$2"; shift 2;; --lan) LAN=1; shift;; --no-gen3d) GEN3D=0; shift;;
  --stub) STUB=1; shift;; --no-service) SERVICE=0; shift;; *) echo "unknown option $1"; exit 1;; esac; done

OS="$(uname -s)"; ARCH="$(uname -m)"
HAS_NV=0; command -v nvidia-smi >/dev/null && nvidia-smi >/dev/null 2>&1 && HAS_NV=1
APPLE=0; [[ "$OS" == "Darwin" && "$ARCH" == "arm64" ]] && APPLE=1
echo "==> Holosmith node on $OS/$ARCH  (NVIDIA=$HAS_NV, AppleSilicon=$APPLE)"

PY=""
if [[ $GEN3D == 1 && ( $HAS_NV == 1 || $APPLE == 1 ) ]]; then
  command -v conda >/dev/null || { echo "!! image->3D needs conda (Miniforge): https://github.com/conda-forge/miniforge"; echo "   re-run with --no-gen3d to install the LLM-sharing node only"; exit 1; }
  mkdir -p vendor
  if [[ $APPLE == 1 ]]; then
    REPO="$TRELLIS_REPO_MLX"; DIR=vendor/trellis2-mlx; ENV=hs-trellis-mlx
  elif [[ "$ARCH" == "aarch64" ]]; then
    REPO="$TRELLIS_REPO_DGX"; DIR=vendor/trellis2; ENV=hs-trellis
  else
    REPO="$TRELLIS_REPO_X86"; DIR=vendor/trellis2; ENV=hs-trellis
  fi
  [[ -d "$DIR" ]] || git clone --depth 1 "$REPO" "$DIR"
  echo "==> Setting up TRELLIS.2 environment '$ENV' (can take 1-2 hours on first install)"
  eval "$(conda shell.bash hook)"
  conda env list | grep -q "^$ENV " || conda create -y -n "$ENV" python=3.10
  conda activate "$ENV"
  if [[ -x "$DIR/setup.sh" ]]; then (cd "$DIR" && bash setup.sh) || echo "!! repo setup.sh reported errors: see its README"
  elif [[ -f "$DIR/requirements.txt" ]]; then pip install -r "$DIR/requirements.txt"
  fi
  pip install -r requirements.txt
  PY="$(command -v python)"
  EXTRA_PYTHONPATH="$NODE_DIR/$DIR"
else
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
  PY="$NODE_DIR/.venv/bin/python"
  EXTRA_PYTHONPATH=""
fi

ARGS=(--port "$PORT" --name "$NAME"); [[ $LAN == 1 ]] && ARGS+=(--lan); [[ $STUB == 1 ]] && ARGS+=(--stub)
cat > run_node.sh <<RUN
#!/usr/bin/env bash
cd "$NODE_DIR"
export PYTHONPATH="$EXTRA_PYTHONPATH:\${PYTHONPATH:-}"
export HS_IDLE_UNLOAD_S="\${HS_IDLE_UNLOAD_S:-600}"
exec "$PY" node_server.py ${ARGS[*]}
RUN
chmod +x run_node.sh

if [[ $SERVICE == 1 ]]; then
  if [[ "$OS" == "Linux" ]]; then
    mkdir -p ~/.config/systemd/user
    cat > ~/.config/systemd/user/holosmith-node.service <<UNIT
[Unit]
Description=Holosmith compute node
After=network-online.target tailscaled.service
[Service]
ExecStart=$NODE_DIR/run_node.sh
Restart=on-failure
[Install]
WantedBy=default.target
UNIT
    systemctl --user daemon-reload
    systemctl --user enable --now holosmith-node.service
    loginctl enable-linger "$USER" 2>/dev/null || true
    if command -v ufw >/dev/null && sudo -n true 2>/dev/null && sudo ufw status | grep -q "Status: active"; then
      sudo ufw allow in on tailscale0 to any port "$PORT" proto tcp comment 'Holosmith node via Tailscale'
    fi
  elif [[ "$OS" == "Darwin" ]]; then
    PL=~/Library/LaunchAgents/ai.holosmith.node.plist
    cat > "$PL" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>ai.holosmith.node</string>
<key>ProgramArguments</key><array><string>$NODE_DIR/run_node.sh</string></array>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>StandardOutPath</key><string>$NODE_DIR/data/node.log</string>
<key>StandardErrorPath</key><string>$NODE_DIR/data/node.log</string>
</dict></plist>
PLIST
    mkdir -p data; launchctl unload "$PL" 2>/dev/null || true; launchctl load "$PL"
  fi
  echo "==> Service installed and started."
else
  echo "==> Start manually with: $NODE_DIR/run_node.sh"
fi

echo
echo "Pairing string (paste into Holosmith > Settings > Setup > Compute nodes):"
PYTHONPATH="$EXTRA_PYTHONPATH" "$PY" node_server.py --pairing --port "$PORT" --name "$NAME"
