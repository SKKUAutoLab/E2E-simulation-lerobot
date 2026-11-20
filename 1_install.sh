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

# 4. Install additional packages using pip
if [ "$ROS_INSTALL" = apt ]; then
    python -m pip install numpy==1.26.4 opencv-python
fi
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
python -m pip install pyserial pynput huggingface_hub
# python -m pip install ultralytics==8.2.69
# python -m pip install setuptools==58.2.0
# python -m pip install transformers
# curl -s https://packagecloud.io/install/repositories/github/git-lfs/script.deb.sh | sudo bash

# 5. 패키지 폴더의 모든 내용을 .gazebo/models 폴더로 복사
MODELS_DIR="$HOME/.gazebo/models"
mkdir -p "$MODELS_DIR"

SOURCE_MODELS_DIR="$WORKSPACE_DIR/src/simulation_pkg/models"
if [ -d "$SOURCE_MODELS_DIR" ]; then
    echo "$SOURCE_MODELS_DIR의 내용을 $MODELS_DIR로 복사합니다."
    cp -r "$SOURCE_MODELS_DIR/"* "$MODELS_DIR/"
else
    echo "$SOURCE_MODELS_DIR 폴더가 존재하지 않습니다."
fi

rm -rf "$MODELS_DIR/etc" # .gazebo/models 폴더 안의 etc 폴더 삭제


# 6. .bashrc에 기본 설정 추가
BASHRC_FILE="$HOME/.bashrc"

add_alias() {
    local alias_cmd="$1"
    if ! grep -q "$alias_cmd" "$BASHRC_FILE"; then
        echo "$alias_cmd" >> "$BASHRC_FILE"
        echo "'$alias_cmd'가 추가되었습니다."
    else
        echo "'$alias_cmd'가 이미 존재합니다."
    fi
}

if ! grep -q "export ROS_DOMAIN_ID=" "$BASHRC_FILE"; then
    echo "export ROS_DOMAIN_ID=0 # 0~232 사이의 숫자로 변경" >> "$BASHRC_FILE"
    echo "ROS_DOMAIN_ID 설정이 추가되었습니다."
else
    echo "ROS_DOMAIN_ID 설정이 이미 존재합니다."
fi

add_alias "alias MOVE='ros2 service call /go std_srvs/srv/SetBool \"{data: true}\"'"
add_alias "alias STOP='ros2 service call /go std_srvs/srv/SetBool \"{data: false}\"'"

if ! grep -q "qqq()" "$BASHRC_FILE"; then
    cat << 'EOF' >> "$BASHRC_FILE"
qqq() {
    PIDS=$(ps aux | grep '[g]zserver' | awk '{print $2}')

    for pid in $PIDS; do
        kill -9 $pid
    done
}
EOF
    echo "qqq 함수가 추가되었습니다."
else
    echo "qqq 함수가 이미 존재합니다."
fi

add_alias "alias bashrc='gedit ~/.bashrc'"
# add_alias "alias ㅠㅁ녹ㅊ='gedit ~/.bashrc'"
add_alias "alias bashup='source ~/.bashrc'"
# add_alias "alias ㅠㅁ노ㅕㅔ='source ~/.bashrc'"
add_alias "alias c='clear'"
# add_alias "alias ㅊ='clear'"
add_alias "alias rma='rm -rf'"

echo "변경된 .bashrc를 적용합니다."
source "$HOME/.bashrc"