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

# 5. Source the workspace's local setup file
cd "$WORKSPACE_DIR"
source install/local_setup.bash

#장애물 없는 환경
sudo killall -9 gazebo gzserver gzclient 
ros2 launch simulation_pkg driving_sim.launch.py
# 4 bit : 6.1GB VMEM, 1.0s/frame
# 8 bit : 9.2GB, 1.75s/frame
# 16 or 32 bit : 15.2GB, 0.6s/frame
# MEM: 18GB

# Manual execution
# gazebo ./src/simulation_pkg/worlds/track.world --verbose -s libgazebo_ros_factory.so
# ros2 run simulation_pkg load_ego_car_node
# ros2 run e2e_pkg resnet18_node
# ros2 run simulation_pkg sim_simulation_sender_node 

# #장애물 없는 환경
# sudo killall -9 gazebo gzserver gzclient; ros2 launch simulation_pkg driving_sim.launch.py

# #장애물 및 신호등 있는 환경
# sudo killall -9 gazebo gzserver gzclient; ros2 launch simulation_pkg mission_sim.launch.py

# #주차 환경
# sudo killall -9 gazebo gzserver gzclient; ros2 launch simulation_pkg parking_sim.launch.py