cmake_minimum_required(VERSION 3.16)
project(gz_lab)

# ============================================================================
# CMakeLists.txt —— ament_cmake 包的最小骨架
# 四件事：找依赖 → 装资源目录 → 装可执行脚本 → 导出
# ============================================================================

find_package(ament_cmake REQUIRED)

# ---- 1) 装资源：worlds / models / launch / config 必须原样拷到 share/gz_lab/ ----
# 为什么用 DIRECTORY 而不是 FILES：这些是整目录资源，而且 models 下面还有子目录，
# 用 FILES 会漏掉两层以下的文件。
install(DIRECTORY worlds models launch config
        DESTINATION share/${PROJECT_NAME})

# ---- 2) 装可执行脚本 ----
# install(PROGRAMS ...) 会自动给可执行位（chmod +x），
# 这是 python 脚本能被 ros2 run 找到并直接执行的关键。
install(PROGRAMS
        scripts/drive_node.py
        scripts/07_snap_gazebo.py
        DESTINATION lib/${PROJECT_NAME})

# ---- 3) 导出 ----
ament_package()
