#!/bin/bash

# 1. Define environment variables
CONDA_PATH="$HOME/miniconda3"
ENV_NAME="ros2"
PYTHON_VERSION="3.12"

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

# 5. Install ROS 2 Humble, gazebo and related packages using conda
conda config --env --add channels nodefaults
conda config --env --add channels conda-forge
conda config --env --add channels robostack-staging

conda install -y ros-humble-desktop ros-dev-tools gazebo ros-humble-xacro ros-humble-gazebo-ros-pkgs

# 6. Initialize rosdep
rosdep init
rosdep update

# 7. Install other build tools
# python -m pip install colcon-override-check

echo "Done."