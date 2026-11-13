"""receipts —— 评测回执字段契约 + 「审计判不可得→北极星表回写触发器」。

蓝图 v3.5.0 两处挂点（docs/超越SOTA蓝图-v3.5.0-设计.md）：
  · ㊴「in-repo 可复现评测 harness」：receipts 全溯源——数据集 sha256、commit、
    硬件、mode、答题模型锚点、数据集版本；数据集两批审计**判不可得 → 北极星表
    回写触发器**（§4 ㊴，§5 M0 行，§6.10 第 10 条）。
  · ㉓「规模上限」：BEAM 官方 fixtures 等 M0 审计**判不可得 → 本行回写撤轴**
    （§4 ㉓ 目标行）。

契约的单一事实源是同目录 `schema.json`：必填字段、版本锚点、星号注记规则、
回写队列参数全部只在那里定义，本模块只加载与执行（字段清单两处维护必然漂移，
config.py `_ALIASES` 的死配置教训是同款）。模块自身 stdlib only，零 extras。
"""
from __future__ import annotations

import datetime
import json
import os
import re
import stat
import threading
from pathlib import Path

# ── schema 加载（契约单源；mtime 缓存同 config._TOML_CACHE 的口径）────────

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.json"
_SCHEMA_CACHE: dict[str, tuple[tuple[int, int], dict]] = {}


def load_schema() -> dict:
    """读同目录 schema.json（缺失/损坏 → RuntimeError，契约加载失败必须炸，不 fail-open）。

    与 config._eco_by_name 不同：配置损坏可以回默认值，**契约损坏不能**——
    静默放行等于没有契约。带 mtime 缓存：一条 eval 命令要校验 N 份 receipts，
    文件没变就不重读。
    """
    st = SCHEMA_PATH.stat()
    if not stat.S_ISREG(st.st_mode):
        raise RuntimeError(f"receipts 契约不是常规文件：{SCHEMA_PATH}")
    stamp = (st.st_mtime_ns, st.st_size)
    cached = _SCHEMA_CACHE.get(str(SCHEMA_PATH))
    if cached is not None and cached[0] == stamp:
        return cached[1]
    data = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    _SCHEMA_CACHE[str(SCHEMA_PATH)] = (stamp, data)
    return data


# ── receipts 字段契约校验（必填 / 版本锚点 / 星号注记）────────────────────

def validate_receipts(record: dict) -> list[str]:
    """按 schema.json 校验一份 receipts record，返回**全部**违约项（空列表=过）。

    收齐再报而不遇错即停：跑一次 eval 才知道所有要补的字段，别让人跑 N 轮。
    不抛异常返回错误串——调用方（eval.py）决定怎么呈现，测试也好断言。
    """
    schema = load_schema()
    spec = schema["receipts"]
    errors: list[str] = []

    for field in spec["required"]:
        value = record.get(field)
        if value is None or value == "" or value == {}:
            errors.append(f"缺必填字段 {field}（{spec['field_notes'].get(field, '')}）")

    # 格式断言（全溯源钉 2）：sha256 必须可复算、commit 必须可复跑——格式不
    # 对的锚点等于没有锚点。模式单源自 schema.json（同必填清单，两处维护必漂移）。
    for field, pattern in spec["formats"].items():
        value = record.get(field)
        if not value:
            continue                     # 缺/空已由 required 报过，不重复计
        if not (isinstance(value, str) and re.fullmatch(pattern, value)):
            errors.append(f"{field} 格式不符（须匹配 {pattern}）：{value!r}")

    # 版本锚点（钉 2）：有锚点的数据集，dataset_version 必须命中锚点表，
    # 自由填版本号=对表双方版本对不上（0.951 行被拒的正是这个）。
    anchors = schema.get("version_anchors", {})
    dataset = record.get("dataset")
    if dataset in anchors:
        allowed = anchors[dataset]
        if record.get("dataset_version") not in allowed:
            errors.append(
                f"dataset_version 未命中锚点：{dataset} 允许 {allowed}，"
                f"实际 {record.get('dataset_version')!r}"
            )

    # 契约版本必须与 schema.json 一致（升级契约后旧 receipts 声明自己是旧的）。
    if record.get("schema_version") is not None and \
            record.get("schema_version") != schema["schema_version"]:
        errors.append(
            f"schema_version {record.get('schema_version')!r} ≠ 契约版本 "
            f"{schema['schema_version']!r}（契约已升级，旧 receipts 需标注）"
        )

    # 星号注记（钉 2）：对表 holder 缺版本或缺分母口径 → 必须带非空 asterisk。
    holder = record.get("holder")
    if isinstance(holder, dict):
        if holder.get("dataset_version") is None or holder.get("denominator") is None:
            if not record.get("asterisk"):
                errors.append(
                    "对表 holder 缺 dataset_version/denominator（口径未公开）→ "
                    "必须带非空 asterisk 星号注记（对表带星号）"
                )

    if not isinstance(record.get("metrics"), dict) or not record.get("metrics"):
        errors.append("metrics 必须是非空 dict（每指标一行，口径注记随行）")

    return errors


# ── 审计判不可得 → 北极星表回写触发器（㉓「本行回写撤轴」/ ㊴ 判据）─────────

# 数据集审计登记表（§5 M0：一批承重 / 二批次要）。north_star_row 指向蓝图
# §3 北极星表或 §4 上限行的行名——判不可得时回写的就是这一行。未登记的
# 数据集判不可得时必须显式传 row，不许静默丢（丢了就是无痕撤轴）。
DATASETS: dict[str, dict] = {
    # 一批承重
    "longmemeval-s": {"batch": 1, "north_star_row": "LongMemEval-S 全集 零 LLM hit@5"},
    "halumem": {"batch": 1, "north_star_row": "挑战轴：HaluMem ≥82"},
    "task-continuation-source": {
        "batch": 1,
        "north_star_row": "任务基线（冻结 N≥50 确定性多步工具任务源，⑱）",
    },
    # 二批次要
    "longmemeval-v2": {
        "batch": 2,
        "north_star_row": "LongMemEval-V2（agent 向，451 题/115M tok）",
    },
    # north_star_row 与二批审计的回写对象同串（audit_batch2.md §0/§7：判不可得
    # 项的留痕行按此断言，fetch_batch2.py UNAVAILABLE 同值——四处一致口径
    # （queue/脚本/审计表/登记表），已闸：fetch_batch2 --check 断言
    # DATASETS↔UNAVAILABLE 同串，只改一处必红；writeback_unavailable 查重命中
    # 分支也比对该串，漂移报账不平）。
    "locomo-v2": {"batch": 2, "north_star_row": "北极星表·① 次要参照行（LoCoMo-v2）"},
    "personamem": {"batch": 2, "north_star_row": "次要参照：PersonaMem（receipts 对照表）"},
    "tau2": {"batch": 2, "north_star_row": "任务基线（OpenViking tau2 对照）"},
    "beam": {"batch": 2, "north_star_row": "㉓ 规模上限：BEAM 10M-token 会话（本行回写撤轴）"},
    "af-fixture": {"batch": 2, "north_star_row": "任务基线（.af fixture 源）"},
}

DEFAULT_QUEUE_PATH = Path(__file__).resolve().parent / "receipts" / "writeback_queue.jsonl"

# 查重→追加的进程内互斥：O_APPEND 只在 POSIX 保证「定位+写」原子，win32 不保证
# ——实测多线程并发追加会静默丢审计行，而丢行=无痕改账，临界区必须持锁。
_QUEUE_LOCK = threading.Lock()


def writeback_unavailable(dataset: str, reason: str, *, row: str | None = None,
                          queue_path: Path | str | None = None,
                          now: str | None = None) -> dict:
    """审计判某数据集不可得 → 追加一条回写队列记录并返回它。

    队列是 JSONL 追加文件（默认 evals/receipts/writeback_queue.jsonl）：触发器只
    负责**留痕**——北极星表本身由人按队列改（蓝图 §6.10：改蓝图永远人工+留痕，
    代码不自动改设计文档）。条目字段单源 schema.json 的 writeback 段（本函数
    逐字执行），审计扩展字段（如二批的 placeholder/evidence）许带不封顶；
    fetch_batch2.py --check 按同一 schema 断言留痕与审计口径一致（并把本模块
    DATASETS 的 north_star_row 纳入比对——同串漂移 --check 必红）。同
    dataset+action 已在队列则幂等返回既有条目：重跑审计不制造重复行，但既有
    留痕的 type/action/north_star_row/trigger_refs/reason 必须与本次触发同值，
    漂移即 ValueError 报账不平（幂等不许吞陈旧口径）；队列里缺 dataset/action
    身份键的行视同账不平，显式报错不靠漏判遮——「查重
    读→后→追」整段临界区持进程内 _QUEUE_LOCK（threading.Lock）：不能只靠
    O_APPEND，win32 上它非原子，实测并发追加会静默丢行。跨进程仍无锁（分片
    文件 + msvcrt.locking 待有真实跨进程场景再做），幂等/原子承诺是单进程口径。
    未登记数据集必须显式给 row，否则 ValueError。
    """
    schema = load_schema()["writeback"]
    info = DATASETS.get(dataset)
    if info is not None:
        target_row = row if row is not None else info["north_star_row"]
        batch = info["batch"]
    elif row is not None:
        target_row = row
        batch = None              # 登记表外的数据集：批次未知，如实置空
    else:
        raise ValueError(
            f"数据集 {dataset!r} 未登记且未显式给 row：判不可得却指不到北极星行，"
            f"拒绝静默回写（登记表 evals/receipts.DATASETS）"
        )

    entry = {
        "type": "north_star_writeback",
        "action": schema["action"],
        "dataset": dataset,
        "audit_batch": batch,
        "north_star_row": target_row,
        "trigger_refs": list(schema["trigger_refs"]),
        "reason": reason,
        "created_utc": now or _utc_now_iso(),
    }

    path = Path(queue_path) if queue_path is not None else DEFAULT_QUEUE_PATH
    with _QUEUE_LOCK:            # 查重读→追加整段持锁（win32 O_APPEND 非原子，见 _QUEUE_LOCK）
        existing = _read_queue(path)
        for old in existing:
            # 查重键=dataset+action（schema.json writeback 段的留痕身份字段）。
            # 「队列里所有留痕行（含入库的历史行）都带这两个键」在此升格为断言：
            # 缺键（或非 dict）行=异 schema 行混入、账不平——靠 .get() 漏判放行
            # 会让查重静默落空、无痕重复追加留痕，必须炸给人看，宁停不凑。
            if not isinstance(old, dict) or "dataset" not in old or "action" not in old:
                raise ValueError(
                    "回写队列存在缺 dataset/action 身份键的行（异 schema 行混入，"
                    "账不平）：%r——修齐队列再触发回写" % (old,))
            if old["dataset"] == dataset and old["action"] == entry["action"]:
                # 幂等返回既有条目（重跑审计不制造重复行），但关键串必须比对：
                # type/action/north_star_row/trigger_refs/reason 与本次触发不一
                # 致 = 队列躺着陈旧口径（改了登记表行名/审计理由/引用清单后重跑
                # 触发，静默返回旧行会把漂移当幂等放行、无痕丢掉新口径）——显式
                # 报账不平，宁停不凑。
                drifted = [f for f in ("type", "action", "north_star_row",
                                       "trigger_refs", "reason")
                           if old.get(f) != entry[f]]
                if drifted:
                    raise ValueError(
                        "回写队列查重命中但关键串漂移（dataset=%s：%s 既有 %r ≠ "
                        "本次触发 %r）——幂等不许吞掉陈旧留痕，以审计口径为单源"
                        "人工改齐队列" % (dataset, "、".join(drifted),
                                          {f: old.get(f) for f in drifted},
                                          {f: entry[f] for f in drifted}))
                return old        # 幂等：同数据集同动作已在队列，不重复追
        path.parent.mkdir(parents=True, exist_ok=True)
        # 行完整性靠 _QUEUE_LOCK 不靠 O_APPEND：win32 上 O_APPEND 的「定位+写」
        # 非原子（POSIX 才保证），单次 write 裸奔实测会丢行；跨进程边界见
        # docstring（幂等承诺是单进程口径）。
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(fd, (json.dumps(entry, ensure_ascii=False, sort_keys=True)
                          + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    return entry


def read_writeback_queue(queue_path: Path | str | None = None) -> list[dict]:
    """读回写队列（待人工回写北极星表的条目，按追加序）。文件缺失 → 空表。"""
    return _read_queue(Path(queue_path) if queue_path is not None else DEFAULT_QUEUE_PATH)


def _read_queue(path: Path) -> list[dict]:
    """读 JSONL 队列。文件不存在（或目录不在）→ 空表；**存在但读不了不吞**——
    权限/IO 错误原样上抛（吞了会让幂等查重落空、重复追加留痕）。坏行带
    路径+行号重抛：审计留痕文件里静默丢行 = 无痕改账，宁可炸给人看。"""
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return []
    out = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"回写队列坏行 {path}:{lineno}：{exc}") from exc
    return out


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
