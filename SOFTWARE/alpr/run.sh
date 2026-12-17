#!/bin/bash
# Start the alpr-dev container and run the ALPR pipeline.
# Usage: sudo ./run.sh                          -> runs main.py
#        sudo ./run.sh bash                     -> opens a shell in the container instead
#        sudo SAVE_CROPS=1 PLATE_CONF=0.5 ./run.sh   -> with options (see main.py docstring)
#        sudo TB_ENABLED=0 ./run.sh             -> messages only logged, no ThingsBoard
#
# ThingsBoard settings (TB_HOST, TB_TOKEN, ...) go in tb.env next to this script,
# one VAR=value per line. tb.env is gitignored: the token must not end up in the repo.
# Values given on the command line (sudo VAR=... ./run.sh) win over tb.env.
cd "$(dirname "$0")"
if [ $# -eq 0 ]; then set -- python3 main.py; fi

# Load tb.env, but don't override variables already set on the command line.
if [ -f tb.env ]; then
  while IFS='=' read -r key val || [ -n "$key" ]; do
    key="${key//[[:space:]]/}"
    [[ -z "$key" || "$key" == \#* ]] && continue
    val="${val%$'\r'}"
    val="${val#"${val%%[![:space:]]*}"}"; val="${val%"${val##*[![:space:]]}"}"   # trim spaces
    [ -z "${!key+x}" ] && export "$key=$val"
  done < tb.env
fi

# Stable camera paths (by serial number), mapped to fixed names inside the container.
ALPR_CAM=/dev/v4l/by-id/usb-046d_Brio_105_2531ZB210048-video-index0   # sees both ramps
# Second camera: set EXIT_CAM=/dev/v4l/by-id/... here, map it below, and see REGIONS in main.py.

# Options passed through to the container (only if set; otherwise the defaults apply).
#   main.py: SAVE_CROPS SAVE_ALL_CROPS PLATE_CONF PLATE_MODEL PORT PLATE_LABEL
#   gate.py: TB_ENABLED TB_HOST TB_PORT TB_TOKEN TB_TLS TB_CA_CERT TB_CLIENT_CERT TB_CLIENT_KEY
#            TB_GATEWAY COOLDOWN_S
# Cert files: put them in certs/ (gitignored); inside the container that's /workspace/certs.
ENV_VARS=(SAVE_CROPS SAVE_ALL_CROPS PLATE_CONF PLATE_MODEL PORT PLATE_LABEL
          TB_ENABLED TB_HOST TB_PORT TB_TOKEN TB_TLS TB_CA_CERT TB_CLIENT_CERT TB_CLIENT_KEY
          TB_GATEWAY COOLDOWN_S)
ENV_ARGS=()
for v in "${ENV_VARS[@]}"; do ENV_ARGS+=(-e "$v"); done

docker run -it --rm --runtime nvidia --ipc=host --network host \
  --device "$ALPR_CAM":/dev/video-alpr \
  "${ENV_ARGS[@]}" \
  -v "$(pwd)":/workspace -w /workspace \
  alpr-dev "$@"
status=$?
# For a second camera, add above:  --device "$EXIT_CAM":/dev/video-exit \

# The container runs as root, so files it created (crops, test crops, TensorRT engine)
# belong to root. Give them back to the user who ran sudo, so they can be edited/deleted.
if [ -n "$SUDO_USER" ]; then
  chown -R "$SUDO_USER": crops testdata models 2>/dev/null
fi
exit $status