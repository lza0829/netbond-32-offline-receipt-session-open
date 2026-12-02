"""配网栓验收夹具公共件:HTTP 调用、断言、水位快照、同屏对拍打印。

只依赖标准库;API 地址用环境变量 NETBOND_API 覆盖,默认 http://127.0.0.1:12500。
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("NETBOND_API", "http://127.0.0.1:12500")

FAILS: list[str] = []


def api(path, method="GET", body=None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        BASE + "/api" + urllib.parse.quote(path),
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            payload = json.loads(raw) if raw else None
        except Exception:
            payload = raw
        return e.code, payload


def check(name, cond, detail=""):
    print(f"  {'✓' if cond else '✗'} {name}" + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)
    return cond


def finish(title):
    print()
    if FAILS:
        print(f"【{title}】失败 {len(FAILS)} 项: {FAILS}")
        sys.exit(1)
    print(f"【{title}】全部通过")


def pin_policy(policy):
    """把离线收口钉到指定臂,并回读配网规确认钉住。"""
    code, rules = api("/配网规", "POST", {"offline_policy": policy})
    assert code == 200, rules
    code, rules = api("/配网规")
    assert code == 200 and rules["offline_policy"] == policy, rules
    print(f"  配网规已钉: 离线收口={rules['offline_policy']}")
    return rules


def new_device(tag):
    serial = f"NB-J{int(time.time() * 1000) % 10**9}-{tag}"
    code, d = api("/待入网册", "POST", {"name": f"夹具-{tag}", "serial": serial, "note": "验收夹具"})
    assert code == 200, d
    return d["id"]


def open_gate(device_id):
    code, s = api("/配网闸/开闸", "POST", {"device_id": device_id})
    assert code == 200, s
    return s


def pair(device_id):
    code, p = api(f"/核读廊/离线对拍/{device_id}")
    assert code == 200, p
    return p


def show_pair(title, p):
    lamp = p["灯"]["lamp"] if p["灯"] else "无灯行"
    opens = "、".join(f"会话{s['id']}·{s['status']}" for s in p["未收口会话"]) or "无"
    marks = "、".join(f"#{m['id']}·{m['policy']}·{m['detail']}" for m in p["离线标记"]) or "无"
    projs = "、".join(f"#{x['id']}·{x['projection']}" for x in p["离线投影"]) or "无"
    print(f"  ── 同屏对拍·{title} ──")
    print(f"    设备: id={p['设备']['id']} 入网态={p['设备']['join_state']} 离线={p['设备']['offline']}")
    print(f"    在线灯: {lamp}")
    print(f"    配网闸未收口会话: {opens}")
    print(f"    离线标记: {marks}")
    print(f"    核读廊离线行: {projs}")
    print(f"    结论: {p['结论']}   错账探针: {p['错账'] or '无'}")


def snapshot(device_id):
    """水位快照:拨离线前/半截失败后逐项对拍,证明退到拨离线前水位。

    覆盖读侧全部旁读路径:待入网册、配网闸、在线灯、凭证匣、握手轨、
    离线标记、核读廊投影、回退痕、轮换口。
    """
    _, devs = api("/待入网册")
    _, sessions = api("/配网闸")
    _, lamps = api("/在线灯")
    _, creds = api("/凭证匣")
    _, steps = api("/握手轨")
    _, marks = api("/离线")
    _, projs = api("/核读廊")
    _, rbs = api("/回退痕")
    _, rts = api("/轮换口")
    dev = next(d for d in devs if d["id"] == device_id)
    sids = {s["id"] for s in sessions if s["device_id"] == device_id}
    cids = {c["id"] for c in creds if c["device_id"] == device_id}
    return {
        "设备": dev,
        "会话": sorted((s for s in sessions if s["device_id"] == device_id), key=lambda s: s["id"]),
        "灯": next((l for l in lamps if l["device_id"] == device_id), None),
        "凭证": sorted((c for c in creds if c["device_id"] == device_id), key=lambda c: c["id"]),
        "握手步": sorted((h for h in steps if h["session_id"] in sids), key=lambda h: h["id"]),
        "离线标记": sorted((m for m in marks if m["device_id"] == device_id), key=lambda m: m["id"]),
        "投影": sorted(
            (
                p
                for p in projs
                if (p["kind"] == "离线" and p["ref_id"] == device_id)
                or (p["kind"] == "会话" and p["ref_id"] in sids)
                or (p["kind"] == "凭证" and p["ref_id"] in cids)
            ),
            key=lambda p: p["id"],
        ),
        "回退痕": sorted((r for r in rbs if r["session_id"] in sids), key=lambda r: r["id"]),
        "轮换口": sorted((r for r in rts if r["device_id"] == device_id), key=lambda r: r["id"]),
    }
