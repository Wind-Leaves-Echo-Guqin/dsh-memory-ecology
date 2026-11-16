"""store —— L0 数据面的唯一读写层（frontmatter / L1 / L2 detail / 候选）。

**为什么要有这一层**：旧项目里 `parse_frontmatter` / `load_detail` / `parse_candidates`
分散在 write_gate / eco_quota / collector / eco_note_query 四处各自实现，格式一改就要
改四处（"双树漂移"的老病）。v3.2.0 收编到本模块：**改格式只改这里**。

数据根布局（v3.2.0）：

    <root>/
      .eco/root.json              {root_id, schema_version, created_at}
      .eco/catalog/<scope>.json   物化视图（插件热路径只读它）
      .eco/costs.json             成本快照（GUI G6 只读它）
      memories/MEMORY.md          L1 主记忆（§ 分隔）
      memories/USER.md            L1 画像
      memories/detail/<id>.md     L2，一条一个文件
      memories/pending/<scope>/*  候选（圈由目录天然表达）
      memories/pending/archive/   已消费候选
      memories/quarantine/        隔离区（**永不物理删除**）
      memories/user_candidates/   门③画像候选
      packs/                      只读记忆包挂载点（v3.2.0 起）
      eco.db                      账本（gate_log / quota_log / distill_log /
                                  review_log / inject / hit / event / cost）

状态机（两轴，取自既有库词汇，**不许自造同义词**）：
    status（活性）：active → dormant → archived
    fate（存续）：retained → superseded / merged / archived
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import paths

# ── 词汇表（对齐既有库，防"挂载旧库时每条退化成同一类"）──────────────

TYPES = ("semantic", "episodic", "procedural", "lesson", "map")
TYPE_ALIASES = {
    "fact": "semantic", "note": "semantic", "summary": "semantic",
    "knowledge": "semantic", "preference": "semantic",
    "decision": "procedural", "howto": "procedural", "process": "procedural",
    "event": "episodic", "log": "episodic", "incident": "episodic",
    "error": "lesson", "pattern": "lesson", "pitfall": "lesson",
    "success": "lesson", "negative": "lesson",
}

STATUSES = ("active", "dormant", "archived")
FATES = ("retained", "superseded", "merged", "archived")

# detail 正文上限（默认）。**必须在文件前部**：`candidate_fp` 拿它当默认参数值，
# 定义在后面会在 import 期抛 NameError（实测踩到过）。
BODY_MAX = 800

# L1 配额（与既有 metrics 常量同口径；改这里即改全系统）
MEMORY_QUOTA = 3000
USER_QUOTA = 1500
QUOTA_RATIO = 0.85
MEMORY_TRIGGER = int(MEMORY_QUOTA * QUOTA_RATIO)   # 2550
USER_TRIGGER = int(USER_QUOTA * QUOTA_RATIO)       # 1275


def norm_type(raw: str) -> str:
    """类型归一：别名 → 既有词汇；未知一律落 semantic（不丢条目、不造新词）。"""
    k = str(raw or "").strip().lower()
    k = TYPE_ALIASES.get(k, k)
    return k if k in TYPES else "semantic"


def norm_scope(raw: str | None) -> str:
    """圈名归一：小写、安全字符、≤40；空/非法 → global。与插件侧 JS 同口径。"""
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(raw or "").strip().lower()).strip("-._")
    return s[:40] or "global"


# ── frontmatter ──────────────────────────────────────────────────────

def parse_frontmatter(text: str) -> tuple[dict, str]:
    """宽松版：无 frontmatter → ({}, 全文)。兼容 BOM / CRLF。"""
    if text.startswith("\ufeff"):
        text = text[1:]
    fm: dict = {}
    body = text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            block = text[3:end].strip()
            body = text[end + 4:].strip()
            for line in block.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    fm[k.strip()] = v.strip()
    return fm, body


def clean_value(value: str) -> str:
    """极简 YAML 标量清理：去尾注释、剥引号。"""
    s = (value or "").strip()
    idx = s.find(" #")
    if idx != -1:
        s = s[:idx].strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1]
    return s.strip()


def _first_nonblank(lines) -> str:
    """已 splitlines 的行表里第一条非空行（strip 后返回）；全空 → ""。"""
    for ln in lines:
        s = ln.strip()
        if s:
            return s
    return ""


def _fm_block_probe(lines: list[str]) -> bool:
    """has_frontmatter_block 的行表版：吃**已 splitlines** 的行表，判
    "首条非空行以 `---` 开头"。

    行表视为"已剥过一层 BOM 的文本"，这里**再剥一层**（剥的是首行行首的
    \ufeff）——旧 damage_reason 调 has_frontmatter_block 时后者内部会再剥
    一次 BOM，实际是双层剥离口径（三 BOM 判正常、双 BOM 判"起始行不是
    独立分隔符"）。这条怪癖是既有行为，差分模糊钉住了它，性能重写不顺手
    "修"。has_frontmatter_block 自己（单层剥）不走这里，避免它的独立语义
    被连带改动。
    """
    if lines and lines[0].startswith("\ufeff"):
        lines = [lines[0][1:]] + lines[1:]
    return _first_nonblank(lines).startswith("---")


def _scan_strict_frontmatter(lines: list[str]) -> tuple[dict | None, int]:
    """在**已 splitlines(keepends=True)** 的行表上做严格 frontmatter 扫描
    → (fields, 结束分隔符行下标)；fields 为 None = 无/坏 frontmatter
    （与 parse_frontmatter_strict 的 (None, 全文) 同口径）。

    单独抽出来是因为 damage_reason 也吃同一份行表（v3.4.2 热点
    damage_reason_repeated_splitlines）——它不该让对方把全文再 splitlines
    一遍。keepends 行的行尾 `\\r\\n` 用 strip() 一并去掉即可（原实现的
    `rstrip("\\r\\n").strip()` 与之逐字符等价：strip 本来就剥 \\r\\n）。
    """
    if not lines or lines[0].strip() != "---":
        return None, -1
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return None, -1
    fields: dict = {}
    for ln in lines[1:end_idx]:
        s = ln.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        key, _, val = s.partition(":")
        fields[key.strip()] = clean_value(val)
    return fields, end_idx


def parse_frontmatter_strict(text: str) -> tuple[dict | None, str]:
    """严格版：无/坏 frontmatter → (None, 全文)。

    存在的理由是**门④要区分"无 frontmatter"与"字段为空"**，宽松版表达不了。
    """
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines(keepends=True)
    fields, end_idx = _scan_strict_frontmatter(lines)
    if fields is None:
        return None, text
    return fields, "".join(lines[end_idx + 1:]).strip()


def dump_frontmatter(fm: dict, body: str) -> str:
    lines = ["---"] + ["%s: %s" % (k, v) for k, v in fm.items()] + ["---", ""]
    return "\n".join(lines) + str(body).strip() + "\n"


def one_line(value: str, cap: int = 80) -> str:
    """自由文本收口成单行安全标量：\\r\\n 与控制字符剥净、空白折叠、截断。

    dump_frontmatter 逐行拼接、parse 后后键覆盖前键（parse_frontmatter 口径），
    reason 带 \\n 即 frontmatter 键注入——'scope: global' 可把圈内条目越权放宽
    （2026-11-16 评审实测跨圈泄漏），凡写进 frontmatter/账行 note 的自由文本
    必须先过这里。全被剥净 → ""（调用方决定回退值）。"""
    kept = "".join(
        ch if ch == "\t" or (ord(ch) >= 32 and ord(ch) != 127) else " "
        for ch in str(value or ""))
    return " ".join(kept.split())[:cap]


# ── 损坏判定（H2：解析失败必须隔离，不能当成"全局"）─────────────────────
#
# 为什么需要它：宽松版 `parse_frontmatter` 对坏 frontmatter 返回 `({}, 全文)`，
# 于是 detail 的 scope 回落到 `"global"`——**最宽的取值**。一个字节的损坏
# （比如把结束分隔符 `---` 写成 `--x`）就能把一条圈内机密单向放宽成全局可见；
# 紧接着门④ 又拿"全文"当正文回写，落盘变成两个 frontmatter 块、`status`
# 同时出现两个互相矛盾的值（实测复现）。
#
# 判定口径刻意保守：**只认"明确写了 frontmatter 但坏了"**。完全没有 frontmatter
# 的老文件（`nofm.md`）不算损坏——那是既有合法形态，见
# `tests/test_compat.py::test_missing_frontmatter_is_not_fatal`。

def has_frontmatter_block(text: str) -> bool:
    """文件是否**看起来想写** frontmatter：首行非空行以 `---` 开头。"""
    if text.startswith("\ufeff"):
        text = text[1:]
    return _first_nonblank(text.splitlines()).startswith("---")


def damage_reason(text: str) -> str:
    """→ "" 表示正常；否则是损坏原因（供 health / quarantine 用）。"""
    # 整体快路径（v3.4.2 二轮）：全文连 "---" 子串都没有时，任何行 strip 后
    # 都不可能等于 "---"，首条非空行也不可能以 "---" 开头 → 必然返回 ""。
    # 一次 C 层子串扫描替掉 splitlines + 行循环（无 frontmatter 的老文件走这里）。
    if "---" not in text:
        return ""
    if text.startswith("\ufeff"):
        text = text[1:]
    # v3.4.2 热点 damage_reason_repeated_splitlines：原实现对同一文本最多做
    # 7 遍全文 splitlines（has_frontmatter_block 1 + 首行提取 1 +
    # parse_frontmatter_strict 1 + 多块检测 4 键各 1），乘在 load_detail /
    # scan_damaged 的每个文件上。二轮改为**单遍 fused 扫描**：一行至多 strip
    # 一次，同时产出首条非空行（起始行判定）、严格 frontmatter 的字段与
    # 闭合标记（缺结束分隔符）、独立 `---` 行数（多块检测）。判定顺序与
    # 消息口径与原实现逐条一致（见循环后的一串判定）。
    lines = text.splitlines()
    if not lines:
        return ""
    it = iter(lines)
    s0 = next(it).strip()
    first = s0                 # 首条非空行（strip 后）；空串 = 第 0 行是空白，行内再找
    opened = s0 == "---"       # 严格版要求**第 0 行**恰好是 `---`（不是首条非空行）
    closed = False             # opened 且已见到结束分隔符
    in_block = opened
    seps = 1 if opened else 0  # 独立成行的 `---` 个数（2 个 = 1 块，≥4 = ≥2 块）
    fields: dict = {}
    for ln in it:
        if in_block:
            # 块内行：找结束分隔符 / 解析字段（字段口径与 _scan_strict_frontmatter 一致）
            s = ln.strip()
            if s == "---":
                seps += 1
                in_block = False
                closed = True
            elif s and not s.startswith("#") and ":" in s:
                key, _, val = s.partition(":")
                fields[key.strip()] = clean_value(val)
        elif first:
            # 块外普通行（常见路径的正文行）：只可能贡献多块检测的 `---` 行数。
            # 先过 C 层子串预过滤再 strip——绝大多数正文行在这里零分配出局。
            if "---" in ln and ln.strip() == "---":
                seps += 1
        else:
            # 第 0 行是空白：首条非空行还没找到，逐行 strip 找它
            s = ln.strip()
            if s:
                first = s
                if s == "---":
                    seps += 1
    # has_frontmatter_block 的口径（首条非空行以 `---` 开头，含它内层那次
    # BOM 剥离）。首行带 BOM 的罕见情形（双/三 BOM 文件）才走 _fm_block_probe
    # 的二次剥层——旧实现对双 BOM 报"起始行不是独立分隔符"、三 BOM 放行，
    # 这条怪癖是既有行为，差分模糊钉住了它，不顺手"修"。
    if lines[0].startswith("\ufeff"):
        if not _fm_block_probe(lines):
            return ""
    elif not first.startswith("---"):
        return ""
    # 严格版要求"第一行**恰好是** `---`"，宽松版的 startswith("---") 会把
    # `----` / `---x` 也吞掉，导致"看起来没坏其实没解析"。（探测已通过，
    # 这里不再复查 startswith——双 BOM 文件的 first 是 `\ufeff---`，旧实现
    # 对它报"起始行不是独立分隔符"而不是当正常文件放行。）
    if first != "---":
        return "frontmatter 起始行不是独立分隔符：%r" % first[:40]
    # opened/closed 合起来等价于旧 parse_frontmatter_strict 返回非 None：
    # 第 0 行是 `---` 且存在结束分隔符（首条非空行是 `---` 但第 0 行不是的
    # 情形也在这里按"缺结束分隔符"落网——旧实现同样如此，语料钉住）。
    if not closed:
        return "frontmatter 缺结束分隔符"
    # v3.4.0（审计 01-P2-9 / REVIEW S4 残留）：H2 修的是块级损坏，值级
    # 损坏（scope 键存在但值为空）仍单向放宽成 global——圈内机密因全角
    # 冒号解析不出 scope 或手工清空值后变成全局可见（实测 R5a）。归属
    # 不可信 = 损坏，fail-closed 隔离（health 可见，不猜圈）。键不存在
    # 仍是合法默认（旧库无 scope 字段 → global）。
    if "scope" in fields and not str(fields.get("scope") or "").strip():
        return "scope 键存在但值为空（圈归属不可信）"
    if not fields:
        # 有块但一个字段都没解析出来（例如全角冒号/缩进错位）→ 不可信。
        # （旧写法外套 `not any(k == "type" for k in fields)`：fields 非空时
        # 内层永假、纯 genexpr 开销——二轮去除，语义逐条等价。）
        return "frontmatter 块内无可解析字段"
    # 多块检测（v3.4.2 热点）：原实现 4 个键各全文 splitlines 一遍、命中多值时
    # _count_fm_blocks 还要对每个键再扫一遍。走到这里的是"frontmatter 完好"
    # 的文件，≥2 块是罕见情形——所以 4 键多值计数**推迟到这里**扫第二遍，
    # 常见路径只付上面的 `---` 预过滤。块数口径不变：正文里任何独立成行的
    # `---` 都算，2 个分隔符 = 1 块（≥4 行 = ≥2 块）；键序 scope/status/type/id，
    # 首个"多值且多块"的键胜出，结果与旧实现逐条一致。
    if seps >= 4:
        counts = dict.fromkeys(("scope", "status", "type", "id"), 0)
        for ln in lines:
            s = ln.strip()
            if s and s != "---" and not s.startswith("#") and ":" in s:
                k = s.split(":", 1)[0].strip()
                if k in counts:
                    counts[k] += 1
        for dup in counts:
            if counts[dup] > 1:
                return "存在多个 frontmatter 块（%s 出现多值）" % dup
    return ""


# ── L1（§ 分隔）───────────────────────────────────────────────────────

_SECTION_RE = re.compile(r"(?m)^[ \t]*§[ \t]*\r?$")


def parse_l1(raw: str) -> tuple[list[str], str]:
    """→ (条目列表, 换行风格)。分隔符 = 单独一行的 §（LF/CRLF 自动识别）。"""
    nl = "\r\n" if "\r\n" in raw else "\n"
    parts = _SECTION_RE.split(raw or "")
    return [p.strip() for p in parts if p.strip()], nl


def chars_of(entries) -> int:
    """条目的字符数：`\\n§\\n` 连接 + 末尾换行；内部 CRLF 归一为 LF 计 1。

    **跳过 None**：挤出过程中会用 `cur[idx] = None` 标记"已移出"，如果这里不跳过，
    一次排版操作就能让整门崩在 `NoneType.replace`（实测踩到过）。
    """
    real = [e for e in entries if e]
    if not real:
        return 0
    return len("\n§\n".join(e.replace("\r\n", "\n") for e in real) + "\n")


def serialize_l1(entries, nl: str = "\n") -> str:
    if not entries:
        return ""
    return (nl + "§" + nl).join(entries) + nl


# ── L2 detail ────────────────────────────────────────────────────────

def load_detail(detail_dir: Path, damaged: list[dict] | None = None) -> list[dict]:
    r"""读 detail 目录 → [{path, name, fm, body}]。空正文跳过（不是错误）。

    **损坏的文件不进返回值**（H2）：解析失败时宽松版会给出 `fm={}`，
    而下游把缺失的 `scope` 归一成 `"global"`——损坏于是把"隔离"单向放宽成
    "全局可见"。这里直接把它们排除在目录/检索/门的视野之外，
    只通过 `scan_damaged()` 暴露成可诊断的清单（"不可见但可查"）。

    `damaged` 传列表时**同一遍顺带收集损坏清单**（v3.4.2 热点
    health_double_read_detail）：health 原来走 root.items() + scan_damaged
    两次全量重读（GUI 健康面板轮询的就是这条），detail 越大税越重。
    判定顺序先损坏后正文：损坏不进 items 的口径不变，空正文且损坏的文件
    则按 scan_damaged 的口径如实进清单（原来 items 侧静默跳过）。
    读不了（OSError）的文件同口径进 damaged（why="读不了：…"），不中断整遍。

    **正文过 paths.strip_ctrl**（M1-G3 评审必改）：本函数是目录/检索/注入宇宙的
    内存源，catalog 行、检索摘要、披露载荷全都从这里取数——deposit 的
    norm_text 不杀 \x02/\x1b 这类不可见字符（不是空白），不在这里折掉，它们
    就一路漏进注入 wire 文本（charter 面已修的同一漏洞类）。换行与制表保留
    （正文合法多行）。fp 口径：门① 落库条目 frontmatter 自带 fp（存的是候选
    时刻指纹），不受清洗影响；无 fp 老条目的 fallback 指纹从清洗后正文算，
    只在正文真含控制字符且原样重投时错位一次——重投会落新 fp，之后照常判重。
    """
    items = []
    d = Path(detail_dir)
    if not d.is_dir():
        return items
    for f in sorted(d.glob("*.md")):
        try:
            text = paths.read_text(f, strict=True)
        except OSError as exc:
            # 读不了（权限/占用）：与 scan_damaged 同口径记「读不了」并继续
            # （H2「损坏必须可见」——静默跳过会把可诊断的损坏退化成凭空消失）。
            if damaged is not None:
                damaged.append({"id": f.stem, "path": str(f),
                                "why": "读不了：%s" % str(exc)[:80]})
            continue
        why = damage_reason(text)
        if why:
            # 已损坏：不参与任何"可见性"计算。修法不是猜它的圈，而是如实报告。
            if damaged is not None:
                damaged.append({"id": f.stem, "path": str(f), "why": why})
            continue
        fm, body = parse_frontmatter(text)
        if not body:
            continue
        body = paths.strip_ctrl(body)
        items.append({
            "path": f, "name": f.stem, "fm": fm, "body": body,
            "type": norm_type(fm.get("type", "")),
            "status": (fm.get("status", "") or "active").strip().lower(),
            "scope": norm_scope(fm.get("scope")) if fm.get("scope") else "global",
        })
    return items


def scan_damaged(detail_dir: Path) -> list[dict]:
    """损坏的 detail 清单（**只诊断，不猜归属**）。

    一次传递要**同时**拿条目与损坏清单的调用方（health）走
    `load_detail(dir, damaged)`，别把这一遍再叠上去。
    """
    out = []
    d = Path(detail_dir)
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.md")):
        try:
            text = paths.read_text(f, strict=True)   # strict：让下面的 except 真正接得到
        except OSError as exc:
            out.append({"id": f.stem, "path": str(f), "why": "读不了：%s" % str(exc)[:80]})
            continue
        why = damage_reason(text)
        if why:
            out.append({"id": f.stem, "path": str(f), "why": why})
    return out


def detail_prefixes(items: list[dict], n: int = 30) -> dict:
    """detail → {slug: 规范化前 N 字符}；**只有 active 参与**同源判定
    （dormant/superseded 参与会把已降级的条目当成"L1 已有"，从而漏提升）。"""
    return {d["name"]: paths.norm_key(d["body"])[:n]
            for d in items
            if d.get("status") == "active" and d.get("body")}


def is_same_source(detail_body: str, entry_text: str, n: int = 30) -> bool:
    """同源判定：detail 正文规范化前 N 字符被 L1 条目**包含**（单向）。

    单向是刻意的：双向会把「L1 条目是 detail 前缀」误判同源（旧实现在
    2026-10-04 已收紧，这里保持同口径）。
    """
    nd = paths.norm_key(detail_body)[:n]
    ne = paths.norm_key(entry_text)
    return bool(nd) and bool(ne) and nd in ne


# ── 时点真值的条目面（M2-G1-1 · rel 双时态图，蓝图 §4③）───────────────

def items_true_at(items: list[dict], conn, at: str) -> list[dict]:
    """detail 行宇宙中在时点 `at`（YYYY-MM-DD）事实仍成立的子集。

    判据单源 = rel.true_at（superseded_by 边的 valid_at/invalid_at 有效时间
    轴——"旧事实从 invalid_from 起不成立、RESTORE 回滚后恢复"）。rel 是账本
    的派生索引而非事实源：conn 打不开 / rel 表不在场 → **原样返回**（fail-open
    ——派生索引缺席不缩小可见宇宙，与 fts 读侧同一口味；绝不因为图数据缺失
    把条目判假）。条目身份 **id/name 双查**：supersede 落边的 src 是**文件名**
    （gates.py:367 gate_log target=old["name"]），而条目面可能只认 fm.id——
    单查 id 会在 fm.id≠文件名时漏掉边、被取代条目留在宇宙（2026-11-16 评审
    correctness #1）；任一身份命中未失效的 superseded_by 边即判不成立。
    惰性 import：rel 拖着 sqlite3，不进本模块的 import 链
    （cli_startup_import_chain 纪律，同 ledger）。
    """
    if conn is None or not items:
        return list(items)
    from . import rel
    return [it for it in items
            if all(rel.true_at(conn, i, at)
                   for i in {str(it.get("name") or ""),
                             str(it.get("fm", {}).get("id") or "")} if i)]


# ── 候选（pending）───────────────────────────────────────────────────

PENDING_SKIP_NAMES = ("README.md", ".watermark", "index.json")
PENDING_SKIP_SUFFIXES = (".done.md", ".rejected.md")

_CAND_RE = re.compile(r"^\s*-\s*\[([^\]]+)\]\s*(.+?)\s*$")
_CHECKBOX_RE = re.compile(r"^\s*-\s*\[\s*[xX]?\s*\]\s+")


def is_pending_active(name: str) -> bool:
    return name not in PENDING_SKIP_NAMES and not name.endswith(PENDING_SKIP_SUFFIXES)


def iter_candidates(pending_dir: Path, scope: str | None = None, text_cache: dict | None = None):
    """产出候选行 (file, lineno, type, text, scope, session)。

    **圈由目录天然表达**：`pending/<scope>/*.md`，顶层文件 = global。
    这样不需要改候选行格式，也不需要额外索引（A2A §5 理论二）。

    `session` 从**文件名**推断（`cand-20261027-<session>.md`）——这是 deposit 的
    命名契约。它是 `session_count` / 交叉印证的唯一来源；拿不到就返回空串
    （匿名投递不算"一次会话"，不能凭空增加 count）。

    `text_cache`（可选 dict）：本生成器每读一个候选文件就把 `(file → 正文)`
    记进去——调用方（门① 归档段）据此**复用同一遍读**，不再回磁盘重读
    （v3.4.2 热点 9 收口：在读文件只读一遍）。键是被打开的文件 Path，
    因此它同时是"本轮真正读过的文件"的准确清单。值 `None` 是**读失败哨兵**
    （strict 读、OSError 时留痕）——不是正文，归档段不得据此判消费。
    """
    p = Path(pending_dir)
    if not p.is_dir():
        return
    for f in sorted(p.rglob("*.md")):
        try:
            rel = f.relative_to(p)
        except ValueError:
            continue
        if "archive" in rel.parts or "quarantine" in rel.parts:
            continue
        if not is_pending_active(f.name):
            continue
        sc = norm_scope(rel.parts[0]) if len(rel.parts) > 1 else "global"
        if scope and sc not in (scope, "global"):
            continue
        sess = session_of_file(f)
        # **读失败不吞**（H2：损坏必须可见）：非 strict 的 read_text 会把
        # 「读不了」伪装成「空文件」，门① 归档段据此判「无未消费候选」→
        # mark_consumed 静默改名 .done.md，候选无声丢失且无损坏痕。改 strict
        # 读：OSError 时在 text_cache 里留 None 哨兵（与"空文件=空串"可区分）
        # 并跳过本文件——文件留在 pending 原地，本轮不产出候选；门① 看到哨兵
        # 落损坏账（gates.integrate 的读失败留痕段）。
        try:
            raw = paths.read_text(f, strict=True)
        except OSError:
            if text_cache is not None:
                text_cache[f] = None
            continue
        if text_cache is not None:
            text_cache[f] = raw
        for i, raw in enumerate(raw.splitlines(), 1):
            line = _CHECKBOX_RE.sub("- ", raw)   # 剥上游泄漏的 checkbox 前缀
            m = _CAND_RE.match(line)
            if not m:
                continue
            ctype = m.group(1).strip()
            text = m.group(2).strip()
            if not text:
                continue
            yield f, i, norm_type(ctype), text, sc, sess


_SESS_RE = re.compile(r"^cand-\d{8}-(.+?)\.md(?:\.\d{4,})?\.done\.md$")


def session_of_file(f: Path) -> str:
    """`cand-YYYYMMDD-<session>.md` → session（不含扩展名与 `.done` 后缀）。"""
    name = Path(f).name
    stem = name
    for suf in (".done.md", ".rejected.md"):
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
            break
    if stem.endswith(".md"):
        stem = stem[:-3]
    parts = stem.split("-")
    # cand-YYYYMMDD-<session...>；session 里可能有 '-'（demo 模式）
    if len(parts) >= 3 and parts[0] == "cand" and parts[1].isdigit() and len(parts[1]) == 8:
        return "-".join(parts[2:])
    return ""


def candidate_lines_of_text(text: str) -> list[str]:
    """候选正文行列表（剥 checkbox 前缀后的 group(2)）——`candidate_lines` 的
    纯文本版：文件已读进内存时（门① 归档段复用 iter_candidates 那一遍读）用这个，
    不再回磁盘。"""
    out = []
    for raw in text.splitlines():
        m = _CAND_RE.match(_CHECKBOX_RE.sub("- ", raw))
        if m:
            out.append(m.group(2))
    return out


def candidate_lines(f: Path) -> list[str]:
    """候选文件里的候选正文列表（剥 checkbox 前缀后的 group(2)）。

    **判重与"是否消费"必须共用这一个口径**：`iter_candidates`（整合时判重）
    与 `unconsumed_in_file`（判文件消费完没有）各自拼正则，一旦有偏差就会出现
    "整合了但文件永远判未消费"（pending 无限堆积）或反过来"候选静默丢失"。
    """
    try:
        return candidate_lines_of_text(paths.read_text(f))
    except OSError:
        return []


def candidate_fp(scope: str, text: str, body_max: int = BODY_MAX) -> tuple[str, str]:
    """候选指纹的**唯一实现**。→ (指纹, 归一后的正文)

    为什么必须单源：指纹在三处被用到（整合时判重、`unconsumed_in_file` 判"这个文件
    消费完没有"、老条目的 fallback 指纹），三处口径一旦不同就有两种恶果：
      · 文件永远判"未消费" → pending 无限堆积（实测：配置把 body_max 调小后复现）；
      · 反过来把未整合的候选当已消费 → 候选静默丢失。
    `scope` **必须参与**：同一句话在两个项目里是两条独立记忆（旧实现跨圈合并过）。
    """
    body = paths.norm_text(text)[:body_max]
    return paths.fingerprint("cand", scope, body), body


def unconsumed_counts(raw: str, scope: str, known: set,
                      body_max: int = BODY_MAX) -> tuple[int, list[str]]:
    """候选正文（已在内存）→ (未消费行数, 全部候选指纹)。

    门① 归档判定的**单遍**实现：判「消费完没有」与收集 H3 待剔除指纹共用
    这一遍（v3.4.2 热点 9 收口：在读文件只读一遍）。`unconsumed_in_file`
    是它的落盘版（tests/tools 校验口径用）。
    """
    fps: list[str] = []
    n = 0
    for text in candidate_lines_of_text(raw):
        fp, _ = candidate_fp(scope, text, body_max)
        fps.append(fp)
        if fp not in known:
            n += 1
    return n, fps


def unconsumed_in_file(f: Path, known: set, body_max: int = BODY_MAX,
                       pending_root: Path | None = None) -> int:
    """该候选文件里尚未被整合的条目数（与 integrate 同口径，**含 scope**）。

    `known` 必须是**整合结束后的**指纹集合：其中要包含
    · detail/candidate 里已有的指纹（按 `it["fm"]["fp"]`，而不是重新算正文指纹）
    · 本轮 `merged` 分支命中的候选指纹
    否则相似合并掉的文件会被判成"未消费"，pending 永远不空（实测复现）。

    读失败**向上抛**（strict，与 load_detail/scan_damaged 同口径）：吞成 0 =
    "读不到 ≡ 全部可归档"，会把读失败的候选文件静默改名归档、候选无声丢失
    （损坏必须可见，H2）。

    门① 的**运行路径**已不走本函数：integrate 用 iter_candidates(text_cache=)
    的一遍读 + `unconsumed_counts` 在内存里判定（读失败留 None 哨兵、文件留在
    pending 并落损坏账——见 gates.integrate 的读失败留痕段）。本函数是同一
    口径的落盘版，现在只剩 tests / tools（口径校验、bench）在调用。
    """
    raw = paths.read_text(f, strict=True)
    n, _ = unconsumed_counts(raw, scope_of_file(f, pending_root), known, body_max)
    return n


def scope_of_file(f: Path, pending_root: Path | None = None) -> str:
    """候选文件 → 圈名。`pending/<scope>/x.md` → scope；直接放 `pending/` → global。

    **必须显式传 pending 根**（不要从路径反推）：圈名可以合法地叫 `pending`
    （`norm_scope` 允许），那种情况下任何"往上找 pending 目录名"的启发式都会算错，
    于是指纹对不上、文件永远不被消费（实测复现过）。
    """
    f = Path(f)
    if pending_root is None:
        return "global"
    try:
        rel = f.relative_to(Path(pending_root))
    except ValueError:
        return "global"
    return norm_scope(rel.parts[0]) if len(rel.parts) > 1 else "global"


def _collect_fps(f: Path, pend: Path, body_max: int = BODY_MAX) -> set[str]:
    """单候选文件的指纹集（消费归集与 replay presence 同一口径）：行形 →
    candidate_fp（scope 按相对 pending 首段归一，与 replay 逐字一致）。读不了
    → OSError 上抛（调用方各自 fail-closed：归集侧跳过该文件不消费）。"""
    sc = scope_of_file(f, pend)
    raw = paths.read_text(f, strict=True)
    return {candidate_fp(sc, line, body_max)[0]
            for line in candidate_lines_of_text(raw)}


def mark_consumed(pending_dir: Path, only: set[str] | None = None,
                  conn=None, fps: set[str] | None = None) -> int:
    """消费后改名 `.done.md`。`only=None` 消费全部。

    **`only` 必须是"相对 pending 的 posix 路径"集合**（不是文件名）。
    只按文件名匹配会串圈：`pending/a/cand-X.md` 与 `pending/proj-beta/cand-X.md`
    同名，只整合了前者却把后者也改名 → **后者永远不再参与整合**（实测：返回
    `new=1 consumed_files=2`，另一圈那条从未入库却已成 .done）。
    截断保护也要靠它（只消费本轮真正整合完的文件）。

    `conn`（可选，M1-G4-3 接线前收口 ③ 裁决方案②）：可写账本连接时，消费
    文件的指纹**先归集进 candidate_consumed 并提交、再改名**——「已改名必已
    归集」由此成立（rename 不进 sqlite 事务，同 commit 的可达形态是归集先
    行：反向窗口「已归集未改名」是良态，指纹仍在活文件里、replay 在场判据
    与门① 整合照常）；「改名了但没记 fp」第三态消除。读不了的文件不归集也
    不改名（留在活树重试，门① 指纹幂等吸收重整）。conn=None 时与旧行为
    逐字节一致（fail-open：不归集；replay 对未归集消费的覆盖缺角见
    replay_pending docstring 已知边界）。

    `fps`（可选，随 conn 用）：调用方**已读过**这些文件的指纹集（gates 门①
    主循环单遍读口径的产出，v3.4.2 热点 9——本函数不再回读文件付第二遍）；
    必须与 `only` 同源同口径（candidate_fp）。缺省时按文件回读提取（直调
    场景，不在门① 热路径上）。"""
    n = 0
    p = Path(pending_dir)
    if not p.is_dir():
        return 0
    todo: list = []
    todo: list[Path] = []
    collected: set[str] = set()
    for f in sorted(p.rglob("*.md")):
        rel = f.relative_to(p)
        if "archive" in rel.parts or "quarantine" in rel.parts:
            continue
        if not is_pending_active(f.name):
            continue
        if only is not None and rel.as_posix() not in only:
            continue
        if conn is not None and fps is None:
            try:
                collected |= _collect_fps(f, p)
            except OSError:
                continue   # 读不了 = 不可归集 = 不可消费（宁留活树，不造第三态）
        todo.append(f)
    if conn is not None and todo:
        import sqlite3
        record = fps if fps is not None else collected
        try:
            conn.executemany(
                "INSERT OR IGNORE INTO candidate_consumed VALUES (?,?)",
                [(fp, paths.now()) for fp in sorted(record)])
            conn.commit()   # 归集先落定（改名前）——第三态消除的关键序
        except sqlite3.Error:
            return 0   # 归集失败 = 不消费（fail-closed）：带 conn 路径改名以归集
                       # 落定为前提，归集不了就整批留在活树下轮重试（门① 幂等
                       # 吸收重整）；不带 conn 的旧路径才允许纯改名。
                       # 失败后**不回滚**——事务原样交还调用方（评审必改，注释
                       # 言明）：生产调用方 gates 门① 在同一未提交事务里已攒
                       # candidate/gate_log 写（门① 收尾才统一 commit），此处
                       # 回滚会连坐清掉整轮门账；中途失败可能已插入的部分归集行
                       # 随调用方收尾一并提交——「已归集未改名」是良态（指纹仍在
                       # 活文件，replay 窄扫照样读活文件），不构成复活窗口
    for f in todo:
        target = f.with_name(f.name + ".done.md")
        if target.exists():
            target = f.with_name("%s.%s.done.md" % (f.name, paths.stamp_ms()))
        try:
            f.rename(target)
            n += 1
        except OSError:
            continue
    return n




# ── 写入管线缓冲化（蓝图 ㉑ · V1 r3）─────────────────────────────────
#
# 机制（蓝图 §4 ㉑「机制」原文）：pending 直入 SQLite 候选表（账本行含全文）
# + md 批 flush 异步 + V1 重放兜底。真相模型 = V1 r3「双写真相 + 双向重放
# 可逆」：候选的账本侧（eco.db，WAL 提交）与文件侧（pending md）互为冗余，
# 「账本行已提交而 md 未落盘」**不构成状态分叉**——replay_pending 以账本为
# 准补 md（零丢失断言钉在 tests/test_write_pipeline.py 的崩溃注入用例）。
#
# 为什么不是直接 INSERT `candidate` 表：门① 的 known 判重把 candidate 表
# 全部指纹当「已整合」（gates.py:79-80），未整合的候选若直入该表会被门①
# 永久判 dup（dup 分支下 by_fp 里没有它，连 occurrences 都不涨）→ 永不入
# detail。所以账本侧缓冲落在 **candidate_stage 暂存表**（列形与 candidate
# 对齐，全文照样入账）：它只承载「已 commit 未落 md」窗口，md 落盘即排空；
# 整合后的全文行仍由门① 落 candidate（现状不变）。V1 的「账本行含全文→
# md 可从账本重放」在候选写入路径上由本表兑现——账本先行不丢内容。
#
# 崩溃一致性窗口（两口径分列的根据，如实声明）：
#   · buffered：deposit 行即 INSERT、随批次 commit() 落 WAL——提交后的行
#     崩溃丢不了（md 缺失由 replay_pending 补）；提交前的缓冲行崩溃即失，
#     这是缓冲口径的代价，窗口由 flush_limit 行数封顶（超限自动 flush）。
#   · durable：deposit_durable 单行 commit + md 即时落盘（排空随批），无
#     「已提交未落 md」窗口，与 cli.cmd_deposit 的逐条 append 同价加账本。
# 「异步」口径：md 落盘相对投递调用异步（不随 deposit 发生），批 flush 由
# 调用方在批次终点触发（常驻进程/eco serve 后续接定时触发）；**不开后台写
# 线程**——单写者不变式（同连接不存在并发写线程，ledger._LOG_PLAN 注）不
# 为吞吐让路，sqlite3 连接跨线程写默认直接抛。
# bench 对应：write_pipeline_endtoend_{durable,buffered}@5k 两 target 函数
# 由 M1-G4-3 落地（tools/bench.py），调的就是这里的两口径；gate① 生产链路
# 的接线（reconcile 前先 replay_pending 对账）随门① 缓冲化项收口。

# 暂存表列形与 candidate 对齐（fp 主键同口径；id 整合前置空——机器 id 以
# 门① 落 candidate/detail 为准）。DDL 在本模块幂等自建：本项只许动 store.py，
# ledger._SCHEMA 的收编随 schema 收口项一并处理。
_CANDIDATE_STAGE_SCHEMA = """CREATE TABLE IF NOT EXISTS candidate_stage(
    fp TEXT PRIMARY KEY, id TEXT, kind TEXT, scope TEXT,
    text TEXT, session TEXT, first_seen TEXT)"""


def _ensure_candidate_stage(conn) -> None:
    """暂存表幂等自建（管线开连接时调；replay_pending 对缺失表按 sqlite_master
    判 no-op——旧库无从丢起的窗口，不给只读连接建表的副作用）。"""
    conn.execute(_CANDIDATE_STAGE_SCHEMA)


def pending_file_name(day: str, session: str) -> str:
    """候选投递文件名（deposit 命名契约的函数化）：`cand-YYYYMMDD-<session>.md`。

    session 清洗口径与 cli.cmd_deposit 一致（非 [A-Za-z0-9._-] → `_`、截 40、
    空 → anon）——session 是 `session_of_file` / 交叉印证的解析来源，命名两处
    一旦漂移，重放出来的文件就丢 session 维度（匿名投递不算一次会话）。
    """
    safe = "".join(ch if ch.isalnum() or ch in "._-" else "_"
                   for ch in (session or "anon"))[:40] or "anon"
    return "cand-%s-%s.md" % (day, safe)


CANDIDATE_FLUSH_LIMIT = 512   # 缓冲行数上限：超限自动 flush（崩溃窗口有界）


class WritePipeline:
    """写入管线（缓冲化）：候选先落账本（含全文），md 批 flush 异步补齐。

    用法（批次终点必须 flush 或 close）：

        pipe = WritePipeline(root)
        for ...:
            pipe.deposit(scope, kind, text, session)   # 行入库 + md 行入批缓冲
        pipe.flush()          # WAL commit（持久点）→ md 批写 → 排空暂存行
        pipe.close()

    `root` 收数据根 Path（rootmod.Root.path / bench Sandbox.root 同收）。
    连接**惰性打开**（首次 deposit 才开库，构造零副作用）；close 幂等，
    支持 with 语句。

    **锁窗契约**（serve 常驻接入 M1-G4-3 必读）：缓冲窗口 = 未提交事务，在
    WAL 下持**写锁**——批内（deposit 后未 flush/commit）第二进程的写面会阻塞
    到其 busy timeout（robustness 实探：第二连接 3.4s 撞 database is locked）。
    常驻接入必须二选一：**批末即 flush**（每请求/每批终点收尾，锁窗 ≤ 单批
    处理时长）或**写面独占文档化**（serve 持管线期间声明不接受并行写方）。
    只读面不受影响（WAL 读写不互斥）。flush/commit 即释放写锁——由
    tests/test_write_pipeline.py 锁窗测试钉死。
    """

    def __init__(self, root, flush_limit: int = CANDIDATE_FLUSH_LIMIT):
        self.root = Path(root)
        self.pending = self.root / "memories" / "pending"
        self.flush_limit = max(1, int(flush_limit))
        self._conn = None
        self._rows = 0          # 已 INSERT 未 commit 的暂存行数（缓冲水位）
        self._md: dict = {}     # 待批写 md：文件 → [(fp, 行), ...]
        self.deposited = 0      # 累计有效投递行（不含空文本拒绝）
        self.md_lines = 0       # 累计已随 flush 落盘的 md 行
        self._rootobj = None    # 惰性自证缓存（_certified_root，首笔 deposit 付一次）

    def _certified_root(self):
        """首笔投递前的只读自证（与 cli.cmd_deposit 的 root.readonly 阀同一对象、
        同一载荷形状）。

        open_rw 对「已标记只读」的根照样可写（eco.db 层面无阻拦）——阀不下沉到
        原语，接线层再漏挂 cli 同款阀时缺陷面就静默扩大（robustness 收口，
        等价断言钉进 tests/test_write_pipeline.py）。阀只拦**已标记**只读
        （root.json 在场而自证失败：损坏/schema 不匹配/探针不可写）——无
        root.json 的裸根是原语的合法沙盒形态（bench/单元口径故意不 init），
        不在此拒；cli 的完整四态阀（含 not-initialized）在接线层持有 Root
        对象处生效（cmd_deposit 原样）。Root.open(create=False) 在缺 root.json
        时早退（只读不写盘、无探针副作用）；已初始化根付一次 writability
        探针，结果按管线实例缓存。惰性 import：root.py 模块级 import store
        （reverse 依赖），store 不进 root 的 import 链（仓库惯例同 ledger）。"""
        if self._rootobj is None:
            from . import root as rootmod
            self._rootobj = rootmod.Root(self.root).open(create=False)
        return self._rootobj

    def _connection(self):
        if self._conn is None:
            from . import ledger   # 惰性（仓库惯例）：sqlite3 不进 store 的 import 链
            self._conn = ledger.open_rw(self.root / "eco.db")
            _ensure_candidate_stage(self._conn)
        return self._conn

    def deposit(self, scope: str, kind: str, text: str, session: str = "") -> dict:
        """缓冲投递：candidate_stage 行立即 INSERT（随批次 commit）+ md 行入批缓冲。

        正文与指纹的唯一口径 = candidate_fp（含 scope + BODY_MAX 截断）；md 行形
        与 cli.cmd_deposit 一致（`- [kind] text`）——投递/重放/门① 三方共用同一
        行形，谁都不许另立格式。跨批幂等：同内容重复投递时暂存行按 fp 主键
        OR IGNORE（md 侧行照记——重复印证的 occurrences 证据是门① 的账，不是
        管线的账，与现投递行为逐字一致）。

        安全阀与 cli.cmd_deposit 同款（评审必改，接线 M1-G4-3 前补齐）：
          ① 圈名塌缩 fail-closed——携带字母/数字的 scope 被归一剥空时拒绝投递，
            不静默落进可见面最宽的 global（cmd_deposit 同一输入 exit 5）；
          ② 只读圈拒绝——circle_readonly 的圈照投等于绕过圈级只读阀；
          ③ 部分塌缩警示——混合名（如「机密圈X」→「x」）照投但 warn 回执让
            投递方看见改名这一步（cli.py 同款文案，M1-G4-3 等价断言的第三项）；
          ④ root.readonly 阀（robustness 收口，本批下沉到原语）——**已标记只读**
            的根（root.json 在场而自证失败：损坏/schema 不匹配/探针不可写）
            open_rw 照样可写，这里在开库前按 cli 同一对象拒绝（readonly_payload
            同一载荷形状）；无 root.json 的裸根不在此列（原语沙盒形态，完整
            四态阀在接线层 cmd_deposit）。

        **账本先行**（错误路径不变式）：先 INSERT 成功、再入 _md 缓冲——库打不开/
        INSERT 失败时 _md 不残留该行，调用方即便吞掉返回值继续跑，flush_md 也不
        会把「账本侧零行」的 md 写上盘（重试即 md 重复行、occurrences 双计）。
        """
        r = self._certified_root()
        if r.readonly and r.meta_path.is_file():
            return r.readonly_payload()
        text = paths.norm_text(text)[:BODY_MAX]
        if not text:
            return {"ok": False, "error": "empty-text"}
        raw_scope = str(scope or "").strip()
        sc = norm_scope(raw_scope)
        if (raw_scope and raw_scope.lower() != "global" and sc in ("", "global")
                and any(ch.isalnum() for ch in raw_scope)):
            return {"ok": False, "error": "scope-collapsed-to-global", "exit": 5,
                    "detail": ("圈名 %r 归一后为空（携带字母/数字的圈名被整段剥掉，"
                               "内容会静默落进可见面最宽的 global）。"
                               "请用 [a-z0-9._-] 组成的圈名。") % raw_scope[:40]}
        if circle_readonly(self.root, sc):
            return {"ok": False, "readonly": True,
                    "reason": "circle-readonly:%s" % sc}
        warn = ""
        if raw_scope and sc and sc != "global" and sc != raw_scope:
            warn = "圈名 %r 被归一为 %r" % (raw_scope[:40], sc)
        k = norm_type(kind)
        fp, body = candidate_fp(sc, text)
        f = (self.pending if sc == "global" else self.pending / sc) / \
            pending_file_name(paths.today().replace("-", ""), session)
        import sqlite3
        try:
            self._connection().execute(
                "INSERT OR IGNORE INTO candidate_stage VALUES (?,?,?,?,?,?,?)",
                (fp, "", k, sc, body, session or "", paths.now()))
        except sqlite3.Error as exc:
            return {"ok": False, "error": "ledger-unavailable",
                    "detail": str(exc)[:200]}
        self._md.setdefault(f, []).append((fp, "- [%s] %s\n" % (k, text)))
        self.deposited += 1
        self._rows += 1
        if self._rows >= self.flush_limit:
            self.flush()
        return {"ok": True, "fp": fp, "scope": sc, "kind": k,
                "file": f.name, "chars": len(text),
                **({"warn": warn} if warn else {})}

    def deposit_durable(self, scope: str, kind: str, text: str,
                        session: str = "") -> dict:
        """durable 口径：单行 commit + md 即时落盘（flush 收尾），无缓冲窗口。"""
        r = self.deposit(scope, kind, text, session)
        if r.get("ok"):
            self.flush()
        return r

    def commit(self) -> int:
        """持久点：缓冲行 WAL 提交（md 不动——此刻崩溃由 replay_pending 收敛）。
        返回本次提交的行数；无连接/无未提交行时零成本。水位在 commit **成功后**
        才清零（robustness 收口）：先清后提时 commit 抛错（盘满/锁 busy）会把
        行数账清零，未提交行成孤儿——后续 commit 因水位 0 跳过，行滞留到 close
        隐式回滚（账本行丢了而调用方拿过 ok:True）。提交失败水位原样保留，
        下次 commit 以同一行数重试。"""
        n = self._rows
        if n and self._conn is not None:
            self._conn.commit()
        self._rows = 0
        return n

    def flush_md(self, drain: bool = False) -> int:
        """只写 md 批（不 commit）。`drain=True` 时顺带删除已落 md 文件的暂存行
        （DELETE 随调用方下一次 commit 落定）。写失败的文件整批留在缓冲等下次
        flush 重试（不静默丢；账本行已兜底，最坏由 replay_pending 补）。排空
        DELETE 失败与本类其余账面错误同形状吸收（robustness 收口：此前裸抛，
        是全类唯一往外扔 sqlite3.Error 的账面写点——deposit 回执 ok:False、md
        写留批重试，都不抛）：md 已落盘、暂存行原样保留，replay_pending 按
        fp 在场幂等排空，不重写行。"""
        import sqlite3
        n = 0
        for f in sorted(self._md):
            items = self._md[f]
            try:
                paths.append_line(f, "".join(l for _fp, l in items))
            except OSError:
                continue
            del self._md[f]
            n += len(items)
            if drain and self._conn is not None:
                try:
                    self._conn.executemany(
                        "DELETE FROM candidate_stage WHERE fp=?",
                        [(fp,) for fp, _l in items])
                except sqlite3.Error:
                    pass
        self.md_lines += n
        return n

    def flush(self) -> int:
        """批次终点：commit（账本先行）→ md 批写 → 排空已落 md 的暂存行并提交。

        顺序即 V1 r3 的「账本先行」：commit 与 md 写之间崩溃 → 重放收敛；
        「md 已写、暂存行未排空」的窗口由 replay_pending 按 fp 在场幂等排空
        （不重写行）。返回落盘 md 行数。"""
        self.commit()
        w = self.flush_md(drain=True)
        if self._conn is not None:
            self._conn.commit()   # 排空的 DELETE 与下批 INSERT 同批提交
        return w

    def close(self) -> None:
        """收尾 flush + 关连接（幂等；with 语句出口同款）。"""
        self.flush()
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "WritePipeline":
        return self

    def __exit__(self, *exc) -> bool:
        self.close()
        return False


def replay_pending(conn, root, body_max: int = BODY_MAX) -> dict:
    """V1 重放兜底（重启对账）：账本暂存行 → pending md 缺失的补写，零丢失收敛。

    判据：行的指纹（candidate_fp 按行内 scope+text **重算**，与写入同口径）
    在 pending 树（含 .done/.rejected/archive/quarantine——**已消费的候选
    不得复活**）任一 md 里出现 → 只排空暂存行不重写；否则按 deposit 命名
    契约补写 md 后排空。md 补写失败的行**留在暂存表**（下次对账重试，
    fsync 债同款：账本为准，绝不静默丢）。旧库没有暂存表 → no-op（无从
    丢起的窗口）。幂等：重放重入按 fp 在场判定，第二遍 replayed=0。

    出界（robustness 收口 ③，裁决 2026-11-15 方案②「消费侧 fp 归集表」）：
    presence 扫描原为全读 pending 树全部 md（.done/.rejected 原地改名后**永不
    剪枝**，无界累积；接线 M1-G4-3 起对账进 reconcile 前置，热度上升）。本批
    收口：**暂存表空 → 零扫描**（常态——行秒级排空——重启对账近零成本；
    归集表读取也挂在本门内，空暂存表连 `candidate_consumed` 都不读——评审
    必改：表无剪枝、200k 行探针实测 ~62ms/次，空表时 consumed_fps 根本用不上）；
    恢复路径改为**窄扫**：已消费指纹从 `candidate_consumed` 归集表直取
    （mark_consumed(conn=...) 归集先提交、改名后行——「已改名必已归集」），
    只读**活 pending** 文件；语义与「已消费的候选不得复活/静默排空不重写」
    逐字节一致（裁决否决了 mtime 截窗——那会翻转同 fp 重投语义）。窄扫自身的
    归集表读取是 O(消费史)（表无剪枝，见下段边界登记）——有暂存行才付。
    覆盖自愈与升级时序（三态，统一走**升级水位**——评审必改 S_eff=88 本体 +
    S_eff=83 宿主收口）。窄扫的可信前提 = `watermark` 表存在
    「replay.backfill-done」行（首跑覆盖账回填已完成）：**缺行一律强制全扫**
    （含把读到的已消费指纹回填归集表，OR IGNORE 幂等并入非空表），验完
    （已消费文件无一读失败 ∧ 回填成功或无可回填）才落水位——与回填行/排空
    DELETE 同事务提交，「表已回填而水位未落」与「水位已落而表未回填」两个
    半态都不存在。可检查（评分器/健康面据此断言「窄扫已获资格」）：
    `SELECT 1 FROM watermark WHERE name='replay.backfill-done'`。
    宿主为何是专表而非 ledger_events sys 账：后者的 CHECK 由 ACTIONS 构造烘进
    CREATE TABLE（SQLite 不改既有表约束、_migrate 只补列不重建），R4..2dd7ed5
    代码创建的库 CHECK 冻结在 12 动作世代——13d7566 曾把水位落 sys 账，老库
    端到端实测 INSERT 永久 IntegrityError 且被吞（全扫/回填照常、水位永不
    落地，「此后窄扫/可检查/每库至多一行」三声明对老库群为假）——改落无
    CHECK 的 watermark 专表（随 open_rw 在既有库补建），世代问题消除。
    水位写失败仅剩连接已坏等瞬态，失败形态如实枚举：下轮仍全扫，宁滥勿缺。
    三态各自的表现：
      ① 升级后首次 replay 先于任何带 conn 消费（表空 + 历史 .done/.rejected
        在场）→ 水位缺行强制全扫 + 回填（一次性成本，此后窄扫）；
      ② **带 conn 的消费先于首次 replay**（表已非空、升级前历史指纹从未回填）
        → 同一水位门照样拦住：缺行强制全扫，历史缺口指纹照常回填并入，
        同 fp 重投复活窗口关闭——不再依赖「接线时记得做」；
      ③ 无 conn 消费的缺口（水位已落、缺口指纹不在表）→ 水位管不到的窄扫
        盲区（见下段已知边界——水位只承诺「首跑验全」，不承诺此后文件面
        不再演化）。
    已知边界（如实写明）：`mark_consumed` 不带 conn 的消费不进归集表，且表
    非空时 replay 的窄扫探测不到这种缺口（改名保 mtime，无覆盖信号可查）——
    生产唯一调用方 gates 显式传 conn（缺口只在直接调用方的测试/工具场景，
    出现即「同 fp 重投被补写交付」的复活窗口；彻底关死需逐文件覆盖账，超出
    本裁决 schema，登记为已知边界）。.done 文件名的**列举**仍是 O(全部历史)
    （无内容读）——按龄归集/剪枝把文件搬出 pending 树是后续独立优化，不在
    本裁决范围。
    归集表剪枝边界（评审必改登记；DDL 侧同文见 ledger._SCHEMA 注）：表
    append-only、行数随消费史单调增长（上界 = 已消费候选的去重指纹总数）。
    **不许**按龄单删（挂进 _auto_prune 之类）：窄扫不读历史文件，指纹先离开
    表 = 该 fp 的暂存行重投被补写复活。合法剪枝只有一种——与「把 .done/
    .rejected 文件搬出 pending 树」同批、**先搬文件后删指纹**（表多留是宁滥
    勿缺，在场判据超覆盖无害；反过来先删即开窗），与上述文件面优化同期落地。

    `conn` 必须可写（root.connect()——要排空暂存行）；调用方进本函数时事务里
    不得持有需保留的未提交写——恢复路径的归集回填失败会 **rollback 整个事务**
    （保空表走全扫宁滥勿缺；生产接线 replay 前置在 reconcile 门① 写面前跑，
    契约自洽）。`root` 是数据根 Path。
    返回 {staged, replayed, drained, files, errors}。
    """
    out = {"staged": 0, "replayed": 0, "drained": 0, "files": 0, "errors": []}
    import sqlite3
    try:
        row = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                           "AND name='candidate_stage'").fetchone()
        rows = [] if row is None else conn.execute(
            "SELECT fp, kind, scope, text, session, first_seen "
            "FROM candidate_stage").fetchall()
    except sqlite3.Error:
        return out
    out["staged"] = len(rows)
    pend = Path(root) / "memories" / "pending"
    present: set[str] = set()
    consumed_fps: set[str] = set()
    if rows and pend.is_dir():   # 空暂存表零扫描（出界常态）——归集表**也一行不读**
        # 归集表取已消费指纹（ledger._SCHEMA 建表，任何 open_rw 都有；防御旧库
        # 异常形态——读不了当空表走全扫回填，宁滥勿缺）。读取必须挂在本门内
        # （评审必改，200k 行探针实测 ~62ms/次）：表无剪枝、行数随消费史只增
        # （剪枝边界登记见 ledger._SCHEMA 注），空暂存表的常态对账用不上
        # consumed_fps，付不起这 O(消费史) 的全表读。
        try:
            consumed_fps = {fp for (fp,) in
                            conn.execute("SELECT fp FROM candidate_consumed")}
        except sqlite3.Error:
            consumed_fps = set()
        # 升级水位（态②缓解本体，评审必改 S_eff=88 本体 + S_eff=83 宿主改专表）：
        # watermark 表一行「replay.backfill-done」= 首跑覆盖账回填已完成——
        # **缺行一律强制全扫**，窄扫在拿到水位前不许信（带 conn 消费先于首次
        # replay 的库上，升级前历史指纹从未回填，窄扫对它们盲）。读失败当缺行
        # （宁滥勿缺）。查询挂本门内：空暂存表连水位都不查（零扫描名实相符）。
        # 宿主是 ledger._SCHEMA 的 watermark 专表（无 CHECK）而非 ledger_events：
        # 后者的 CHECK 烘在 CREATE TABLE 里，R4..2dd7ed5 代码创建的库冻结在旧
        # 枚举世代，新 kind 的 INSERT 永久 IntegrityError（S_eff=83 老库端到端
        # 实锤：全扫/回填照常、水位永不落地且异常被吞）——专表随 open_rw 在
        # 既有库补建，无世代问题。
        try:
            marker = conn.execute(
                "SELECT 1 FROM watermark WHERE name='replay.backfill-done'"
            ).fetchone() is not None
        except sqlite3.Error:
            marker = False
        active: list[Path] = []
        consumed_files: list[Path] = []
        for f in sorted(pend.rglob("*.md")):
            try:
                rel = f.relative_to(pend)
            except ValueError:
                continue
            if "archive" in rel.parts or "quarantine" in rel.parts:
                # 归档/隔离区同消费桶：表空全扫时照旧算在场（与原判据逐字节
                # 一致）；窄扫由归集表覆盖——未来往这里写文件的机制必须同步记
                # candidate_consumed（已知边界见 docstring）。
                consumed_files.append(f)
                continue
            (consumed_files if not is_pending_active(f.name)
             else active).append(f)
        if not marker:
            # 首跑强制全扫（态②缓解本体）：不管表空不空，历史 .done/.rejected
            # 全读一遍验覆盖，读到的指纹照常回填（OR IGNORE 幂等并入非空表）。
            scan_files = consumed_files + active
            backfill = bool(consumed_files)
        elif not consumed_fps and consumed_files:
            scan_files = consumed_files + active   # 覆盖自愈（态①残余）：全扫 + 回填
            backfill = True
        else:
            scan_files = active   # 窄扫：水位在场 + 归集表接管，不读历史文件
            backfill = False
        present |= consumed_fps   # 归集表 = 已消费在场（窄扫模式下唯一来源；全扫模式重叠无害）
        consumed_set = set(consumed_files)
        consumed_read_fails = 0   # 已消费文件读失败计数——覆盖没验全，水位不落
        for f in scan_files:
            sc = norm_scope(f.relative_to(pend).parts[0]) \
                if len(f.relative_to(pend).parts) > 1 else "global"
            try:
                raw = paths.read_text(f, strict=True)
            except OSError:
                if f in consumed_set:
                    consumed_read_fails += 1   # 历史消费文件读不了 = 覆盖账没验全
                continue   # 读不了的文件本轮不判「在场」——行按缺失补写（宁滥勿缺）
            file_fps = set()
            for line in candidate_lines_of_text(raw):
                fp, _ = candidate_fp(sc, line, body_max)
                present.add(fp)
                file_fps.add(fp)
            if backfill and f in consumed_set:   # 归档/隔离区也在桶内（按桶记，不按名后缀）
                consumed_fps.update(file_fps)
        backfill_ok = not backfill
        if backfill and consumed_fps:
            try:
                conn.executemany(
                    "INSERT OR IGNORE INTO candidate_consumed VALUES (?,?)",
                    [(fp, paths.now()) for fp in sorted(consumed_fps)])
                backfill_ok = True
            except sqlite3.Error:
                # 回填**中途**失败（磁盘满/IO 错）会留部分行——INSERT OR IGNORE
                # 只防约束冲突、不防中途错（触发器引爆探针实测：先执行的行滞留
                # 未提交事务），部分行静默坐表 = 缺口指纹永远回填不齐（同 fp 重投
                # 复活窗口，恰是本收口要关死的）。显式回滚把表退回本事务前的
                # 形态（态①退回空表、态②退回已提交的旧账），下轮水位仍缺 →
                # 仍全扫宁滥勿缺；rollback 只及本事务（并发他方的已提交行免疫），
                # 调用方前置未提交写被连坐——调用契约见 docstring（进本函数不得
                # 持有需保留的未提交写）。本轮 decisions 不受影响：present 在
                # 回填前已并入 consumed_fps。
                try:
                    conn.rollback()
                except sqlite3.Error:
                    pass   # 连接已坏时回滚也救不回——下轮重开连接仍全扫，宁滥勿缺
        # 水位落账（态②缓解本体的可检查出口）：首跑全扫验完（已消费文件无一
        # 读失败 ∧ 回填成功或本就无可回填）才落，**与回填行/排空 DELETE 同事务
        # 提交**——「表已回填而水位未落」「水位已落而表未回填」两个半态都不
        # 存在。落不了（连接已坏等瞬态）→ 下轮水位仍缺仍全扫，宁滥勿缺；
        # watermark 表无 CHECK（宿主选择见上注），不存在 CHECK 世代的永久性
        # 拒写形态。
        if not marker and not consumed_read_fails and backfill_ok:
            try:
                conn.execute(
                    "INSERT INTO watermark(name, ts) VALUES (?, ?)",
                    ("replay.backfill-done", paths.now()))
            except sqlite3.Error:
                pass
    todo: dict = {}
    for fp, kind, scope, text, sess, first_seen in rows:
        text = str(text or "")
        if not text.strip():
            continue   # 空正文行写进 md 也解析不出候选——留着只会永远重放
        if fp in present:
            conn.execute("DELETE FROM candidate_stage WHERE fp=?", (fp,))
            out["drained"] += 1
            continue
        sc = norm_scope(scope)
        # day 与 session/scope 同批清洗（评审必改）：day 直接拼进文件名，被篡改/
        # 损坏的暂存行（first_seen='../../x'）可注入 '..' 路径段越出 pending/<sc>
        # ——非 8 位数字一律回退今天，不让账本字段裸奔进路径。
        day = str(first_seen or paths.today())[:10].replace("-", "")
        if not (len(day) == 8 and day.isdigit()):
            day = paths.today().replace("-", "")
        f = (pend if sc == "global" else pend / sc) / pending_file_name(day, sess or "")
        todo.setdefault(f, []).append((fp, "- [%s] %s\n" % (norm_type(kind), text)))
    for f, items in sorted(todo.items()):
        try:
            paths.append_line(f, "".join(l for _fp, l in items))
        except OSError as exc:
            out["errors"].append({"file": f.name, "why": str(exc)[:80]})
            continue   # 行留在暂存表，下次对账重试
        out["files"] += 1
        out["replayed"] += len(items)
        for fp, _l in items:
            conn.execute("DELETE FROM candidate_stage WHERE fp=?", (fp,))
            out["drained"] += 1
    conn.commit()
    return out


# ── 圈配置（circle.json）──────────────────────────────────────────────

CIRCLE_DEFAULT_BUDGET = 600
CIRCLE_DEFAULT_LIMIT = 20
CIRCLE_SCHEMA = 1


def circle_file(root: Path) -> Path:
    return Path(root) / "circles.json"


def load_circles(root: Path) -> dict:
    """读 `<root>/circles.json`；缺失/损坏 → 空配置（fail-open，不抛）。

    读侧归一（与 save_circles 同口径，但更宽——手改文件绕过了写侧校验）：
      - 非 dict 条目**丢弃**（`{"circles":[1,2,3]}` 这类坏形状回落空圈，
        而不是让下游 AttributeError 冒成 internal——安全测试探测 9）
      - `attachable` 只认真布尔语义；字符串/数字等模糊形态一律按**不可挂**
        处理（fail-closed：类型混淆不能变成挂载授权——安全测试探测 2）
    """
    p = circle_file(root)
    if not p.is_file():
        return {"schema_version": CIRCLE_SCHEMA, "global_budget_chars": CIRCLE_DEFAULT_BUDGET,
                "circles": []}
    try:
        data = json.loads(paths.read_text(p) or "{}")
    except (ValueError, TypeError):
        return {"schema_version": CIRCLE_SCHEMA, "global_budget_chars": CIRCLE_DEFAULT_BUDGET,
                "circles": [], "error": "corrupt"}
    if not isinstance(data, dict):
        return {"schema_version": CIRCLE_SCHEMA, "circles": []}
    data.setdefault("schema_version", CIRCLE_SCHEMA)
    data.setdefault("global_budget_chars", CIRCLE_DEFAULT_BUDGET)
    circles = data.get("circles")
    norm: list[dict] = []
    if isinstance(circles, list):
        for c in circles:
            if not isinstance(c, dict):
                continue
            if "attachable" in c:
                # **严格 fail-closed**（二轮审查 P2：旧写法 "true"/1/"nope" 等
                # 模糊形态归一成可挂，与"字符串/数字按不可挂"的自述相悖）——
                # 非 bool 一律按不可挂处理；要授权就写真正的布尔
                v = c["attachable"]
                c["attachable"] = v is True
            norm.append(c)
    if len(norm) > 200:
        # 手改文件绕过写侧校验时的兜底（安全测试探测 5）：超额截断并落 warn，
        # materialize 扇出不受限比报错更糟
        norm = norm[:200]
        data["warn"] = "circles 超过上限 200，读侧截断（手改文件请走 circles-write）"
    data["circles"] = norm
    return data


def save_circles(root: Path, data: dict) -> Path:
    """写 circles.json（唯一写入口；GUI 也必须经核心 CLI 走这里）。

    写前备份 + 原子写 + schema 归一，**并且先校验**：任何非法项整份拒绝，
    不写入"半对"的配置（否则下次启动路由全错）。
    """
    errs = validate_circles(data)
    if errs:
        raise ValueError("; ".join(errs))
    out = {
        "schema_version": CIRCLE_SCHEMA,
        "global_budget_chars": int(data.get("global_budget_chars", CIRCLE_DEFAULT_BUDGET)),
        "circles": [],
    }
    for c in data.get("circles", []):
        out["circles"].append({
            "id": norm_scope(c.get("id")),
            # 控制字符/换行清洗（漏洞扫描低#8）：display_name 会进 GUI 清单与
            # 插件 memory_circle_list 的单行输出——内嵌换行可伪造清单行
            "display_name": re.sub(r"[\x00-\x1f\x7f]+", " ",
                                   str(c.get("display_name") or c.get("id") or ""))[:80],
            "match": {"cwd_prefix": [str(x) for x in (c.get("match", {}) or {}).get("cwd_prefix", [])]},
            # sa 兼容 role 维（P0）：圈声明只对哪些宿主角色开放（Router/Worker/…）。
            # 空/缺 = 全角色开放——不带 roles 的旧配置语义一字不变（向后兼容硬要求）。
            # 读侧 _role_allows 对 roles 缺省时兜底读 match.roles（手改文件通道）——
            # 写侧必须同口径**归位**，否则手配的 match.roles 会在下一次 circles-write
            # 被剥成 roles:[]（全角色开放）无声扩权。顶层已声明时以顶层为准（读侧同序）。
            "roles": [str(x) for x in ((c.get("roles") if c.get("roles") is not None
                                        else (c.get("match") or {}).get("roles")) or [])],
            "budget_chars": int(c.get("budget_chars") or CIRCLE_DEFAULT_BUDGET),
            "catalog_limit": int(c.get("catalog_limit") or CIRCLE_DEFAULT_LIMIT),
            "readonly": bool(c.get("readonly", False)),
            # 多生态圈：挂载授权（设计文档 §4）。缺省 true——声明圈即授权挂载，
            # `attachable: false` 显式退出（机密项目"可写不可挂"）。归一成显式
            # 布尔：语义不依赖"键缺不缺"，GUI/插件读到的配置没有隐式态。
            # 非 bool 类型已被 validate_circles 拒绝，这里是最后一道归一。
            "attachable": bool(c.get("attachable", True)),
            # 3.3.0 的只读挂载源声明（本轮只存不用，A2A 决策 D1）
            "sources": [str(x) for x in (c.get("sources") or [])],
        })
    p = circle_file(root)
    if p.is_file():
        paths.backup_before_write(p, tag="改圈前")
    paths.write_atomic(p, json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    return p


def validate_circles(data: dict) -> list[str]:
    """校验圈配置。返回错误列表（空 = 合法）。"""
    errs: list[str] = []
    if not isinstance(data, dict):
        return ["circles.json 必须是对象"]
    try:
        budget = int(data.get("global_budget_chars", CIRCLE_DEFAULT_BUDGET))
        if budget < 60 or budget > 20000:
            errs.append("global_budget_chars 须在 60..20000")
    except (TypeError, ValueError):
        errs.append("global_budget_chars 必须是整数")
    circles = data.get("circles", [])
    if not isinstance(circles, list):
        return errs + ["circles 必须是数组"]
    if len(circles) > 200:
        # 上限依据：每个声明圈都会物化一个目录文件并参与路由表——
        # 安全测试探测 5 实测 5000 圈 = materialize 扇出 5000 文件
        errs.append("circles 数量超过上限 200（实际 %d）" % len(circles))
    seen = set()
    for i, c in enumerate(circles):
        if not isinstance(c, dict):
            errs.append("circles[%d] 不是对象" % i)
            continue
        cid = norm_scope(c.get("id"))
        if cid == "global":
            errs.append("circles[%d] id 不能是 global（全局圈是隐含的）" % i)
        if cid in seen:
            errs.append("circles[%d] id 重复：%s" % (i, cid))
        seen.add(cid)
        if "attachable" in c and not isinstance(c["attachable"], bool):
            # 类型混淆 = 授权语义漂移（"false" 字符串在旧读侧会被当真值）——
            # 写入时就拦下，别等读侧 fail-closed 兜底
            errs.append("circles[%d].attachable 必须是布尔（得到 %r）"
                        % (i, c["attachable"]))
        prefixes = (c.get("match") or {}).get("cwd_prefix")
        if prefixes is not None:
            if not isinstance(prefixes, list):
                errs.append("circles[%d].match.cwd_prefix 必须是数组" % i)
            else:
                for pre in prefixes:
                    if not isinstance(pre, str) or not pre.strip():
                        errs.append("circles[%d] cwd_prefix 含空项" % i)
        roles = c.get("roles")
        if roles is None:
            # 与 save_circles 归位 / _role_allows 读侧兜底同口径：match.roles 也
            # 是合法的声明位，同样要拦畸形形态（否则写侧归位时 dict 会被迭代成
            # 键列表，静默变成另一种角色集）
            roles = (c.get("match") or {}).get("roles")
        if roles is not None:
            # sa 兼容 role 维（P0）：要声明就声明对——字符串/数字等模糊形态
            # 会在路由匹配时变成说不清的语义，写侧就拦下
            if not isinstance(roles, list) or any(
                    not isinstance(x, str) or not x.strip() for x in roles):
                errs.append("circles[%d].roles 必须是非空字符串数组（缺省=全角色开放）" % i)
        try:
            b = int(c.get("budget_chars") or CIRCLE_DEFAULT_BUDGET)
            if b < 60 or b > 20000:
                errs.append("circles[%d].budget_chars 须在 60..20000" % i)
        except (TypeError, ValueError):
            errs.append("circles[%d].budget_chars 必须是整数" % i)
    return errs


def _role_allows(c: dict, role: str | None) -> bool:
    """圈对该角色是否开放。role=None（不带 --role 的旧调用方）**不感知**
    roles 维——永远放行，匹配语义与 3.4.x 逐字节一致（向后兼容硬要求）。
    roles 空/缺 = 全角色开放；手改文件允许把 roles 写在 match 里（读侧兜底）。
    畸形 roles（对象等非数组形态）**fail-closed** 拒绝放行——与 load_circles
    的 fail-closed 方针一致：说不清的授权语义宁可收窄，不许静默扩权。
    威胁模型（拍板 2026-11-12）：--role 是**自声明**（无凭据），本机单用户
    前提下不防"谎报角色"——roles 维防的是配置畸形与意外扩权；能写
    circles.json 的调用方本就全权（同一信任边界，与 attachable 一致）。"""
    if role is None:
        return True
    roles = c.get("roles")
    if roles is None:
        roles = (c.get("match") or {}).get("roles")
    if roles is None:
        return True       # 完全缺省 = 全角色开放（不要与畸形形态混淆）
    if isinstance(roles, str):
        roles = [roles]   # 容错：单个字符串当单元素数组（写侧校验拦得住，读侧别崩）
    if not isinstance(roles, (list, tuple)):
        return False      # 畸形形态：fail-closed（写侧 validate_circles 已拦，这里兜底）
    if not roles:
        return True
    return str(role) in [str(x) for x in roles]


def route_circle(root: Path, cwd: str | None, role: str | None = None) -> str:
    """cwd → 圈名。**前缀最长匹配**（最近祖先圈）；都不中 → global。

    `role`（sa 兼容 P0）：给了 role 就只在**对该角色开放**的圈里匹配——
    对该角色全不开放时自然回落 global。role=None（不带 --role）不感知 roles 维。

    前缀比较前把分隔符统一成 `/`、去尾分隔符、Windows 下忽略大小写
    （`D:\\Work` 与 `d:\\work` 必须是同一个圈，否则同一项目会因为 shell 起法不同
     分裂成两个圈——这是实测踩过的）。
    """
    data = load_circles(root)
    target = _norm_cwd(cwd)
    best, best_len = "global", -1
    for c in data.get("circles", []):
        if not _role_allows(c, role):
            continue
        for pre in (c.get("match", {}) or {}).get("cwd_prefix", []) or []:
            p = _norm_cwd(pre)
            if not p:
                continue
            if target == p or target.startswith(p.rstrip("/") + "/"):
                if len(p) > best_len:
                    best, best_len = norm_scope(c.get("id")), len(p)
    return best


def _norm_cwd(value: str | None) -> str:
    s = str(value or "").strip().replace("\\", "/")
    s = re.sub(r"/+", "/", s)
    if len(s) > 1:
        s = s.rstrip("/")
    return s.lower() if _is_windows() else s


def _is_windows() -> bool:
    import os
    return os.name == "nt"


def circle_budget_from(data: dict, scope: str) -> tuple[int, int]:
    """circle_budget 的纯算版：吃**已读入**的 load_circles 结果，不重读文件。

    逐圈循环里调 `circle_budget(root, …)` 会把 circles.json 每圈重读一遍
    （cmd_circles 热点：8 圈 = 17 次 load_circles）；调用方手上已有 cfg 时
    一律走这里。
    """
    for c in data.get("circles", []):
        if norm_scope(c.get("id")) == scope:
            return (int(c.get("budget_chars") or data.get("global_budget_chars",
                                                         CIRCLE_DEFAULT_BUDGET)),
                    int(c.get("catalog_limit") or CIRCLE_DEFAULT_LIMIT))
    return int(data.get("global_budget_chars", CIRCLE_DEFAULT_BUDGET)), CIRCLE_DEFAULT_LIMIT


def circle_budget(root: Path, scope: str) -> tuple[int, int]:
    """→ (字符预算, 条数上限)。圈自己没配就吃 global_budget_chars + 默认条数。"""
    return circle_budget_from(load_circles(root), scope)


def circle_readonly_from(data: dict, scope: str) -> bool:
    """circle_readonly 的纯算版（同 circle_budget_from 的理由）。"""
    for c in data.get("circles", []):
        if norm_scope(c.get("id")) == scope:
            return bool(c.get("readonly", False))
    return False


def circle_readonly(root: Path, scope: str) -> bool:
    return circle_readonly_from(load_circles(root), scope)

