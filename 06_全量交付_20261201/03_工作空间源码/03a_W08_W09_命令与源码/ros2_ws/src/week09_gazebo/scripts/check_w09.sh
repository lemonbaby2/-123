#!/usr/bin/env bash
# 第09周 课前自检 / 学生自查脚本
#   用法：  bash scripts/check_w09.sh
#
# 覆盖手册 A 段全部 + B 段世界能否起来 + E 段桥接是否通。
# 全程不改系统状态，起的进程用完就杀。
set +e
cd "$(dirname "$0")/.." || exit 1

OK=0
NG=0
pass() { printf '  \033[1;32mPASS\033[0m  %s\n' "$1"; OK=$((OK + 1)); }
fail() { printf '  \033[1;31mFAIL\033[0m  %s\n' "$1"; NG=$((NG + 1)); }
warn() { printf '  \033[1;33mWARN\033[0m  %s\n' "$1"; }
head_() { printf '\n\033[1;36m▍%s\033[0m\n' "$1"; }

head_ "A1  Gazebo 版本"
if command -v gz >/dev/null 2>&1; then
  V=$(gz sim --versions 2>/dev/null | head -1)
  pass "gz -> $(command -v gz)   sim 版本 $V"
  case "$V" in
    8.*) pass "Harmonic (8.x) —— 与 Jazzy 配套" ;;
    9.*|10.*) warn "版本 $V：Jetty 及更新，需确认 ros_gz 分支与之匹配" ;;
    *) warn "版本 $V：非 Harmonic，命令参数可能有差异" ;;
  esac
else
  fail "gz 命令不存在。若 ROS 已 source，gz 在 \$ROS_DISTRO/opt/gz_tools_vendor/bin，"
  fail "  先 source /opt/ros/\$ROS_DISTRO/setup.bash；否则 apt install gz-harmonic"
fi

head_ "A2  桥接包"
NEED="ros_gz_bridge ros_gz_sim ros_gz_image ros_gz_interfaces"
MISS=0
for p in $NEED; do
  if ros2 pkg list 2>/dev/null | grep -qx "$p"; then
    pass "$p"
  else
    fail "$p 缺失 -> sudo apt install ros-$ROS_DISTRO-ros-gz"
    MISS=1
  fi
done
[ "$MISS" -eq 0 ] && pass "桥接生态齐全"

head_ "A3  世界文件语法"
if [ -f worlds/course_world.sdf ]; then
  OUT=$(gz sdf -p worlds/course_world.sdf 2>&1)
  if echo "$OUT" | grep -q '<world name=.course_world.>'; then
    pass "course_world.sdf 解析通过（版本 $(echo "$OUT" | head -1 | grep -o "version='[^']*'")）"
    echo "$OUT" | grep -E '<model name=|<physics' | sed 's/^ */        /' | head -6
  else
    fail "SDF 解析失败"
    echo "$OUT" | head -6 | sed 's/^/        /'
  fi
else
  fail "worlds/course_world.sdf 不存在"
fi

head_ "B2  世界能否真正起服务端"
if command -v gz >/dev/null 2>&1 && [ -f worlds/course_world.sdf ]; then
  # ★ 实测：Harmonic 的 gz sim -s --iterations N 跑完就静默退出，
  #   既不打印 "Iterations limit reached"，日志也是 0 字节（老教程那句话是 ign 时代的）。
  #   所以这里判据改成「退出码 + 用时」：300 步约 2~3 秒，明显短于超时即为成功。
  T0=$(date +%s)
  timeout 45 gz sim -s -r --iterations 300 worlds/course_world.sdf > /tmp/_w09_world.log 2>&1
  RC=$?
  T1=$(date +%s)
  DT=$((T1 - T0))
  if [ "$RC" -eq 0 ] && [ "$DT" -lt 40 ]; then
    pass "无界面服务端跑通 300 步（用时 ${DT}s，rc=0，日志 $(stat -c%s /tmp/_w09_world.log) 字节属正常）"
  elif [ "$RC" -eq 124 ]; then
    warn "45 秒超时没退出（服务端起得来，但 --iterations 没生效）"
  else
    fail "服务端启动失败 rc=$RC，日志尾部："
    tail -6 /tmp/_w09_world.log | sed 's/^/        /'
  fi
  if grep -qiE 'error|\[Err\]' /tmp/_w09_world.log; then
    warn "日志里有 Error 行（多数是 EGL / 渲染相关，无界面模式下可忽略）："
    grep -iE 'error|\[Err\]' /tmp/_w09_world.log | head -3 | sed 's/^/        /'
  fi
else
  fail "跳过：gz 不可用或世界文件缺失"
fi

head_ "E 段 桥接语法自检（不落盘，只验证参数能被解析）"
if [ -f config/bridge.yaml ]; then
  python3 - <<'PY'
import sys
try:
    import yaml
except ImportError:
    print('  \033[1;33mWARN\033[0m  pyyaml 未安装，跳过 yaml 校验'); sys.exit(0)
need = {'ros_topic_name', 'gz_topic_name', 'ros_type_name', 'gz_type_name', 'direction'}
try:
    d = yaml.safe_load(open('config/bridge.yaml', encoding='utf-8'))
except Exception as e:
    print(f'  \033[1;31mFAIL\033[0m  yaml 解析失败: {e}'); sys.exit(1)
ok = True
for i, item in enumerate(d or []):
    miss = need - set(item)
    if miss:
        print(f'  \033[1;31mFAIL\033[0m  第 {i+1} 条缺字段 {miss}'); ok = False
    elif item['direction'] not in ('GZ_TO_ROS', 'ROS_TO_GZ', 'BIDIRECTIONAL'):
        print(f'  \033[1;31mFAIL\033[0m  第 {i+1} 条 direction 非法'); ok = False
if ok:
    print(f'  \033[1;32mPASS\033[0m  {len(d)} 条桥接配置字段完整')
PY
else
  fail "config/bridge.yaml 不存在"
fi

printf '\n\033[1m===== 结果：PASS %d 项，FAIL %d 项 =====\033[0m\n' "$OK" "$NG"
[ "$NG" -eq 0 ] && echo "可以一键起闭环：" && \
  echo "  ros2 launch week09_gazebo demo_w09.launch.py" || \
  echo "先修上面的 FAIL。"
exit "$NG"
