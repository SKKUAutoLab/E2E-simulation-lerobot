#!/usr/bin/env python3

import os
import subprocess
from launch_ros.actions import Node
from launch import LaunchDescription
from launch.actions import ExecuteProcess
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
        
    subprocess.run(['killall', 'gzserver'])
    subprocess.run(['killall', 'gzclient'])
    
    package_dir=get_package_share_directory('simulation_pkg')
    world_file = os.path.join(package_dir, 'worlds', 'track.world')
        
    return LaunchDescription([
        ExecuteProcess(
            cmd=['gazebo', '--verbose', world_file, '-s', 'libgazebo_ros_factory.so', '-s', 'libgazebo_ros_init.so'],
            output='screen'),
            
        ExecuteProcess(
            cmd=['rqt'], 
            output='screen'),
        
        # Node(
        #     package='simulation_pkg', 
        #     executable='video_recording_node',
        #     output='screen'
        # ),
        
        Node(
            package='simulation_pkg',
            executable='load_ego_car_node',
            output='screen'
        ),

        # Node(
        #     package='camera_perception_pkg', 
        #     executable='yolov8_node',
        #     output='screen'
        # ),
        
        # Node(
        #     package='debug_pkg',
        #     executable='yolov8_visualizer_node',
        #     output='screen'
        # ),   

        # Node(
        #     package='debug_pkg',
        #     executable='path_visualizer_node',
        #     output='screen'
        # ),
        
        # Node(
        #     package='camera_perception_pkg', 
        #     executable='lane_info_extractor_node',
        #     output='screen'
        # ),

        # Node(
        #     package='decision_making_pkg', 
        #     executable='path_planner_node',
        #     output='screen'
        # ),
       
        # Node(
        #     package='decision_making_pkg', 
        #     executable='motion_planner_node',
        #     output='screen'
        # ),
       
        Node(
            package='simulation_pkg', 
            executable='sim_simulation_sender_node',
            output='screen'
        ),

        # Node(
        #     package='lidar_perception_pkg', 
        #     executable='lidar_publisher_node',
        #     output='screen'
        # ),
        # Node(
        #     package='lidar_perception_pkg', 
        #     executable='lidar_processor_node',
        #     output='screen'
        # ),
        # Node(
        #     package='lidar_perception_pkg', 
        #     executable='lidar_obstacle_detector_node',
        #     output='screen'
        # ),
               
        # Node(
        #     package='e2e_pkg', 
        #     executable='resnet18_node',
        #     output='screen'
        # ),

        Node(
            package='e2e_pkg', 
            executable='smolvla_node',
            output='screen'
        ),

        # Node(
        #     package='e2e_pkg', 
        #     executable='lightemma_node',
        #     output='screen'
        # ),

        # Node(
        #     package='e2e_pkg', 
        #     executable='safeauto_node',
        #     output='screen'
        # ),
        # Node(
        #     package='e2e_pkg', 
        #     executable='safeauto_server_node',
        #     output='screen'
        # ),
        # Node(
        #     package='e2e_pkg', 
        #     executable='safeauto_client_node',
        #     output='screen'
        # ),

        # In complete node, can cause issue
        # Node(
        #     package='e2e_pkg', 
        #     executable='e2e_motion_node',
        #     output='screen'
        # ),     
    ])