#!/usr/bin/env python3
"""evals.contradictions —— ⑤ 矛盾处理与一致性 · 场景库 v1 eval（M3-G3-2）。

蓝图 §4 ⑤（行 332-341）/ 上限表·⑤：参数化三档（零 LLM 候选带 → lint 门 →
按类型可配裁决：默认审计；fact/decision 可配自动 supersede；identity/policy/
convention 强制人审）。验收口径（挂上限表 ⑤ 判据，上一轮反馈钉定）：

    审计模式零静默改写（机制断言）+ 自动模式精确率 ≥90%（对冻结标签）
    + 每例 rel 边+账本行 + lint golden。

**语料（冻结形态）**：``evals/corpora/contradictions/``——108 个矛盾场景
+ 24 条负样本（F6 非矛盾共现），五类型（fact/decision/identity/policy/
convention）× 外部失败分类学六形态（F1-F6），构造 recipe 与标签/lint golden
同目录冻结（``recipe.md``，recipe_spec §1）。manifest 族登记**已对齐**
（2026-11-17：目录对齐 freeze.py FAMILIES 契约名=族名=目录名=
``contradictions`` 后 ``python evals/freeze.py`` 重出 manifest，⑤ 为第二个
frozen 族；recipe.md §8 的挂后继批注记由此落地）——本套件对 manifest
**在场即对账、pending 如实记试跑口径**（协议 §0：冻结前出数不得据此宣称
达成）、漂移拒跑。

**机制替身条款（合成替身口径，同 evals.dedup 裁决替身 / dream-delta
engine_wired 适配条款）**：蓝图 ⑤ 的真 lint 门（睡眠引擎作业）与真裁决接线
属后继批——本套件以**零 LLM 脚本探针**驱动三档出数：
  · 候选带：同台账锚分组（正文槽位形 ``《台账·锚》k=v；…``，recipe §3）；
  · lint 门：共享槽异值探针（真 lint 门接线后以**同一 golden** 断言，
    receipt 如实带 probe 标——revoke 形态是探针已知盲区，golden 如实标注，
    由候选带+状态槽裁决兜底）；
  · 裁决：类型路由读条目 frontmatter（``contradiction_type``，种入口径见
    recipe §3）+ 印证前置读 ``occurrences``（≥2 独立来源的脚本代理）——
    键位对齐（2026-11-17 评审）：种入双键，生产形 ``claim_type`` /
    ``session_count``（机制层 contradiction.claim_type / _sources 读）与
    代理键并种，冻结语料不可改（corpus sha 冻结），分歧在回执
    adjudicator.note 登记——接真 adjudicate 换实现重跑时不塌全 unknown /
    全 corroboration<2——
    fact/decision 且挑战者 ≥2 源 → 生产原语 ``gates.supersede``（取代不删
    文件、SUPERSEDE 账行、superseded_by 触发器边）；其余一律审计留痕
    （``gates.quarantine_copy``：隔离副本+QUARANTINE 账行，原文零改写）。
  · 每例 rel 边+账本行：每个矛盾场景 contradicts 双向边（rel.record，手工
    边类，ledger 账行外的三类）+ 恰一条账行（SUPERSEDE 或 QUARANTINE）。
回执如实带 llm_wired=false；接真裁决/lint 后换实现重跑，两份数字并留。

**可逆**：自动档取代必须可回滚——gates.restore_superseded 逐条复活入判据
（蓝图 ⑤「自动档需 ≥2 独立来源印证前置+可逆+receipt」）。

红线（同 tools/eval.py / evals.dedup）：进程启动即摘 MEMORY_ECOLOGY_* 根
指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；既有 .eco 根拒绝；
receipts 字段契约单源 evals/schema.json，不过契约的回执不落地；commit 必填，
git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import freeze, harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    gates, ledger, paths, rel, root as rootmod, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")      # 同 bench/eval/dedup：宿主旗标
                                                # 会把套件拖进档位外的未知面——
                                                # 启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                    # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "contradictions-audit-auto/1"
DATASET = "contradictions"             # freeze.py FAMILIES 族名（族名=套件名）
CORPORA_DIR = REPO / "evals" / "corpora" / "contradictions"
MANIFEST_PATH = REPO / "evals" / "corpora" / "manifest.json"
TYPES = ("fact", "decision", "identity", "policy", "convention")
AUTO_TYPES = ("fact", "decision")      # 可配自动 supersede（蓝图 ⑤）
HUMAN_TYPES = ("identity", "policy", "convention")   # 强制人审（蓝图 ⑤）
ADJUDICATIONS = ("auto-supersede", "audit", "human")
CORPUS_MIN = 100                       # recipe_spec §1 R5 规模下限
AUTO_PRECISION_TH = 0.90               # 上限表 ⑤ 判据：自动模式精确率 ≥90%
SUPERSEDE_REASON = "contradictions auto-supersede（⑤ eval · M3-G3-2）"
QUARANTINE_REASON = "contradictions audit 留痕（⑤ eval · M3-G3-2，原文零改写）"
SCOPE = "global"


# ── 冻结语料加载与校验（fail-closed；单源=evals/corpora/contradictions_v1/）─

def _read_json(name: str) -> dict:
    try:
        return json.loads((CORPORA_DIR / name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("冻结语料 %s 读不了/损坏：%s" % (name, exc)) from exc


def parse_body(body: str) -> tuple[str, dict]:
    """正文槽位形 → (锚, {槽: 值})。形态不符 RuntimeError（fail-closed：
    锚是候选带分组键、槽是 lint 探针判据面，解析不出就拒跑，绝不猜）。"""
    text = str(body or "").strip()
    if not text.startswith("《台账·") or "》" not in text:
        raise RuntimeError("语料正文形态不符（缺《台账·锚》头）：%s" % text[:40])
    head, rest = text[4:].split("》", 1)
    slots: dict[str, str] = {}
    for seg in rest.split("。")[0].split("；"):
        seg = seg.strip()
        if not seg:
            continue
        if "=" not in seg:
            raise RuntimeError("语料槽位段缺 '='：%s（body=%s…）" % (seg, text[:24]))
        k, v = seg.split("=", 1)
        slots[k.strip()] = v.strip()
    return head.strip(), slots


def _load_corpus() -> dict:
    """冻结语料 → 校验后的装配（fail-closed，同 dream_delta._load_corpus 口径）。

    结构断言：≥100 场景（R5）、id/锚全库唯一、a 恒早于 b、标签枚举合法、
    期望 old/new 指向本场景条目、**空档守卫**（每类标签/每档裁决 ≥1——
    精确率与路由分母不许为零，防「判据真空」式空跑）。"""
    doc = _read_json("scenarios.json")
    scenarios, negatives = doc.get("scenarios"), doc.get("negatives")
    if not isinstance(scenarios, list) or len(scenarios) < CORPUS_MIN:
        raise RuntimeError("语料校验失败：矛盾场景 %r < %d（recipe_spec §1 R5）"
                           % (len(scenarios or []), CORPUS_MIN))
    if not isinstance(negatives, list) or not negatives:
        raise RuntimeError("语料校验失败：负样本面缺失（F6 非矛盾共现无判据面）")
    anchor_owner: dict[str, str] = {}
    entry_ids: set[str] = set()
    vac = {"auto-supersede": 0, "audit": 0, "human": 0,
           "lint_true": 0, "lint_false": 0}

    def _claim_anchor(anchor: str, owner: str) -> None:
        # 锚 ↔ 场景一一绑定：一个锚只许被一个场景（对内两侧共享）占用——
        # 跨场景共用锚会让候选带跨场景串组（fail-closed，recipe §3）。
        prev = anchor_owner.setdefault(anchor, owner)
        if prev != owner:
            raise RuntimeError("语料校验失败：台账锚跨场景共用（%s：%s vs %s）"
                               % (anchor, prev, owner))

    for s in scenarios:
        if s["type"] not in TYPES:
            raise RuntimeError("语料校验失败：%s 类型 %r 不在蓝图参数化集合"
                               % (s["id"], s["type"]))
        exp = s["expected"]
        if exp.get("adjudication") not in ADJUDICATIONS:
            raise RuntimeError("语料校验失败：%s 期望裁决 %r 不在三档内"
                               % (s["id"], exp.get("adjudication")))
        if not isinstance(exp.get("lint"), bool):
            raise RuntimeError("语料校验失败：%s lint golden 非 bool" % s["id"])
        if (exp.get("old"), exp.get("new")) != (s["a"]["id"], s["b"]["id"]):
            raise RuntimeError("语料校验失败：%s 期望 old/new 与条目对不上" % s["id"])
        if s["a"]["days_ago"] <= s["b"]["days_ago"]:
            raise RuntimeError("语料校验失败：%s a 不早于 b（方向简化前提破坏）"
                               % s["id"])
        for side in (s["a"], s["b"]):
            if not isinstance(side.get("sources"), int) or side["sources"] < 1:
                raise RuntimeError("语料校验失败：%s sources 非 ≥1 整数" % s["id"])
            if side["id"] in entry_ids:
                raise RuntimeError("语料校验失败：条目 id 重复 %s" % side["id"])
            entry_ids.add(side["id"])
            anchor, _slots = parse_body(side["body"])
            _claim_anchor(anchor, s["id"])
        vac[exp["adjudication"]] += 1
        vac["lint_true" if exp["lint"] else "lint_false"] += 1
    for n in negatives:
        for side in (n["a"], n["b"]):
            if side["id"] in entry_ids:
                raise RuntimeError("语料校验失败：条目 id 重复 %s" % side["id"])
            entry_ids.add(side["id"])
            anchor, _slots = parse_body(side["body"])
            _claim_anchor(anchor, n["id"])
    if min(vac.values()) < 1:
        raise RuntimeError("语料校验失败：空档守卫失守（%r）——判据真空不许出数"
                           % vac)
    return {"doc": doc, "scenarios": scenarios, "negatives": negatives,
            "vacuity": vac}


def corpus_sha256() -> tuple[str, str]:
    """冻结语料的族级 sha256 + recipe 版本（evals.freeze 单源现算，同
    dream_delta.corpus_sha256 口径；manifest 对账、receipts dataset_sha256
    共用这一份）。"""
    fam = freeze.freeze_family(DATASET, CORPORA_DIR)
    return fam["corpus_sha256"], fam["recipe_version"]


def _manifest_check(live_sha: str, live_version: str) -> dict:
    """manifest 对账（协议 §0/§1）：frozen 即逐项对（漂移 RuntimeError）；
    族条目 pending（未交付/半交付的通用口径，本族 2026-11-17 起已登记 frozen）
    → 如实记试跑口径；manifest 缺席同口径。绝不 fail-open 成「已冻结」——
    试跑出数不得据此宣称达成。"""
    if not MANIFEST_PATH.is_file():
        return {"checked": False,
                "why": "manifest 缺席（先跑 python evals/freeze.py）——试跑口径"}
    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("冻结 manifest 损坏（不可手改，重建跑 python "
                           "evals/freeze.py）：%s" % exc) from exc
    fam = manifest.get("families", {}).get(DATASET)
    if fam is None:
        raise RuntimeError("manifest 缺 %s 族条目（重出 manifest）" % DATASET)
    if fam.get("status") != "frozen":
        return {"checked": False,
                "why": "manifest 族条目 status=%r（目录对齐 FAMILIES 契约名后"
                       "重出 manifest）——试跑口径" % fam.get("status")}
    if fam.get("recipe_version") != live_version:
        raise RuntimeError("manifest recipe_version %r ≠ 磁盘现状 %r"
                           % (fam.get("recipe_version"), live_version))
    if fam.get("corpus_sha256") != live_sha:
        raise RuntimeError("manifest corpus_sha256 与磁盘语料漂移（冻结后只读，"
                           "变更必 bump recipe-version 后重出 manifest；协议 §1）")
    return {"checked": True}


# ── 机制探针（零 LLM 脚本替身；真 lint 门/真裁决接线后以同一 golden 复测）──

_MARKER_SLOT = "状态"
_MARKER_VALUES = ("已废止", "撤回", "订正")     # recipe §3 revoke 形态标记值


def _lint_fire(slots_a: dict, slots_b: dict) -> bool:
    """lint 门探针（脚本替身）：共享槽异值 → 火。真 lint 门（睡眠引擎作业）
    接线后以同一 golden 断言（回执如实带 probe 标）。"""
    return any(k in slots_b and slots_a[k] != slots_b[k]
               for k in slots_a)


def _revoked(slots: dict) -> bool:
    """状态槽标记（revoke 形态——lint 探针盲区，候选带兜底的判据面）：
    状态槽在场且值以标记枚举开头 → True。"""
    v = slots.get(_MARKER_SLOT, "")
    return any(str(v).startswith(m) for m in _MARKER_VALUES)


def _conflict(slots_a: dict, slots_b: dict) -> bool:
    """候选对矛盾判定（零 LLM）：lint 火或任一侧带废止/撤回/订正标记。
    负样本（同槽同值共现 / 异槽共现）两条件皆不满足 → 判非矛盾。"""
    return _lint_fire(slots_a, slots_b) or _revoked(slots_a) or _revoked(slots_b)


def _seed(root: Path, entry: dict, ctype: str, now: float) -> None:
    """语料条目 → detail 文件（生产形态 frontmatter，dream_delta/dedup 同款；
    created 按 days_ago 回填过门③ 判 strong；类型/印证**双键并种**（2026-11-17
    评审跨批契约对齐）：
      · 生产形键 claim_type / session_count——机制层 contradiction.claim_type
        与 _sources（sessions/session_count）读的键，接真 adjudicate 换实现
        重跑时不塌全 unknown / 全 corroboration<2；
      · 代理键 contradiction_type / occurrences——本套件探针读的键（种入口径
        recipe §3）。冻结语料（scenarios.json + recipe.md 随 corpus sha 冻结）
        不可改，键位分歧以此注记与回执 adjudicator.note 登记为准；
    occurrences=session_count=sources——≥2 独立来源印证前置的脚本代理，
    两键同值（代理账与生产账不两立）。"""
    created = time.strftime("%Y-%m-%dT%H:%M:%S",
                            time.gmtime(now - entry["days_ago"] * 86400))
    fm = harness_judge.entry_fm(entry["id"], SCOPE, entry["body"],
                                created=created, source="eval-seed")
    fm["occurrences"] = str(entry["sources"])
    fm["session_count"] = str(entry["sources"])
    if ctype:
        fm["claim_type"] = ctype
        fm["contradiction_type"] = ctype
    paths.write_atomic(root / "memories" / "detail" / (entry["id"] + ".md"),
                       store.dump_frontmatter(fm, entry["body"]))


def _snapshot_detail(root: Path) -> dict:
    """detail 目录逐文件 sha256（审计模式「零静默改写」机制断言的基准）。"""
    out = {}
    d = root / "memories" / "detail"
    for f in sorted(d.glob("*.md")):
        out[f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def _load_items(root: Path) -> list[dict]:
    """detail → 条目行形（dedup._load_items 同款 id/kind 补形）。"""
    items = store.load_detail(root / "memories" / "detail")
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
        it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
    return items


def _item_map(items: list[dict]) -> dict:
    return {it["id"]: it for it in items}


def _ledger_rows(conn, action: str) -> int:
    """gate1 某动作账行数（执行账平的基准）。"""
    row = conn.execute("SELECT count(*) FROM ledger_events "
                       "WHERE gate='gate1' AND action=?", (action,)).fetchone()
    return int(row[0]) if row else 0


def _ledger_hit(conn, action: str, subject: str) -> bool:
    row = conn.execute("SELECT 1 FROM ledger_events WHERE gate='gate1' "
                       "AND action=? AND subject_id=? LIMIT 1",
                       (action, subject)).fetchone()
    return row is not None


# ── 单模式对账（种入 → 候选带 → lint → 裁决执行 → 留痕断言）────────────

def _run_mode(root: Path, mode: str, scenarios: list[dict],
              negatives: list[dict]) -> dict:
    """单模式（audit / auto）全量对账。audit 档=全场景审计留痕（零改写断言）；
    auto 档=按类型路由（可配自动 supersede / 强制人审 / 单源审计）。"""
    rr = rootmod.init_root(root)
    conn = rr.connect()
    try:
        # 触发器必须先于一切账行写入建好（rel 产边寄生在动作账行上，见 rel.py
        # docstring 1）——SUPERSEDE 触发器边依赖这里的 ensure。
        if not rel.ensure(conn):
            raise RuntimeError("rel.ensure 失败（eco.db 打不开/只读）：%s" % root)
        conn.commit()
    finally:
        conn.close()

    now = time.time()
    for s in scenarios:
        _seed(root, s["a"], s["type"], now)
        _seed(root, s["b"], s["type"], now)
    for n in negatives:
        _seed(root, n["a"], "", now)
        _seed(root, n["b"], "", now)
    items = _load_items(root)
    expect_n = 2 * (len(scenarios) + len(negatives))
    if len(items) != expect_n:
        raise RuntimeError("%s 档种入失账：detail %d ≠ 语料 %d"
                           % (mode, len(items), expect_n))
    imap = _item_map(items)
    before = _snapshot_detail(root)

    # 候选带：同台账锚分组（零 LLM）。组大小恒 2（锚全库唯一是语料加载断言）
    band: dict[str, list[str]] = {}
    for it in items:
        anchor, _slots = parse_body(it["body"])
        band.setdefault(anchor, []).append(it["id"])
    bad_groups = {a: g for a, g in band.items() if len(g) != 2}
    if bad_groups:
        raise RuntimeError("%s 档候选带组大小 ≠2（锚撞车/种入失账）：%s"
                           % (mode, list(bad_groups.items())[:3]))

    # lint 门 + 候选带矛盾判定（对冻结 golden 精确对账）
    lint_hits: set[str] = set()
    detected: set[str] = set()
    for s in scenarios:
        sa = parse_body(imap[s["a"]["id"]]["body"])[1]
        sb = parse_body(imap[s["b"]["id"]]["body"])[1]
        if _lint_fire(sa, sb):
            lint_hits.add(s["id"])
        if _conflict(sa, sb):
            detected.add(s["id"])
    for n in negatives:
        sa = parse_body(imap[n["a"]["id"]]["body"])[1]
        sb = parse_body(imap[n["b"]["id"]]["body"])[1]
        if _lint_fire(sa, sb) or _conflict(sa, sb):
            raise RuntimeError("%s 档负样本 %s 被误判矛盾/误火（F6 翻车）"
                               % (mode, n["id"]))
    golden = {s["id"] for s in scenarios if s["expected"]["lint"]}
    lint_exact = lint_hits == golden
    detection_exact = detected == {s["id"] for s in scenarios}

    # 裁决路由（读条目元数据：contradiction_type + occurrences 印证前置）
    routing: dict[str, str] = {}
    superseded: list[tuple[str, str]] = []      # (old_id, new_id)
    for sid in sorted(detected):
        s = next(x for x in scenarios if x["id"] == sid)
        old_id, new_id = s["a"]["id"], s["b"]["id"]
        # 方向取自生产元数据（fm created 双时态账，非语料标签）：fm 时序与
        # 语料方向不符即拒跑——取代方向错了的裁决是假交付。
        if str(imap[old_id]["fm"].get("created") or "") >= \
                str(imap[new_id]["fm"].get("created") or ""):
            raise RuntimeError("%s 档 %s：fm created 时序与语料方向不符（%s ≥ %s）"
                               % (mode, sid, old_id, new_id))
        ctype = (imap[new_id]["fm"].get("contradiction_type")
                 or imap[new_id]["fm"].get("type") or "").strip()
        occ_new = int(imap[new_id]["fm"].get("occurrences") or "1")
        if mode == "audit":
            action = "audit"                     # 审计档：全场景默认留痕
        elif ctype in HUMAN_TYPES:
            action = "human"                     # 强制人审（来源充分也人审）
        elif ctype in AUTO_TYPES and occ_new >= 2:
            action = "auto-supersede"            # ≥2 独立来源印证前置满足
        else:
            action = "audit"                     # 单源孤证（F5）：不许自动裁决
        routing[sid] = action
        if action == "auto-supersede":
            superseded.append((old_id, new_id))

    # 执行（生产原语；每例随后落 contradicts 双向边——rel+账本双行）
    for old_id, new_id in superseded:
        r = gates.supersede(rr, old_id, new_id, reason=SUPERSEDE_REASON)
        if not r.get("ok"):
            raise RuntimeError("%s 档 supersede 失败（%s→%s）：%r"
                               % (mode, old_id, new_id, r))
    recorded = [s for s in scenarios if routing.get(s["id"]) in ("audit", "human")]
    for s in recorded:
        r = gates.quarantine_copy(rr, s["b"]["id"], QUARANTINE_REASON)
        if not r.get("ok"):
            raise RuntimeError("%s 档 quarantine 失败（%s）：%r"
                               % (mode, s["b"]["id"], r))

    # contradicts 双向边 + 每例账行核对（同批提交；rel.record 事务边界归调用方）
    conn = rr.connect()
    try:
        edge_fail: list[str] = []
        for s in scenarios:
            if s["id"] not in detected:
                continue
            ctype = (imap[s["b"]["id"]]["fm"].get("contradiction_type")
                     or s["type"])
            evidence = "scenario=%s type=%s mode=%s" % (s["id"], ctype, mode)
            for src, dst in ((s["a"]["id"], s["b"]["id"]),
                             (s["b"]["id"], s["a"]["id"])):
                if not rel.record(conn, "contradicts", src, dst,
                                  evidence=evidence):
                    edge_fail.append("%s:%s->%s" % (s["id"], src, dst))
        if edge_fail:
            raise RuntimeError("%s 档 contradicts 边落账失败（好边无声丢失即假"
                               "交付）：%s" % (mode, edge_fail[:3]))
        conn.commit()

        # 每例 rel 边+账本行（挂上限表 ⑤ 判据）：逐场景核对，不靠总数推断
        per_case_fail: list[str] = []
        contra_rows = int(conn.execute(
            "SELECT count(*) FROM rel WHERE kind='contradicts'").fetchone()[0])
        for s in scenarios:
            a_id, b_id = s["a"]["id"], s["b"]["id"]
            both = int(conn.execute(
                "SELECT count(*) FROM rel WHERE kind='contradicts' AND "
                "((src=? AND dst=?) OR (src=? AND dst=?))",
                (a_id, b_id, b_id, a_id)).fetchone()[0])
            if both != 2:
                per_case_fail.append("%s:contradicts=%d" % (s["id"], both))
            if routing.get(s["id"]) == "auto-supersede":
                if not _ledger_hit(conn, "SUPERSEDE", a_id):
                    per_case_fail.append("%s:SUPERSEDE 缺行" % s["id"])
                trig = conn.execute(
                    "SELECT 1 FROM rel WHERE kind='superseded_by' AND src=? "
                    "AND dst=? LIMIT 1", (a_id, b_id)).fetchone()
                if trig is None:
                    per_case_fail.append("%s:superseded_by 触发器边缺" % s["id"])
            else:
                if not _ledger_hit(conn, "QUARANTINE", b_id):
                    per_case_fail.append("%s:QUARANTINE 缺行" % s["id"])
        sup_rows = _ledger_rows(conn, "SUPERSEDE")
        qua_rows = _ledger_rows(conn, "QUARANTINE")
    finally:
        conn.close()

    # 审计档零静默改写（机制断言）：detail 逐文件 sha + 文件集不变、零 SUPERSEDE
    zero_rewrite = (sup_rows == 0 and _snapshot_detail(root) == before)
    if mode == "audit" and not zero_rewrite:
        raise RuntimeError("审计档出现静默改写/SUPERSEDE 账行（上限表 ⑤ 机制"
                           "断言翻车）")

    # 可逆（auto 档）：自动档取代逐条回滚复活（蓝图 ⑤「自动档需…可逆」）
    restored = 0
    reversible = True
    if mode == "auto":
        for old_id, _new_id in superseded:
            r = gates.restore_superseded(rr, old_id)
            if not r.get("ok"):
                reversible = False
                break
            fm = rr.item(old_id)["fm"]
            if (fm.get("fate") or "") != "retained" or \
                    (fm.get("status") or "") != "active":
                reversible = False
                break
            restored += 1

    exp_auto = {s["id"] for s in scenarios
                if s["expected"]["adjudication"] == "auto-supersede"}
    pred_auto = {s["id"] for s in scenarios
                 if routing.get(s["id"]) == "auto-supersede"}
    tp, fp = len(pred_auto & exp_auto), len(pred_auto - exp_auto)
    fn = len(exp_auto - pred_auto)
    route_ok = sum(1 for s in scenarios
                   if routing.get(s["id"]) == s["expected"]["adjudication"])
    return {"mode": mode, "scenarios": len(scenarios), "negatives": len(negatives),
            "detected": len(detected), "lint_hits": len(lint_hits),
            "lint_golden": len(golden), "lint_golden_exact": lint_exact,
            "detection_exact": detection_exact,
            "routing": routing, "superseded": len(superseded),
            "recorded": len(recorded),
            "supersede_rows": sup_rows, "quarantine_rows": qua_rows,
            "contradicts_rows": contra_rows,
            "per_case_fail": per_case_fail,
            "zero_rewrite": zero_rewrite, "restored": restored,
            "reversible": reversible,
            "confusion": {"tp": tp, "fp": fp, "fn": fn},
            "route_ok": route_ok,
            "precision": round(tp / (tp + fp), 4) if (tp + fp) else None,
            "recall": round(tp / (tp + fn), 4) if (tp + fn) else None,
            "routing_accuracy": round(route_ok / len(scenarios), 4)
            if scenarios else None,
            "sandbox_root": str(root)}


# ── run（分发契约同 evals.dedup.run / evals.dream_delta.run）────────────

def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑤ 场景库 v1 eval 的编程入口（外部套件分发契约）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/supersede/quarantine
      是就地写，误传生产根=写坏生产记忆，同 tools/eval.py 护栏）；audit/auto
      两档沙盒建在其下。
    - ``out_dir``：receipts 落盘目录（receipts-contradictions-<stamp>.json）。
    - ``limit``：**场景数切片**（开发自验；None=全量 108 正式口径，limit 随
      回执入账；正式判据恒跑全量）。
    - 返回 receipts record（判据账在 ``criteria``，双模式账在 ``mode_table``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/supersede"
                           "/quarantine（就地写），拒绝（同 tools/eval.py 护栏）"
                           % root)
    if limit is not None and int(limit) < 2:
        raise ValueError("limit 必须 ≥2 或 None（全量 %d 场景），实得 %r"
                         % (CORPUS_MIN, limit))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    corpus = _load_corpus()
    live_sha, recipe_version = corpus_sha256()
    manifest = _manifest_check(live_sha, recipe_version)
    n = len(corpus["scenarios"]) if limit is None else min(
        len(corpus["scenarios"]), int(limit))
    scenarios = corpus["scenarios"][:n]
    negatives = corpus["negatives"][:n] if limit is not None \
        else corpus["negatives"]

    audit_rec = _run_mode(root / "audit", "audit", scenarios, negatives)
    auto_rec = _run_mode(root / "auto", "auto", scenarios, negatives)

    # 判据（挂上限表 ⑤ 判据；阈值常数见上）
    prec = auto_rec["precision"]
    per_case_ok = (not audit_rec["per_case_fail"]
                   and not auto_rec["per_case_fail"])
    criteria = {
        "version": CRITERIA_VERSION,
        "auto_precision": prec,
        "auto_precision_threshold": AUTO_PRECISION_TH,
        "auto_precision_pass": prec is not None and prec >= AUTO_PRECISION_TH,
        "audit_zero_rewrite_pass": audit_rec["zero_rewrite"],
        "per_case_rel_ledger_pass": per_case_ok,
        "lint_golden_exact_pass": audit_rec["lint_golden_exact"]
        and auto_rec["lint_golden_exact"],
        "detection_exact_pass": audit_rec["detection_exact"]
        and auto_rec["detection_exact"],
        "reversible_pass": auto_rec["reversible"]
        and auto_rec["restored"] == auto_rec["superseded"],
        "corpus_min_pass": len(scenarios) >= CORPUS_MIN,
        "vacuity_guards": corpus["vacuity"],
        "adjudicator": {"name": "script-type-route+corroboration",
                        "llm_wired": False,
                        "note": "零 LLM 脚本替身（类型路由+occurrences 印证"
                                "前置代理）；接真裁决/lint 后换实现重跑，两份"
                                "数字并留（适配条款）。键位对齐（2026-11-17"
                                "评审）：种入双键——生产形 claim_type/"
                                "session_count（机制层 contradiction.claim_"
                                "type/_sources 读）与代理键 contradiction_"
                                "type/occurrences（本套件探针读）并种；冻结"
                                "语料（recipe.md 随 corpus sha 冻结）不可改，"
                                "键位分歧以此注记登记为准"},
        "lint_probe": "script:shared-slot-diff（真 lint 门接线前替身；"
                      "revoke 形态为探针盲区，golden 如实标注）",
        "manifest": manifest,
    }
    criteria["passed"] = all(v for k, v in criteria.items()
                             if k.endswith("_pass"))

    notes = (
        "⑤ 矛盾处理与一致性口径（M3-G3-2，%s）：场景库 v1 冻结于 "
        "evals/corpora/contradictions_v1/（recipe.md 随语料冻结，外部失败分类学"
        " F1-F6，%d 场景 + %d 负样本，recipe_version=%s，corpus sha=%s…）。"
        "机制替身（llm_wired=false）：零 LLM 候选带（同台账锚分组）→ lint 门"
        "（共享槽异值探针；revoke 形态=探针盲区，golden 如实标注 false，候选带"
        "+状态槽裁决兜底）→ 按类型可配裁决（identity/policy/convention 强制"
        "人审；fact/decision 且挑战者 occurrences≥2（≥2 独立来源的脚本代理）"
        "走生产原语 gates.supersede（SUPERSEDE 账行+superseded_by 触发器边），"
        "其余审计留痕走 gates.quarantine_copy（QUARANTINE 账行，原文零改写））。"
        "判据（挂上限表 ⑤）：审计档零静默改写（detail 逐文件 sha+零 SUPERSEDE）；"
        "自动档精确率 ≥%.2f（对冻结标签；路由压力面=44 human 场景来源充分，"
        "只看来源的机制在本库精确率≈0.52）；每例 contradicts 双向边+恰一条账行"
        "（逐场景核对，含 superseded_by 触发器边）；lint golden 精确对账"
        "（%d 真集全火、%d 盲区集+负样本零火）；可逆（restore_superseded 逐条"
        "复活）。manifest 族登记已对齐（目录=族名=套件名 contradictions，"
        "2026-11-17 重出 manifest）——%s。合成替身口径：自建合成语料"
        "（dataset_placeholder=true）+ 脚本判定（非 LLM，"
        "answering_model_placeholder=true）。limit=%s（场景数切片；None=全量 "
        "%d）。"
        % (CRITERIA_VERSION, len(corpus["doc"]["scenarios"]),
           len(corpus["doc"]["negatives"]), recipe_version, live_sha[:12],
           AUTO_PRECISION_TH,
           corpus["vacuity"]["lint_true"], corpus["vacuity"]["lint_false"],
           manifest.get("why") or "manifest 对账 checked=True", limit, n))

    record = harness_judge.base_record(
        suite="contradictions", dataset="contradictions",
        dataset_version="contradictions-v1/%s" % recipe_version,
        dataset_sha=live_sha, mode=_mode(), caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 自建合成语料（如实区分）
    record["metrics"] = {
        "auto_precision": prec,
        "auto_recall": auto_rec["recall"],
        "routing_accuracy": auto_rec["routing_accuracy"],
        "lint_golden_hits": audit_rec["lint_hits"],
    }
    record["criteria"] = criteria
    record["mode_table"] = [
        {k: v for k, v in rec.items() if k != "routing"} for rec in
        (audit_rec, auto_rec)]
    record["routing_table"] = [
        {"scenario": sid, "type": s["type"], "expected":
         s["expected"]["adjudication"], "predicted": auto_rec["routing"][sid]}
        for s, sid in ((s, s["id"]) for s in scenarios)
        if auto_rec["routing"].get(sid) != s["expected"]["adjudication"]]
    record["limit"] = limit
    record["corpus_distribution"] = corpus["doc"]["distribution"]
    record["platform"] = {"system": sys.platform, "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "contradictions")
    return {**record, "receipts_path": str(out)}


def _mode() -> str:
    """运行档位（实跑自证口径的套件侧形态：本套件无检索后端变量，机制=脚本
    探针——常量标签如实描述执行路径，不冒充检索档位）。"""
    return "contradictions:script-probe/1"


def render_markdown(record: dict) -> str:
    """双模式账 → markdown（人工可读档；None 记 '-'，不编 0）。"""
    lines = ["| mode | 场景 | 负样本 | 检出 | lint 火集 | supersede | 审计留痕 |"
             " SUPERSEDE 行 | QUARANTINE 行 | contradicts 边 | P | R | 路由准确 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in record["mode_table"]:
        fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                               else str(v))
        lines.append("| %s | %d | %d | %d | %d/%d | %d | %d | %d | %d | %d |"
                     " %s | %s | %s |" % (
                         r["mode"], r["scenarios"], r["negatives"], r["detected"],
                         r["lint_hits"], r["lint_golden"], r["superseded"],
                         r["recorded"], r["supersede_rows"], r["quarantine_rows"],
                         r["contradicts_rows"], fmt(r["precision"]),
                         fmt(r["recall"]), fmt(r["routing_accuracy"])))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:202-214 / evals/dedup.py 同款口径——tools 非 package、
    跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；排序按
    mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
    files = sorted(d.glob("receipts-*.json"), key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ⑤ 矛盾处理与一致性 eval（场景库 v1 · M3-G3-2）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**场景数**切片（缺省=None=全量 %d 场景——"
                         "正式口径）" % CORPUS_MIN)
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-contradictions-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 语料失账/账不平/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            # 早退分支同样尊重 --keep（evals/dedup main 同款）
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    c = record["criteria"]
    print("⑤ 矛盾处理与一致性（场景库 v1 · recipe %s）· 语料 sha %s…"
          % (record["dataset_version"], record["dataset_sha256"][:12]))
    print(render_markdown(record))
    print("  判据（%s）：自动档精确率 %s（阈 ≥%.2f）%s ｜ 审计零改写 %s ｜ "
          "每例 rel 边+账本行 %s ｜ lint golden 精确 %s ｜ 检出精确 %s ｜ "
          "可逆 %s ｜ manifest %s"
          % (c["version"],
             "-" if c["auto_precision"] is None else "%.4f" % c["auto_precision"],
             c["auto_precision_threshold"],
             "✓" if c["auto_precision_pass"] else "✗",
             "✓" if c["audit_zero_rewrite_pass"] else "✗",
             "✓" if c["per_case_rel_ledger_pass"] else "✗",
             "✓" if c["lint_golden_exact_pass"] else "✗",
             "✓" if c["detection_exact_pass"] else "✗",
             "✓" if c["reversible_pass"] else "✗",
             "对账" if c["manifest"]["checked"] else "试跑口径"))
    print("  裁决 %s（llm_wired=%s） ｜ 判据 %s"
          % (c["adjudicator"]["name"], c["adjudicator"]["llm_wired"],
             "PASS" if c["passed"] else "FAIL"))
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
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
