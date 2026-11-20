#!/bin/bash
# Launch the SmolVLA inference server in the `lerobot` conda env.
#
# Runs from any cwd: the checkpoint and the base SmolVLM2 backbone are both
# loaded from $WORKSPACE_DIR/weights/.
#
# Usage: ./6_smolvla_server.sh [--checkpoint DIR] [--host H] [--port P]

# 1. Define environment variables
CONDA_PATH="$HOME/miniconda3"
LEROBOT_ENV_NAME="lerobot"
WORKSPACE_DIR="$HOME/E2E-simulation"

# 2. Initialize Conda for this script's subshell
if [ -f "$CONDA_PATH/etc/profile.d/conda.sh" ]; then
    . "$CONDA_PATH/etc/profile.d/conda.sh"
else
    echo "Error: conda.sh not found at $CONDA_PATH"
    exit 1
fi

# 3. Run the server node in the lerobot conda env
ENV_PYTHON="$CONDA_PATH/envs/$LEROBOT_ENV_NAME/bin/python"
NODE="$WORKSPACE_DIR/src/e2e_pkg/e2e_pkg/smolvla_node.py"

[ -x "$ENV_PYTHON" ] || { echo "Error: no python in conda env '$LEROBOT_ENV_NAME' ($ENV_PYTHON)."; exit 1; }
[ -f "$NODE" ]       || { echo "Error: $NODE not found."; exit 1; }

exec conda run --no-capture-output -n "$LEROBOT_ENV_NAME" python -u "$NODE" --server "$@"