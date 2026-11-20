#!/bin/bash

# 1. Define environment variables
CONDA_PATH="$HOME/miniconda3"
ENV_NAME="ros2"
PYTHON_VERSION="3.10"

# 2. Initialize Conda for this script's subshell
if [ -f "$CONDA_PATH/etc/profile.d/conda.sh" ]; then
    . "$CONDA_PATH/etc/profile.d/conda.sh"
else
    echo "Error: conda.sh not found at $CONDA_PATH"
    exit 1
fi

# 3. Create the environment if it doesn't already exist
if [ -d "$CONDA_PATH/envs/$ENV_NAME" ]; then
    echo "Environment '$ENV_NAME' already exists."
else
    echo "Creating Conda environment '$ENV_NAME' with Python $PYTHON_VERSION..."
    conda create -y -n "$ENV_NAME" python="$PYTHON_VERSION"
fi

# 4. Activate the environment
conda activate "$ENV_NAME" || { echo "Error: could not activate '$ENV_NAME'."; exit 1; }

# 5. Install ROS 2 Humble, gazebo and related packages using APT
sudo apt update && sudo apt install -y curl
export ROS_APT_SOURCE_VERSION=$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
curl -L -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb 

sudo apt update && sudo apt install -y ros-humble-desktop gazebo ros-humble-xacro ros-humble-gazebo-ros-pkgs

# 6. Install rosdep build tools; initialize rosdep
python -m pip install rosdep colcon-common-extensions empy==3.3.4 lark-parser lxml
sudo "$CONDA_PREFIX/bin/rosdep" init
rosdep update

# 7. Install other build tools
# python -m pip install colcon-override-check

echo "Done."