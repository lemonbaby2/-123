cmake_minimum_required(VERSION 3.16)
project(my_robot_description)

# 本包不带任何可执行文件，只做“模型资源安装”。
# 选 ament_cmake 的唯一理由：一条 install(DIRECTORY ...) 就能把
# urdf / meshes / launch / rviz / config 原样装到 share/<pkg>/ 下，
# 不需要写 setup.py 的 data_files 列表。
find_package(ament_cmake REQUIRED)

install(DIRECTORY urdf meshes launch rviz config
        DESTINATION share/${PROJECT_NAME})

ament_package()
