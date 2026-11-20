#!/bin/bash

# 1. Define environment variables
CONDA_PATH="$HOME/miniconda3"
ENV_NAME="ros2"
ROS_INSTALL="apt" # apt | conda
WORKSPACE_DIR="$HOME/E2E-simulation"

# 2. Initialize Conda for this script's subshell
if [ -f "$CONDA_PATH/etc/profile.d/conda.sh" ]; then
    . "$CONDA_PATH/etc/profile.d/conda.sh"
else
    echo "Error: conda.sh not found at $CONDA_PATH"
    exit 1
fi

# 3. Activate the environment
conda activate "$ENV_NAME" || { echo "Error: could not activate '$ENV_NAME'."; exit 1; }

# 4. Source the ROS 2 environment based on the installation method.
if [ "$ROS_INSTALL" = apt ]; then
    source /opt/ros/humble/setup.bash
else
    source "$CONDA_PREFIX/setup.bash"
fi

# 5. Install dependencies using rosdep
cd "$WORKSPACE_DIR"
# export AMENT_PREFIX_PATH=''
# export CMAKE_PREFIX_PATH=''
rosdep install -i --from-path src --rosdistro humble -y