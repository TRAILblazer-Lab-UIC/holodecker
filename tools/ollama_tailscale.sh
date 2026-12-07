#!/usr/bin/env bash
# Holosmith: expose a machine's Ollama to your Tailscale network and pull the
# recommended models. Run ON THE GPU MACHINE:   bash ollama_tailscale.sh  [--no-pull]
# (Alternative: install the Holosmith compute node, which proxies Ollama on one port.)
#
# What it does:
#   1. systemd override for ollama.service:
#        OLLAMA_HOST=0.0.0.0:11434   (listen beyond localhost)
#        OLLAMA_FLASH_ATTENTION=1, OLLAMA_KEEP_ALIVE=30m, OLLAMA_CONTEXT_LENGTH=32768
#        OLLAMA_MAX_LOADED_MODELS=1 (one big model at a time)
#   2. firewall: allow 11434 only on the tailscale0 interface (if ufw is active)
#   3. restarts Ollama and pulls the recommended models
set -euo pipefail

MODELS=("qwen3.6:35b" "qwen3-coder-next")   # add "gpt-oss:120b" for deep reasoning (~65 GB)
PULL=1; [[ "${1:-}" == "--no-pull" ]] && PULL=0

command -v ollama >/dev/null || { echo "Ollama not found. Install: curl -fsSL https://ollama.com/install.sh | sh"; exit 1; }
command -v tailscale >/dev/null && TS_IP=$(tailscale ip -4 2>/dev/null | head -1) || TS_IP=""

echo "==> Writing systemd override"
sudo mkdir -p /etc/systemd/system/ollama.service.d
sudo tee /etc/systemd/system/ollama.service.d/holosmith.conf >/dev/null <<'EOF'
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KEEP_ALIVE=30m"
Environment="OLLAMA_CONTEXT_LENGTH=32768"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
EOF

if command -v ufw >/dev/null && sudo ufw status | grep -q "Status: active"; then
  echo "==> ufw: allow 11434 on tailscale0 only"
  sudo ufw allow in on tailscale0 to any port 11434 proto tcp comment 'Ollama via Tailscale'
  sudo ufw deny 11434/tcp comment 'Ollama: block non-Tailscale' || true
else
  echo "==> ufw not active: Ollama will listen on all interfaces. Restrict with your Tailscale ACLs"
  echo "    or enable ufw (sudo ufw allow ssh; sudo ufw allow in on tailscale0; sudo ufw enable)."
fi

echo "==> Restarting Ollama"
sudo systemctl daemon-reload
sudo systemctl restart ollama
sleep 3
curl -fsS http://127.0.0.1:11434/api/version && echo

if [[ $PULL == 1 ]]; then
  for m in "${MODELS[@]}"; do echo "==> Pulling $m"; ollama pull "$m"; done
fi

echo
echo "Done. From your PC, test:   curl http://$(hostname):11434/api/version"
[[ -n "$TS_IP" ]] && echo "                     or:   curl http://$TS_IP:11434/api/version"
echo "Add it in Holosmith > Settings > Open-source models (URL http://<tailscale-name>:11434)."
