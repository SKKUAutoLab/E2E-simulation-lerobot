import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from nav_msgs.msg import Odometry
from std_srvs.srv import Empty
from interfaces_pkg.msg import MotionCommand
from message_filters import Subscriber, ApproximateTimeSynchronizer
from cv_bridge import CvBridge
import cv2
import torch
import torch.nn as nn
from torchvision.models import resnet18
import torchvision.transforms as transforms
from rclpy.qos import QoSProfile, QoSHistoryPolicy, QoSDurabilityPolicy, QoSReliabilityPolicy

import os
import time
import json
import math

PUB_TOPIC_NAME = "topic_control_signal"

STEERING_MAX_ABS = 6.0
SPEED_MAX = 255.0

LOCKSTEP_ENABLE = True  # Set to True to enable lock-step simulation

class ResNet18SingleViewNode(Node):
    def __init__(self):
        super().__init__('resnet18_singleview_node')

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

        # Load trained ResNet18 model
        self.model = resnet18(weights=None)
        self.model.fc = nn.Linear(self.model.fc.in_features, 2)
        self.model.load_state_dict(torch.load('best_r1.pt', map_location='cpu'))
        self.model.eval()

        self.preprocess = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485]*3, std=[0.229]*3)
        ])

        self.get_logger().info("✅ ResNet18 Single-View Inference Node Initialized.")

        self.frame_id = 0

        os.makedirs(os.path.join("output", "images"), exist_ok=True)
        os.makedirs(os.path.join("output", "pred"), exist_ok=True)

    def synced_callback(self, img_msg: Image, odom_msg: Odometry):
        # Pause simulator
        if LOCKSTEP_ENABLE:
            self.pause_client.call_async(Empty.Request())

        try:
            cv_image = self.bridge.imgmsg_to_cv2(img_msg, desired_encoding='bgr8')
            input_tensor = self.preprocess(cv_image).unsqueeze(0)

            t1 = time.time()
            with torch.no_grad():
                output = self.model(input_tensor)
                steering_norm, speed_norm = output[0]
            t2 = time.time()

            # Denormalize outputs
            steering = steering_norm.item() * STEERING_MAX_ABS
            speed = speed_norm.item() * SPEED_MAX

            # Round steering and speed to integer, as resnet18 model seems to be overfitted to this.
            steering = round(steering) * 1.0
            speed = round(speed) * 1.0

            # Extract timestamp and pose from odometry
            stamp_sec = img_msg.header.stamp.sec
            stamp_nanosec = img_msg.header.stamp.nanosec

            pose = odom_msg.pose.pose
            twist = odom_msg.twist.twist
            yaw = self.quaternion_to_yaw(pose.orientation)

            ego_x = pose.position.x
            ego_y = pose.position.y
            ego_z = pose.position.z
            ego_yaw = yaw
            ego_vx = twist.linear.x
            ego_vy = twist.linear.y

            frame_data = {
                "frame_id": self.frame_id,
                "timestamp": {
                    "sec": stamp_sec,
                    "nanosec": stamp_nanosec
                },
                "signals": {
                    "speed": speed,
                    "steering": steering
                },
                "pose": {
                    "position": {
                        "x": ego_x,
                        "y": ego_y,
                        "z": ego_z
                    },
                    "orientation": {
                        "yaw": ego_yaw
                    },
                    "velocity": {
                        "vx": ego_vx,
                        "vy": ego_vy
                    },
                }
            }

            # Save image and JSON data
            image_path = os.path.join("output", "images", f"{self.frame_id:06d}.jpg")
            cv2.imwrite(image_path, cv_image)
            json_path = os.path.join("output", "pred", f"{self.frame_id:06d}.json")
            with open(json_path, "w") as of:
                json.dump(frame_data, of, indent=4)

            self.get_logger().info(f"Inference: frame {self.frame_id} - steering={steering:.2f}, speed={speed:.2f} - time: {(t2 - t1):.2f}s/img")

            cmd = MotionCommand()
            cmd.steering = round(steering)
            cmd.left_speed = round(speed)
            cmd.right_speed = round(speed)
            # cmd.left_speed = 150
            # cmd.right_speed = 150
            self.publisher.publish(cmd)

            self.get_logger().info(f"📤 Published: steering={cmd.steering}, speed={cmd.left_speed}")
        except Exception as e:
            self.get_logger().error(f"❌ Inference error: {e}")
        finally:
            # Unpause simulator
            if LOCKSTEP_ENABLE:
                self.unpause_client.call_async(Empty.Request())

        self.frame_id += 1

    def quaternion_to_yaw(self, quat):
        siny_cosp = 2.0 * (quat.w * quat.z + quat.x * quat.y)
        cosy_cosp = 1.0 - 2.0 * (quat.y * quat.y + quat.z * quat.z)
        return math.atan2(siny_cosp, cosy_cosp)


def main(args=None):
    rclpy.init(args=args)
    node = ResNet18SingleViewNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()