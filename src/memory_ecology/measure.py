"""measure —— 成本度量（插件/CLI/GUI 共读同一批账本）。

三条原则（都是旧项目踩出来的）：
  1. **数字必须从真实会话日志量**，不能从文档里抄（A2A §5：`tools/measure.py` 与 GUI 的
     数字必须一致，否则"双口径漂移"重演）。
  2. **落一行 `cost` 账**：GUI 的 G6 直接读账本，不自己再算一套。
  3. **KPI 判定在代码里**（≤3 条 / ≤1,200 字符），超标即 `over_kpi=True`，GUI 标红。

会话日志格式（实测，dsh 桌面 v4，**一行一条 NDJSON，zstd 多帧流式压缩**）：
    {"type":"user/message","seq":8,"data":{"source":{"kind":"eco-catalog"},...},
     "surfaceOp":"append"}
    {"type":"request/header","data":{"tools":[...],"systemPrompt":...}}
    {"type":"system/message","data":{"content":[...]}}

**注意**：`ZstdDecompressor().decompress()` 只能解**单帧**，遇到多帧/大文件会截断
（实测 13MB 的会话只解出 1 行）——必须用 `stream_reader`。这是个真实的坑，
`tests/test_measure.py` 用多帧夹具钉住它。

工具调用两种实测形（⑬ 挖掘源，M7-G1-1；`extract_tool_trace` 是提取面，
skills.py 聚类消费）：
  · dsh v4 独立信封（真实日志实测的主形，2026-11-23 重做时补）：发起
    `{"type":"tool/call","data":{"callId":…,"name":…,"arguments":"…"}}`，
    回执 `{"type":"tool/result","data":{"message":{"toolCallId":…,
    "content":[{"type":"text","text":…}],"isError":…}}}`；
  · content 块形（assistant/user 信封内的块）：发起块
    `{"type":"tool_use","name":…,"input":{…}}`，回执块
    `{"type":"tool_result","tool_use_id":…,"content":…,"is_error":…}`。
两种形都按 callId/tool_use_id 配对，提取出同一事件账。
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import config, ledger, paths, retrieve

KPI_MSG = config.INJECT_MAX_MESSAGES
KPI_CHARS = config.INJECT_MAX_CHARS

_MEANINGFUL = {"user/message", "system/message", "request/header", "assistant/message",
               "agent/inject"}


def session_dirs() -> list[Path]:
    home = Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh"))
    return [home / "sessions"]


def iter_session_files(limit: int = 200) -> list[Path]:
    out: list[Path] = []
    for d in session_dirs():
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("session*.jsonl*"), key=lambda x: -x.stat().st_mtime):
            out.append(p)
            if len(out) >= limit:
                return out
    return out


def _read_session_lines_ck(p: Path) -> tuple[list[str], bool]:
    """read_session_lines 的带账形：(行, 可读)。fail-open 面（缺 zstandard/
    解压失败/OSError）从这里可见——2026-11-23 第2次评审必改①：静默返回空曾
    让「读不了」与「确实零事件」在消费方混为一谈（fail-open 静默收窄）。

    普通文件分支用 strict 读取探测（2026-11-23 第4次评审必改②）：
    paths.read_text 缺省吞 OSError 返回空串——glob 与读取之间消失/被锁的
    文件曾落「可读+零行」（与真空文件混同）；strict=True 让 OSError 上抛
    进 (…, False)，zstd 面的解压失败口径对齐。"""
    p = Path(p)
    try:
        if p.suffix == ".zstd":
            try:
                import zstandard  # type: ignore
            except Exception:
                return [], False
            try:
                with open(p, "rb") as f:
                    raw = zstandard.ZstdDecompressor().stream_reader(f).read()
                return raw.decode("utf-8", "replace").splitlines(), True
            except Exception:
                return [], False
        return paths.read_text(p, strict=True).splitlines(), True
    except OSError:
        return [], False


def read_session_lines(p: Path) -> list[str]:
    """读会话日志。**多帧 zstd 必须流式解**；缺 zstandard 模块则 fail-open
    返回空（可读性账走 _read_session_lines_ck——extract_tool_trace 消费）。"""
    return _read_session_lines_ck(p)[0]


def _source_kind(data: dict) -> str:
    src = data.get("source")
    if isinstance(src, dict):
        return str(src.get("kind") or src.get("name") or "unknown")
    if isinstance(src, str):
        return src[:60] or "unknown"
    return "unknown"


def measure_session(p: Path, needle: str = "记忆目录") -> dict:
    """单会话：工具 schema / 系统提示词 / 追加注入条数与字符（按 source）/ 本插件注入。"""
    lines = read_session_lines(p)
    tools_chars = 0
    sys_prompt = 0
    appended = 0
    appended_chars = 0
    eco_chars = 0
    by_source: dict[str, int] = {}
    for ln in lines:
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except ValueError:
            continue
        t = obj.get("type")
        if t == "request/header":
            data = obj.get("data") or {}
            header = data.get("header") or data
            tools = header.get("tools") if isinstance(header, dict) else None
            if isinstance(tools, list):
                tools_chars = max(tools_chars,
                                  len(json.dumps(tools, ensure_ascii=False, separators=(",", ":"))))
            sp = (header.get("systemPrompt") or header.get("system_prompt")
                  if isinstance(header, dict) else None)
            if isinstance(sp, str):
                sys_prompt = max(sys_prompt, len(sp))
            elif sp is not None:
                sys_prompt = max(sys_prompt, len(json.dumps(sp, ensure_ascii=False)))
        elif t == "system/message":
            data = obj.get("data") or {}
            msg = data.get("message") or data
            content = msg.get("content") if isinstance(msg, dict) else None
            if isinstance(content, list):
                n = sum(len(str(item.get("text") or "")) if isinstance(item, dict) else len(str(item))
                        for item in content)
                sys_prompt = max(sys_prompt, n)
            elif isinstance(content, str):
                sys_prompt = max(sys_prompt, len(content))
        elif t == "user/message":
            data = obj.get("data") or {}
            src = _source_kind(data)
            op = obj.get("surfaceOp") or ""
            if op != "append":
                continue
            # 只有"注入"源才算追加成本；用户自己打字不算（旧 measure 把两者混在一起）
            if src in ("user", "unknown"):
                continue
            appended += 1
            text = json.dumps(data.get("content"), ensure_ascii=False)
            appended_chars += len(text)
            by_source[src] = by_source.get(src, 0) + 1
            if src.startswith("eco-") or needle in text:
                eco_chars += len(text)
    return {"session": p.name, "path": str(p), "lines": len(lines),
            "tools_schema": tools_chars, "system_prompt": sys_prompt,
            "injected_msgs": appended, "injected_chars": appended_chars,
            "eco_chars": eco_chars, "by_source": by_source}


def _content_blocks(data) -> list:
    """消息载荷里的 content 块列表（宽容面：data.content 或 data.message.content，
    其余形状不算块）。"""
    if not isinstance(data, dict):
        return []
    for key in ("content", "message"):
        inner = data.get(key)
        if isinstance(inner, dict):
            inner = inner.get("content")
        if isinstance(inner, list):
            return [b for b in inner if isinstance(b, dict)]
    return []


def _block_text(blocks: list) -> str:
    return " ".join(str(b.get("text") or "") for b in blocks if b.get("text"))


def extract_tool_trace(p: Path) -> dict:
    """单会话 → 顺序工具流水（⑬ 挖掘源 · M7-G1-1，skills.py 聚类的输入）。

    提取口径（消费方是聚类不是账务，宽容面）：
      · 两种实测形都认（模块 docstring）：dsh v4 独立信封 tool/call / tool/result
        （真实日志主形——2026-11-23 重做：此前只认 content 块形，真实 v4 会话
        提取恒空，实测 200 份会话 0 事件）；content 块列表里的 tool_use /
        tool_result 块（通用形，兼容保留）；
      · 事件 = {"name", "input_chars", "result_chars", "ok", "task"}——发起与
        回执按 callId/tool_use_id 配对，配不上的记 ok=None（诚实缺证，不猜
        成功）；result_chars=回执文本长度（重放成本账原料）；信封形
        input=arguments（字符串原长），块形 input=JSON 序列化长度；
      · task = 该 tool_use 之前最近一条**用户自打字** user/message 的文本
        （source kind user/unknown——注入源不算；且 `<system-reminder>` 开头
        的文本不算：真实日志里系统提醒走 kind=user 通道，但它不是任务陈述
        ——2026-11-23 重做实测修正，与 measure_session 的注入口径同源）；
      · zstd 多帧走 read_session_lines 同一读面；坏行跳过不炸。

    返回 {"session", "path", "events", "unreadable"}；events 保序（聚类按
    连续子序列找重复工作流，顺序是承重面）。``unreadable=True`` = 读面
    fail-open（缺 zstandard 模块 / 解压失败 / OSError，read_session_lines
    静默返回空——2026-11-23 第2次评审必改①：静默收窄曾零可见，消费方
    据此把「读不了」与「确实零事件」分开计数，不带病聚合）。
    """
    events: list[dict] = []
    pending: dict[str, int] = {}     # callId/tool_use_id → 事件下标（回执配对）
    orphan: list[int] = []           # 无 id 的 tool_use（FIFO 配对）
    last_task = ""

    def _open(name: str, input_chars: int, tid) -> None:
        events.append({"name": str(name or ""), "input_chars": input_chars,
                       "result_chars": None, "ok": None, "task": last_task})
        if tid:
            pending[str(tid)] = len(events) - 1
        else:
            orphan.append(len(events) - 1)

    def _close(text: str, tid, is_error) -> None:
        idx = pending.pop(str(tid), None) if tid else None
        if idx is None and orphan:
            idx = orphan.pop(0)
        if idx is not None:
            ev = events[idx]
            ev["result_chars"] = len(text)
            ev["ok"] = not is_error

    lines, readable = _read_session_lines_ck(p)
    unreadable = not readable
    for ln in lines:
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        t = obj.get("type")
        data = obj.get("data")
        blocks = _content_blocks(data)
        if t == "user/message" and (obj.get("surfaceOp") or "") == "append":
            src = _source_kind(data if isinstance(data, dict) else {})
            if src in ("user", "unknown"):
                text = _block_text(blocks)
                if text and not text.startswith("<system-reminder>"):
                    last_task = text
            continue
        # dsh v4 独立信封（真实日志主形）：发起/回执各自是信封类型
        if t == "tool/call" and isinstance(data, dict):
            args = data.get("arguments")
            input_chars = (len(args) if isinstance(args, str)
                           else len(json.dumps(args, ensure_ascii=False,
                                               separators=(",", ":")))
                           if args is not None else 0)
            _open(data.get("name"), input_chars,
                  data.get("callId") or data.get("id"))
            continue
        if t == "tool/result" and isinstance(data, dict):
            msg = data.get("message")
            if isinstance(msg, dict):
                tid = msg.get("toolCallId")
                if not tid and isinstance(msg.get("source"), dict):
                    tid = msg["source"].get("callId")
                _close(_block_text(msg.get("content") or []), tid,
                       bool(msg.get("isError", False)))
            continue
        # content 块形（通用形，兼容保留）
        for b in blocks:
            btype = b.get("type")
            if btype == "tool_use":
                try:
                    input_chars = len(json.dumps(b.get("input"),
                                                 ensure_ascii=False,
                                                 separators=(",", ":")))
                except (TypeError, ValueError):
                    input_chars = len(str(b.get("input") or ""))
                _open(b.get("name"), input_chars,
                      b.get("tool_use_id") or b.get("id"))
            elif btype == "tool_result":
                text = b.get("content")
                if not isinstance(text, str):
                    text = json.dumps(text, ensure_ascii=False) if text else ""
                _close(text, b.get("tool_use_id") or b.get("id"),
                       bool(b.get("is_error", False)))
    return {"session": p.name, "path": str(p), "events": events,
            "unreadable": unreadable}


def measure_root(root, record: bool = True, limit: int = 5, needle: str = "记忆目录") -> dict:
    """量最近 N 个有内容的会话 + 本库目录成本；按需落 `cost` 账。
    `catalog` 字段取**物化视图的真实字符数**（不是估算）——GUI G6 与插件注入看到的
    是同一个文件的同一个数，不可能漂移。

    **KPI 只对本插件自己的注入源计**（`eco-*` 前缀 + 含目录关键词的块）。

    这条区分很重要：`time-context` / `skill-catalog` / `subagent-settled` 等来源
    **不属于本项目**，把它们算进 KPI 会让"本插件超标"变成常态误报，进而让告警失去意义
    （实测：同一会话里本插件 1 条 / 368 字符，而全量注入是 19 条 / 92k 字符——
    全算进来等于永远超标）。`total_*` 字段仍然如实报告全量，只是不参与 `over_kpi`。
    """
    # v3.4.0（审计 01-P2-7 / REVIEW S13）：曾绕过 Root 只读自证——readonly 标记
    # 不是闸门，schema-mismatch/未 init 的根照样被建出 eco.db 并写 cost 账
    #（实测 R5b），违反 root.py 契约「只读时所有写命令返回 readonly 3」。这里
    # 在账务入口降级：只读根一律 record=False（度量照跑，零写面）。
    if record and getattr(root, "readonly", False):
        record = False

    sess: list[dict] = []
    for p in iter_session_files(limit=60):
        m = measure_session(p, needle=needle)
        if m["lines"] >= 0 and (m["injected_msgs"] or m["tools_schema"]):
            sess.append(m)
        if len(sess) >= limit:
            break
    cat = retrieve.read_materialized(root, "global")
    cat_chars = len(retrieve.render_catalog_text(cat)) if cat else 0

    def eco_msgs(s: dict) -> int:
        return sum(n for src, n in (s.get("by_source") or {}).items()
                   if str(src).startswith("eco-"))

    worst_eco_msgs = max((eco_msgs(s) for s in sess), default=0)
    worst_eco_chars = max((s["eco_chars"] for s in sess), default=0)
    worst_total_msgs = max((s["injected_msgs"] for s in sess), default=0)
    worst_total_chars = max((s["injected_chars"] for s in sess), default=0)
    out = {
        "ok": True, "root": str(root.path), "sessions": sess,
        "catalog_chars": cat_chars, "catalog_items": (cat or {}).get("count", 0),
        "kpi": {"max_messages": KPI_MSG, "max_chars": KPI_CHARS,
                "applies_to": "本插件自己的注入源（eco-* / 含目录关键词的块）"},
        "worst_messages": worst_eco_msgs, "worst_chars": worst_eco_chars,
        "over_kpi": bool(worst_eco_msgs > KPI_MSG or worst_eco_chars > KPI_CHARS),
        "total_messages": worst_total_msgs, "total_chars": worst_total_chars,
        "tools_schema": max((s["tools_schema"] for s in sess), default=0),
        "system_prompt": max((s["system_prompt"] for s in sess), default=0),
        "eco_chars": worst_eco_chars,
    }
    if record and sess:
        conn = root.connect()
        try:
            for s in sess:
                ledger.log(conn, "cost", {
                    "ts": paths.now(), "session": s["session"],
                    "tools_schema": s["tools_schema"],
                    "system_prompt": s["system_prompt"], "catalog": cat_chars,
                    "injected_msgs": s["injected_msgs"],
                    "injected_chars": s["injected_chars"],
                    # **分来源落账**：KPI 只对 eco_* 成立（见 measure_root 的 docstring）
                    "eco_msgs": eco_msgs(s), "eco_chars": s["eco_chars"]})
            conn.commit()
        finally:
            conn.close()
    return out
