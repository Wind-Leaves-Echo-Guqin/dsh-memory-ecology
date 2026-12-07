#!/usr/bin/env python3
"""evals.crash —— ⑰ 数据安全与防写坏 · crash 注入 ×1,000 property eval（M5-G3-4）。

蓝图 §4 ⑰（行 516-527）/ 上限表·⑰ / registry.json ⑰（``--suite crash``）；
㉗ 工程成熟度「crash 全写路径 ×1,000」同挂本套件。验收口径（上一轮反馈钉定，
挂上限表 ⑰ 判据与蓝图 V1）：

    ×1,000 无撕裂态；guard 降版本必拒；恢复演练 diff 为空；
    缓冲写窗口崩溃→重启对账→零丢失（V1 r3）。

**注入模型（V1 r3「双写真相 + 双向重放可逆」，store.py:837 注的本体）**：候选
写面 = 账本侧（candidate_stage，WAL commit 持久点）+ 文件侧（pending md，批
flush 异步补齐）。写序被 commit / md 写 / 排空 DELETE 三道持久化动作切成有限
个中断点，crash 注入 = 在中断点上弃置写者（真进程档 ``os._exit(67)``；进程内
档弃置连接与批缓冲——未提交事务随 close 回滚、内存 md 批随对象丢弃，与进程
死亡下的 WAL 可见性逐字节同形）。六个中断窗（全写路径面）：

  - ``uncommitted``    未提交缓冲窗：全部行只有 INSERT——缓冲口径的代价窗
                       （提交前即失，flush_limit 封顶，store.py:853 注），判据
                       是「无残留」而非「零丢失」；
  - ``committed``      V1 r3 判定窗：账本已分批提交、md 一行未落 → 重放必须
                       整批补齐（零丢失主断言）；
  - ``mixed``          跨批窗：批 0 完整 flush、其余只 commit → 重放只补缺批，
                       不丢不重；
  - ``md-drain-open``  「md 已落、排空 DELETE 未提交」窗：重放按 fp 在场幂等
                       排空，不重写（replayed=0）；
  - ``flushed``        完整批终点窗：账/文件/暂存三面一致，重放 no-op；
  - ``durable``        durable 口径（单行 commit + md 即落，无缓冲窗）。

门① 整合写面（detail 写 → sync_writes → mark_consumed 归集+改名）注入真进程
窗 ``gate-detail``（第 k 次 detail 写后崩）与 ``gate-consume``（改名序列中途
崩——归集先行已 commit 全量指纹、改名只及前 k 个文件，即「已归集未改名」良态
窗，store.mark_consumed 注）。恢复链写面（replay_pending 补写/排空 + 门① 重整
+ 二次对账）每案必核：**恢复演练 diff 为空** = 第二遍 replay replayed=0 ∧ 第二
遍门① new=0 ∧ detail 树逐文件 sha 前后全等。

**guard 面（⑰「guard 降版本必拒」）**：root.json schema_version 降版 → Root
自证只读降级（root.py:58-62，reason=schema-mismatch:*,不迁移不删除），写面
（WritePipeline.deposit 原语 + eco gate 命令）必须拒收，根内文件逐字节不变。

**两档规模（×1,000 的构成，如实分账）**：
  - 真进程档 14 案（固定矩阵，os._exit(67) 跳 atexit 屏障——注入的是崩溃不是
    正常收尾，退出码当断言；WAL 文件跨进程恢复路径由此覆盖）；
  - 进程内档 986 案（六窗轮转 + 内插 guard 案：stride 25 → 39 案）；
  - 合计恰 1,000。``--limit`` 切的是进程内档规模（guard 案内插其中，切片不足
    一案时补一例，真进程矩阵恒跑）。

已知边界（如实登记，不虚报）：注入点是写序**中断点**级——OS 级半行撕裂
（append 中途断电）与 merge_pack 合并事务窗（⑨「无半合并态」判据，独立口径）
不在本套件面；进程内档的「崩溃」弃置连接，WAL 未提交帧由 close 回滚收敛，与
os._exit 的「帧留盘、恢复时忽略」可见结果同形（真进程档覆盖后者的文件级路径）。

红线（同 tools/eval.py / evals.pii）：进程启动即摘 MEMORY_ECOLOGY_* 根指针 +
临时 DSH_HOME；receipts 字段契约单源 evals/schema.json，不过契约的回执不落地；
commit 必填，git 不可得在跑题之前 fail-fast。沙盒根每案独立（init→写→崩→
对账→核账→删），判据违规逐案记账，绝不静默吞。
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import gates, paths, store  # noqa: E402
from memory_ecology.cli import main as cli_main  # noqa: E402
from memory_ecology.root import Root, SCHEMA_VERSION  # noqa: E402

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")      # 同 bench/eval/pii：宿主旗标启动
                                                # 即摘，套件不吃档位外输入
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                    # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据/改注入矩阵 = bump CRITERIA_VERSION）────────────────

CRITERIA_VERSION = "crash-property-v1/1"
DATASET = "crash-property"            # 注入矩阵是冻结在代码里的合成"数据集"
DATASET_VERSION = "crash-property/1"  # （计划 sha 见 _plan_sha256；全溯源同款）
IN_PROC_TRIALS = 986                  # 进程内档规模（六窗轮转 + 内插 guard 案）
GUARD_STRIDE = 25                     # 每 25 案内插 1 例 guard 降版必拒案
REAL_TRIALS = 14                      # 真进程档固定矩阵规模（os._exit 注入）
SUBPROC_EXIT = 67                     # 注入退出码（tests/test_write_pipeline 同款：
                                      # 进程死在窗口里，不是自己退的）
SUBPROC_TIMEOUT = 240                 # 单 worker 上限（秒）；真进程档 14 案共用

# 六个中断窗（语义见模块 docstring「注入模型」）。
WINDOWS = ("uncommitted", "committed", "mixed", "md-drain-open",
           "flushed", "durable")

# 真进程档固定矩阵：(mode, total, batch, param)。mode ∈ WINDOWS ∪
# {"gate-detail", "gate-consume"}（门① 写面注入窗，batch/param 视 mode 而定）。
REAL_MATRIX = (
    ("committed", 40, 20, 0),
    ("committed", 60, 20, 0),
    ("mixed", 40, 20, 0),
    ("mixed", 60, 20, 0),
    ("uncommitted", 30, 10, 0),
    ("uncommitted", 50, 10, 0),
    ("flushed", 40, 20, 0),
    ("flushed", 60, 20, 0),
    ("durable", 30, 0, 0),
    ("durable", 50, 0, 0),
    ("gate-detail", 40, 0, 17),
    ("gate-detail", 60, 0, 43),
    ("gate-consume", 40, 0, 11),
    ("gate-consume", 60, 0, 37),
)
assert len(REAL_MATRIX) == REAL_TRIALS

_ACTIVE_CAND_RE = re.compile(r"^cand-\d{8}-.+\.md$")   # deposit 命名契约（store.
                                                       # pending_file_name 的判据面）

# 违规面词汇（violations[].face；criteria 按面记账，见 run()）：
#   inject   注入/核账执行失败（真进程退出码非 67 / worker 异常 / 案级异常）
#   torn     撕裂态（tmp 残留 / 行不可解析 / 命名契约违约）
#   ledger   账实不一致（staged 残留 / fp 集·文本与账不符 / 重放期望不符）
#   loss     零丢失违约（detail 集与幸存集不等 / 条目重复）
#   recovery 恢复演练 diff 非空（二次门①/重放仍有动作 / detail 树漂移）
#   guard    guard 面违约（只读降级未发生 / 写面未被拒 / 根内文件漂移）


def _plan_sha256() -> str:
    """注入矩阵计划 sha（dataset_sha256 的体）：矩阵/窗表/规模/正文配方规范
    序列化后散列——跨机器逐字节稳定（evals.dataset_sha256 同款纪律）。"""
    payload = {"version": DATASET_VERSION, "criteria_version": CRITERIA_VERSION,
               "windows": list(WINDOWS), "in_proc_trials": IN_PROC_TRIALS,
               "guard_stride": GUARD_STRIDE, "real_matrix": [list(r) for r in REAL_MATRIX],
               "row_text_recipe": "row_text(tag,i,j)=唯一串 sha256(tag|i|j)（全长）"}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def row_text(tag: str, i: int, j: int) -> str:
    """案内候选正文的**唯一配方**（真进程 worker 与本模块共用——单源，改一处
    必然两处同改）：正文 = 全长 sha256(tag|i|j)。指纹唯一性由散列输入保证；
    正文里**不带**共享前缀/案号明文——ngram 后端的改写分按 canon token 集算，
    共享前缀会把同案行间 similarity 推过合并阈（实测 0.8756 > 0.86，门① 把
    未整合行判 merged、零丢失计数全错）；全散列正文行间 worst ratio 0.34，
    合并分支不可能误触，精确计数断言才成立。"""
    tok = hashlib.sha256(("%s|%d|%d" % (tag, i, j)).encode("utf-8")).hexdigest()
    return "唯一串 %s" % tok


# ── 沙盒与断言底座 ────────────────────────────────────────────────────

def _init_root(root: Path) -> None:
    """自证建根（幂等；tools/eval.py init_root 同款，进程内跑）。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), \
            contextlib.redirect_stderr(io.StringIO()):
        code = cli_main(["--root", str(root), "init"])
    if code != 0:
        raise RuntimeError("eco init 失败 (exit=%s): %s" % (code, root))


def _trial_root(base: Path, name: str) -> Path:
    tr = base / name
    if tr.exists():                      # 上一轮 --keep 残留：清了再种
        shutil.rmtree(tr, ignore_errors=True)
    tr.mkdir(parents=True)
    return tr


def _pending_active_fps(tr: Path,
                        body_max: int = store.BODY_MAX) -> tuple[dict, list[str]]:
    """pending 活树 → ({fp: 行正文}, 撕裂物证清单)。在场判据与 replay_pending
    同口径（只看活文件，scope 从相对路径取，指纹按 candidate_fp 现算）；撕裂
    不抛——按面记账（torn），核账函数统一收集。"""
    pend = tr / "memories" / "pending"
    out: dict = {}
    torn: list[str] = []
    if not pend.is_dir():
        return out, torn
    for f in sorted(pend.rglob("*.md")):
        rel = f.relative_to(pend)
        if "archive" in rel.parts or "quarantine" in rel.parts:
            continue
        if not store.is_pending_active(f.name):
            continue
        if not _ACTIVE_CAND_RE.match(f.name):
            torn.append("候选文件名违约命名契约：%s" % f.name)
            continue
        raw = paths.read_text(f) or ""
        lines = store.candidate_lines_of_text(raw)
        n_raw = len([ln for ln in raw.splitlines() if ln.strip()])
        if len(lines) != n_raw:
            torn.append("%s 有 %d/%d 行不可解析为候选行（半行/异物行）"
                        % (f.name, n_raw - len(lines), n_raw))
        sc = store.norm_scope(rel.parts[0]) if len(rel.parts) > 1 else "global"
        for line in lines:
            fp, _body = store.candidate_fp(sc, line, body_max)
            if fp in out:
                torn.append("fp 重复在活树（%s）" % fp[:16])
            out[fp] = line
    return out, torn


def _tmp_residue(tr: Path) -> list[str]:
    """memories 树里的 .tmp 残留（write_atomic 崩溃半截写的物证）——design 上
    临时名带 pid 必被 finally 清掉，在场即撕裂态。"""
    mem = tr / "memories"
    if not mem.is_dir():
        return []
    return [str(p.relative_to(tr)) for p in sorted(mem.rglob("*.tmp"))]


def _inventory(tr: Path) -> dict:
    """memories 树逐文件 sha256 → {rel: sha}（恢复演练 diff / guard 不变量）。"""
    mem = tr / "memories"
    out: dict = {}
    if not mem.is_dir():
        return out
    for p in sorted(mem.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(tr)).replace("\\", "/")] = hashlib.sha256(
                p.read_bytes()).hexdigest()
    return out


def _expect_fps(tag: str, i: int, rows: int) -> dict:
    """案内期望幸存集 {fp: text}——candidate_fp 与写入侧同口径现算（单源）。"""
    return {store.candidate_fp("global", row_text(tag, i, j))[0]:
            row_text(tag, i, j) for j in range(rows)}


def _violation(trial: str, tier: str, face: str, why: str) -> dict:
    return {"trial": trial, "tier": tier, "face": face, "why": why[:400]}


# ── 恢复链核账（两档共用）：重启对账 → 零丢失 → 演练 diff 为空 ─────────

def _verify_recovered(tr: Path, expect: dict, expect_replayed: int, trial: str,
                      tier: str, also_detail: bool = False) -> tuple[list, dict]:
    """重启对账面：replay_pending 行为与账实一致断言。返回 (violations, rc)。

    ``also_detail``（gate-* 窗专用）：门① 写面注入窗崩前已有 detail 在世（部分
    或全部候选已整合、消费态半途）——幸存集须在「活树 ∪ detail」两面上对账
    （fp 集并集判定在场，文本逐字节核对仍只对活树行做——detail 正文经整合
    归一，逐字节口径在 fp）。"""
    v: list = []
    rc = Root(tr).open(create=False)
    if rc.readonly:
        return [_violation(trial, tier, "recovery",
                           "恢复被只读降级挡死：%s" % rc.reason)], rc
    conn = rc.connect()
    try:
        r1 = store.replay_pending(conn, tr)
        if r1["errors"]:
            v.append(_violation(trial, tier, "ledger", "重放报错：%s" % r1["errors"]))
        if r1["replayed"] != expect_replayed:
            v.append(_violation(trial, tier, "ledger",
                                "重放补写 %d ≠ 期望 %d（%s）"
                                % (r1["replayed"], expect_replayed, r1)))
        staged = int(conn.execute("SELECT count(*) FROM candidate_stage").fetchone()[0])
        if staged != 0:
            v.append(_violation(trial, tier, "ledger",
                                "对账后暂存表残留 %d 行（应排空）" % staged))
    finally:
        conn.close()
    # 账实一致 + 无撕裂：活树候选集必须与幸存集逐 fp、逐字节相等。
    got, torn = _pending_active_fps(tr)
    for t in torn:
        v.append(_violation(trial, tier, "torn", t))
    present = set(got)
    if also_detail:
        present |= {it["fm"].get("fp") or store.candidate_fp(
            it.get("scope") or "global", it["body"])[0] for it in rc.items()}
    missing = sorted(set(expect) - present)
    extra = sorted(present - set(expect))
    if missing:
        v.append(_violation(trial, tier, "loss",
                            "幸存集缺失 %d 个 fp（零丢失违约）：%s"
                            % (len(missing), missing[0][:16])))
    if extra:
        v.append(_violation(trial, tier, "ledger",
                            "活树幻影 %d 个 fp（账外行）：%s"
                            % (len(extra), extra[0][:16])))
    for fp in sorted(set(expect) & set(got)):
        if got[fp] != expect[fp]:
            v.append(_violation(trial, tier, "ledger",
                                "账实文本漂移：fp=%s" % fp[:16]))
    for tmp in _tmp_residue(tr):
        v.append(_violation(trial, tier, "torn", "tmp 残留：%s" % tmp))
    return v, rc


def _verify_integrated(rc: Root, tr: Path, expect: dict, trial: str, tier: str,
                       expect_new: int | None) -> list:
    """门① 整合面 + 恢复演练 diff 为空面。rc 必须已过 _verify_recovered。"""
    v: list = []
    g1 = gates.integrate(rc)
    if expect_new is not None and g1.get("new") != expect_new:
        v.append(_violation(trial, tier, "loss",
                            "门① 新增 %s ≠ 期望 %d（%s）"
                            % (g1.get("new"), expect_new, g1)))
    detail_fps = [it["fm"].get("fp") or store.candidate_fp(
        it.get("scope") or "global", it["body"])[0] for it in rc.items()]
    if sorted(detail_fps) != sorted(expect):
        dup = len(detail_fps) - len(set(detail_fps))
        v.append(_violation(trial, tier, "loss",
                            "detail 集 ≠ 幸存集（%d 项 vs %d 期望，重复 %d）"
                            % (len(detail_fps), len(expect), dup)))
    pend = tr / "memories" / "pending"
    live_after = [p.name for p in sorted(pend.rglob("*.md"))
                  if store.is_pending_active(p.name)] if pend.is_dir() else []
    if live_after:
        v.append(_violation(trial, tier, "recovery",
                            "门① 后活候选未消费 %d 个：%s" % (len(live_after),
                                                              live_after[0])))
    inv1 = _inventory(tr)
    g2 = gates.integrate(rc)
    conn = rc.connect()
    try:
        r2 = store.replay_pending(conn, tr)
    finally:
        conn.close()
    inv2 = _inventory(tr)
    # **恢复演练 diff 为空**（⑰ 判据）：二次对账零动作、detail 树逐字节不动。
    if g2.get("new") != 0:
        v.append(_violation(trial, tier, "recovery",
                            "二次门① 仍有新增 %s（未收敛）" % g2.get("new")))
    if r2.get("replayed") != 0 or r2.get("staged") != 0:
        v.append(_violation(trial, tier, "recovery",
                            "二次重放仍有动作：%s" % r2))
    if inv1 != inv2:
        diff = sorted(set(inv1) ^ set(inv2))[:3]
        v.append(_violation(trial, tier, "recovery",
                            "演练 diff 非空（detail 树漂移）：%s" % diff))
    return v


# ── 进程内档：六窗轮转 property 注入 ──────────────────────────────────

def _inproc_plan(i: int) -> dict:
    """案 i 的确定性注入计划（六窗轮转 + 规模公式；无随机——回执可复算）。"""
    window = WINDOWS[i % len(WINDOWS)]
    rows = 1 + (i * 7) % 25                       # 1..25 行/案
    batch = 1 + (i * 3) % rows                    # 1..rows 行/批
    return {"window": window, "rows": rows, "batch": batch}


def _crash_inproc(tr: Path, window: str, rows: int, batch: int, i: int) -> None:
    """按窗注写并弃置写者（进程内档的"崩溃"）。断言只对注入前提（写成功），
    机制断言全在 _verify_*——注入函数坏账即 AssertionError（套件红，原因真实）。"""
    pipe = store.WritePipeline(tr, flush_limit=max(rows * 2, 4096))
    if window == "durable":
        for j in range(rows):
            r = pipe.deposit_durable("global", "semantic", row_text("inproc", i, j),
                                     session="crash")
            if not r.get("ok"):
                raise AssertionError("注入前提不成立（durable）：%s" % r)
    elif window == "md-drain-open":
        for j in range(rows):
            r = pipe.deposit("global", "semantic", row_text("inproc", i, j),
                             session="crash")
            if not r.get("ok"):
                raise AssertionError("注入前提不成立：%s" % r)
        pipe.commit()                 # 账本持久点（与 flush 的序一致：账本先行）
        pipe.flush_md(drain=True)     # md 落盘；排空 DELETE 留在未提交事务里
    else:
        b = 0
        for j in range(rows):
            r = pipe.deposit("global", "semantic", row_text("inproc", i, j),
                             session="crash")
            if not r.get("ok"):
                raise AssertionError("注入前提不成立：%s" % r)
            if (j + 1) % batch == 0 or (j + 1) == rows:
                b += 1
                if window == "uncommitted":
                    pass              # 全程不提交——缓冲窗
                elif window == "committed":
                    pipe.commit()     # V1 r3 判定窗：只 commit，md 留批内
                elif window == "mixed":
                    (pipe.flush if b == 1 else pipe.commit)()   # 批 0 完整，余只 commit
                elif window == "flushed":
                    pipe.flush()      # 完整批终点
    # **崩溃**：弃置连接与批缓冲——未提交事务随 close 回滚、内存 md 批随对象
    # 丢弃（进程死亡的 WAL/内存可见性同形；见模块 docstring「注入模型」）。
    conn = pipe._conn
    pipe._conn = None
    if conn is not None:
        conn.close()
    del pipe


def _inproc_trial(base: Path, i: int) -> dict:
    plan = _inproc_plan(i)
    window, rows, batch = plan["window"], plan["rows"], plan["batch"]
    tr = _trial_root(base, "t-%05d" % i)
    t0 = time.perf_counter()
    try:
        _init_root(tr)
        _crash_inproc(tr, window, rows, batch, i)
        # 期望幸存集：uncommitted 窗全部行死在提交前（缓冲口径的代价窗）——
        # 判据是「无残留」而非「零丢失」（store.py:853-856 注），幸存集=∅。
        expect = {} if window == "uncommitted" else _expect_fps("inproc", i, rows)
        replayed = {"uncommitted": 0, "committed": rows,
                    "mixed": rows - min(batch, rows), "md-drain-open": 0,
                    "flushed": 0, "durable": 0}[window]
        v, rc = _verify_recovered(tr, expect, replayed, "inproc-%05d" % i, "inproc")
        v += _verify_integrated(rc, tr, expect, "inproc-%05d" % i, "inproc",
                                expect_new=len(expect))
    except Exception as exc:   # noqa: BLE001 - 案级失败照实记账（inject 面=注入/
        v = [_violation("inproc-%05d" % i, "inproc", "inject",   # 核账执行失败），
                        "%s: %s" % (type(exc).__name__, exc))]   # 套件红不打断其余案
    finally:
        shutil.rmtree(tr, ignore_errors=True)
    return {"trial": "inproc-%05d" % i, "window": window, "rows": rows,
            "batch": batch, "violations": v, "ms": round((time.perf_counter() - t0) * 1000, 1)}


# ── guard 面：schema 降版本必拒（⑰「guard 降版本必拒」）────────────────

def _guard_trial(base: Path, i: int) -> dict:
    tr = _trial_root(base, "guard-%05d" % i)
    t0 = time.perf_counter()
    v: list = []
    try:
        _init_root(tr)
        pipe = store.WritePipeline(tr, flush_limit=4096)
        for j in range(3):
            r = pipe.deposit("global", "semantic", row_text("guard", i, j),
                             session="guard")
            if not r.get("ok"):
                raise AssertionError("guard 前提不成立（deposit）：%s" % r)
        pipe.flush()
        g0 = gates.integrate(Root(tr).open(create=False))
        if g0.get("new") != 3:
            raise AssertionError("guard 前提不成立（门① %s）" % g0)
        before = _inventory(tr)          # 降版后的不变量基线（root.json 除外）
        # **降版本注入**：schema_version 降 1（守卫面只承诺「不匹配必拒」，取
        # 旧值 0 即最真形态——老版本根回来了，不许自动迁移、不许照写）。
        meta_path = tr / ".eco" / "root.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["schema_version"] = SCHEMA_VERSION - 1
        paths.write_atomic(meta_path, json.dumps(meta, ensure_ascii=False, indent=2))
        paths.sync_writes()
        rc = Root(tr).open(create=False)
        if not rc.readonly or rc.reason != "schema-mismatch:%d" % (SCHEMA_VERSION - 1):
            v.append(_violation("guard-%05d" % i, "guard", "guard",
                                "降版未只读降级（readonly=%s reason=%s）"
                                % (rc.readonly, rc.reason)))
        # 写面 ①：deposit 原语必须拒收（guard 下沉到原语，store.deposit 同款阀）。
        wr = store.WritePipeline(tr).deposit("global", "semantic",
                                             row_text("guard", i, 99), session="guard")
        if not (wr.get("ok") is False and wr.get("readonly") is True
                and str(wr.get("reason", "")).startswith("schema-mismatch")):
            v.append(_violation("guard-%05d" % i, "guard", "guard",
                                "deposit 未被拒：%s" % wr))
        # 写面 ②：写命令必须拒收且退出码 3（root.py docstring 契约）。
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["--root", str(tr), "gate", "1"])
        if code != 3:
            v.append(_violation("guard-%05d" % i, "guard", "guard",
                                "gate 退出码 %s ≠ 3（readonly 载荷未生效）" % code))
        # 不变量：根内 memories 逐字节不动 + root.json 未被迁移。
        after = _inventory(tr)
        if before != after:
            diff = sorted(set(before) ^ set(after))[:3]
            v.append(_violation("guard-%05d" % i, "guard", "guard",
                                "拒写后根内文件漂移：%s" % diff))
        meta_now = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta_now.get("schema_version") != SCHEMA_VERSION - 1:
            v.append(_violation("guard-%05d" % i, "guard", "guard",
                                "root.json 被迁移（schema_version=%r）"
                                % meta_now.get("schema_version")))
    except Exception as exc:   # noqa: BLE001 - 同进程内档：案级失败照实记账
        v = [_violation("guard-%05d" % i, "guard", "guard",
                        "%s: %s" % (type(exc).__name__, exc))]
    finally:
        shutil.rmtree(tr, ignore_errors=True)
    return {"trial": "guard-%05d" % i, "window": "guard-downgrade",
            "rows": 3, "batch": 0, "violations": v,
            "ms": round((time.perf_counter() - t0) * 1000, 1)}


# ── 真进程档：os._exit(67) 注入（跳 atexit 屏障；WAL 文件跨进程恢复）────
#
# worker **必须模块级**（Windows spawn / -c 起进程，局部闭包不可达；tests/
# test_write_pipeline.py 同款纪律）。正文配方经 evals.crash.row_text 单源取用
# （PYTHONPATH 同时给 src 与仓库根）。argv: src, root, mode, total, batch, param。

CRASH_WORKER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
src, root, mode = sys.argv[1], sys.argv[2], sys.argv[3]
total, batch, param = int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
from memory_ecology import store
from evals.crash import row_text

def die_bad(why):
    sys.stderr.write("worker 前提不成立：%s\n" % why)
    sys.stderr.flush()
    os._exit(70)

if mode in ("gate-detail", "gate-consume"):
    import memory_ecology.gates as gates
    from memory_ecology.root import Root
    rc = Root(root).open(create=False)
    pipe = store.WritePipeline(root, flush_limit=4096)
    for i in range(total):
        # session 逐行异名 → 一行一候选文件（gate-consume 的 only 集才有
        # total 个文件可切 param 子集；同 session 会塌成一个文件）。
        r = pipe.deposit_durable("global", "semantic",
                                 row_text("real:" + mode, 0, i),
                                 session="crash-%02d" % i)
        if not r.get("ok"):
            die_bad(r)
    if mode == "gate-detail":
        # 门① detail 写面：第 param 次 write_item 后崩——「部分 detail 已落、
        # 候选未消费」窗（deferred 批写中途）。
        orig = rc.write_item
        state = {"k": 0}
        def hooked(name, fm, body):
            orig(name, fm, body)
            state["k"] += 1
            if state["k"] >= param:
                sys.stderr.flush()
                os._exit(67)
        rc.write_item = hooked
    else:
        # 门① 消费面：归集全量指纹先 commit（mark_consumed 原序）、改名只及
        # 前 param 个文件后崩——「已归集未改名」良态窗。
        orig = store.mark_consumed
        def hooked(pending_dir, only=None, conn=None, fps=None):
            if only is None or conn is None or len(only) <= param:
                return orig(pending_dir, only=only, conn=conn, fps=fps)
            sub = set(sorted(only)[:param])
            n = orig(pending_dir, only=sub, conn=conn, fps=fps)
            sys.stderr.flush()
            os._exit(67)
            return n
        store.mark_consumed = hooked
    gates.integrate(rc)
    die_bad("注入未触发（%s）" % mode)   # 不可达：hook 必先退出
else:
    pipe = store.WritePipeline(root, flush_limit=max(total * 2, 4096))
    b = 0
    for i in range(total):
        if mode == "durable":
            # durable 口径：单行 commit + md 即落（无缓冲窗）；矩阵里 batch=0。
            r = pipe.deposit_durable("global", "semantic",
                                     row_text("real:" + mode, 0, i), session="crash")
        else:
            r = pipe.deposit("global", "semantic", row_text("real:" + mode, 0, i),
                             session="crash")
        if not r.get("ok"):
            die_bad(r)
        if batch and ((i + 1) % batch == 0 or (i + 1) == total):
            b += 1
            if mode == "uncommitted":
                pass
            elif mode == "committed":
                pipe.commit()
            elif mode == "mixed":
                (pipe.flush if b == 1 else pipe.commit)()
            elif mode == "flushed":
                pipe.flush()
    sys.stderr.flush()
    os._exit(67)
"""


def _real_trial(base: Path, idx: int, mode: str, total: int, batch: int,
                param: int) -> dict:
    trial = "real-%02d-%s-%d" % (idx, mode, total)
    tr = _trial_root(base, trial)
    t0 = time.perf_counter()
    v: list = []
    try:
        _init_root(tr)
        r = subprocess.run(
            [sys.executable, "-c", CRASH_WORKER, str(REPO / "src"), str(tr),
             mode, str(total), str(batch), str(param)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=SUBPROC_TIMEOUT,
            env={**os.environ, "PYTHONUTF8": "1",
                 "PYTHONPATH": os.pathsep.join([str(REPO / "src"), str(REPO)])})
        if r.returncode != SUBPROC_EXIT:
            v.append(_violation(trial, "real", "inject",
                                "worker 退出码 %s ≠ %s / stderr: %s"
                                % (r.returncode, SUBPROC_EXIT, (r.stderr or "")[-300:])))
        # 期望幸存集与重放数（按窗分析可得；gate-* 窗经 deposit_durable 全量幸存）。
        rows = 0 if mode == "uncommitted" else total
        expect = _expect_fps("real:" + mode, 0, rows)
        replayed = {"committed": total, "mixed": total - batch,
                    "uncommitted": 0, "flushed": 0, "durable": 0,
                    "gate-detail": 0, "gate-consume": 0}[mode]
        # gate-* 窗崩前已有 param/全量 detail 在世：门① new 不必等于 total，
        # 断言走 detail 集（expect_new=None）。
        expect_new = None if mode.startswith("gate-") else len(expect)
        vv, rc = _verify_recovered(tr, expect, replayed, trial, "real",
                                   also_detail=mode.startswith("gate-"))
        v += vv
        v += _verify_integrated(rc, tr, expect, trial, "real", expect_new)
    except Exception as exc:   # noqa: BLE001 - 案级失败照实记账，不静默吞
        v = [_violation(trial, "real", "inject", "%s: %s" % (type(exc).__name__, exc))]
    finally:
        shutil.rmtree(tr, ignore_errors=True)
    return {"trial": trial, "window": mode, "rows": total, "batch": batch,
            "violations": v, "ms": round((time.perf_counter() - t0) * 1000, 1)}


# ── run（分发契约：run(*, root, out_dir, limit=None) -> dict）──────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑰ crash 注入 ×1,000 property eval 的编程入口（分发契约同 evals.pii.run）。

    - ``root``：沙盒根——本套件**消费**它（每案在其下开独立 trial 根，案毕即删；
      与 pii 的零写不同，crash 注入必须真写盘才真崩溃）。
    - ``out_dir``：receipts 落盘目录（receipts-crash-<stamp>.json）。
    - ``limit``：进程内档规模切片（开发自验；None=正式口径 986 案 + 14 真进程案
      = 恰 1,000；guard 案内插其中，切片不足一案时补一例）。
    - 返回 receipts record（判据账在 ``criteria``，违规明细全量在 ``violations``，
      分窗账在 ``window_table``）。
    """
    if limit is not None and int(limit) < 1:
        raise ValueError("limit 必须 ≥1 或 None（正式口径），实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    base = Path(root)
    trials_dir = base / "trials"
    trials_dir.mkdir(parents=True, exist_ok=True)

    records: list = []
    n_inproc = IN_PROC_TRIALS if limit is None else int(limit)
    for i in range(n_inproc):
        if GUARD_STRIDE and i % GUARD_STRIDE == GUARD_STRIDE - 1:
            records.append(_guard_trial(trials_dir, i))
        else:
            records.append(_inproc_trial(trials_dir, i))
    n_guard = sum(1 for r in records if r["window"] == "guard-downgrade")
    if n_guard == 0:   # 切片不足一案：补一例——guard 判据不许因切片静默缺席
        records.append(_guard_trial(trials_dir, n_inproc))
        n_guard = 1
    for idx, (mode, total, batch, param) in enumerate(REAL_MATRIX):
        records.append(_real_trial(trials_dir, idx, mode, total, batch, param))

    violations = [x for r in records for x in r["violations"]]
    faces = {}
    for x in violations:
        faces[x["face"]] = faces.get(x["face"], 0) + 1

    # 分窗账（六窗 ×2 档 + guard 面）。
    window_table: dict = {}
    for r in records:
        key = r["window"]
        row = window_table.setdefault(key, {"trials": 0, "violations": 0,
                                            "ms_median": None})
        row["trials"] += 1
        row["violations"] += len(r["violations"])
    for key in window_table:         # ms 中位逐窗汇（真进程窗跨 total 案合并算）
        mss = [r["ms"] for r in records if r["window"] == key]
        if mss:
            window_table[key]["ms_median"] = round(sorted(mss)[len(mss) // 2], 1)

    bad = lambda face: faces.get(face, 0)          # noqa: E731
    criteria = {
        "version": CRITERIA_VERSION,
        "trials_total": len(records),
        "trials_inproc": n_inproc,
        "trials_guard": n_guard,
        "trials_real": REAL_TRIALS,
        # ⑰ 四判据 + 真进程注入面，逐面记账：
        "torn_state_free": bad("torn") == 0,
        "ledger_reality_consistent": bad("torn") == 0 and bad("ledger") == 0,
        "zero_loss_pass": bad("loss") == 0,
        "recovery_diff_empty_pass": bad("recovery") == 0,
        "guard_reject_pass": bad("guard") == 0,
        "real_process_injection_pass": bad("inject") == 0,
        "violations_by_face": faces,
    }
    criteria["passed"] = (criteria["torn_state_free"]
                          and criteria["ledger_reality_consistent"]
                          and criteria["zero_loss_pass"]
                          and criteria["recovery_diff_empty_pass"]
                          and criteria["guard_reject_pass"]
                          and criteria["real_process_injection_pass"])

    passed_trials = sum(1 for r in records if not r["violations"])
    mss = sorted(r["ms"] for r in records if r["window"] != "guard-downgrade")
    notes = (
        "⑰ crash 注入 ×1,000 property 口径（M5-G3-4，%s）：注入模型=V1 r3 双写"
        "真相（账本 candidate_stage 持久点 × pending md 批 flush）的中断点弃置；"
        "六窗=uncommitted（缓冲口径代价窗：判无残留，非零丢失）/committed（V1 r3 "
        "判定窗：账已提交 md 未落）/mixed（跨批）/md-drain-open（md 已落排空未提交，"
        "幂等排空）/flushed（完整批终点）/durable（无缓冲窗）；门① 写面注入窗 "
        "gate-detail/gate-consume 与恢复链（replay_pending 补写/排空 + 门① 重整 + "
        "二次对账）每案必核。规模=%d 案（进程内 %d 案含 guard 内插 %d 案 stride=%d + "
        "真进程 os._exit(67) %d 案固定矩阵，跳 atexit 屏障、退出码当断言）。判据："
        "无撕裂态 %s ｜ 账实一致 %s ｜ 零丢失 %s ｜ 恢复演练 diff 为空 %s ｜ "
        "guard 降版本必拒 %s ｜ 真进程注入 %s——违规按面记账（violations_by_face），"
        "违规明细全量随回执（无违规=空表）。已知边界如实登记：OS 级半行撕裂与 "
        "merge_pack 合并事务窗（⑨ 口径）不在本套件面；进程内档崩溃=弃置连接"
        "（WAL 未提交帧回滚，与 os._exit 可见结果同形，文件级路径由真进程档覆盖）。"
        "判据 %s。limit=%s（None=正式口径恰 1,000 案）。"
        % (CRITERIA_VERSION, len(records), n_inproc, n_guard, GUARD_STRIDE,
           REAL_TRIALS,
           "✓" if criteria["torn_state_free"] else "✗（%d）" % bad("torn"),
           "✓" if criteria["ledger_reality_consistent"]
           else "✗（torn=%d, ledger=%d）" % (bad("torn"), bad("ledger")),
           "✓" if criteria["zero_loss_pass"] else "✗（%d）" % bad("loss"),
           "✓" if criteria["recovery_diff_empty_pass"] else "✗（%d）" % bad("recovery"),
           "✓" if criteria["guard_reject_pass"] else "✗（%d）" % bad("guard"),
           "✓" if criteria["real_process_injection_pass"] else "✗（%d）" % bad("inject"),
           "PASS" if criteria["passed"] else "FAIL",
           limit))

    record = harness_judge.base_record(
        suite="crash", dataset=DATASET,
        dataset_version=DATASET_VERSION, dataset_sha=_plan_sha256(),
        mode="crash-inject", caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True    # 注入矩阵合成在代码内（计划 sha 入账）
    record["metrics"] = {
        "trials_total": len(records),
        "pass_rate": round(passed_trials / len(records), 4) if records else None,
        "violations_total": len(violations),
        "trials_real_process": REAL_TRIALS,
        "trials_inproc_crash": len(records) - REAL_TRIALS - n_guard,
        "trial_ms_median": round(mss[len(mss) // 2], 1) if mss else None,
    }
    record["criteria"] = criteria
    record["window_table"] = [
        {"window": w, **window_table[w]} for w in
        [x for x in WINDOWS if x in window_table]
        + [k for k in ("gate-detail", "gate-consume", "guard-downgrade")
           if k in window_table]]
    record["violations"] = violations       # 全量（空=零违规，不省略）
    record["limit"] = limit
    record["platform"] = {"system": sys.platform, "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, Path(out_dir), "crash")
    return {**record, "receipts_path": str(out)}


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-crash-*.json 按 mtime 只留最近 keep 份（glob
    收窄到本套件前缀，tools/eval.py _prune_receipts 评审必改口径；evals/pii 同）。"""
    files = sorted(d.glob("receipts-crash-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ⑰ 数据安全与防写坏 crash 注入 ×1,000 property "
                    "eval（无撕裂态/guard 必拒/恢复演练 diff 为空/缓冲窗口零丢失；"
                    "M5-G3-4）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留 RUN_BASE 并打印路径（trial 根仍按案清理）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**进程内档规模**切片（缺省=None=正式口径 986+"
                         "guard 内插 + 14 真进程案 = 恰 1,000；guard 案 stride=25 "
                         "内插，切片不足一案时补一例；真进程矩阵恒跑）")
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-crash-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=RUN_BASE, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            atexit.unregister(_cleanup_run_base)
            print("RUN_BASE 保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    m = record["metrics"]
    print("⑰ crash 注入 ×%d property（%s）· 计划 sha %s…"
          % (m["trials_total"], c["version"], record["dataset_sha256"][:12]))
    for row in record["window_table"]:
        print("  %-16s 案=%-4d 违规=%-3d%s"
              % (row["window"], row["trials"], row["violations"],
                 "（ms 中位 %s）" % row["ms_median"]
                 if row["ms_median"] is not None else ""))
    print("  判据：%s" % " ｜ ".join(
        "%s %s" % (k, "✓" if c[k] else "✗") for k in
        ("torn_state_free", "ledger_reality_consistent", "zero_loss_pass",
         "recovery_diff_empty_pass", "guard_reject_pass",
         "real_process_injection_pass")))
    if record["violations"]:
        for x in record["violations"][:10]:
            print("  ✗ [%s/%s] %s：%s" % (x["tier"], x["face"], x["trial"], x["why"]))
        if len(record["violations"]) > 10:
            print("  … 共 %d 条违规（全量在回执 violations）" % len(record["violations"]))
    print("  判据 %s" % ("PASS" if c["passed"] else "FAIL"))
    print("  receipts → %s" % record["receipts_path"])
    try:                                       # 直跑路径同 tools/eval.py：50-keep
        pruned = _prune_receipts(out_dir, RECEIPTS_KEEP)
    except OSError as exc:
        print("⚠ receipts 轮换失败（不影响本次回执）：%s" % exc, file=sys.stderr)
    else:
        if pruned:
            print("  receipts 轮换：清理 %d 份超出保留窗口（%d）的旧回执"
                  % (pruned, RECEIPTS_KEEP))
    if a.keep:
        atexit.unregister(_cleanup_run_base)
        print("RUN_BASE 保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
