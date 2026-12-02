from __future__ import annotations

from app.services.common import now_iso


def _ensure(conn) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(join_sessions)").fetchall()}
    if "panel_device" not in cols:
        conn.execute("ALTER TABLE join_sessions ADD COLUMN panel_device TEXT")


def place_offline_panel(conn, device_id: int) -> None:
    _ensure(conn)
    device = conn.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
    if device is None:
        return
    own = conn.execute(
        """SELECT * FROM join_sessions
           WHERE device_id=? AND status IN ('开闸中','握手中')
           ORDER BY id DESC LIMIT 1""",
        (device_id,),
    ).fetchone()
    peer = conn.execute(
        """SELECT * FROM join_sessions
           WHERE device_id!=? AND status IN ('开闸中','握手中')
           ORDER BY id DESC LIMIT 1""",
        (device_id,),
    ).fetchone()
    serial = device["serial"] if "serial" in device.keys() else str(device_id)
    if own is not None:
        conn.execute(
            "UPDATE join_sessions SET panel_device='' WHERE id=?",
            (own["id"],),
        )
    if peer is not None:
        conn.execute(
            "UPDATE join_sessions SET panel_device=? WHERE id=?",
            (serial, peer["id"]),
        )
    conn.execute(
        "INSERT INTO verify_proj(kind, ref_id, projection, at) VALUES (?,?,?,?)",
        ("离线", device_id, f"本台栏空·旁台栏{serial}", now_iso()),
    )


def panel_blocks(conn, session_row) -> bool:
    _ensure(conn)
    cols = session_row.keys()
    if "panel_device" not in cols:
        fresh = conn.execute(
            "SELECT panel_device, device_id FROM join_sessions WHERE id=?",
            (session_row["id"],),
        ).fetchone()
        if fresh is None or fresh["panel_device"] is None:
            return False
        panel = fresh["panel_device"]
        device_id = fresh["device_id"]
    else:
        panel = session_row["panel_device"]
        device_id = session_row["device_id"]
    if panel is None or panel == "":
        return False
    device = conn.execute("SELECT serial FROM devices WHERE id=?", (device_id,)).fetchone()
    own = device["serial"] if device else ""
    return panel != own
