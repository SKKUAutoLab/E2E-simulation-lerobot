"""SmolVLA driving node — one file, two modes.

Client mode (default, system Python 3.10 + ROS 2 Humble):
    ros2 run e2e_pkg smolvla_node
    Mirrors lightemma_node's ROS plumbing (synced /camera/image_raw + /front_pose,
    lockstep pause/unpause, MotionCommand on topic_control_signal, per-frame JSON
    dumps to output/pred/) and drains a pending-action buffer, requesting a new
    50-action chunk from the server whenever the buffer empties.

Server mode (conda env `lerobot`, Python 3.12, any cwd):
    python smolvla_node.py --server [--checkpoint DIR] [--host H] [--port P]
    Loads the SmolVLA checkpoint and serves action chunks over a localhost TCP
    socket. Everything it loads lives in the workspace-root weights/ folder: the
    fine-tuned checkpoint and the base SmolVLM2 backbone (BASE_VLM).

Module-level imports are stdlib-only so the same file imports cleanly in both
environments; ROS and lerobot are imported lazily inside their own mode.
"""

import argparse
import base64
import json
import math
import socket
import struct
import sys
import time
import traceback
from pathlib import Path

# ------------------------------------------------------ CONFIG ------------------------------------------------------
LOCKSTEP_ENABLE = True   # Set to True to enable lock-step simulation
DRY_RUN = False          # True: run everything but never publish MotionCommand

# Server-side weights. `last` is a symlink to the final step. BASE_VLM replaces the
# checkpoint's cwd-relative vlm_model_name ("checkpoints/SmolVLM2-500M-Video-Instruct").
WEIGHTS_DIR = Path(__file__).resolve().parents[3] / "weights"   # <workspace>/weights
BASE_VLM = WEIGHTS_DIR / "SmolVLM2-500M-Video-Instruct"
CHECKPOINT = WEIGHTS_DIR / "smolvla_gazebo" / "checkpoints" / "last" / "pretrained_model"
# CHECKPOINT = Path.home() / "vla/lerobot/outputs/train/smolvla_gazebo_v1.1-3/checkpoints/last/pretrained_model"

# Task string the policy was trained with (convert_gazebo_to_lerobot_v1.1.py).
TASK = "Drive the car around the track, following the lane."

# Chunk cadence: dataset is 10 Hz, sim camera is 30 Hz -> one action = 3 sim frames.
# The server always returns the full 50-action chunk; the client consumes the first
# CHUNK_ACTIONS_USED actions, holding each for FRAMES_PER_ACTION frames, then re-infers.
CHUNK_ACTIONS_USED = 10
FRAMES_PER_ACTION = 3

# Client <-> server socket
SMOLVLA_HOST = "127.0.0.1"
SMOLVLA_PORT = 8791
JPEG_QUALITY = 95            # matches the cv2 default used by the capture nodes
CONNECT_TIMEOUT_S = 2.0
REQUEST_TIMEOUT_S = 120.0

# Policy feature keys (checkpoint config.json / dataset info.json)
IMG_KEY = "observation.images.front"
STATE_KEY = "observation.state"
# ------------------------------------------------------ CONFIG ------------------------------------------------------


# ------------------------------------------------ socket protocol ---------------------------------------------------
# 4-byte big-endian length prefix + UTF-8 JSON, both directions.

def _send_msg(sock, obj):
    data = json.dumps(obj).encode("utf-8")
    sock.sendall(struct.pack(">I", len(data)) + data)


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def _recv_msg(sock):
    header = _recv_exact(sock, 4)
    if header is None:
        return None
    (length,) = struct.unpack(">I", header)
    data = _recv_exact(sock, length)
    if data is None:
        return None
    return json.loads(data.decode("utf-8"))


# ------------------------------------------------- server (smolvla env) ---------------------------------------------

def _load_smolvla(checkpoint):
    """Load policy + the checkpoint's own serialized pre/post processor pipelines."""
    import torch

    from lerobot.configs.policies import PreTrainedConfig
    from lerobot.policies import make_pre_post_processors
    from lerobot.policies.smolvla import SmolVLAPolicy

    if not torch.cuda.is_available():
        print("⚠️  CUDA not available — the checkpoint is configured for cuda and will likely fail to load.")

    # Without a local backbone, transformers would treat vlm_model_name as a Hub repo id.
    if not (BASE_VLM / "config.json").is_file():
        sys.exit(f"❌ Base VLM not found at {BASE_VLM}")
    config = PreTrainedConfig.from_pretrained(checkpoint)
    config.vlm_model_name = str(BASE_VLM)

    policy = SmolVLAPolicy.from_pretrained(checkpoint, config=config)
    preprocess, postprocess = make_pre_post_processors(policy.config, checkpoint)
    return policy, preprocess, postprocess


def _predict_chunk(policy, preprocess, postprocess, image_chw01, state, task):
    """One fresh inference -> the full n_action_steps chunk, un-normalized.

    image_chw01: numpy float32 (3, H, W), RGB, values in [0, 1]
    state:       iterable of 5 floats [x, y, yaw, vx, vy] (world frame, raw units)
    Returns list of [speed, steering] pairs in MotionCommand units.
    """
    import torch

    obs = {
        IMG_KEY: torch.from_numpy(image_chw01),
        STATE_KEY: torch.tensor(list(state), dtype=torch.float32),
        "task": task,
    }
    # reset() empties the action queue so the first select_action call runs the model
    # and queues all n_action_steps actions; the remaining calls are free queue pops.
    policy.reset()
    batch = preprocess(obs)
    actions = []
    for _ in range(policy.config.n_action_steps):
        action = postprocess(policy.select_action(batch))  # (1, 2) float32 on cpu
        actions.append([float(action[0, 0]), float(action[0, 1])])
    return actions


def _jpeg_b64_to_chw01(image_jpeg_b64):
    """JPEG (base64) -> RGB float32 CHW in [0, 1], the format the policy expects."""
    import io

    import numpy as np
    from PIL import Image as PILImage

    with PILImage.open(io.BytesIO(base64.b64decode(image_jpeg_b64))) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0  # HWC
    return np.ascontiguousarray(arr.transpose(2, 0, 1))               # CHW


def server_main(argv=None):
    parser = argparse.ArgumentParser(description="SmolVLA inference server")
    parser.add_argument("--server", action="store_true", help="run in server mode (this mode)")
    parser.add_argument("--checkpoint", default=str(CHECKPOINT))
    parser.add_argument("--host", default=SMOLVLA_HOST)
    parser.add_argument("--port", type=int, default=SMOLVLA_PORT)
    args = parser.parse_args(argv)

    import numpy as np

    print(f"⏳ Loading SmolVLA checkpoint: {args.checkpoint}")
    t0 = time.time()
    policy, preprocess, postprocess = _load_smolvla(args.checkpoint)
    print(f"✅ Policy loaded in {time.time() - t0:.1f}s "
          f"(chunk_size={policy.config.chunk_size}, n_action_steps={policy.config.n_action_steps})")

    # Warmup: pay CUDA init / lazy allocations before the first real frame.
    t0 = time.time()
    _predict_chunk(policy, preprocess, postprocess,
                   np.zeros((3, 480, 640), dtype=np.float32), [0.0] * 5, TASK)
    print(f"✅ Warmup inference done in {time.time() - t0:.1f}s")

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(1)
    print(f"✅ Serving on {args.host}:{args.port} — waiting for the ROS client.")

    try:
        while True:
            conn, addr = srv.accept()
            print(f"🔌 Client connected: {addr}")
            try:
                while True:
                    request = _recv_msg(conn)
                    if request is None:
                        break
                    if request.get("cmd") == "ping":
                        _send_msg(conn, {"cmd": "pong"})
                        continue
                    t1 = time.time()
                    try:
                        image = _jpeg_b64_to_chw01(request["image_jpeg_b64"])
                        actions = _predict_chunk(policy, preprocess, postprocess,
                                                 image, request["state"], request.get("task", TASK))
                        latency = time.time() - t1
                        _send_msg(conn, {"frame_id": request.get("frame_id"),
                                         "actions": actions,
                                         "latency_s": latency})
                        print(f"📤 frame {request.get('frame_id')}: {len(actions)} actions in {latency:.2f}s "
                              f"(first: speed={actions[0][0]:.2f}, steering={actions[0][1]:.2f})")
                    except Exception as e:
                        traceback.print_exc()
                        _send_msg(conn, {"frame_id": request.get("frame_id"), "error": str(e)})
            except (ConnectionResetError, BrokenPipeError):
                pass
            finally:
                conn.close()
                print("🔌 Client disconnected.")
    except KeyboardInterrupt:
        print("Server shutting down.")
    finally:
        srv.close()


# ------------------------------------------------- client (ROS env) -------------------------------------------------

try:
    import cv2
    import rclpy
    from cv_bridge import CvBridge
    from interfaces_pkg.msg import MotionCommand
    from message_filters import ApproximateTimeSynchronizer, Subscriber
    from nav_msgs.msg import Odometry
    from rclpy.node import Node
    from rclpy.qos import QoSDurabilityPolicy, QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy
    from sensor_msgs.msg import Image
    from std_srvs.srv import Empty
    _ROS_AVAILABLE = True
except ImportError:
    _ROS_AVAILABLE = False
    Node = object  # keep the class definition importable in the server env


class SmolVLANode(Node):
    def __init__(self):
        super().__init__('smolvla_node')

        # QoS for publication
        qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            durability=QoSDurabilityPolicy.VOLATILE,
            depth=1,
        )

        # Subscribers for image and odometry, synchronized with ApproximateTimeSynchronizer
        self.image_sub = Subscriber(self, Image, '/camera/image_raw', qos_profile=qos)
        self.odom_sub = Subscriber(self, Odometry, '/front_pose', qos_profile=qos)
        self.sync = ApproximateTimeSynchronizer(
            [self.image_sub, self.odom_sub],
            queue_size=5,
            slop=0.02,
        )
        self.sync.registerCallback(self.synced_callback)

        # Publisher for MotionCommand
        self.publisher = self.create_publisher(MotionCommand, 'topic_control_signal', qos)

        # Create clients for Gazebo Pause/Unpause services
        if LOCKSTEP_ENABLE:
            self.pause_client = self.create_client(Empty, '/pause_physics')
            self.unpause_client = self.create_client(Empty, '/unpause_physics')
            self.pause_client.wait_for_service()
            self.unpause_client.wait_for_service()
            self.get_logger().info("✅ '/pause_physics' and '/unpause_physics' services are available.")

        # Image converter
        self.bridge = CvBridge()

        # Connect to the SmolVLA inference server (blocks until it is up and warmed).
        self.sock = None
        self.connect_to_server(blocking=True)

        # Buffer of scheduled (speed, steering) commands, one entry per sim frame
        self.pending_commands = []
        self.next_frame_id = 0
        self.chunk_id = 0

        # Setup for output
        Path("output/images").mkdir(parents=True, exist_ok=True)
        Path("output/pred").mkdir(parents=True, exist_ok=True)

        self.get_logger().info("✅ SmolVLA Node Initialized.")

    # ------------------------------------------------ server link ------------------------------------------------

    def connect_to_server(self, blocking):
        """Connect (and ping) the inference server. blocking=True retries forever."""
        attempt = 0
        while True:
            sock = None
            try:
                sock = socket.create_connection((SMOLVLA_HOST, SMOLVLA_PORT), timeout=CONNECT_TIMEOUT_S)
                sock.settimeout(REQUEST_TIMEOUT_S)
                _send_msg(sock, {"cmd": "ping"})
                reply = _recv_msg(sock)
                if reply is None or reply.get("cmd") != "pong":
                    raise ConnectionError(f"unexpected handshake reply: {reply}")
                self.sock = sock
                self.get_logger().info(f"✅ Connected to SmolVLA server at {SMOLVLA_HOST}:{SMOLVLA_PORT}.")
                return True
            except OSError as e:
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
                if not blocking:
                    self.get_logger().error(f"❌ Cannot reach SmolVLA server: {e}")
                    return False
                if attempt % 10 == 0:
                    self.get_logger().info(
                        f"⏳ Waiting for SmolVLA server at {SMOLVLA_HOST}:{SMOLVLA_PORT} "
                        f"(start it with 6_smolvla_server.sh) ...")
                attempt += 1
                time.sleep(1.0)

    def request_chunk(self, frame_id, cv_image, state):
        """Send one frame to the server, return (actions, latency_s) or (None, 0.0).

        cv_image is the raw bgr8 frame: cv2.imencode assumes BGR input, so the JPEG
        holds true colors and the server's PIL decode yields RGB — the exact pipeline
        the training data went through (cv2.imwrite -> PIL convert("RGB")).
        """
        if self.sock is None and not self.connect_to_server(blocking=False):
            return None, 0.0
        try:
            ok, buf = cv2.imencode('.jpg', cv_image, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
            if not ok:
                raise RuntimeError("cv2.imencode failed")
            request = {
                "frame_id": frame_id,
                "image_jpeg_b64": base64.b64encode(buf.tobytes()).decode("ascii"),
                "state": [float(v) for v in state],
                "task": TASK,
            }
            t1 = time.time()
            _send_msg(self.sock, request)
            reply = _recv_msg(self.sock)
            latency = time.time() - t1
            if reply is None:
                raise ConnectionError("server closed the connection")
            if "actions" not in reply:
                raise RuntimeError(f"server error: {reply.get('error', reply)}")
            return reply["actions"], latency
        except Exception as e:
            self.get_logger().error(f"❌ Inference request failed: {e}")
            try:
                if self.sock is not None:
                    self.sock.close()
            except OSError:
                pass
            self.sock = None
            return None, 0.0

    # ------------------------------------------------- callback --------------------------------------------------

    def synced_callback(self, img_msg, odom_msg):
        # Pause simulator
        if LOCKSTEP_ENABLE:
            self.pause_client.call_async(Empty.Request())

        speed, steering = 0.0, 0.0
        try:
            pose = odom_msg.pose.pose
            twist = odom_msg.twist.twist
            yaw = self.quaternion_to_yaw(pose.orientation)

            frame_id = self.next_frame_id
            self.next_frame_id += 1

            # observation.state = [x, y, yaw, vx, vy], world frame, raw units
            state = [pose.position.x, pose.position.y, yaw, twist.linear.x, twist.linear.y]

            # If no pending commands, ask the server for a fresh action chunk
            inference_info = None
            if not self.pending_commands:
                cv_image = self.bridge.imgmsg_to_cv2(img_msg, desired_encoding='bgr8')
                actions, latency = self.request_chunk(frame_id, cv_image, state)
                if actions is None:
                    self.pending_commands = [(0.0, 0.0)]
                    inference_info = {"chunk_id": self.chunk_id, "error": "server request failed"}
                else:
                    used = actions[:CHUNK_ACTIONS_USED]
                    self.pending_commands = [
                        (float(a[0]), float(a[1])) for a in used for _ in range(FRAMES_PER_ACTION)
                    ]
                    inference_info = {
                        "checkpoint": str(CHECKPOINT),
                        "chunk_id": self.chunk_id,
                        "actions": actions,
                        "actions_returned": len(actions),
                        "chunk_actions_used": CHUNK_ACTIONS_USED,
                        "frames_per_action": FRAMES_PER_ACTION,
                        "latency_s": latency,
                    }
                    self.get_logger().info(
                        f"🧠 Chunk {self.chunk_id}: {len(actions)} actions in {latency:.2f}s, "
                        f"scheduled {len(self.pending_commands)} frame-commands")
                    # Save the frame the chunk was predicted from (capture-pipeline format)
                    cv2.imwrite(str(Path("output") / "images" / f"{frame_id:06d}.jpg"), cv_image)
                self.chunk_id += 1

            # Pop the next scheduled command for this frame
            speed, steering = self.pending_commands.pop(0)

            # Round the steering and speed values (seems the resnet18 model was overfit to this)
            # steering = round(steering) * 1.0
            # speed = round(speed) * 1.0

            # Per-frame JSON dump, same schema as resnet18_node / lightemma_node
            frame_data = {
                "frame_id": frame_id,
                "timestamp": {
                    "sec": img_msg.header.stamp.sec,
                    "nanosec": img_msg.header.stamp.nanosec
                },
                "signals": {
                    "speed": speed,
                    "steering": steering
                },
                "pose": {
                    "position": {
                        "x": pose.position.x,
                        "y": pose.position.y,
                        "z": pose.position.z
                    },
                    "orientation": {
                        "yaw": yaw
                    },
                    "velocity": {
                        "vx": twist.linear.x,
                        "vy": twist.linear.y
                    },
                },
            }
            if inference_info is not None:
                frame_data["inference"] = inference_info
            with open(Path("output") / "pred" / f"{frame_id:06d}.json", "w") as of:
                json.dump(frame_data, of, indent=4)

        except Exception as e:
            self.get_logger().error(f"❌ Callback error: {e}")
            self.get_logger().error(traceback.format_exc())
        finally:
            # Unpause simulator
            if LOCKSTEP_ENABLE:
                self.unpause_client.call_async(Empty.Request())

        if not DRY_RUN:
            self.send_motion_command(speed, steering)

    def quaternion_to_yaw(self, quat):
        siny_cosp = 2.0 * (quat.w * quat.z + quat.x * quat.y)
        cosy_cosp = 1.0 - 2.0 * (quat.y * quat.y + quat.z * quat.z)
        return math.atan2(siny_cosp, cosy_cosp)

    def send_motion_command(self, speed, steering):
        """ Publish MotionCommand — policy outputs are already in command units. """
        cmd = MotionCommand()
        cmd.steering = float(steering)
        cmd.left_speed = float(speed)
        cmd.right_speed = float(speed)

        self.publisher.publish(cmd)
        self.get_logger().info(
            f"📤 Published MotionCommand: speed={cmd.left_speed:.2f}, steering={cmd.steering:.2f}"
            "\n----------------------------------------------"
        )

    def destroy_node(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        super().destroy_node()


def client_main(args=None):
    if not _ROS_AVAILABLE:
        sys.exit(
            "❌ ROS 2 imports unavailable. Client mode needs the ROS environment "
            "(source /opt/ros/humble/setup.bash + the workspace install/local_setup.bash). "
            "For the inference server, run with --server inside the `lerobot` conda env."
        )
    rclpy.init(args=args)
    node = None
    try:
        # Constructor can block waiting for the inference server; keep it inside
        # the try so Ctrl+C during that wait still shuts rclpy down cleanly.
        node = SmolVLANode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.shutdown()


def main(args=None):
    if "--server" in sys.argv[1:]:
        server_main()
    else:
        client_main(args)


if __name__ == '__main__':
    main()
