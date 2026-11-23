"""skills —— 技能蒸馏闭环（蓝图 §4⑬ · M7-G1-1 机制层）。

闭环五段（对表蓝图 ⑬ 目标行「聚类重复工具序列→skill md（触发边界+步骤+校验）
→嵌入索引→相似任务召回；版本化+review inbox 人审」）：

  1. **挖掘**：会话日志 → 顺序工具流水（measure.extract_tool_trace，流式解析
     扩为挖掘源的蓝图机制行落点）；
  2. **聚类**：op 序列的连续窗口计数（occurrences≥MIN_SUPPORT 且跨会话），
     极大化贪心收长模式 + 边界修剪（support 严格更大才动刀、触发多数派不
     缩水）+ 出现位认领分区（嵌套出现位归最长模式）——重复工作流出候选，
     一次性噪声压不出支持度（真实日志实测的工序边界噪声在此收口）；
  3. **skill md**：触发边界（多数派任务词）/步骤（规范 op 序列）/校验（历史
     成功率后验）三段，FS 真相源 ``.eco/skills/<id>.md``（frontmatter+正文，
     store 单源解析）；
  4. **索引与召回**：approved 技能的 title/trigger/example/steps **分字段**
     similarity.ratio 打分取最大（字段池化——整段拼接被真实触发面的长度差
     压死，冻结语料实测必改；打分原语仍 similarity 单源，后端档位随
     MEMORY_ECOLOGY_SIM_BACKEND 对账，core 档 ngram——真向量档挂 eco[vec]
     后继批，dedup 探针条款同款不冒充）；
  5. **review inbox**：draft 恒落 pending，人审 approve→procedural 投影走
     门① 投递管线（WritePipeline.deposit_durable，不直写 detail/L1）/
     reject→留档零删除；版本化：新草案与既有技能同家族（触发签名 Jaccard
     ≥VERSION_MATCH，或步骤扩形包含——_steps_family）时 version=旧版+1 且
     记 supersedes，人审裁决生效。

红线对账（不新增例外）：
  · **零物理删除**——reject/retired 只改状态留档（test_core 零删除调用扫描
    同源红线）；同 steps 重复蒸馏幂等：同 fp 刷新 support，不重文、不改状态
    （approved 的技能不因重蒸馏回炉）；
  · **不扩 ledger ACTIONS 枚举**——skill 资产生命周期账在 skill md
    frontmatter（review 字段），账本账形零新增（dream._job_distill 只出候选、
    同款纪律）；
  · **只读根阀**——写面入口（distill/review）readonly 先答，载荷同
    root.readonly_payload；
  · 纯 stdlib 顶层导入（test_core_imports_only_stdlib 同款约束）。
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from . import measure, paths, retrieve, similarity, store

SKILL_SCHEMA = "skill/1"          # skill md 格式版本（改布局必 bump）
MIN_SUPPORT = 3                   # 提案阈：occurrences ≥3（dream ⑬ 触阈同数量级）
MIN_SPAN_SESSIONS = 2             # 至少跨 2 个会话——单会话习惯不成技能
MIN_LEN = 2                       # 模式最短步数（2026-11-23 真实语料实测修正：
                                  # 跨会话复现的主形恰是 2 步流——检索
                                  # web_search→web_fetch 78 会话、任务收尾
                                  # job_output→job_kill 31 会话；旧值 3 的
                                  # 「1-2 步是动作不是工作流」是虚构语料期的
                                  # 假设，被真实日志推翻。1 步仍是动作，不入）
MAX_LEN = 8                       # 模式最长步数（超过的工作流该拆）
VERIFY_MIN_RATIO = 0.6            # 校验阀：历史成功率低于此不出草案（常败不成技能）
TRIGGER_MAJORITY = 0.6            # 触发词多数派阈：≥60% occurrence 的任务文本含此词
RECALL_MIN = 0.25                 # 召回阈：字段池化分低于此不算命中（宁缺勿滥）。
                                  # 2026-11-23 冻结语料实测重标定：真实任务词面
                                  # 下正查询字段分 0.26-0.52、负查询 ≤0.12
                                  # （旧值 0.35 是虚构语料期短串口径，真实
                                  # 触发面下正查询够不着）——两向留余量。
RECALL_TOP = 3                    # 召回返回条数缺省（cli --k 缺省同此单源）
VERSION_MATCH = 0.6               # 版本化阈：触发签名 Jaccard ≥ 此值算同技能家族
STATUSES = ("pending", "approved", "rejected", "retired")
PROJECTION_KIND = "howto"         # store.norm_type 映射单源：howto → procedural
PROJECTION_SESSION = "skill-distill"   # 投影候选的 session 痕迹位（provenance 面）

_SKILL_FN_PREFIX = "skill-"
# id 形状闸（2026-11-23 三轮评审防御纵深）：skill id 直接拼文件路径
# （_write_skill），伪造 'id: ../../x' / win32 绝对路径的合法 schema 文件
# 可把 review/refresh 的写面带出 .eco/skills/——fail-closed 全匹配封死。
# distill 生成端 _skill_id（fp=sha1 hex[:12]）恒满足，零合法路径破坏；
# 磁盘侧由 _load_all 按 damaged: id-malformed 拦，写面由 _write_skill 兜底。
_SKILL_ID_RE = re.compile(r"skill-[0-9a-f]{12}")


# ── 根与目录 ──────────────────────────────────────────────────────────

def _root_path(root) -> Path:
    """Root 对象 / 路径同收（WritePipeline 的口径一致）。"""
    return Path(getattr(root, "path", root))


def _readonly(root) -> bool:
    """只读自证（Root 对象读标记；路径形态补一次 open(create=False) 同源自证）。"""
    ro = getattr(root, "readonly", None)
    if ro is None:
        from . import root as rootmod
        opened = rootmod.Root(_root_path(root)).open(create=False)
        return bool(opened.readonly)
    return bool(ro)


def _readonly_payload(root) -> dict:
    """只读回执（Root 形态用原载荷；路径形态补建同一对象取同一载荷形状）。"""
    if hasattr(root, "readonly_payload"):
        return root.readonly_payload()
    from . import root as rootmod
    return rootmod.Root(_root_path(root)).open(create=False).readonly_payload()


def skill_dir(root) -> Path:
    """skill md 真相源目录：``<root>/.eco/skills/``。

    放 .eco（协调区）不放 memories 活树：pending 草案还没过人审、更没过门①，
    不是记忆；approved 后由投影（deposit 管线）把内容送进门①，记忆面只有
    门① 整合出的那份——技能资产与记忆条目各自单源，不双写。
    """
    return _root_path(root) / ".eco" / "skills"


def iter_session_files(sessions) -> list[Path]:
    """蒸馏输入：Path（目录=递归收 session*.jsonl*，文件=单文件）/ None=
    measure 缺省源（DSH_HOME/sessions 最近 200 份）。"""
    if sessions is None:
        return measure.iter_session_files()
    if isinstance(sessions, (str, Path)):
        sessions = [Path(sessions)]
    out: list[Path] = []
    for s in sessions:
        p = Path(s)
        if p.is_dir():
            out.extend(sorted(p.rglob("session*.jsonl*")))
        elif p.is_file():
            out.append(p)
    return out


# ── 聚类（重复工具序列 → 候选工作流）──────────────────────────────────

def cluster(traces: list[dict], *, min_support: int = MIN_SUPPORT) -> list[dict]:
    """会话工具流水 → 候选工作流簇（确定性：同输入恒同输出）。

    算法（stdlib 可复算，无随机性）：
      0. **重试折叠**——连续同名 op 合并为一步（现实里失败步的原地重试就是
         「同名 op 连续出现」；不折叠，中间步失败的工作流规范序列在窗口里
         就断了，聚类会把「带重试的成功工作流」整段漏掉——冻结语料实测）；
         折叠步的跨度含全部重试事件，失败检测（校验账）不受影响；
      1. 候选 = 每会话折叠后 op 序列的全部连续窗口（len ∈ [MIN_LEN, MAX_LEN]）；
      2. 频繁过滤 = occurrences ≥ min_support 且跨会话 ≥ MIN_SPAN_SESSIONS；
      3. 极大化贪心 = 按 (−长度, −次数, −会话数, 模式串) 序逐个验收，出现位
         与已收模式重叠即弃——长模式吞掉落在它出现位内的短模式，同一工作流
         不出双提案（含其子串）；
      4. **边界修剪**（2026-11-23 真实语料实测新增）：极大窗口的首尾常粘着
         环境步（真实日志里检索流前后的 pwsh 探查等）——把工作流边界撑变形。
         对每个已收模式反复尝试去首/去尾：修剪后的模式必须仍过频繁过滤
         （support ≥ min_support 且跨会话）、触发多数派不缩水（修剪后触发词
         集合 ⊇ 原集合——修剪不许偷走技能的任务边界）、且 support **严格
         更大**（更短形更多出现=长形只是出现位的边界涨落，修剪才收敛到
         规范工序；等 support 不动刀——「skill→检索」这类引导步去掉后
         support 持平，说明它承重，保留）。并列取尾优先（确定性）。

    每簇带触发边界原料（occurrence 起点前的用户任务文本）与校验账（显式失败
    占比、跨度 I/O 成本），draft 阶段消费。
    """
    occ: dict[tuple, list] = {}
    for tr in traces:
        events = tr.get("events") or []
        sess = tr.get("session") or tr.get("path") or "?"
        # 重试折叠：连续同名 op → 一个候选步（跨度并住全部重试事件）
        runs: list[list] = []          # [name, start, end, events slice]
        for i, e in enumerate(events):
            name = str(e.get("name") or "")
            if runs and runs[-1][0] == name:
                runs[-1][2] = i + 1
                runs[-1][3].append(e)
            else:
                runs.append([name, i, i + 1, [e]])
        ops = [r[0] for r in runs]
        for L in range(MIN_LEN, min(MAX_LEN, len(ops)) + 1):
            for i in range(len(ops) - L + 1):
                pat = tuple(ops[i:i + L])
                span_events: list = []
                for r in runs[i:i + L]:
                    span_events.extend(r[3])
                occ.setdefault(pat, []).append(
                    {"session": sess, "start": i, "end": i + L,
                     "events": span_events,
                     "task": str(runs[i][3][0].get("task") or "")})
    # 频繁过滤（跨会话计数）
    freq = []
    for pat, spans in occ.items():
        sessions = {s["session"] for s in spans}
        if len(spans) >= min_support and len(sessions) >= MIN_SPAN_SESSIONS:
            freq.append((pat, spans, len(sessions)))
    # 极大化贪心（排序键全确定性；模式串是最后一道并列钉）
    freq.sort(key=lambda x: (-len(x[0]), -len(x[1]), -x[2], "\u241f".join(x[0])))
    covered: dict[str, set] = {}
    accepted: list[tuple] = []
    for pat, spans, _nsess in freq:   # 预过滤会话数不再用（support 记验收后 fresh 面）
        fresh = [s for s in spans
                 if not any(j in covered.get(s["session"], ())
                            for j in range(s["start"], s["end"]))]
        if len(fresh) < min_support:
            continue
        for s in fresh:
            covered.setdefault(s["session"], set()).update(
                range(s["start"], s["end"]))
        accepted.append(pat)
    # 边界修剪（阶段 4）：每模式独立收敛到规范工序形；修剪判据用**全出现面**
    # （occ 索引，保守上界）；修剪后与既有提案同形的（occ 索引按模式串单源，
    # 同形=同跨度集）在收尾去重合并。
    final: list[tuple] = []
    for pat in accepted:
        cur = pat
        while True:
            support_cur = len(occ[cur])
            trig_cur = set(_majority_terms([s["task"] for s in occ[cur]]))
            cands = []
            for side, trimmed in (("tail", cur[:-1]), ("front", cur[1:])):
                if len(trimmed) < MIN_LEN:
                    continue
                spans_t = occ.get(trimmed)
                if spans_t is None:
                    continue
                if len(spans_t) < min_support or \
                        len({s["session"] for s in spans_t}) < MIN_SPAN_SESSIONS:
                    continue
                if len(spans_t) <= support_cur:
                    continue                        # 只在更短形**更频繁**时动刀
                trig_t = set(_majority_terms([s["task"] for s in spans_t]))
                if not trig_t >= trig_cur:
                    continue                        # 修剪不许偷走任务边界
                cands.append((len(spans_t), side, trimmed))
            if not cands:
                break
            # support 大者优先；并列取尾（确定性）
            cands.sort(key=lambda x: (-x[0], 0 if x[1] == "tail" else 1))
            cur = cands[0][2]
        if cur not in final:
            final.append(cur)
    # 出现位认领分区（长模式优先）：嵌套模式的共同出现位归最长模式——
    # [skill,检索] 的出现位里嵌着的裸 [检索] 子窗不算检索簇的 occurrence
    # （否则裸检索簇的触发多数派被别簇任务域稀释——冻结语料实测）。校验账
    # （失败占比/I/O）按认领后的 occurrence 计。
    final.sort(key=lambda p: (-len(p), "\u241f".join(p)))
    claimed: dict[str, set] = {}
    out = []
    for pat in final:
        mine = [s for s in occ[pat]
                if not any(j in claimed.get(s["session"], ())
                           for j in range(s["start"], s["end"]))]
        if len(mine) < min_support:
            continue
        for s in mine:
            claimed.setdefault(s["session"], set()).update(
                range(s["start"], s["end"]))
        fails = sum(1 for s in mine
                    if any(e.get("ok") is False for e in s["events"]))
        chars = [sum((e.get("input_chars") or 0) + (e.get("result_chars") or 0)
                     for e in s["events"]) for s in mine]
        out.append({
            "steps": list(pat),
            "occurrences": [{"session": s["session"], "task": s["task"]}
                            for s in mine],
            "sessions": len({s["session"] for s in mine}),
            "verify_ratio": round(1.0 - fails / len(mine), 4),
            "mean_chars": round(sum(chars) / len(chars), 1) if chars else 0.0,
            "max_chars": max(chars) if chars else 0,
        })
    return out


_WORDY = re.compile(r"[\u4e00-\u9fff]|[a-z0-9]{2}")


def _majority_terms(tasks: list[str]) -> list[str]:
    """任务文本的**多数派检索词**（retrieve.terms 单源：中文整串+2-gram、拉丁
    整词）。≥60% 任务含此词才入选——把任务里的措辞漂移（改写、补充）挡在
    边界外，边界收得窄，召回才准。纯结构符不是任务词：只含标点/单个数字字母
    的 token（markdown 的 '###'、序号 '1.'）滤掉——真实日志的任务文本带
    markdown 脚手架，不滤则边界被结构符挤满、领域词（CJK 排序靠后）被上限
    截掉（冻结语料实测）。上限 24 词：再宽就不是边界了；同级词频并列按词面
    序（确定性），词频降序优先——多数派里高频词先保。"""
    per = [set(retrieve.terms(t)) for t in tasks]
    n = len(per)
    if not n:
        return []
    need = max(1, math.ceil(TRIGGER_MAJORITY * n))
    counted: dict[str, int] = {}
    for ts in per:
        for t in ts:
            if _WORDY.search(t):
                counted[t] = counted.get(t, 0) + 1
    hit = [(t, cnt) for t, cnt in counted.items() if cnt >= need]
    hit.sort(key=lambda x: (-x[1], x[0]))
    return [t for t, _c in hit][:24]


def _trigger_tokens(c: dict) -> list[str]:
    """触发边界 = 簇 occurrence 任务文本的多数派检索词（_majority_terms 单源）。"""
    return _majority_terms([o["task"] for o in c["occurrences"]])


# ── skill md（FS 真相源）─────────────────────────────────────────────

def _skill_fp(steps: list[str]) -> str:
    return paths.fingerprint("\u241f".join(steps))[:12]


def _fm_int(v, default: int) -> int:
    """fm 标量 → int（容错）：磁盘自由面值非数字（手编/伪造）按缺省处理——
    int() 直转抛 ValueError 会把版本比对/续版整班炸掉（2026-11-23 三轮评审
    防御纵深；可达性同 id 伪造面，需本地 FS 直写）。None/"" → default。"""
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _fm_float(v, default: float) -> float:
    """fm 标量 → float（容错，_fm_int 同族）：verify_ratio 等校验账数值位
    被手编为非数值（'abc'/list）时按缺省处理——render_body 与 review 投影
    的 float() 直转曾把 distill/review approve 整班炸掉，且 list_skills
    damaged=[] 完全不可见（2026-11-23 第2次评审必改①；可达性同 _fm_int）。"""
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _skill_id(steps: list[str]) -> str:
    return _SKILL_FN_PREFIX + _skill_fp(steps)


def _steps_family(old: list[str], new: list[str]) -> bool:
    """步骤家族（扩形向）：新工序 = 旧工序的**连续扩形**（多出若干步、旧序列
    逐位连在其中——真实语料实测的续版形：检索环 v2 在旧工序上加步）。收缩形
    不算续版（更短的工艺是独立技能，不该把既有技能"降版"）。同长同序是同一
    技能（同 id 走刷新面），不入此判。"""
    if not old or not new or len(new) <= len(old):
        return False
    return any(new[i:i + len(old)] == old
               for i in range(len(new) - len(old) + 1))


def _steps_of(fm: dict) -> list[str]:
    """fm 的 steps 位（逗号连存——frontmatter 是扁平标量面，store 解析单源只吃
    标量，嵌套结构落盘即字符串）拆回 op 序列；工具名允许带点/横杠，逗号是
    保留分隔符。"""
    return [s for s in str(fm.get("steps") or "").split(",") if s]


def render_body(fm: dict) -> str:
    """skill md 正文：触发边界/步骤/校验三段（蓝图 ⑬ 括号里的三件套）。"""
    lines = ["## 触发边界", "", str(fm.get("trigger") or "（无多数派任务词）")]
    if fm.get("example"):
        lines.append("- 示例：%s" % fm["example"])
    lines += ["", "## 步骤", ""]
    lines += ["%d. `%s`" % (i + 1, s) for i, s in enumerate(_steps_of(fm))]
    lines += ["", "## 校验", "",
              "- 历史成功率：%.2f（%s 次观测；低于 %.2f 不出草案）"
              % (_fm_float(fm.get("verify_ratio"), 0.0),
                 fm.get("verify_observed") or 0, VERIFY_MIN_RATIO),
              "- 重放后验：末步 tool_result 无 is_error，且跨度内无显式失败块",
              "- 成本参照：单次跨度 I/O ≈ %s 字符（含回执）"
              % (fm.get("cost_mean_chars") or "?")]
    if fm.get("supersedes"):
        lines += ["", "> 本版（v%s）supersedes %s——旧版留档不删，人审裁决生效。"
                  % (fm.get("version"), fm["supersedes"])]
    return "\n".join(lines) + "\n"


def _write_skill(root, fm: dict) -> Path:
    if not _SKILL_ID_RE.fullmatch(str(fm.get("id") or "")):
        # id 拼路径的 fail-closed 闸（三轮评审防御纵深，_SKILL_ID_RE 注）：
        # 非法 id 一律拒绝成 ValueError（cli 兜 invalid），绝不带出 skill_dir。
        raise ValueError("skill id 非法（须 skill-<12 位 hex>）：%r"
                         % (fm.get("id"),))
    d = skill_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    p = d / ("%s.md" % fm["id"])
    paths.write_atomic(p, store.dump_frontmatter(fm, render_body(fm)))
    return p


def _load_all(root) -> tuple[list[dict], list[dict]]:
    """全部 skill md（按 id 序）→ (entries, damaged)。

    坏文件跳过不猜不删，但**必须可见**（vfs errors 行同款纪律，H2「读不了
    必须可见」——2026-11-22 二轮评审必改）：damaged 每项 {file, why}（why =
    read-failed / schema-mismatch），由 list_skills/load_skill 消费——pending
    草案从 review inbox 无痕消失即人审面失明，「如实跳过」没有可见面就是
    静默吞。"""
    d = skill_dir(root)
    if not d.is_dir():
        return [], []
    out = []
    damaged: list[dict] = []
    for p in sorted(d.glob(_SKILL_FN_PREFIX + "*.md")):
        try:
            # strict=True：读不了（权限/占用/被删）向上抛进 damaged——缺省
            # read_text 会把 OSError 吞成空串，坏文件就只剩 schema 面一种
            # 形态，「读不了」与「不是 skill」混为一谈（H2 可见性口径）。
            fm, body = store.parse_frontmatter(paths.read_text(p, strict=True))
        except (OSError, ValueError):
            damaged.append({"file": p.name, "why": "read-failed"})
            continue
        if fm.get("schema") != SKILL_SCHEMA:
            damaged.append({"file": p.name, "why": "schema-mismatch"})
            continue
        if not _SKILL_ID_RE.fullmatch(str(fm.get("id") or "")):
            # id 形状闸（_SKILL_ID_RE 注）：伪造 id 的文件进不了任何消费面
            # （review/refresh 的写路径带不出 skill_dir），并随 damaged 账可见。
            damaged.append({"file": p.name, "why": "id-malformed"})
            continue
        out.append({"fm": fm, "body": body, "path": p})
    return out, damaged


# ── 蒸馏（挖掘→聚类→草案落盘）────────────────────────────────────────

def distill(root, sessions=None, *, min_support: int = MIN_SUPPORT) -> dict:
    """蒸馏一班：挖掘 → 聚类 → skill md 草案（status=pending 入 review inbox）。

    幂等与版本化：
      · 同 steps（同 id）已有文件 → 刷新 support/updated，不重文、不改状态
        （approved 的技能不因重蒸馏回炉）；
      · steps 变了但与既有技能同家族（触发签名 Jaccard ≥ VERSION_MATCH，或
        步骤互为连续子列——_steps_family）→ 新草案 version=旧版+1、记
        supersedes，人审裁决新旧。
    只读根 readonly 先答；sessions 见 iter_session_files。

    **写者锁**（2026-11-23 第2次评审必改②）：distill 的 skill md 写面是
    读-改-写整文件（刷新/续版都读全 `existing` 面再落盘），与 review 并发
    可把 approved 写回 pending、与另一 distill 并发可对同家族各出一份 v2
    ——并入 proclock「gate」与四门/dream/curriculum.generate 同一位写者排队
    （单写入方不变量 2）；被挡 {ok:false, locked:true, holder} 零写入退出。
    挖掘/聚类（纯读）在锁外先行——被挡班的算力不浪费，结果不入盘。
    """
    # 支持度下限钳制（2026-11-23 三轮评审必改）：负值/0 在 cluster 的
    # len(spans) >= min_support 过滤里恒真——大日志上每个跨 2 会话的 3-8 步
    # 窗口都落草案，海量 draft 写爆；CLI 同款钳制（cmd_skills）。
    min_support = max(1, int(min_support))
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    files = iter_session_files(sessions)
    all_traces = [measure.extract_tool_trace(p) for p in files]
    # 输入面可见性（2026-11-23 第2次评审必改①）：读面 fail-open（read_session_
    # lines 静默返回空）与零事件面此前静默收窄——「源里一半会话根本没进蒸馏」
    # 对调用方不可见。unreadable=读不了（缺模块/解压失败/IO）、dropped=读得了
    # 但零事件（与聚类无关的会话）。计数如实回执，不带病聚合。
    unreadable = [t["path"] for t in all_traces if t.get("unreadable")]
    traces = [t for t in all_traces if t["events"]]
    dropped = [t["path"] for t in all_traces
               if not t["events"] and not t.get("unreadable")]
    clusters = cluster(traces, min_support=min_support)
    if not clusters:
        # 零簇零写面：锁外直接回（零写入，不值得排队——dream.run 基线班同款），
        # 输入面可见性账照带。
        return {"ok": True, "sessions": len(traces), "clusters": 0,
                "written": [], "refreshed": [], "skipped": [],
                "unreadable": unreadable, "dropped": dropped,
                "skill_dir": str(skill_dir(rp))}
    from . import proclock   # 惰性（写面才需要；纯 stdlib 顶层约束不破）
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "locked": True, "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress",
                "sessions": len(traces), "clusters": len(clusters),
                "written": [], "refreshed": [], "skipped": [],
                "unreadable": unreadable, "dropped": dropped,
                "skill_dir": str(skill_dir(rp))}
    try:
        return _distill_locked(rp, clusters, min_support,
                               unreadable, dropped, len(traces))
    finally:
        proclock.release(rp, "gate")


def _distill_locked(rp, clusters, min_support, unreadable, dropped,
                    n_sessions) -> dict:
    """蒸馏写面（skill md 落盘）：持「gate」锁内执行（连接账/锁账由 distill
    管——本函数不管锁生死）。"""
    existing, _damaged = _load_all(rp)   # 坏文件不进聚类对账面；同 id 重写即自愈
    now = paths.now()
    written, refreshed, skipped = [], [], []
    for c in clusters:
        trig = _trigger_tokens(c)
        if not trig:
            skipped.append({"steps": c["steps"], "reason": "no-trigger"})
            continue
        if c["verify_ratio"] < VERIFY_MIN_RATIO:
            skipped.append({"steps": c["steps"],
                            "reason": "verify-ratio:%.2f" % c["verify_ratio"]})
            continue
        sid = _skill_id(c["steps"])
        trig_str = "、".join(trig)
        mine = set(trig)
        prev = None
        for e in existing:
            tset = set(retrieve.terms(str(e["fm"].get("trigger") or "")))
            # 同家族两路（2026-11-23 真实语料实测收口）：触发签名 Jaccard 重叠
            # （旧规：措辞漂移挡得住、跨任务措辞挡不住——真实日志里同一工序
            # 的任务文本各异，Jaccard 难达阈）；或步骤家族（互为连续子列——
            # 真实 v2 变体就是「原工序加一步」）。任一路命中即续版。
            jaccard = (len(mine & tset) / len(mine | tset)
                       if tset and mine else 0.0)
            if jaccard >= VERSION_MATCH or \
                    _steps_family(_steps_of(e["fm"]), c["steps"]):
                if prev is None or _fm_int(e["fm"].get("version"), 1) > \
                        _fm_int(prev["fm"].get("version"), 1):
                    prev = e
        examples = sorted({o["task"] for o in c["occurrences"] if o["task"]})[:2]
        # 任务文本/tool 名是**外部内容**（会话日志自由文本，measure 'unknown'
        # 归类同样可进任务文本）：写 frontmatter 前一律过 store.one_line 单行
        # 收口——dump_frontmatter 逐行拼接、parse 后键覆盖前键，自由文本夹
        # '\nstatus: approved\nreview_reviewer: …' 即键注入，把 pending 草案
        # 伪造成人审已过（2026-11-22 评审实测复现；store.one_line docstring
        # 同款纪律：凡写进 frontmatter 的自由文本必须先过这里）。trigger 不在
        # 此列：retrieve.terms 词类 [a-z0-9_+.#-]/[\u4e00-\u9fff] 出不了空白
        # 与 ':'，结构上不可注入。
        target = next((e for e in existing if e["fm"].get("id") == sid), None)
        if target is not None:
            fm = dict(target["fm"])
            fm["support_occurrences"] = len(c["occurrences"])
            fm["support_sessions"] = c["sessions"]
            fm["updated"] = now
            fm.setdefault("example", store.one_line(examples[0]) if examples
                          else "")
            path = _write_skill(rp, fm)
            existing[existing.index(target)] = {"fm": fm, "body": "", "path": path}
            refreshed.append(sid)
            continue
        # 续版号：prev 在场且 version 非数字（伪造/手编）按 1 处理（_fm_int
        # 三轮评审防御纵深——int() 直转曾把整班蒸馏炸掉）；prev 缺位 = 首版 1。
        version = _fm_int((prev or {}).get("fm", {}).get("version"),
                          1 if prev is not None else 0) + 1
        fm = {
            # frontmatter 扁平标量面（store 解析单源只吃标量——嵌套结构落盘
            # 即字符串，round-trip 不回来；repo detail fm 同款惯例）
            "schema": SKILL_SCHEMA, "id": sid, "status": "pending",
            "version": version,
            "title": (store.one_line(examples[0], 32) or sid
                      if examples else sid),
            "trigger": trig_str,
            "example": store.one_line(examples[0]) if examples else "",
            "steps": ",".join(store.one_line(s) for s in c["steps"]),
            "step_count": len(c["steps"]),
            "support_occurrences": len(c["occurrences"]),
            "support_sessions": c["sessions"],
            "verify_ratio": c["verify_ratio"],
            "verify_observed": len(c["occurrences"]),
            "cost_mean_chars": c["mean_chars"], "cost_max_chars": c["max_chars"],
            "fp": _skill_fp(c["steps"]),
            "created": now, "updated": now,
            "source": "session-distill",
            **({"supersedes": prev["fm"]["id"]} if prev is not None else {}),
            "review_reviewer": "", "review_decision": "",
            "review_note": "", "review_at": "",
        }
        path = _write_skill(rp, fm)
        existing.append({"fm": fm, "body": "", "path": path})
        written.append({"id": sid, "version": version,
                        **({"supersedes": prev["fm"]["id"]}
                           if prev is not None else {})})
    return {"ok": True, "sessions": n_sessions, "clusters": len(clusters),
            "written": written, "refreshed": refreshed, "skipped": skipped,
            "unreadable": unreadable, "dropped": dropped,
            "skill_dir": str(skill_dir(rp))}


# ── 索引与召回（approved 面）─────────────────────────────────────────

def recall(root, query: str, k: int | None = None) -> list[dict]:
    """相似任务召回：approved 技能按字段池化分排序取前 k（RECALL_MIN 以下
    不召回——宁缺勿滥）。

    字段池化（2026-11-23 冻结语料实测必改）：对 title / trigger / example /
    steps **各字段**分别 similarity.ratio(query, 字段) 取最大——整段拼接的
    打分被文本长度差压死（真实触发面 24 词级、查询一句级，整段比 similarity
    恒 <0.16，正查询全灭）；分字段后长度同量级，任务词面的相似才显出来。
    打分原语仍是 similarity.ratio 单源（backend() 可切 difflib/ngram/
    embedding），池化是召回面的取分策略。

    档位如实：core 档 = ngram 字面相似；真向量索引挂 eco[vec] 后继批，本面
    不冒充向量档。pending/rejected 不在召回面——人审生效点就是这里。
    """
    k = RECALL_TOP if k is None else int(k)
    q = str(query or "").strip()
    hits = []
    entries, _damaged = _load_all(root)   # damaged 文件读不出 status，进不了召回面
    for e in entries:
        fm = e["fm"]
        if fm.get("status") != "approved":
            continue
        score = 0.0
        for field in ("title", "trigger", "example", "steps"):
            text = (str(fm.get(field) or "") if field != "steps"
                    else ",".join(_steps_of(fm)))
            if text:
                score = max(score, similarity.ratio(q, text) if q else 0.0)
        if score >= RECALL_MIN:
            hits.append({"id": fm["id"], "title": fm.get("title"),
                         "version": fm.get("version"), "score": round(score, 4),
                         "steps": _steps_of(fm)})
    hits.sort(key=lambda h: (-h["score"], h["id"]))
    return hits[:max(0, int(k))]


# ── review inbox（人审）──────────────────────────────────────────────

def list_skills(root, status: str | None = None) -> dict:
    """skill 资产清单（review inbox 视图；status=None=全部，按状态过滤）。

    damaged = 读不出/不合规的 skill md 账（_load_all 单源）——坏文件跳过但
    必须可见，否则 pending 草案从 inbox 无痕消失（2026-11-22 二轮评审必改）。"""
    if status is not None and status not in STATUSES:
        return {"ok": False, "error": "unknown-skill-status",
                "detail": "可用：%s" % ", ".join(STATUSES), "exit": 2}
    entries, damaged = _load_all(root)
    rows = [{"id": e["fm"].get("id"), "status": e["fm"].get("status"),
             "version": e["fm"].get("version"), "title": e["fm"].get("title"),
             "step_count": e["fm"].get("step_count"),
             "support_occurrences": e["fm"].get("support_occurrences"),
             "support_sessions": e["fm"].get("support_sessions"),
             "updated": e["fm"].get("updated"),
             **({"supersedes": e["fm"]["supersedes"]}
                if e["fm"].get("supersedes") else {})}
            for e in entries
            if status is None or e["fm"].get("status") == status]
    return {"ok": True, "count": len(rows), "skills": rows, "damaged": damaged}


def load_skill(root, skill_id: str) -> dict:
    entries, damaged = _load_all(root)
    hit = next((d for d in damaged
                if d["file"] == str(skill_id) + ".md"), None)
    if hit is not None:
        # 文件在场但读不出：真因回执，不冒充 skill-not-found（二轮评审必改——
        # not-found 掩盖「文件明明在」的事实，人审面无从对号）。
        return {"ok": False, "error": "skill-damaged", "id": skill_id,
                "file": hit["file"], "why": hit["why"], "exit": 2}
    for e in entries:
        if e["fm"].get("id") == skill_id:
            return {"ok": True, **e["fm"], "body": e["body"],
                    "file": str(e["path"])}
    return {"ok": False, "error": "skill-not-found", "id": skill_id, "exit": 2}


def review(root, skill_id: str, decision: str, reviewer: str = "",
           note: str = "") -> dict:
    """人审裁决（review inbox 唯一生效点）：approve = procedural 投影走门①
    投递管线（WritePipeline.deposit_durable——不直写 detail/L1，session 痕迹位
    =PROJECTION_SESSION）+ 置 approved；reject = 置 rejected 留档（零删除）。
    非 pending 一律拒绝（已裁决不可改判——修订走新版本草案）。

    只读根 readonly 先答（与 distill 同款自证阀——模块红线「写面入口 readonly
    先答」对称闭合，2026-11-22 评审必改：此前只靠 cli.py 单点先答，程序化持
    只读 Root 调本函数会照常改写 skill md 并投递）。
    **投影先行**（同批评审必改）：approve 先落账，投影 ok 后才写盘翻状态——
    投影失败时 md 未动仍 pending，重试 review 即修复面；旧序（先写盘后投影）
    的半失败形态不再可达：盘上 approved 而 memories/pending 零投影、重试得
    not-pending(exit 5) 无 repair 面、fail-open 档（ledger-unavailable）返回
    ok:True 而 cmd_skills 无 exit 键 → shell exit 0 对调用方不可见。投影失败
    现以 ok:False + exit 透传非零退出。reviewer/note 是 CLI 自由文本，写
    frontmatter 前过 store.one_line（键注入防线，distill 同款纪律）。

    **写者锁**（2026-11-23 第2次评审必改②，distill 同款并入）：裁决是
    读-改-写整文件 + 门① 投影落账——与并发 distill（刷新路径不查状态）竞争
    可把 approved 技能写回 pending（投影账行在场而盘上回 pending，状态两面
    矛盾）。并入 proclock「gate」与四门/dream/curriculum.generate/distill
    同一位写者排队；被挡 {ok:false, locked:true, holder, exit:5} 零写入退出。
    门① 投递（WritePipeline）在 gate 锁内是既有锁序（cli.cmd_gate/cmd_reconcile
    持同锁调 gates.integrate 走同一管线），零新死锁面。"""
    import sqlite3   # 落账失败面（下 try/except）的异常型（store.flush_md 同款惰性导入）
    rp = _root_path(root)
    if _readonly(root):
        return _readonly_payload(root)
    if decision not in ("approve", "reject"):
        return {"ok": False, "error": "unknown-decision",
                "detail": "approve|reject 二选一", "exit": 2}
    from . import proclock   # 惰性（写面才需要；纯 stdlib 顶层约束不破）
    lock = proclock.acquire(rp, "gate")
    if not lock.get("ok"):
        return {"ok": False, "error": "locked", "locked": True,
                "holder": lock.get("holder"),
                "reason": "another-gate-run-in-progress", "id": skill_id,
                "exit": 5}
    try:
        return _review_locked(rp, skill_id, decision, reviewer, note)
    finally:
        proclock.release(rp, "gate")


def _review_locked(rp, skill_id, decision, reviewer, note) -> dict:
    """裁决写面（状态改写+投影落账）：持「gate」锁内执行（锁账由 review 管）。"""
    entries, damaged = _load_all(rp)
    hit = next((d for d in damaged
                if d["file"] == str(skill_id) + ".md"), None)
    if hit is not None:
        # 文件在场但读不出：真因回执不冒充 not-found（load_skill 同款，二轮
        # 评审必改）——已裁决不可改判的防线对坏文件同样成立。
        return {"ok": False, "error": "skill-damaged", "id": skill_id,
                "file": hit["file"], "why": hit["why"], "exit": 2}
    target = next((e for e in entries if e["fm"].get("id") == skill_id), None)
    if target is None:
        return {"ok": False, "error": "skill-not-found", "id": skill_id,
                "exit": 2}
    fm = dict(target["fm"])
    if fm.get("status") != "pending":
        return {"ok": False, "error": "not-pending", "id": skill_id,
                "status": fm.get("status"),
                "detail": "已裁决技能不可改判；修订走新版本草案", "exit": 5}
    reviewer_line = store.one_line(reviewer) or "human"
    fm["status"] = "approved" if decision == "approve" else "rejected"
    fm["review_reviewer"] = reviewer_line
    fm["review_decision"] = decision
    fm["review_note"] = store.one_line(note)
    fm["review_at"] = paths.now()
    fm["updated"] = paths.now()
    out = {"ok": True, "id": skill_id, "status": fm["status"],
           "version": fm.get("version")}
    if decision != "approve":
        _write_skill(rp, fm)
        return out
    # procedural 投影（蓝图 ⑬ 机制行「skill 落 FS 真相源+procedural 投影」）：
    # 候选文本 = 自足的一行记忆（howto → procedural 由 store.norm_type 映射），
    # 门① 整合出的 detail 才是记忆面那份。变量位（title/trigger/steps/
    # reviewer）在写入侧均已过 one_line 或词法收口，无键注入面。
    proj_text = ("技能「%s」（v%s，%s 审核通过）：触发 %s。步骤：%s。"
                 "校验：末步无 is_error；历史成功率 %.2f/%s 次。"
                 % (fm.get("title"), fm.get("version"), reviewer_line,
                    fm.get("trigger"), "→".join(_steps_of(fm)),
                    _fm_float(fm.get("verify_ratio"), 0.0),
                    fm.get("verify_observed") or 0))
    pipe = store.WritePipeline(rp)
    try:
        try:
            proj = pipe.deposit_durable("global", PROJECTION_KIND, proj_text,
                                        session=PROJECTION_SESSION)
        except sqlite3.Error as exc:
            # 落账抛（盘满/持久锁的 commit 失败）走同一修复面回执：md 未动仍
            # pending、真因入 detail——不裸抛（否则 cli 兜成 internal，掩盖
            # projection-failed 契约）；连接由 store.WritePipeline.close 的
            # try/finally 保证释放，同进程立即重试不再撞滞留锁（2026-11-22
            # 二轮评审必改）。
            proj = {"ok": False, "error": "ledger-unavailable",
                    "detail": str(exc)[:200]}
    finally:
        try:
            pipe.close()
        except sqlite3.Error:
            pass   # 二次 flush 同因失败不掩盖投影失败回执（连接已关，重试面在）
    if not proj.get("ok"):
        # 投影失败 → 裁决整体不生效（含 fail-open 档 ledger-unavailable）：
        # md 未写仍 pending，修复后重试 review 即唯一修复面；不再返回
        # ok:True+projected.ok:False 的半失败（对调用方不可见，2026-11-22
        # 评审必改收口）。
        return {"ok": False, "error": "projection-failed", "id": skill_id,
                "projected": proj, "exit": 4,
                "detail": "门① 投递未落账，裁决未生效（技能保持 pending）"}
    paths.sync_writes()   # 屏障：投影账行已持久，其暂存 md 载荷随行落盘
                          # （paths 合批持久化纪律：写文件+落账两动作间必须屏障）
    _write_skill(rp, fm)
    paths.sync_writes()   # 屏障：approved 状态落盘后裁决才算数——崩溃窗若残留
                          # （账行在场而 md 回 pending），重试 review 即收敛
                          # （deposit 幂等键 INSERT OR IGNORE，同文重投不重账）
    out["projected"] = proj
    return out
