#!/usr/bin/env bash
# 第08周 课前自检 / 学生自查脚本
#   用法：  bash scripts/check_w08.sh
#   位置：  必须在包根目录（含 urdf/ 的那一层）执行
#
# 它会把手册 A~D 段的关键命令全跑一遍，逐条打印 PASS / FAIL，
# 最后给出一句总结。任何一条 FAIL，后面 RViz 都必然翻车，先修再上课。
set +e
cd "$(dirname "$0")/.." || exit 1

OK=0
NG=0
pass() { printf '  \033[1;32mPASS\033[0m  %s\n' "$1"; OK=$((OK + 1)); }
fail() { printf '  \033[1;31mFAIL\033[0m  %s\n' "$1"; NG=$((NG + 1)); }
head_() { printf '\n\033[1;36m▍%s\033[0m\n' "$1"; }

head_ "A1  ROS 环境"
if [ -n "${ROS_DISTRO:-}" ]; then
  pass "ROS_DISTRO=$ROS_DISTRO"
else
  fail "ROS_DISTRO 为空 —— 先 source /opt/ros/<distro>/setup.bash"
fi

head_ "A3  工具链"
for t in check_urdf xacro rviz2; do
  if command -v "$t" >/dev/null 2>&1; then
    pass "$t -> $(command -v "$t")"
  else
    fail "$t 不存在（check_urdf 需 apt install liburdfdom-tools）"
  fi
done
if ros2 pkg list 2>/dev/null | grep -qx robot_state_publisher; then
  pass "robot_state_publisher 已安装"
else
  fail "robot_state_publisher 缺失 -> apt install ros-$ROS_DISTRO-robot-state-publisher"
fi
for p in joint_state_publisher joint_state_publisher_gui; do
  ros2 pkg list 2>/dev/null | grep -qx "$p" \
    && pass "$p 已安装" \
    || fail "$p 缺失 -> apt install ros-$ROS_DISTRO-${p//_/-}"
done

head_ "C1  URDF 语法校验"
if [ -f urdf/demo_bot.urdf ]; then
  OUT=$(check_urdf urdf/demo_bot.urdf 2>&1)
  if echo "$OUT" | grep -q "Successfully Parsed XML"; then
    pass "demo_bot.urdf 解析通过"
    echo "$OUT" | sed 's/^/        /' | head -4
  else
    fail "demo_bot.urdf 解析失败"
    echo "$OUT" | sed 's/^/        /' | head -6
  fi
else
  fail "urdf/demo_bot.urdf 不存在"
fi

head_ "C3  规模自检（link 必须 = joint + 1）"
if [ -f urdf/demo_bot.urdf ]; then
  L=$(grep -c '^ *<link' urdf/demo_bot.urdf)
  J=$(grep -c '^ *<joint' urdf/demo_bot.urdf)
  echo "        link=$L  joint=$J  (期望 13 / 12)"
  if [ "$L" -eq $((J + 1)) ]; then
    pass "满足 link = joint + 1"
  else
    fail "link=$L 与 joint=$J 不满足树恒等式 —— 有孤立 link 或多根"
  fi
fi

head_ "D2  Xacro 展开 + 校验（先展开再校验）"
if [ -f urdf/demo_bot.urdf.xacro ]; then
  if xacro urdf/demo_bot.urdf.xacro > /tmp/_w08_expand.urdf 2>/tmp/_w08_xacro.err; then
    pass "xacro 展开成功（$(wc -l < /tmp/_w08_expand.urdf) 行）"
    if check_urdf /tmp/_w08_expand.urdf 2>&1 | grep -q "Successfully Parsed XML"; then
      pass "展开产物 check_urdf 通过"
    else
      fail "展开产物结构错误，看 check_urdf 输出"
    fi
  else
    fail "xacro 展开失败"
    sed 's/^/        /' /tmp/_w08_xacro.err | head -6
  fi
else
  fail "urdf/demo_bot.urdf.xacro 不存在"
fi

head_ "D3  传参展开（wheel_radius / wheel_gap / arm_len1）"
if [ -f urdf/demo_bot.urdf.xacro ]; then
  if xacro urdf/demo_bot.urdf.xacro wheel_radius:=0.08 wheel_gap:=0.22 arm_len1:=0.32 \
        > /tmp/_w08_param.urdf 2>/tmp/_w08_param.err; then
    A=$(grep -c 'radius="0.08"' /tmp/_w08_param.urdf)
    B=$(grep -c '"0 0.22 0.02"' /tmp/_w08_param.urdf)
    C=$(grep -c 'length="0.32"' /tmp/_w08_param.urdf)
    if [ "$A" -ge 1 ] && [ "$C" -ge 1 ]; then
      pass "传参生效：wheel_radius=0.08 (${A}处)、wheel_gap=0.22 (${B}处)、arm_len1=0.32 (${C}处)"
    else
      fail "传参没生效 —— xacro 里缺少对应 <xacro:arg>"
    fi
    if grep -q 'name="demo_bot"' /tmp/_w08_param.urdf; then
      pass "根名仍是 demo_bot（正常：根属性先求值，arg 改不了它）"
    fi
  else
    fail "传参展开失败"
    sed 's/^/        /' /tmp/_w08_param.err | head -4
  fi
fi

head_ "E5  验收数值（laser_joint origin）"
if [ -f urdf/demo_bot.urdf ]; then
  V=$(grep -A5 '<joint name="laser_joint"' urdf/demo_bot.urdf | grep -o 'xyz="[^"]*"' | head -1)
  echo "        $V   （tf2_echo 应打出 -0.040 0.000 0.150）"
  echo "$V" | grep -q '\-0.04 0 0.15' && pass "与手册验收值一致" || fail "与手册验收值不一致"
fi

printf '\n\033[1m===== 结果：PASS %d 项，FAIL %d 项 =====\033[0m\n' "$OK" "$NG"
[ "$NG" -eq 0 ] && echo "全部通过，可以起 RViz 了：" && \
  echo "  ros2 launch my_robot_description display.launch.py" || \
  echo "先修上面的 FAIL，再继续。"
exit "$NG"
