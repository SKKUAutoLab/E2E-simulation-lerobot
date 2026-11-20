# ROS 2 Humble + Gazebo Classic Simulation Setup

## 1. Prerequisites

- Ubuntu Linux 22.04.
- An NVIDIA GPU with working driver.
- Conda or Miniforge installed. This instruction uses Miniconda installed at `~/miniconda3`.
- For the SmolVLA server: a separate `lerobot` Conda environment with LeRobot installed.
- An ROS 2 workspace cloned from this repo into `~/E2E-simulation`:

```bash
git clone https://github.com/SKKUAutoLab/E2E-simulation-lerobot.git ~/E2E-simulation
cd ~/E2E-simulation
```

## 2. Install and build

Run, in order, from `~/E2E-simulation`:

```bash
bash 0_prepare_ros2_apt.sh   # Create ros2 Conda env; install ROS Humble, Gazebo and build tools
bash 1_install.sh            # Install necessary Python packages; copy Gazebo models; configure aliases
source ~/.bashrc             # Apply ROS_DOMAIN_ID and shell aliases to this terminal
bash 2_initialize.sh         # Install workspace dependencies using rosdep
bash 3_build.sh              # Build all ROS packages with colcon
```

**Note:** 
- The scripts use **APT** for ROS 2 Humble and Gazebo Classic (`ROS_INSTALL="apt"`), while Conda provides the Python environment. 
- The install script places simulation models in `~/.gazebo/models`. 
- The PyTorch command targets **CUDA 12.6**; choose a compatible build if needed.
- It is recommended to rebuild the packages whenever the source code is modified.

## 3. Launch and stop the simulation

Launch the simulation with:

```bash
bash 4_execution.sh
```

After use, press **Ctrl+C** to stop the simulation. To forcibly terminate any remaining Gazebo processes:

```bash
bash 5_killall.sh
```

## 4. Start the SmolVLA inference server

The simulation starts `smolvla_node`, which waits until this server is up, so the car won't drive without it. Start order doesn't matter.

This step uses the **`lerobot` Conda environment**, not `ros2`. The default server loads everything from `~/E2E-simulation/weights/`:

```
weights/
├── SmolVLM2-500M-Video-Instruct/                       # base VLM backbone
└── smolvla_gazebo/checkpoints/last/pretrained_model/   # fine-tuned policy (step 25000)
```

For demonstration, download both from the Hugging Face Hub once:

```bash
# Base VLM backbone, the ONNX exports are not needed
hf download HuggingFaceTB/SmolVLM2-500M-Video-Instruct --exclude "onnx/*" \
    --local-dir weights/SmolVLM2-500M-Video-Instruct
# Fine-tuned policy
hf download SKKUAutoLab/smolvla_gazebo --local-dir weights/smolvla_gazebo
```

Then, in a **separate terminal**:

```bash
cd ~/E2E-simulation
bash 6_smolvla_server.sh
# Optional node arguments:
# bash 6_smolvla_server.sh --checkpoint DIR --host HOST --port PORT
```

