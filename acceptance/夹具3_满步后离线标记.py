#!/usr/bin/env python3
"""夹具3 · 满步后离线标记

不打断路为主:握手满三步 → 已入网/灯亮 → 再拨离线:
  · 回执处置=无未收口会话,回执写核读廊离线行
  · 设备仍已入网(离线不撤入网),灯与离线标记同屏可核
  · 离线行不得冒充已入网;重复拨离线 409 防重账
对照:强制收口臂满步后拨离线同样只写投影(无闸可收),不得冒充关闸权威。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _netbond as nb


def run(policy, tag):
    print(f"\n[满步后离线·{policy}]")
    nb.pin_policy(policy)
    d = nb.new_device(tag)
    s = nb.open_gate(d)
    nb.api("/凭证匣/下发", "POST", {"device_id": d, "session_id": s["id"], "ssid": "fixture-net"})
    for _ in range(3):
        code, step = nb.api("/握手轨/推进一步", "POST", {"session_id": s["id"], "ok": True})
        assert code == 200, step
    p0 = nb.pair(d)
    nb.check("满步后设备已入网", p0["设备"]["join_state"] == "已入网")
    nb.check("满步后灯已亮", p0["灯"] is not None and p0["灯"]["lamp"] == "亮")
    nb.check("满步后会话已收口(已入网)", p0["未收口会话"] == [])
    nb.check("满步前未离线", p0["设备"]["offline"] == "否")

    code, r = nb.api("/离线/拨离线", "POST", {"device_id": d})
    nb.check("满步后拨离线回执 200", code == 200, r)
    nb.check("回执处置=无未收口会话(无闸可收)", r.get("disposition") == "无未收口会话", r)
    nb.check("回执带离线投影编号", bool(r.get("projection_id")))
    p = nb.pair(d)
    nb.show_pair(f"满步后离线·{policy}", p)
    nb.check("离线标记已写设备投影", p["设备"]["offline"] == "是")
    nb.check("设备仍已入网(离线不撤入网)", p["设备"]["join_state"] == "已入网")
    nb.check("灯与离线标记同屏可核(灯亮+标记在)", p["灯"] is not None and p["灯"]["lamp"] == "亮" and p["设备"]["offline"] == "是")
    nb.check("核读廊离线行在", any("已离线" in x["projection"] for x in p["离线投影"]))
    nb.check("离线行不冒充已入网", all("已入网" not in x["projection"] for x in p["离线投影"]))
    nb.check("离线行不冒充关闸权威", all("关闸" not in x["projection"] for x in p["离线投影"]))
    nb.check("错账探针为空", p["错账"] == [])
    code, body = nb.api("/离线/拨离线", "POST", {"device_id": d})
    nb.check("重复拨离线 409 防重账", code == 409, body)
    return d


def main():
    print("夹具3 · 满步后离线标记(不打断主路 + 强制对照)")
    run("不打断", "满步不")
    run("强制收口", "满步强")
    nb.finish("夹具3·满步后离线标记")


if __name__ == "__main__":
    main()
