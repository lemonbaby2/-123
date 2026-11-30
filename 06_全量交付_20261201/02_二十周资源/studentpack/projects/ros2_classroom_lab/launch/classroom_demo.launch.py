from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='ros2_classroom_lab',
            executable='demo_publisher',
            name='demo_publisher',
            output='screen',
        ),
        Node(
            package='ros2_classroom_lab',
            executable='topic_monitor',
            name='topic_monitor',
            output='screen',
        ),
    ])
