from setuptools import setup, find_packages

package_name = 'hw_homework'

setup(
    name=package_name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', [
            'launch/homework_all.launch.py',
            'launch/turtle_rotate.launch.py',
        ]),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    description='ROS 2 homework solutions for topic/service/action/TF',
    license='MIT',
    entry_points={
        'console_scripts': [
            'turtle_spawner      = hw_homework.q2_turtle_spawner:main',
            'turtle_pose_printer = hw_homework.q2_pose_printer:main',
            'turtle_rotator      = hw_homework.q2_turtle_rotator:main',
            'move_action_server  = hw_homework.q3_action_server:main',
            'move_action_client  = hw_homework.q3_action_client:main',
            'tf_broadcaster      = hw_homework.q4_tf_broadcaster:main',
            'tf_listener         = hw_homework.q4_tf_listener:main',
        ],
    },
)
