from __future__ import annotations
import sqlite3
from app.services.common import now, row_dict


def active_node_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM nodes WHERE active='是' ORDER BY id LIMIT 1").fetchone()
    if not row:
        raise RuntimeError("无活动节点")
    return int(row["id"])


def get_pressure(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute("SELECT * FROM pressure WHERE node_id=?", (node_id,)).fetchone()
    return row_dict(row)


def get_rules(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT * FROM rules WHERE id=1").fetchone()
    return row_dict(row)


def get_watermarks(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute("SELECT * FROM watermarks WHERE node_id=?", (node_id,)).fetchone()
    return row_dict(row)


def get_throttle(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute("SELECT * FROM throttle WHERE node_id=?", (node_id,)).fetchone()
    return row_dict(row)


def add_event(conn: sqlite3.Connection, node_id: int, kind: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO events(node_id, kind, detail, at) VALUES (?,?,?,?)",
        (node_id, kind, detail, now()),
    )


def protected_ids(conn: sqlite3.Connection, node_id: int) -> set[int]:
    rows = conn.execute(
        "SELECT proc_id FROM protect WHERE node_id=? AND active='是'",
        (node_id,),
    ).fetchall()
    ids = {int(r["proc_id"]) for r in rows}
    for r in conn.execute(
        "SELECT id FROM procs WHERE node_id=? AND protected='是' AND alive='是'",
        (node_id,),
    ):
        ids.add(int(r["id"]))
    return ids


def list_candidates(conn: sqlite3.Connection, node_id: int) -> list[dict]:
    rules = get_rules(conn)
    sort_key = (rules or {}).get("sort_key") or "oom_score"
    rows = conn.execute(
        "SELECT * FROM procs WHERE node_id=? AND alive='是' ORDER BY id",
        (node_id,),
    ).fetchall()
    prot = protected_ids(conn, node_id)
    items = []
    for r in rows:
        d = row_dict(r)
        d["受护"] = "是" if int(d["id"]) in prot else "否"
        d["可杀"] = "否" if d["受护"] == "是" else "是"
        items.append(d)
    if sort_key == "rss_mb":
        items.sort(key=lambda x: (-int(x["rss_mb"]), int(x["id"])))
    elif sort_key == "started_at":
        items.sort(key=lambda x: (x["started_at"], -int(x["oom_score"])))
    else:
        items.sort(key=lambda x: (-int(x["oom_score"]), -int(x["rss_mb"]), int(x["id"])))
    items.sort(key=lambda x: (0 if x["可杀"] == "是" else 1,))
    return items


LISTEN_WITHDRAW = "撤"
LISTEN_CONTINUE = "继续"
LISTEN_NONE = "无"

DECISION_WITHDRAW = "立刻撤半压"
DECISION_CONTINUE = "半压继续"
DECISION_LINE_ONLY = "仅改线"


def half_rows(conn: sqlite3.Connection, node_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM inflight WHERE node_id=? ORDER BY id DESC LIMIT 30", (node_id,)
    ).fetchall()
    return [row_dict(r) for r in rows]


def active_half_rows(conn: sqlite3.Connection, node_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM inflight WHERE node_id=? AND state='进行中' ORDER BY id", (node_id,)
    ).fetchall()
    return [row_dict(r) for r in rows]


def half_state(conn: sqlite3.Connection, node_id: int) -> dict:
    act = active_half_rows(conn, node_id)
    return {
        "有无": "有" if act else "无",
        "条数": len(act),
        "ids": [int(r["id"]) for r in act],
        "目标": "；".join(str(r.get("target") or "") for r in act),
        "目标长度": sum(int(r.get("target_len") or 0) for r in act),
        "听法": (act[0].get("listen_policy") or LISTEN_NONE) if act else LISTEN_NONE,
    }


def latest_change(conn: sqlite3.Connection, node_id: int) -> dict:
    row = conn.execute(
        "SELECT * FROM waterline_changes WHERE node_id=? ORDER BY id DESC LIMIT 1", (node_id,)
    ).fetchone()
    return row_dict(row)


def confirmed_changes(conn: sqlite3.Connection, node_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM waterline_changes WHERE node_id=? AND status='已确认' ORDER BY id",
        (node_id,),
    ).fetchall()
    return [row_dict(r) for r in rows]


def locked_listen(conn: sqlite3.Connection, node_id: int, half_ids: list[int]) -> str:
    """连续改线两轮：同一批半压行上的听法锁死，第二轮不得翻听。"""
    for ch in reversed(confirmed_changes(conn, node_id)):
        if ch.get("half_present") != "有" or ch.get("listen_policy") not in (
            LISTEN_WITHDRAW,
            LISTEN_CONTINUE,
        ):
            continue
        ids = [int(x) for x in str(ch.get("half_ids") or "").split(",") if x.strip()]
        if half_ids and set(half_ids) & set(ids):
            return str(ch["listen_policy"])
    return ""


def kill_basis(conn: sqlite3.Connection, node_id: int, score: float) -> dict:
    """处决放行口径。一次只按一种：危线 / 半压起压 / 常压。"""
    wm = get_watermarks(conn, node_id)
    crit = float((wm or {}).get("crit_pct") or 0)
    act = active_half_rows(conn, node_id)
    last = latest_change(conn, node_id)
    if act:
        policy = str(act[0].get("listen_policy") or LISTEN_NONE)
        if policy == LISTEN_WITHDRAW:
            return {"允许": False, "口径": "半压已撤", "说明": "半压行已按撤收口，不得按半压高压口径放行"}
        if policy == LISTEN_CONTINUE:
            start = float(act[0].get("score_at_start") or 0)
            return {
                "允许": True,
                "口径": "半压起压",
                "说明": f"听继续，按起压分{start}口径",
            }
        # 听法未定的进行中半压只是旁读，放行仍按危线。
        if score >= crit:
            return {"允许": True, "口径": "危线高压", "说明": f"压感分{score}不低于危线{crit}"}
        if not confirmed_changes(conn, node_id):
            return {"允许": True, "口径": "常压开", "说明": "未改线，沿用常压放行"}
        return {"允许": False, "口径": "无口径", "说明": f"压感分{score}低于新危线{crit}，半压听法未定"}
    if last and last.get("status") == "已确认" and last.get("decision") == DECISION_WITHDRAW:
        return {"允许": False, "口径": "半压已撤", "说明": "改线听撤，半压已失败收口，无高压口径"}
    if score >= crit:
        return {"允许": True, "口径": "危线高压", "说明": f"压感分{score}不低于危线{crit}"}
    if not confirmed_changes(conn, node_id):
        return {"允许": True, "口径": "常压开", "说明": "未改线，沿用常压放行"}
    return {"允许": False, "口径": "无口径", "说明": f"压感分{score}低于新危线{crit}且无进行中半压"}


def apply_waterline(
    conn: sqlite3.Connection,
    node_id: int,
    low: float,
    high: float,
    crit: float,
    listen: str | None = None,
) -> dict:
    """改危线：一次只听一种（立刻撤 或 半压继续）。整笔在调用方事务内，失败由异常回滚。"""
    cur = get_watermarks(conn, node_id)
    before_crit = float(cur["crit_pct"])
    if listen is not None and listen not in (LISTEN_WITHDRAW, LISTEN_CONTINUE):
        raise ValueError("听法不识别：只能听撤或听继续")
    if float(crit) < before_crit:
        raise ValueError("禁止改低危线")
    act = active_half_rows(conn, node_id)
    hs = half_state(conn, node_id)
    score = float((get_pressure(conn, node_id) or {}).get("score") or 0)
    if listen in (LISTEN_WITHDRAW, LISTEN_CONTINUE) and not act:
        raise ValueError("无半压只改危线，不得带听法")
    if act:
        if listen not in (LISTEN_WITHDRAW, LISTEN_CONTINUE):
            raise ValueError("有半压须指定听法，改线未确认")
        locked = locked_listen(conn, node_id, hs["ids"])
        if locked and listen != locked:
            raise ValueError(f"连续改线第二轮不得翻听（锁{locked}）")
        decision = DECISION_WITHDRAW if listen == LISTEN_WITHDRAW else DECISION_CONTINUE
    else:
        decision = DECISION_LINE_ONLY

    ts = now()
    cur_ins = conn.execute(
        """INSERT INTO waterline_changes(
            node_id, before_crit, after_crit, before_low, before_high, after_low, after_high,
            before_half_present, before_half_ids, before_half_target, before_half_target_len,
            score_at_change, half_present, half_count, half_ids, half_target, half_target_len,
            listen_policy, decision, status, basis, at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            node_id, before_crit, float(crit), cur["low_pct"], cur["high_pct"], low, high,
            hs["有无"], ",".join(str(i) for i in hs["ids"]), hs["目标"], hs["目标长度"],
            score, "无", 0, "", "", 0,
            listen or LISTEN_NONE, decision, "已确认",
            "起压" if listen == LISTEN_CONTINUE else "撤收口" if listen == LISTEN_WITHDRAW else "常压",
            ts,
        ),
    )
    change_id = int(cur_ins.lastrowid)

    if act and listen == LISTEN_WITHDRAW:
        for r in act:
            conn.execute(
                "UPDATE inflight SET state='失败', listen_policy='撤', basis='撤收口', "
                "finish_reason='改线听撤' WHERE id=?",
                (int(r["id"]),),
            )
            add_event(conn, node_id, "半压收", f"{int(r['id'])}|失败|改线听撤")
    elif act and listen == LISTEN_CONTINUE:
        for r in act:
            conn.execute(
                "UPDATE inflight SET listen_policy='继续', basis='起压' WHERE id=?",
                (int(r["id"]),),
            )
        add_event(conn, node_id, "半压听", f"继续|{','.join(str(i) for i in hs['ids'])}")

    # 改线确认后，本笔半压快照进入「改后」格。撤的袋子改后为空。
    post = half_state(conn, node_id) if listen == LISTEN_CONTINUE else {
        "有无": "无", "条数": 0, "ids": [], "目标": "", "目标长度": 0,
    }
    conn.execute(
        "UPDATE waterline_changes SET half_present=?, half_count=?, half_ids=?, "
        "half_target=?, half_target_len=? WHERE id=?",
        (
            post["有无"], post["条数"], ",".join(str(i) for i in post["ids"]),
            post["目标"], post["目标长度"], change_id,
        ),
    )

    conn.execute(
        "UPDATE watermarks SET low_pct=?, high_pct=?, crit_pct=? WHERE node_id=?",
        (low, high, float(crit), node_id),
    )
    add_event(conn, node_id, "改水位", f"{low}/{high}/{crit}")
    add_event(
        conn, node_id, "改线",
        f"旧危{before_crit}→新危{float(crit)}|半压{hs['有无']}"
        f"|听{listen or LISTEN_NONE}|目标{hs['目标']}|长度{hs['目标长度']}",
    )
    refresh_verify(conn, node_id)
    return latest_change(conn, node_id)


def record_change_exec(
    conn: sqlite3.Connection, node_id: int, result: str, basis: str
) -> int | None:
    ch = latest_change(conn, node_id)
    if not ch:
        return None
    conn.execute(
        "UPDATE waterline_changes SET exec_result=?, exec_basis=?, exec_at=? WHERE id=?",
        (result, basis, now(), int(ch["id"])),
    )
    return int(ch["id"])


def refresh_verify(conn: sqlite3.Connection, node_id: int) -> None:
    p = get_pressure(conn, node_id)
    alive = conn.execute(
        "SELECT COUNT(*) AS c, COALESCE(SUM(rss_mb),0) AS s FROM procs WHERE node_id=? AND alive='是'",
        (node_id,),
    ).fetchone()
    dead = conn.execute(
        "SELECT COUNT(*) AS c FROM procs WHERE node_id=? AND alive='否'",
        (node_id,),
    ).fetchone()
    th = get_throttle(conn, node_id)
    projections = [
        ("压力册", f"占用{p.get('used_mb',0)}/{p.get('total_mb',0)} 分{p.get('score',0)}"),
        ("进程台账", f"存活{alive['c']} RSS合计{alive['s']} 已死{dead['c']}"),
        ("限流态", f"{th.get('mode','无')}|帽{th.get('cap_mb',0)}"),
    ]
    conn.execute("DELETE FROM verify_proj WHERE node_id=?", (node_id,))
    ts = now()
    for kind, proj in projections:
        conn.execute(
            "INSERT INTO verify_proj(node_id, kind, projection, at) VALUES (?,?,?,?)",
            (node_id, kind, proj, ts),
        )


def recompute_score(conn: sqlite3.Connection, node_id: int) -> float:
    p = get_pressure(conn, node_id)
    if not p or not p.get("total_mb"):
        return 0.0
    used = int(p["used_mb"])
    total = int(p["total_mb"])
    score = round(used / total * 100.0, 1)
    conn.execute(
        "UPDATE pressure SET score=?, at=? WHERE node_id=?",
        (score, now(), node_id),
    )
    return score


def bump_pressure(conn: sqlite3.Connection, node_id: int, delta_mb: int) -> dict:
    p = get_pressure(conn, node_id)
    used = max(0, min(int(p["total_mb"]), int(p["used_mb"]) + delta_mb))
    conn.execute(
        "UPDATE pressure SET used_mb=?, at=? WHERE node_id=?",
        (used, now(), node_id),
    )
    score = recompute_score(conn, node_id)
    out = get_pressure(conn, node_id)
    out["score"] = score
    return out
