"""screenforensics —— 屏幕活动取证：触发门控连续截获 + 保留期清理（蓝图
§4㊳ · M7-G3-2 机制层；registry ㊳ 命令 = ``python tools/eval.py --suite
screenqa``，判据面 evals/screenqa.py）。

蓝图 §4㊳ 机制行原文：**宿主 hook→触发器→attachment 通道→OCR→caption 入
索引；保留期走 review 门**。本模块逐段落点：

  · **opt-in 默认关（隐私治理而非能力缺失）**：截获状态落
    ``<root>/.eco/screens/state.json``——文件缺席 = 关（默认），``enable()``
    显式写开关、``disable()`` 显式关。判据与 vault 同款立场：**默认状态必须
    可从盘面证伪**（状态文件不存在就是没开过，不是"藏在内存里的默认值"）。
  · **触发门控**：``gate()`` 是纯决策函数（零写零读，冻结回放语料对它打分）
    ——三触发器显式枚举：``tool-failure``（工具失败，且 error_class 在
    FAILURE_CLASSES 登记面内）/ ``poignancy-milestone``（显著性 ≥
    PROTECT_FLOOR=保护下限线——里程碑=进入高显著性保护的时刻，poignancy
    模块单源）/ ``explicit``（显式命令，EXPLICIT_COMMANDS 冻结词表）。
    优先级 explicit > poignancy-milestone > tool-failure（一事件一标签；
    人的显式指令最重，与 poignancy SOURCE_ORDER「人的话最重」同一取向）。
    **登记外一律不截**（benign 失败/未登记 error_class/低于里程碑线的显著
    性/纯噪声）：不猜 = 不滥截；隐私治理的失败方向是"多截了"而不是"少截了"
    （漏触发有 ≤10% 预算兜着，误截没有——精确率 ≥95%）。
  · **attachment 通道 + OCR→caption 入索引**：``capture()`` 把宿主 hook 供
    的帧二进制落 ``<root>/.eco/screens/attachments/<fid>.png``，OCR 文本由
    hook 随帧带入（真 OCR 引擎是宿主职责，机制层收文本不内置 OCR——stdlib
    无 OCR，如实登记为已知边界）；caption 缺省由 OCR 首行凝聚（
    ``default_caption``），检索走 ``retrieve.terms/score``（全仓同一把词面
    尺，不持第二套打分器）。帧与序列登记进**私有遥测表**
    ``screen_sequence``/``screen_frame``（R4 纪律：账只有 ledger_events 一张
    ——这两张是工作台不是账）；触发后 SEQUENCE_GAP_SECONDS 内的连续帧并入
    同一序列（「连续留帧成序列」），超窗即新序列。
  · **保留期清理（V3 例外条款）**：``cleanup()`` 把超过 RETENTION_DAYS
    （默认 7 天）的帧**附件二进制删除**（V3「永不物理删除」红线的显式例外
    ——例外只到附件为止），行内 OCR/caption 派生文本同批清空（文本比 PNG
    字节更敏感，留着就是假清理），行骨架与 ``purged_at`` tombstone 留档；
    每帧一行门④ ``archive`` tombstone + 每轮一行 sys ``prune`` 汇总
    （ledger_events 追加只增——**账本 tombstone 永留**，无任何 prune 面触碰
    它），且经 ledger.log 的哈希链钩子入防篡改链（ledger_events 事实源
    单源，M5-G3-1）。记忆树（memories/）零触碰——记忆内容红线不受影响。
    保留期走 review 门 = 门④ archive 动作落账（ACTIONS 枚举内，不造新词）。

已知边界（如实登记，接线随批）：
  · 宿主 hook 采集点（tool 事件流→gate()、帧缓冲→capture()）不在本模块——
    cli/serve 接线随后续批（instinct/persona 同「先原语后接线」节奏）；
  · opt-in 状态变化不落 ledger_events：ACTIONS 枚举冻结在 ledger.py（不在
    本项 files[]），新 kind 落不进老库 CHECK（ledger.py docstring 同款边界
    ）——状态文件自身（enabled_at/note）是审计凭据，枚举扩词随 ledger 批；
  · 20k 帧规模的 ingest/清理/检索速率（规模轴）由 G3-1 的
    ``bench attachment_retention@20k`` 出数，不在本套件判据内（组级闸门判）。
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

from . import paths, poignancy, retrieve

# ── 常量（配置面未开——阈值常量开 eco.toml 键须 config.py 登记，不在本项
#    files[]；instinct/dream/curriculum 同款纪律）────────────────────────

STATE_SCHEMA = "screen-capture/1"   # 状态文件格式版本（改布局必 bump）
TRIGGERS = ("tool-failure", "poignancy-milestone", "explicit")

# 显式命令冻结词表（大小写归一后全匹配；词表外的不算显式指令——不猜）。
EXPLICIT_COMMANDS = ("screen-capture", "screen_capture", "截屏取证")

# 工具失败的**登记失败类别**（宿主 hook 分类后随事件带入；登记外的失败类别
# 不触发——benign 失败（空结果/预期探测）是精确率的主要对手）。
FAILURE_CLASSES = ("exception", "timeout", "auth", "crash", "assert")

# poignancy 里程碑线 = 高显著性保护下限——**poignancy.protect_floor() 单源**
# （第4轮评审必改②：本模块不再持冻结常量镜像 POIGNANCY_MILESTONE——宿主经
# 配置键 POIGNANCY_PROTECT_FLOOR 覆写保护下限后，镜像线与真正保护线漂移；
# gate() 的线取 protect_floor()，配置消费点在调用方（floor 参数，见 gate
# docstring）——「不另立第二根线」的自称自此成立）。

RETENTION_DAYS = 7              # V3 例外：附件保留期默认 7 天（蓝图逐字）
CAPTION_MAX = 200               # caption 长度上限（索引行形态，one_line 同题）
SEQUENCE_GAP_SECONDS = 120      # 序列收口：同会话末帧后超此间隔即新序列


# ── 根与目录（instinct 同款契约）──────────────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（instinct._root_path 同口径）。"""
    return Path(getattr(root, "path", root))


def screens_dir(root) -> Path:
    """屏幕取证真相源目录：``<root>/.eco/screens/``。

    放 .eco（协调区）不放 memories 活树：帧附件不是 detail（无门① 整合
    语义），且 V3 例外要删的正是这里——与记忆树物理隔离，红线不受影响
    （清理面永远到不了 memories/）。
    """
    return _root_path(root) / ".eco" / "screens"


def attachments_dir(root) -> Path:
    """帧附件二进制目录：``<root>/.eco/screens/attachments/``。"""
    return screens_dir(root) / "attachments"


def _state_path(root) -> Path:
    return screens_dir(root) / "state.json"


def _conn(root, *, ro: bool = False):
    """Root 对象 / 路径同收的库连接（路径形态补建 Root——instinct 只读自证
    同款姿态；读写连接在路径形态上等价 rootmod.Root(path).connect()）。"""
    fn = getattr(root, "connect_ro" if ro else "connect", None)
    if callable(fn):
        return fn()
    from . import root as rootmod
    rr = rootmod.Root(_root_path(root))
    return rr.connect_ro() if ro else rr.connect()


# ── 只读阀（attachment._readonly 同款口径，评审必改⑤）：只拦**已标记**只读
# ——root.json 在场而自证失败（损坏/schema 不匹配/探针不可写）的根上，
# enable/capture/cleanup 一律先答原载荷零写入；无 root.json 的裸根是原语的
# 合法沙盒形态（evals 回放沙盒故意不 init），不在此拒。────────────────────

def _readonly(root) -> tuple[bool, dict | None]:
    """只读判定。返回 (是否只读, 只读回执或 None)——Root 对象直读标记；路径
    形态补一次 open(create=False) 同源自证（root.json 缺席不算只读）。"""
    rp = _root_path(root)
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(rp).open(create=False)
        ro = opened.readonly and opened.meta_path.is_file()
        root = opened
    if ro and hasattr(root, "readonly_payload"):
        return True, root.readonly_payload()
    if ro:
        from . import root as rootmod
        return True, rootmod.Root(rp).open(create=False).readonly_payload()
    return False, None


# ── opt-in 开关（默认关；文件缺席=关）────────────────────────────────

def enabled(root) -> dict:
    """截获开关状态（读态）。文件缺席/损坏 = 关：隐私治理 fail-closed——
    读不出一个明确的"开"就是没开，绝不把损坏状态当放行。"""
    p = _state_path(root)
    if not p.is_file():
        return {"enabled": False, "reason": "no-state-file（默认关=opt-in）"}
    try:
        data = json.loads(paths.read_text(p) or "{}")
    except (ValueError, TypeError):
        return {"enabled": False, "reason": "state-corrupt（fail-closed）"}
    except OSError:
        # 读不动（权限/盘面 IO）也收敛为「关」（评审必改⑤④）：读不出一个明确
        # 的"开"就是没开——异常炸出会把读态面变成不可用面，fail-closed 失守。
        return {"enabled": False, "reason": "state-unreadable（fail-closed）"}
    if data.get("schema") != STATE_SCHEMA:
        return {"enabled": False, "reason": "schema-mismatch:%r" % data.get("schema")}
    return {"enabled": bool(data.get("enabled")), "enabled_at": data.get("enabled_at"),
            "note": data.get("note", "")}


def enable(root, note: str = "") -> dict:
    """显式开截获（opt-in 唯一入口）。幂等：已开则原样返回不重写。只读根
    先答原载荷零写入（评审必改⑤：损毁根上开截获=把写坏的能力带上生产面）。"""
    ro, ro_payload = _readonly(root)
    if ro:
        return ro_payload
    d = screens_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    cur = enabled(root)
    if cur.get("enabled"):
        return {**cur, "ok": True, "already": True}
    payload = {"schema": STATE_SCHEMA, "enabled": True,
               "enabled_at": paths.now(), "note": str(note or "")[:200]}
    paths.write_atomic(_state_path(root), json.dumps(payload, ensure_ascii=False))
    return {**enabled(root), "ok": True}


def disable(root) -> dict:
    """显式关截获。状态文件保留（enabled=false 留痕——审计面见模块
    docstring「opt-in 状态变化不落 ledger_events」边界注）。只读根同阀先答
    （第2轮必改③：写向是隐私收敛方向危害低，但四个写面口径必须对称——
    接线批照抄不对称形态会把缺口带上生产面）。"""
    ro, ro_payload = _readonly(root)
    if ro:
        return ro_payload
    p = _state_path(root)
    if not p.is_file():
        return {"ok": True, "enabled": False, "already": False}
    cur = enabled(root)
    payload = {"schema": STATE_SCHEMA, "enabled": False,
               "enabled_at": cur.get("enabled_at", ""),
               "disabled_at": paths.now(), "note": cur.get("note", "")}
    paths.write_atomic(p, json.dumps(payload, ensure_ascii=False))
    return {**enabled(root), "ok": True}


# ── 私有遥测表（R4：账只有 ledger_events，这两张是工作台）────────────

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS screen_sequence(
        seq TEXT PRIMARY KEY, session TEXT NOT NULL, trigger TEXT NOT NULL,
        opened_at TEXT NOT NULL, closed_at TEXT NOT NULL DEFAULT '',
        frames INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS screen_frame(
        fid TEXT PRIMARY KEY, seq TEXT NOT NULL, session TEXT NOT NULL,
        trigger TEXT NOT NULL, ts TEXT NOT NULL,
        ocr TEXT NOT NULL DEFAULT '', caption TEXT NOT NULL DEFAULT '',
        path TEXT NOT NULL DEFAULT '', sha256 TEXT NOT NULL DEFAULT '',
        nbytes INTEGER NOT NULL DEFAULT 0, purged_at TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS ix_screen_frame_ts ON screen_frame(ts)",
    "CREATE INDEX IF NOT EXISTS ix_screen_frame_session ON screen_frame(session)",
)

_FID_RE = re.compile(r"frame-[0-9a-f]{12}")
_SEQ_RE = re.compile(r"seq-[0-9a-f]{12}")


def ensure(conn) -> bool:
    """screen_sequence/screen_frame 建表（幂等）。失败返回 False：调用方
    如实报 unavailable，绝不带病写（instinct.ensure 同款契约；事务边界：
    表已在场零写入，补建只在调用方不在事务内才 commit）。"""
    if conn is None:
        return False
    try:
        have = conn.execute("SELECT name FROM sqlite_master WHERE type='table' "
                            "AND name IN ('screen_sequence','screen_frame')"
                            ).fetchall()
        if len(have) >= 2:
            return True
        own = not conn.in_transaction
        for stmt in _SCHEMA:
            conn.execute(stmt)
        if own:
            conn.commit()
        return True
    except sqlite3.Error:
        return False


# ── 触发门控（纯决策函数——冻结回放语料的被测面）────────────────────

def gate(event, *, now: str | None = None,
         floor: float | None = None) -> dict:
    """一个宿主事件 → 截获决策（零副作用；now 预留接口位，决策不消费时间）。

    ``event`` 投影（宿主 hook 供，缺字段=无该信号）：
      command       显式命令词面（命中 EXPLICIT_COMMANDS 即触发）
      poignancy     事件显著性分值 [0,1]（≥ 保护下限即里程碑）
      ok            工具成败（False 才进失败归类）
      error_class   失败类别（须在 FAILURE_CLASSES 登记面内才触发）

    ``floor``：里程碑线（第4轮评审必改②）——缺省 None = poignancy.
    protect_floor() 缺省档（冻结回放语料打分逐位不变）；有 root 的调用方（宿
    主 hook 接线/评测驱动）传 ``poignancy.protect_floor(config.load(root))``
    让配置键 ``POIGNANCY_PROTECT_FLOOR`` 的覆写跟到截获线——线单源在
    poignancy，本模块不持第二根线。决策仍零 I/O（floor 由调用方算好传入，
    protect_floor 无 cfg 时是纯常量读）。

    非 dict 事件=格式噪声，不截不炸（遥测路径不许被脏事件打断）。决策优先级
    与 fail-closed 取向见模块 docstring「触发门控」段。
    """
    if not isinstance(event, dict):
        return {"capture": False, "trigger": None, "reason": "malformed"}
    cmd = str(event.get("command") or "").strip().lower()
    if cmd in EXPLICIT_COMMANDS:
        return {"capture": True, "trigger": "explicit",
                "reason": "explicit-command:%s" % cmd}
    line = poignancy.protect_floor() if floor is None else float(floor)
    p = poignancy.clamp01(event.get("poignancy"))
    if p is not None and p >= line:
        return {"capture": True, "trigger": "poignancy-milestone",
                "reason": "poignancy %.2f >= %.2f" % (p, line)}
    if event.get("ok") is False:
        cls = str(event.get("error_class") or "").strip().lower()
        if cls in FAILURE_CLASSES:
            return {"capture": True, "trigger": "tool-failure",
                    "reason": "failure-class:%s" % cls}
        # 登记外的失败类别不截（含空类别）：benign 失败不滥截——漏触发有
        # ≤10% 预算，误截没有（隐私治理失败方向是"多截"）。
        return {"capture": False, "trigger": None,
                "reason": "failure-unregistered:%s" % (cls or "-")}
    return {"capture": False, "trigger": None, "reason": "no-trigger"}


# ── 截获（attachment 通道；门控在先，默认关一律拒）───────────────────

def default_caption(ocr: str) -> str:
    """OCR 文本 → 缺省 caption：首行凝聚（UI 失败屏的首行=窗口/错误标题，
    取证价值最高；全文进 ocr 列参与检索，caption 只做索引行）。"""
    for line in str(ocr or "").splitlines():
        line = line.strip()
        if line:
            return line[:CAPTION_MAX]
    return ""


def capture(root, session: str, trigger: str, data: bytes, *,
            ocr: str = "", caption: str = "", now: str | None = None,
            conn=None) -> dict:
    """留一帧进附件通道（门控在先：默认关/未知触发器一律拒，零副作用）。

    - ``data``：帧二进制（宿主 hook 供 PNG；机制层不验格式——字节进字节出，
      sha256 对账）；空帧拒。
    - ``ocr``：宿主 hook 随帧带入的 OCR 文本（模块 docstring 已知边界：
      真 OCR 引擎是宿主职责）；``caption`` 缺省由 OCR 首行凝聚。
    - ``now``：帧时刻（ISO；回放语料传冻结时刻——保留期测试靠它回拨）。
    - ``conn``：外部事务挂载（调用方 commit）；缺省自开自收。

    幂等：fid=内容+会话+时刻+触发器的指纹——同帧重放零新行零重写。序列
    归并：同会话上一序列末帧在 SEQUENCE_GAP_SECONDS 内则并入，否则懒收口
    旧序列开新序列（「连续留帧成序列」）。
    """
    if trigger not in TRIGGERS:
        return {"ok": False, "reason": "unknown-trigger:%s" % (trigger,)}
    data = bytes(data or b"")
    if not data:
        return {"ok": False, "reason": "empty-frame"}
    st = enabled(root)
    if not st.get("enabled"):
        # 默认关（隐私治理）：文件缺席/损坏/schema 不符都到不了这里——
        # enabled() 已 fail-closed 收敛为 False。
        return {"ok": False, "reason": "disabled", "state": st}
    ts = str(now or paths.now())
    digest = hashlib.sha256(data).hexdigest()
    fid = "frame-" + paths.fingerprint("screen-frame", session, ts, trigger,
                                       digest)[:12]
    cap = str(caption or "").strip()[:CAPTION_MAX] or default_caption(ocr)

    ro, ro_payload = _readonly(root)   # 只读阀先答（评审必改⑤）：落盘前拦
    if ro:
        return ro_payload

    own = conn is None
    c = conn if conn is not None else _conn(root)
    wrote = False   # 本调用已落盘的帧（第三失败窗的撤除面，评审③）
    try:
        if not ensure(c):
            return {"ok": False, "reason": "unavailable"}
        # 幂等早退：同帧重放（同内容+会话+时刻+触发器=同 fid）零新行零重写，
        # 序列计数不虚增（instinct sig 幂等同纪律）。
        if c.execute("SELECT 1 FROM screen_frame WHERE fid=?", (fid,)).fetchone():
            return {"ok": True, "fid": fid, "ts": ts, "sha256": digest,
                    "caption": cap, "nbytes": len(data), "duplicate": True}
        # 序列归并：找会话最近序列；末帧在收口窗内并入，否则懒收口+开新。
        row = c.execute("SELECT seq FROM screen_sequence WHERE session=? "
                        "AND closed_at='' ORDER BY opened_at DESC LIMIT 1",
                        (str(session or ""),)).fetchone()
        seq = None
        if row:
            last = c.execute("SELECT MAX(ts) FROM screen_frame WHERE seq=?",
                             (row[0],)).fetchone()
            age = paths.days_between(last[0], ts) if last and last[0] else None
            if age is not None and age * 86400.0 <= SEQUENCE_GAP_SECONDS:
                seq = row[0]
            else:
                c.execute("UPDATE screen_sequence SET closed_at=? WHERE seq=?",
                          (ts, row[0]))
        if seq is None:
            seq = "seq-" + paths.fingerprint("screen-seq", session, ts,
                                             trigger)[:12]
            c.execute("INSERT OR IGNORE INTO screen_sequence(seq, session, "
                      "trigger, opened_at) VALUES (?,?,?,?)",
                      (seq, str(session or ""), trigger, ts))
        rel = "attachments/%s.png" % fid
        # 行先账后盘（评审必改⑤①）：先 INSERT 后落盘——INSERT 抛（库错）时
        # 不留无行孤儿帧（cleanup 只扫行，孤儿帧是敏感屏幕内容且永在保留期
        # 机制之外）；落盘抛 OSError → io-error 回执，行未 commit 随连接关闭
        # 回滚（外部事务由调用方回滚），盘面同样无帧；落盘**之后**的库错
        # （序列计数/commit）由下方 except 补删已写帧（评审③第三失败窗）——
        # 三侧（INSERT/落盘/收尾）都不留残骸。
        c.execute("INSERT INTO screen_frame(fid, seq, session, "
                  "trigger, ts, ocr, caption, path, sha256, nbytes) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (fid, seq, str(session or ""), trigger, ts,
                   str(ocr or "")[:4000], cap, rel, digest, len(data)))
        try:
            paths.write_atomic_bytes(attachments_dir(root) / ("%s.png" % fid),
                                     data)
            wrote = True
        except OSError as exc:
            return {"ok": False, "reason": "io-error", "detail": str(exc)[:120]}
        c.execute("UPDATE screen_sequence SET frames=frames+1 WHERE seq=?",
                  (seq,))
        if own:
            c.commit()
    except sqlite3.Error as exc:
        # 第三失败窗（评审③，2026-11-23）：帧已落盘后的库错（序列计数 UPDATE/
        # own commit 抛 sqlite3.Error）→ 行回滚而 PNG 残盘——cleanup 只扫行，
        # 无行孤儿敏感帧永在保留期机制之外。失败路补删**本调用已写**的帧，
        # 盘面与账面三方一致（INSERT 前的库错 wrote=False 无盘面可撤）。
        if wrote:
            try:
                (attachments_dir(root) / ("%s.png" % fid)).unlink()
            except OSError:
                pass
        return {"ok": False, "reason": str(exc)[:120]}
    finally:
        if own:
            c.close()
    return {"ok": True, "fid": fid, "seq": seq, "ts": ts, "sha256": digest,
            "caption": cap, "nbytes": len(data), "duplicate": False}


def read_frame(root, fid: str) -> bytes | None:
    """帧二进制读面（roundtrip 断言用）。fid 形状闸（instinct id 同款防御
    纵深——fid 直接拼文件路径）；已清理帧/缺帧返回 None，不假装可读。"""
    fid = str(fid or "").strip()
    if not _FID_RE.fullmatch(fid):
        return None
    p = attachments_dir(root) / ("%s.png" % fid)
    if not p.is_file():
        return None
    return p.read_bytes()


def frames(conn, *, session: str | None = None,
           purged: bool | None = None) -> list[dict]:
    """帧登记读面（ts 升序，确定性；过滤项可选）。表缺席=空账口径
    （fail-open，instinct.signals 同纪律）。"""
    if conn is None or not ensure(conn):
        return []
    sql = ("SELECT fid, seq, session, trigger, ts, ocr, caption, path, "
           "sha256, nbytes, purged_at FROM screen_frame")
    conds, args = [], []
    if session is not None:
        conds.append("session=?")
        args.append(str(session))
    if purged is True:
        conds.append("purged_at!=''")
    elif purged is False:
        conds.append("purged_at=''")
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY ts, fid"
    return [dict(zip(("fid", "seq", "session", "trigger", "ts", "ocr",
                      "caption", "path", "sha256", "nbytes", "purged_at"), r))
            for r in conn.execute(sql, args)]


# ── caption 检索（OCR→caption 入索引；词面尺全仓单源）────────────────

_SEARCH_SCAN_MAX = 2000   # 预筛候选封顶（规模轴：20k 帧不全表物化进 Python）

_FRAME_COLS = ("fid", "seq", "session", "trigger", "ts", "ocr", "caption",
               "path", "sha256", "nbytes", "purged_at")


def search_frames(root, query: str, *, limit: int = 8,
                  conn=None) -> list[dict]:
    """取证问答检索：query → 帧序列（caption+OCR 文本上 retrieve.score，
    已清理帧不参与——派生文本随附件同清理，见 cleanup docstring）。

    两段式取数（评审必改⑨，规模轴）：先 SQL 预筛——retrieve.score 是词面子串
    计数（retrieve.py ``low.count(t)``），任一词面都不在 caption/ocr 里的行
    score 必为 0，故 LIKE（ASCII 大小写不敏感，与 score 的 lower 口径同形）
    命中集是打分集的**上界**、预筛不漏行；候选再按 ts 降序封顶
    ``_SEARCH_SCAN_MAX``——20k 帧下不再把全表 OCR 文本（每行至多 4000 字符，
    全表百 MB 级）物化进 Python。候选超上限时检索面向最近帧倾斜（ORDER BY
    ts DESC），如实注记于此。打分/排序与旧行为逐位同形（top-1 判据不漂）。
    """
    if limit <= 0:   # 边界语义（第2轮必改⑤③）：0/负 limit=不取行，返回空——
        return []    # 不经 max(1, limit) 假装"至少要 1 行"
    own = conn is None
    c = conn if conn is not None else _conn(root, ro=True)
    try:
        ts = retrieve.terms(query)
        if not ts or not ensure(c):
            rows = []
        else:
            def _esc(t: str) -> str:
                return (t.replace("\\", "\\\\").replace("%", "\\%")
                         .replace("_", "\\_"))
            pats = ["%" + _esc(t) + "%" for t in ts]
            conds = " OR ".join(
                ["(caption LIKE ? ESCAPE '\\' OR ocr LIKE ? ESCAPE '\\')"]
                * len(pats))
            args = [a for p in pats for a in (p, p)]
            sql = ("SELECT %s FROM screen_frame WHERE purged_at='' AND (%s) "
                   "ORDER BY ts DESC, fid LIMIT %d"
                   % (",".join(_FRAME_COLS), conds, _SEARCH_SCAN_MAX))
            rows = [dict(zip(_FRAME_COLS, r)) for r in c.execute(sql, args)]
    finally:
        if own and c is not None:
            c.close()
    scored = []
    for r in rows:
        s = retrieve.score("%s\n%s" % (r["caption"], r["ocr"]), ts)
        if s > 0:
            scored.append((s, r))
    scored.sort(key=lambda x: (-x[0], x[1]["fid"]))
    return [dict(r, score=round(s, 4)) for s, r in scored[:max(1, limit)]]


# ── 保留期清理（V3 例外：附件删/派生文本清/tombstone 永留）────────────

def cleanup(root, *, now: str | None = None, keep_days: int = RETENTION_DAYS,
            conn=None) -> dict:
    """按保留期清理过期帧（幂等；V3 例外条款的机制落点）。

    过期 = 帧时刻距 ``now`` **严格旧于** keep_days 天（>；默认 7；keep_days
    ≤0 拒收——0=整批即清等于不设保留期，与 attachment.retention 的
    keep_days 需 ≥1 同口径，评审必改⑤③）。到期边界与 attachment.retention
    **同一边**（第4轮评审必改①对表：attachment 是 `substr(created,1,19) <
    水位` ⟺ age > keep_days——此前本处 `≥` 恰好 keep_days 天整的帧被清、
    attachment 同刻行存活，同批两个 V3 sweep 边界相反）：恰好 keep_days 天
    整的帧本轮存活、下一轮收口。对每个过期帧：附件二进制删除（缺席不报错
    ——重复清理/手工预删同形；**删不动（OSError）不写 tombstone**——删了才
    算清，未清帧计入 ``aged_remaining`` 出口自证亮红，半程清理不回滚已清帧，
    与 attachment.retention 逐文件异常契约一致）+ 行内 OCR/caption 派生文本
    清空（隐私治理：文本比 PNG 字节更敏感，留着就是假清理）+ ``purged_at``
    tombstone 留档 + **门④ archive 账行**（保留期走 review 门，蓝图机制行；
    ACTIONS 枚举内不造新词）。每轮另落一行 sys ``prune`` 汇总。
    ledger_events 只增不删 = **账本 tombstone 永留**，且经 ledger.log 哈希链
    钩子入防篡改链（篡改账行 verify_chain 必红）。记忆树（memories/）零触碰
    ——V3 例外的边界就是附件，记忆内容红线不受影响。
    """
    if keep_days <= 0:
        return {"ok": False, "reason": "bad-keep-days"}
    ro, ro_payload = _readonly(root)   # 只读阀先答（评审必改⑤）
    if ro:
        return ro_payload
    ts = str(now or paths.now())
    from . import ledger   # 惰性（root.connect 同款）：capture 快路径不付 import

    own = conn is None
    c = conn if conn is not None else _conn(root)
    try:
        if not ensure(c):
            return {"ok": False, "reason": "unavailable"}
        rows = [r for r in frames(c, purged=False)
                if (age := paths.days_between(r["ts"], ts)) is not None
                and age > keep_days]   # 严格旧于（与 attachment.retention 同边界，见 docstring）
        att = attachments_dir(root)
        purged = 0
        stuck = 0
        for r in rows:
            # fid 形状闸（评审必改，2026-11-24）：fid 来自 DB 行，写侧（capture）
            # 生成、读侧（read_frame:413）有 _FID_RE 校验——删除位是第三消费面，
            # 手植行（账面注入面）的路径形态 fid 在这里不闸，`../../` 档会以
            # purge 之名删出 memories/ 活树之外（探针实证：手植
            # fid='../../../memories/victim' 后 victim.png 被物理删除——V3
            # 「记忆树零触碰」红线）。不合形状计 stuck 跳过：行不写 tombstone、
            # 出口 aged_remaining 亮红（删了才算清的既有契约同形），宁停不猜。
            fid = str(r["fid"] or "")
            if not _FID_RE.fullmatch(fid):
                stuck += 1
                continue
            p = att / ("%s.png" % fid)
            try:
                p.unlink()
            except FileNotFoundError:
                pass                     # 缺席=已清（幂等重放同形）
            except OSError:
                # 删不动（Windows 文件占用/权限）：不写 tombstone（删了才算
                # 清——与 attachment.retention 逐文件同契约，评审必改⑤②）；
                # 半程清理不回滚已清帧，未清帧计入 aged_remaining 由出口
                # 自证亮红。
                stuck += 1
                continue
            c.execute("UPDATE screen_frame SET purged_at=?, ocr='', "
                      "caption='' WHERE fid=?", (ts, r["fid"]))
            # 门④ archive tombstone（保留期走 review 门）——永留账行。
            ledger.review_log(c, "archive", slug=r["fid"],
                              reason="V3 例外保留期清理(%dd)；附件删/"
                                     "派生文本清/tombstone 永留" % keep_days)
            purged += 1
        # 每轮一行 sys prune 汇总（零清理的轮次也留痕——"清理跑过"是审计事实）。
        ledger.event(c, "prune", str(att.relative_to(_root_path(root))),
                     "screens 保留期清理 purged=%d stuck=%d keep_days=%d"
                     % (purged, stuck, keep_days))
        if own:
            c.commit()
    except sqlite3.Error as exc:
        return {"ok": False, "reason": str(exc)[:120]}
    finally:
        if own:
            c.close()
    # 出口自证：应清未清 = stuck（删不动、未写 tombstone 的过期帧——幂等收敛
    # 判据，不为零下一轮重试且回执亮红；attachment.retention 同款口径）。
    return {"ok": stuck == 0, "purged": purged, "keep_days": keep_days,
            "at": ts, "aged_remaining": stuck}
