#!/usr/bin/env python3
"""夹具2 · 离线与握手交错半截

四条交错路径,强制收口/不打断两臂各走一遍:
  ① 开闸未下发就拨离线
  ② 握到一半再拨离线
  ③ 离线与末步握手对敲:强制臂末步必被拒且不得误入网;不打断臂末步照常入网,灯与离线标记同屏可核
  ④ 拨离线半截注入故障:必须退回拨离线前水位,且可重拨
旁读:凭证匣/握手轨/回退痕/轮换口/配网规,全部走到。
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _netbond as nb

SHORT = {"强制收口": "强", "不打断": "不"}


def expect_arm(policy, tag, device_id, session_id):
    """按钉死的臂断言拨离线后的会话存续。"""
    p = nb.pair(device_id)
    nb.show_pair(f"{tag}·{policy}", p)
    if policy == "强制收口":
        nb.check(f"{tag}[{SHORT[policy]}] 无未收口会话残留", p["未收口会话"] == [])
        nb.check(
            f"{tag}[{SHORT[policy]}] 会话已关闸",
            any(s["id"] == session_id and s["status"] == "已关闸" for s in p["会话列表"]),
        )
    else:
        nb.check(
            f"{tag}[{SHORT[policy]}] 会话存续未收口",
            any(s["id"] == session_id and s["status"] in ("开闸中", "握手中") for s in p["未收口会话"]),
        )
    nb.check(f"{tag}[{SHORT[policy]}] 错账探针为空", p["错账"] == [])
    return p


def s1_unissued(policy):
    """① 开闸未下发就拨离线。"""
    print(f"\n[① 开闸未下发拨离线·{policy}]")
    nb.pin_policy(policy)
    d = nb.new_device(f"①{SHORT[policy]}")
    s = nb.open_gate(d)
    code, r = nb.api("/离线/拨离线", "POST", {"device_id": d})
    nb.check("① 回执 200", code == 200, r)
    nb.check("① 处置与钉臂一致", r.get("disposition") == policy, r)
    expect_arm(policy, "①", d, s["id"])
    _, creds = nb.api("/凭证匣")
    nb.check("① 凭证匣旁读:该会话无下发记录", all(c["session_id"] != s["id"] for c in creds))


def s2_mid_handshake(policy):
    """② 握到一半再拨离线。"""
    print(f"\n[② 握到一半拨离线·{policy}]")
    nb.pin_policy(policy)
    d = nb.new_device(f"②{SHORT[policy]}")
    s = nb.open_gate(d)
    code, cred = nb.api("/凭证匣/下发", "POST", {"device_id": d, "session_id": s["id"], "ssid": "fixture-net"})
    assert code == 200, cred
    code, step = nb.api("/握手轨/推进一步", "POST", {"session_id": s["id"], "ok": True})
    assert code == 200, step
    code, r = nb.api("/离线/拨离线", "POST", {"device_id": d})
    nb.check("② 回执 200", code == 200, r)
    nb.check("② 处置与钉臂一致", r.get("disposition") == policy, r)
    p = expect_arm(policy, "②", d, s["id"])
    nb.check("② 握手轨旁读:已落的第 1 步仍在", any(h["step_no"] == 1 for h in p["握手步"]))
    _, creds = nb.api("/凭证匣")
    mine = [c for c in creds if c["session_id"] == s["id"]]
    nb.check(
        "② 凭证匣旁读:已下发凭证仍有效(收回是回退痕的事,不混账)",
        len(mine) == 1 and mine[0]["status"] == "有效",
    )
    _, rbs = nb.api("/回退痕")
    nb.check("② 回退痕旁读:无该会话回退记录", all(rb["session_id"] != s["id"] for rb in rbs))


def s3_final_step_race(policy):
    """③ 离线与末步握手对敲:先握两步,点离线,再抢末步。"""
    print(f"\n[③ 离线与末步对敲·{policy}]")
    nb.pin_policy(policy)
    d = nb.new_device(f"③{SHORT[policy]}")
    s = nb.open_gate(d)
    nb.api("/凭证匣/下发", "POST", {"device_id": d, "session_id": s["id"], "ssid": "fixture-net"})
    nb.api("/握手轨/推进一步", "POST", {"session_id": s["id"], "ok": True})
    nb.api("/握手轨/推进一步", "POST", {"session_id": s["id"], "ok": True})
    code, r = nb.api("/离线/拨离线", "POST", {"device_id": d})
    nb.check("③ 回执 200", code == 200, r)
    code, step = nb.api("/握手轨/推进一步", "POST", {"session_id": s["id"], "ok": True})
    p = nb.pair(d)
    nb.show_pair(f"③末步对敲后·{policy}", p)
    if policy == "强制收口":
        nb.check("③[强] 末步被拒 409(会话已收口)", code == 409, step)
        nb.check("③[强] 设备不得误入网", p["设备"]["join_state"] == "待入网")
        nb.check("③[强] 握手轨停在第 2 步", all(h["step_no"] <= 2 for h in p["握手步"]))
        nb.check("③[强] 灯未被末步点亮", p["灯"] is None or p["灯"]["lamp"] != "亮")
    else:
        nb.check("③[不] 末步照常落第 3 步", code == 200 and step.get("step_no") == 3, step)
        nb.check("③[不] 设备由握手满步入网", p["设备"]["join_state"] == "已入网")
        nb.check("③[不] 灯亮且离线标记在(同屏可核)", p["灯"] is not None and p["灯"]["lamp"] == "亮" and p["设备"]["offline"] == "是")
        nb.check("③[不] 离线行不冒充已入网", all("已入网" not in x["projection"] for x in p["离线投影"]))
    nb.check("③ 错账探针为空", p["错账"] == [])


def s4_half_fail_rollback(policy):
    """④ 拨离线半截注入故障:整笔退回拨离线前水位,且可重拨。"""
    print(f"\n[④ 半截失败回退·{policy}]")
    nb.pin_policy(policy)
    d = nb.new_device(f"④{SHORT[policy]}")
    s = nb.open_gate(d)
    nb.api("/凭证匣/下发", "POST", {"device_id": d, "session_id": s["id"], "ssid": "fixture-net"})
    nb.api("/握手轨/推进一步", "POST", {"session_id": s["id"], "ok": True})
    fault = "收口后" if policy == "强制收口" else "投影前"
    before = nb.snapshot(d)
    code, body = nb.api("/离线/拨离线", "POST", {"device_id": d, "fault_inject": fault})
    nb.check(f"④ 注入「{fault}」半截故障 → 500", code == 500, body)
    after = nb.snapshot(d)
    nb.check("④ 水位退回拨离线前(九路读侧逐项相等)", before == after)
    if before != after:
        for k in before:
            if before[k] != after[k]:
                print(f"    ✗ 水位差在「{k}」: 前={before[k]} 后={after[k]}")
    nb.check("④ 设备未留离线标记", after["设备"]["offline"] == "否")
    nb.check("④ 会话仍握手中(未脏收口)", any(x["id"] == s["id"] and x["status"] == "握手中" for x in after["会话"]))
    code, r = nb.api("/离线/拨离线", "POST", {"device_id": d})
    nb.check("④ 故障后可重拨且回执 200", code == 200, r)
    nb.check("④ 重拨处置与钉臂一致", r.get("disposition") == policy, r)
    expect_arm(policy, "④重拨", d, s["id"])


def main():
    print("夹具2 · 离线与握手交错半截(四路径 × 两臂)")
    for policy in ("强制收口", "不打断"):
        s1_unissued(policy)
        s2_mid_handshake(policy)
        s3_final_step_race(policy)
        s4_half_fail_rollback(policy)
    _, rts = nb.api("/轮换口")
    _, devs = nb.api("/待入网册")
    fixture_ids = {d["id"] for d in devs if (d.get("note") or "") == "验收夹具"}
    nb.check("轮换口旁读:全程无夹具设备轮换记录", all(r["device_id"] not in fixture_ids for r in rts))
    nb.finish("夹具2·离线与握手交错半截")


if __name__ == "__main__":
    main()
