#!/bin/bash
# Start the alpr-dev container and run the ALPR pipeline.
# Usage: sudo ./run.sh                          -> runs main.py
#        sudo ./run.sh bash                     -> opens a shell in the container instead
#        sudo SAVE_CROPS=1 PLATE_CONF=0.5 ./run.sh   -> with options (see main.py docstring)
# At boot the systemd service garage-alpr runs this script (deploy/, README "Automatsko pokretanje").
# The camera can be used by one process only: stop the service before running by hand
#   sudo systemctl stop garage-alpr      ...      sudo systemctl start garage-alpr
cd "$(dirname "$0")"
if [ $# -eq 0 ]; then set -- python3 main.py; fi

# Stable camera paths (by serial number), mapped to fixed names inside the container.
ENTRY_CAM=/dev/v4l/by-id/usb-046d_Brio_105_2531ZB210048-video-index0
EXIT_CAM=      # e.g. /dev/v4l/by-id/<exit-camera-id>-video-index0; also uncomment "exit" in CAMERAS in main.py

# Options passed through to main.py (only if set; otherwise main.py defaults apply).
ENV_VARS=(SAVE_CROPS SAVE_ALL_CROPS PLATE_CONF PLATE_MODEL PORT PLATE_LABEL)
ENV_ARGS=(-e PYTHONUNBUFFERED=1)
for v in "${ENV_VARS[@]}"; do ENV_ARGS+=(-e "$v"); done

# A camera that is not connected (yet) is a clear error instead of a docker error.
# The systemd service retries every few seconds, so ALPR starts as soon as the camera is there.
DEVICE_ARGS=()
add_camera() {   # $1 = path on the Jetson, $2 = name inside the container
  if [ ! -e "$1" ]; then
    echo "[run.sh] camera not found: $1" >&2
    echo "[run.sh] connected cameras (set ENTRY_CAM / EXIT_CAM in run.sh):" >&2
    ls /dev/v4l/by-id/ >&2 2>/dev/null || echo "  none" >&2
    exit 1
  fi
  DEVICE_ARGS+=(--device "$1":"$2")
}
add_camera "$ENTRY_CAM" /dev/video-entry
if [ -n "$EXIT_CAM" ]; then add_camera "$EXIT_CAM" /dev/video-exit; fi

# -it only from a terminal; the systemd service has none.
# CONTAINER_NAME is set by the service, so it can stop the container by name.
EXTRA_ARGS=()
if [ -t 0 ] && [ -t 1 ]; then EXTRA_ARGS+=(-it); fi
if [ -n "$CONTAINER_NAME" ]; then EXTRA_ARGS+=(--name "$CONTAINER_NAME"); fi

docker run "${EXTRA_ARGS[@]}" --rm --runtime nvidia --ipc=host --network host \
  "${DEVICE_ARGS[@]}" \
  "${ENV_ARGS[@]}" \
  -v "$(pwd)":/workspace -w /workspace \
  alpr-dev "$@"
status=$?

# The container runs as root, so files it created (crops, test crops, TensorRT engine)
# belong to root. Give them back to the user who ran sudo, so they can be edited/deleted.
if [ -n "$SUDO_USER" ]; then
  chown -R "$SUDO_USER": crops testdata models 2>/dev/null
fi
exit $status
