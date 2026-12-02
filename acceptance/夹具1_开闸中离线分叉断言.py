#!/usr/bin/env python3
"""夹具1 · 开闸中离线分叉断言 + 会话存续对拍

同一前提「开闸中(未下发凭证)点离线」下,两臂必须给出相反且可核的会话存续结论:
  强制收口臂:离线连带收口 → 配网闸列表不得残留开闸中/握手中
  不打断臂:  离线只改投影 → 会话仍在开闸中,且不得把离线装成已入网
旁证:拨离线回执必写核读廊离线行;撤册收口/回退痕/轮换口不得与本夹具混账。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _netbond as nb


def main():
    print("夹具1 · 开闸中离线分叉断言(同一前提,两臂相反可核)")

    # ── 臂A:强制收口 ──
    print("\n[臂A] 配网规钉「强制收口」")
    nb.pin_policy("强制收口")
    da = nb.new_device("分叉A")
    sa = nb.open_gate(da)
    print(f"  前提: 设备{da} 开闸中·会话{sa['id']}(未下发凭证),点离线")
    code, receipt = nb.api("/离线/拨离线", "POST", {"device_id": da})
    nb.check("臂A 拨离线回执 200", code == 200, receipt)
    nb.check("臂A 回执钉政策=强制收口", receipt.get("policy") == "强制收口")
    nb.check("臂A 回执会话处置=强制收口", receipt.get("disposition") == "强制收口")
    nb.check("臂A 回执会话状态=已关闸", receipt.get("session_status") == "已关闸")
    nb.check("臂A 回执带离线投影编号", bool(receipt.get("projection_id")))
    pa = nb.pair(da)
    nb.show_pair("臂A·强制收口", pa)
    nb.check("臂A 设备离线投影已写", pa["设备"]["offline"] == "是")
    nb.check("臂A 无未收口会话残留", pa["未收口会话"] == [])
    nb.check("臂A 会话已关闸", pa["会话列表"][0]["status"] == "已关闸")
    nb.check("臂A 核读廊离线行在", any("已离线" in p["projection"] for p in pa["离线投影"]))
    nb.check("臂A 会话投影记强制收口", any("离线强制收口" in p["projection"] for p in pa["会话投影"]))
    nb.check("臂A 错账探针为空", pa["错账"] == [])
    _, all_sess = nb.api("/配网闸")
    residue = [s for s in all_sess if s["device_id"] == da and s["status"] in ("开闸中", "握手中")]
    nb.check("臂A 配网闸列表独立复核:无开闸中残留", residue == [])

    # ── 臂B:不打断 ──
    print("\n[臂B] 配网规钉「不打断」")
    nb.pin_policy("不打断")
    dbid = nb.new_device("分叉B")
    sb = nb.open_gate(dbid)
    print(f"  前提: 设备{dbid} 开闸中·会话{sb['id']}(未下发凭证),点离线")
    code, receipt = nb.api("/离线/拨离线", "POST", {"device_id": dbid})
    nb.check("臂B 拨离线回执 200", code == 200, receipt)
    nb.check("臂B 回执钉政策=不打断", receipt.get("policy") == "不打断")
    nb.check("臂B 回执会话处置=不打断", receipt.get("disposition") == "不打断")
    nb.check("臂B 回执会话状态=开闸中", receipt.get("session_status") == "开闸中")
    pb = nb.pair(dbid)
    nb.show_pair("臂B·不打断", pb)
    nb.check("臂B 会话仍开闸中(存续)", any(s["id"] == sb["id"] and s["status"] == "开闸中" for s in pb["未收口会话"]))
    nb.check("臂B 设备未误入网", pb["设备"]["join_state"] == "待入网")
    nb.check("臂B 离线行不冒充已入网", all("已入网" not in p["projection"] for p in pb["离线投影"]))
    nb.check("臂B 错账探针为空", pb["错账"] == [])

    # ── 对拍:同一前提两臂结论必须相反 ──
    print("\n[对拍] 同一「开闸中点离线」前提,两臂会话存续必须相反可核")
    a_alive = len(pa["未收口会话"]) > 0
    b_alive = len(pb["未收口会话"]) > 0
    print(f"    强制收口臂会话存续={a_alive} · 不打断臂会话存续={b_alive}")
    nb.check("两臂结论相反可核", a_alive != b_alive)

    # ── 不混账旁证 ──
    print("\n[旁证] 撤册收口/回退痕/轮换口不得与本夹具混账")
    code, body = nb.api(f"/待入网册/{dbid}/撤册", "POST")
    nb.check("不打断臂有未收口会话 → 撤册仍 409", code == 409, body)
    dc = nb.new_device("分叉C")
    code, body = nb.api(f"/待入网册/{dc}/撤册", "POST")
    nb.check("无闸设备撤册 200(撤册正路不受离线夹具影响)", code == 200, body)
    code, body = nb.api("/离线/拨离线", "POST", {"device_id": dc})
    nb.check("已撤设备拨离线 409(撤册另题不混账)", code == 409, body)
    _, rbs = nb.api("/回退痕")
    _, rts = nb.api("/轮换口")
    nb.check("回退痕无本夹具会话记录", all(r["session_id"] not in {sa["id"], sb["id"]} for r in rbs))
    nb.check("轮换口无本夹具设备记录", all(r["device_id"] not in {da, dbid, dc} for r in rts))

    # 收尾:臂B 关闸,保持环境整洁
    nb.api(f"/配网闸/{sb['id']}/关闸", "POST")
    nb.finish("夹具1·开闸中离线分叉断言")


if __name__ == "__main__":
    main()
