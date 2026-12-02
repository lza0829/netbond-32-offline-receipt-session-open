from __future__ import annotations
from fastapi import APIRouter, HTTPException
from app.db import db
from app.services.common import row_dict

router = APIRouter(tags=["核读廊"])


@router.get("/核读廊")
def list_proj():
    with db() as conn:
        return [row_dict(r) for r in conn.execute("SELECT * FROM verify_proj ORDER BY id DESC LIMIT 80").fetchall()]


@router.get("/核读廊/摘要")
def summary():
    with db() as conn:
        devices = conn.execute("SELECT COUNT(*) AS c FROM devices WHERE join_state!='已撤'").fetchone()["c"]
        open_s = conn.execute(
            "SELECT COUNT(*) AS c FROM join_sessions WHERE status IN ('开闸中','握手中')"
        ).fetchone()["c"]
        valid_c = conn.execute("SELECT COUNT(*) AS c FROM credentials WHERE status='有效'").fetchone()["c"]
        lit = conn.execute("SELECT COUNT(*) AS c FROM online_lamps WHERE lamp='亮'").fetchone()["c"]
        off = conn.execute("SELECT COUNT(*) AS c FROM devices WHERE offline='是'").fetchone()["c"]
        return {
            "在册设备": devices,
            "开闸中会话": open_s,
            "有效凭证": valid_c,
            "在线灯亮": lit,
            "离线标记": off,
        }


@router.get("/核读廊/离线对拍/{device_id}")
def offline_pair(device_id: int):
    """开闸中拨离线后会话还在不在:配网闸列表与离线投影同屏可核。"""
    with db() as conn:
        d = conn.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
        if not d:
            raise HTTPException(404, "设备不存在")
        lamp = conn.execute("SELECT * FROM online_lamps WHERE device_id=?", (device_id,)).fetchone()
        sessions = [
            row_dict(r)
            for r in conn.execute(
                "SELECT * FROM join_sessions WHERE device_id=? ORDER BY id DESC", (device_id,)
            ).fetchall()
        ]
        sids = [s["id"] for s in sessions]
        open_sessions = [s for s in sessions if s["status"] in ("开闸中", "握手中")]
        marks = [
            row_dict(r)
            for r in conn.execute(
                "SELECT * FROM offline_marks WHERE device_id=? ORDER BY id DESC", (device_id,)
            ).fetchall()
        ]
        projs = [
            row_dict(r)
            for r in conn.execute(
                "SELECT * FROM verify_proj WHERE kind='离线' AND ref_id=? ORDER BY id DESC", (device_id,)
            ).fetchall()
        ]
        sess_projs, steps = [], []
        if sids:
            q = ",".join("?" * len(sids))
            sess_projs = [
                row_dict(r)
                for r in conn.execute(
                    f"SELECT * FROM verify_proj WHERE kind='会话' AND ref_id IN ({q}) ORDER BY id DESC",
                    sids,
                ).fetchall()
            ]
            steps = [
                row_dict(r)
                for r in conn.execute(
                    f"SELECT * FROM handshake_steps WHERE session_id IN ({q}) ORDER BY id DESC",
                    sids,
                ).fetchall()
            ]
        latest_policy = marks[0]["policy"] if marks else None
        offline = d["offline"] == "是"
        if offline and open_sessions:
            verdict = f"离线标记在·会话{open_sessions[0]['id']}仍{open_sessions[0]['status']}·政策钉「{latest_policy}」·闸与投影分离"
        elif offline:
            verdict = f"离线标记在·无未收口会话·政策钉「{latest_policy}」"
        else:
            verdict = "未离线"
        错账 = []
        if offline and latest_policy == "强制收口" and open_sessions:
            错账.append("已离线仍开闸中")
        if offline and any("已入网" in p["projection"] for p in projs):
            错账.append("离线却误入网")
        return {
            "设备": row_dict(d),
            "灯": row_dict(lamp) if lamp else None,
            "会话列表": sessions,
            "未收口会话": open_sessions,
            "离线标记": marks,
            "离线投影": projs,
            "会话投影": sess_projs,
            "握手步": steps,
            "结论": verdict,
            "错账": 错账,
        }
