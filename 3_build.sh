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

# 5. Build the workspace using colcon
cd "$WORKSPACE_DIR"
colcon build --symlink-install

# colcon build --packages-select interfaces_pkg --allow-overriding interfaces_pkg 
# source install/local_setup.bash

# colcon build --symlink-install --packages-select camera_perception_pkg --allow-overriding camera_perception_pkg 
# source install/local_setup.bash

# colcon build --symlink-install --packages-select decision_making_pkg --allow-overriding decision_making_pkg 
# source install/local_setup.bash

# colcon build --symlink-install --packages-select debug_pkg --allow-overriding debug_pkg 
# source install/local_setup.bash

# colcon build --symlink-install --packages-select simulation_pkg --allow-overriding simulation_pkg
# source install/local_setup.bash

# colcon build --symlink-install --packages-select lidar_perception_pkg --allow-overriding lidar_perception_pkg
# source install/local_setup.bash