#!/usr/bin/env bash
# 三份复跑路径:开闸中离线分叉断言 / 离线与握手交错半截 / 满步后离线标记。
# 每份都自成新设备、自钉配网规,可反复执行;NETBOND_API 可指向其他实例。
set -euo pipefail
cd "$(dirname "$0")"
for s in 夹具1_开闸中离线分叉断言.py 夹具2_离线与握手交错半截.py 夹具3_满步后离线标记.py; do
  echo "══ 复跑 $s ══"
  python3 "$s"
  echo
done
echo "══ 三份复跑路径全部通过 ══"
