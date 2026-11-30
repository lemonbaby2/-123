cmake_minimum_required(VERSION 3.16)
project(week09_gazebo)

find_package(ament_cmake REQUIRED)

# 世界 / 桥接 yaml / rviz 配置 / launch，全部装到 share/week09_gazebo/
install(DIRECTORY worlds launch rviz config
        DESTINATION share/${PROJECT_NAME})

# 两个可执行脚本要能被 ros2 run 找到，必须装到 lib/<pkg>/
install(PROGRAMS
        scripts/gz_pose_relay.py
        scripts/check_w09.sh
        DESTINATION lib/${PROJECT_NAME})

ament_package()
