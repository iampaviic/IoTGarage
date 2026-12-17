#!/usr/bin/env bash
# One-time setup on the Jetson: after this, ALPR starts by itself at every boot (plug and play).
# Run after the steps in README "Postavljanje" (model, TensorRT engine, camera in run.sh):
#   sudo bash deploy/install_autostart.sh
# Checks everything ALPR needs at boot, then installs and starts the systemd service garage-alpr.
# Safe to run again (e.g. after moving the folder or changing the camera).
set -uo pipefail

SERVICE=garage-alpr
ALPR_DIR=$(cd "$(dirname "$0")/.." && pwd)
cd "$ALPR_DIR" || exit 1

ok()   { echo "  ok    $*"; }
warn() { echo "  WARN  $*"; WARNINGS=$((WARNINGS + 1)); }
fail() { echo "  FAIL  $*"; echo; echo "Not installed. Fix the problem above and run the script again."; exit 1; }
WARNINGS=0

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo bash $0"; exit 1; }

echo "1. Docker"
command -v docker >/dev/null || fail "docker is not installed"
systemctl enable --quiet docker && ok "docker starts at boot" || fail "could not enable docker"
docker info 2>/dev/null | grep -qi 'runtimes:.*nvidia' && ok "NVIDIA runtime" \
  || fail "no NVIDIA runtime in Docker (nvidia-container-toolkit, comes with JetPack)"

echo "2. Image alpr-dev"
if docker image inspect alpr-dev >/dev/null 2>&1; then
  ok "image exists (after changing requirements.txt: sudo docker build -t alpr-dev .)"
else
  echo "  building, this takes a while..."
  docker build -t alpr-dev . || fail "docker build failed"
  ok "image built"
fi

echo "3. Model"
if [ -f models/plate.engine ]; then
  ok "models/plate.engine (TensorRT)"
elif [ -f models/plate.pt ]; then
  warn "no models/plate.engine: runs on PyTorch, slower (README, Postavljanje step 3)"
else
  fail "models/plate.pt is missing (README, Postavljanje step 2)"
fi

echo "4. Camera and GPU in the container"
# run.sh checks the camera(s) set in run.sh and starts the container with them
if ./run.sh python3 -c "import torch, sys; sys.exit(0 if torch.cuda.is_available() else 1)"; then
  ok "camera found, container starts, CUDA available"
else
  fail "see the message above (camera path in run.sh, image, NVIDIA runtime)"
fi

echo "5. Sending to ThingsBoard"
[ -f gate.py ] && ok "gate.py" \
  || warn "no gate.py: plates are read but not sent to ThingsBoard (GitLab branch mqtt-decision-publisher)"
[ -f tb.env ] && ok "tb.env" || warn "no tb.env: no ThingsBoard address and token"

echo "6. Network at boot"
if command -v nmcli >/dev/null; then
  if nmcli -t -f NAME,TYPE,AUTOCONNECT connection show | grep -Eq ':(802-11-wireless|802-3-ethernet):yes$'; then
    ok "network connection that connects by itself:"
    nmcli -t -f NAME,TYPE,AUTOCONNECT connection show | grep -E ':(802-11-wireless|802-3-ethernet):yes$' | sed 's/^/          /'
  else
    warn "no Wi-Fi/Ethernet connection with autoconnect: nmcli connection modify <name> connection.autoconnect yes"
  fi
else
  warn "nmcli not found, check by hand that the Jetson joins the network after boot"
fi

echo "7. Service $SERVICE"
sed "s#/home/garage/IoTGarage/SOFTWARE/alpr#$ALPR_DIR#g" deploy/$SERVICE.service \
  > /etc/systemd/system/$SERVICE.service || fail "could not write /etc/systemd/system/$SERVICE.service"
systemctl daemon-reload
systemctl enable --quiet $SERVICE || fail "systemctl enable $SERVICE failed"
systemctl restart $SERVICE || fail "systemctl restart $SERVICE failed"
ok "installed and started, starts at every boot"

echo
[ "$WARNINGS" -gt 0 ] && echo "Done, with $WARNINGS warning(s) above." || echo "Done."
echo "  systemctl status $SERVICE        is it running?"
echo "  journalctl -u $SERVICE -f        live log (\"Running.\" and \"first frame\" when it is up)"
echo "  sudo systemctl stop $SERVICE     before ./run.sh by hand; start again with: sudo systemctl start $SERVICE"
echo "Test: switch the Jetson off and on, then check the log and the stream on port 8000 (TC-A05)."
