from setuptools import setup

package_name = 'ros2_classroom_lab'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/classroom_demo.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    description='ROS 2 classroom exercises (Humble/Jazzy/Lyrical)',
    license='MIT',
    entry_points={
        'console_scripts': [
            'demo_publisher = ros2_classroom_lab.demo_publisher:main',
            'topic_monitor = ros2_classroom_lab.topic_monitor:main',
            'cmd_vel_publisher = ros2_classroom_lab.cmd_vel_publisher:main',
        ],
    },
)
