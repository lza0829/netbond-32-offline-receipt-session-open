from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.db import db
from app.services.common import now_iso, row_dict

router = APIRouter(tags=["离线"])

# 离线收口只认这两臂;配网规钉哪臂,拨离线就走哪臂,混用即错账
POLICIES = ("强制收口", "不打断")
# 验收夹具注入口:模拟「做到一半断电」,整笔必须退回拨离线前水位
FAULT_POINTS = ("收口后", "投影前")


class OfflineIn(BaseModel):
    device_id: int
    fault_inject: str | None = None  # 夹具专用:半截故障注入点


@router.get("/离线")
def list_marks():
    with db() as conn:
        return [row_dict(r) for r in conn.execute("SELECT * FROM offline_marks ORDER BY id DESC").fetchall()]


@router.post("/离线/拨离线")
def mark_offline(body: OfflineIn):
    if body.fault_inject is not None and body.fault_inject not in FAULT_POINTS:
        raise HTTPException(400, f"未知注入口,只能是: {'/'.join(FAULT_POINTS)}")
    with db() as conn:
        d = conn.execute("SELECT * FROM devices WHERE id=?", (body.device_id,)).fetchone()
        if not d:
            raise HTTPException(404, "设备不存在")
        if d["join_state"] == "已撤":
            raise HTTPException(409, "已撤设备不拨离线,撤册另题不混账")
        if d["offline"] == "是":
            raise HTTPException(409, "设备已离线,拒重复拨")
        rules = conn.execute("SELECT * FROM join_rules WHERE id=1").fetchone()
        policy = rules["offline_policy"] if rules else "强制收口"
        if policy not in POLICIES:
            raise HTTPException(500, "离线收口政策未钉死,混用即错账")
        s = conn.execute(
            "SELECT * FROM join_sessions WHERE device_id=? AND status IN ('开闸中','握手中') ORDER BY id DESC LIMIT 1",
            (body.device_id,),
        ).fetchone()
        if body.fault_inject == "收口后" and not (s and policy == "强制收口"):
            raise HTTPException(400, "注入口「收口后」不在本次路径上(需强制收口臂且有未收口会话)")

        sid = s["id"] if s else None
        disposition = "无未收口会话"
        if s and policy == "强制收口":
            # 强制收口臂:离线连带收口该会话,同一事务内落账
            conn.execute(
                "UPDATE join_sessions SET status='已关闸', closed_at=?, detail=? WHERE id=?",
                (now_iso(), "离线强制收口", sid),
            )
            conn.execute(
                "INSERT INTO verify_proj(kind, ref_id, projection, at) VALUES (?,?,?,?)",
                ("会话", sid, "已关闸·离线强制收口", now_iso()),
            )
            disposition = "强制收口"
            if body.fault_inject == "收口后":
                raise HTTPException(500, "夹具注入故障:收口后断电,整笔回滚")
        elif s:
            # 不打断臂:离线只改投影,会话可继续握
            disposition = "不打断"

        cur = conn.execute(
            "INSERT INTO offline_marks(device_id, session_id, policy, marked_at, detail) VALUES (?,?,?,?,?)",
            (body.device_id, sid, policy, now_iso(), f"拨离线·{disposition}"),
        )
        mark_id = cur.lastrowid
        conn.execute("UPDATE devices SET offline='是' WHERE id=?", (body.device_id,))
        from app.services.panel_bind import place_offline_panel
        place_offline_panel(conn, body.device_id)
        if body.fault_inject == "投影前":
            raise HTTPException(500, "夹具注入故障:投影前断电,整笔回滚")
        sess_word = f"会话{sid}" if sid else "无开闸会话"
        cur = conn.execute(
            "INSERT INTO verify_proj(kind, ref_id, projection, at) VALUES (?,?,?,?)",
            ("离线", body.device_id, f"已离线·{policy}·{sess_word}", now_iso()),
        )
        proj_id = cur.lastrowid
        sess_status = None
        if sid:
            sess_status = conn.execute("SELECT status FROM join_sessions WHERE id=?", (sid,)).fetchone()["status"]
        return {
            "receipt": "拨离线回执",
            "device_id": body.device_id,
            "offline": "是",
            "policy": policy,
            "disposition": disposition,
            "session_id": sid,
            "session_status": sess_status,
            "mark_id": mark_id,
            "projection_id": proj_id,
            "at": now_iso(),
        }
