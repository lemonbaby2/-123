cmake_minimum_required(VERSION 3.8)
project(recon3d)

# =============================================================================
# 第 9 章 3D 重建与语义建图
# =============================================================================
# 这是一个「纯资源 + Python 脚本」包，没有 C++ 编译产物。
# 为什么要用 ament_cmake 而不是 ament_python？
#   因为包含 worlds/ models/ config/ rviz/ 四类非 Python 资源，
#   ament_cmake 的 install(DIRECTORY ...) 最直接、也最不容易漏装。
# =============================================================================

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)

# ---------- 资源目录整体安装 ----------
# 缺一个目录，就有一类文件在 install 空间里找不到，
# 表现是 launch 里 os.path.join(pkg, ...) 拼出来的路径不存在。
install(DIRECTORY config worlds
  DESTINATION share/${PROJECT_NAME}
)

install(DIRECTORY models/
  DESTINATION share/${PROJECT_NAME}/models
)

install(DIRECTORY rviz
  DESTINATION share/${PROJECT_NAME}
)

install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME}
)

# ---------- Python 脚本 ----------
# ★ 必须用 PROGRAMS 而不是 FILES：
#   FILES 会丢掉可执行位，install 后 ros2 run 报 "permission denied"，
#   这是学生自己打包时最常踩的一个坑。
install(PROGRAMS
  scripts/rgbd_to_cloud.py
  scripts/semantic_label.py
  scripts/auto_drive.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
