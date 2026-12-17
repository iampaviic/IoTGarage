#!/bin/bash
# Start the alpr-dev container and run the ALPR pipeline.
# Usage: sudo ./run.sh                          -> runs main.py
#        sudo ./run.sh bash                     -> opens a shell in the container instead
#        sudo SAVE_CROPS=1 PLATE_CONF=0.5 ./run.sh   -> with options (see main.py docstring)
cd "$(dirname "$0")"
if [ $# -eq 0 ]; then set -- python3 main.py; fi

# Stable camera paths (by serial number), mapped to fixed names inside the container.
ENTRY_CAM=/dev/v4l/by-id/usb-046d_Brio_105_2531ZB210048-video-index0
# EXIT_CAM=/dev/v4l/by-id/<exit-camera-id>-video-index0

# Options passed through to main.py (only if set; otherwise main.py defaults apply).
ENV_VARS=(SAVE_CROPS SAVE_ALL_CROPS PLATE_CONF PLATE_MODEL PORT PLATE_LABEL)
ENV_ARGS=()
for v in "${ENV_VARS[@]}"; do ENV_ARGS+=(-e "$v"); done

docker run -it --rm --runtime nvidia --ipc=host --network host \
  --device "$ENTRY_CAM":/dev/video-entry \
  "${ENV_ARGS[@]}" \
  -v "$(pwd)":/workspace -w /workspace \
  alpr-dev "$@"
status=$?
# For the exit camera, add above:  --device "$EXIT_CAM":/dev/video-exit \

# The container runs as root, so files it created (crops, test crops, TensorRT engine)
# belong to root. Give them back to the user who ran sudo, so they can be edited/deleted.
if [ -n "$SUDO_USER" ]; then
  chown -R "$SUDO_USER": crops testdata models 2>/dev/null
fi
exit $status