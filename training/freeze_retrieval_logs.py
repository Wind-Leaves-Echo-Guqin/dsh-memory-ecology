#!/usr/bin/env python3
"""freeze_retrieval_logs —— ㉛ 训练数据冻结：**真源蒸馏** + MANIFEST 对账
（M7-G4-2 重做版；蓝图 §4 ㉛ / 上限表·㉛）。

**v1→v2（用户裁决重做，2026-11-24）**：v1 的合成替身语料被判据面否决——标签
与特征同源生成（相关级=生成器语义真值，而 age 特征正来自同一生成函数），
模型考的是「生成函数可逆性」不是检索质量；nDCG@5=1.0、merge/keep 精确率
=1.0 的满分顶格是数据面造假的红旗，placeholder 语料不许承载 ㉛ 的量化验收
行。v2 把考场换成真的：

  · ranker 真源 = **LongMemEval-S cleaned**（pinned，MIT；
    evals/datasets/audit_batch1.md §1 一批审计钉定）——真实问题 × 真实
    haystack 会话 × 官方金证据标注。蒸馏器以**生产 retrieve.search 实跑**
    产检索日志（query→基线名次，hybrid FTS+scan RRF），相关级=金证据
    session（官方标注，非本方生成）——「检索日志蒸馏」的实体形态。
  · decider 真源 = **冻结审计语料两族**（evals/freeze_protocol.md 冻结纪
    律，字面量直书、冻结标签、零生成器自由度）：⑤ contradictions
    scenarios.json（108 判例带冻结裁决标签 auto-supersede/audit/human +
    24 负样本，M3-G3-2）+ ⑧ dream-delta rich.json（canonical/复述组=重复
    面、filler=无关共现面，M3-G1-2）——「账本标注蒸馏」的实体形态。

**蒸馏形态（体量纪律，如实声明）**：ranker 冻结**特征行**——每查询一行
``{"kind":"query", baseline/pool/rel/feats}``（特征实现单源 =
training/train_ranker.featurize——蒸馏器调用与 recipe 同一实现，禁分叉；
正文**不入**冻结档——真源正文由 pinned 语料按 sha256 锚定复得，复训三件
齐：特征实现+选题规则+pinned sha，MANIFEST 全登记）；decider 冻结**原始
对**——真源语料本就在仓且体量小，保留全文可人工审计。heldout 按题/按锚
切分，训练面不可见。

**零随机自由度**：选题=非 abstention 题按语料原序、heldout=每第 3 题；
判例/重复组切分同理（下述常数）——同输入恒同语料，逐字节可复现。评测量钟
冻结在 NOW_ANCHOR（新近度特征确定性——不随跑评日期漂移）。

CLI：
  python training/freeze_retrieval_logs.py            # 重冻结（需 pinned
                                                      # 真源在盘；校验与既有
                                                      # MANIFEST 逐字节一致）
  python training/freeze_retrieval_logs.py --check    # 只校验不写（离线可跑）
  python training/freeze_retrieval_logs.py --force    # 语义改动后强推新 MANIFEST

evals/model_tiers.py 启动即 verify（sha 不对/文件缺 → RuntimeError 拒跑；
重冻结是显式 --force 的决定——评测面对仓内语料零副作用）。
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from memory_ecology import paths as _paths  # noqa: E402

DATA_DIR = HERE / "data"

# ── 冻结常数（改任一 = 语义改动 = --force 重冻结 + MANIFEST version bump）──

FREEZE_VERSION = "model-tiers-distill/3"
NOW_ANCHOR = "2026-11-23T00:00:00"    # 评测量钟冻结点（新近度特征基准）
RANKER_HELDOUT_EVERY = 3              # 题切分：非 abstention 题原序，i%3==0 → heldout
DECIDER_HELDOUT_EVERY = 3             # ⑤ 判例切分：场景原序，i%3==0 → heldout
# ⑧ 重复组切分：组名排序后 i%3==0 → heldout（组内成员不跨 split）
DECIDER_GROUP_OFFSET = 3
DATA_FILES = ("ranker_train.jsonl", "ranker_heldout.jsonl",
              "decider_train.jsonl", "decider_heldout.jsonl")
_CONTRA_SRC = REPO / "evals" / "corpora" / "contradictions" / "scenarios.json"
_DREAM_SRC = REPO / "evals" / "corpora" / "dream-delta" / "rich.json"
_CORPORA_MANIFEST = REPO / "evals" / "corpora" / "manifest.json"


# ── 真源锚定（fail-closed：真源漂移不出训练面）────────────────────────

def _sha_of(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _check_frozen_family(manifest: dict, family: str, path: Path) -> None:
    """真源语料必须与 corpora manifest 的冻结账一致（协议 §1 冻结纪律）。"""
    fam = (manifest.get("families") or {}).get(family) or {}
    if fam.get("status") != "frozen":
        raise RuntimeError("%s 语料 manifest status=%r 非 frozen——冻结协议 "
                           "未达，不出训练数据" % (family, fam.get("status")))
    pin = {f["path"]: f["sha256"] for f in fam.get("files") or []}
    # manifest 的 files[].path 相对族目录（evals/corpora/<族名>/）
    if pin.get(path.name) != _sha_of(path):
        raise RuntimeError("%s/%s 与 corpora manifest sha256 不符（冻结面漂移）"
                           % (family, path.name))


def _require_sources() -> dict:
    """真源在盘且锚定 → {"longmemeval": Path, "contradictions": dict,
    "dream_delta": dict}。LongMemEval 走 ① 套件同一 pinned 校验面（sha 不符
    → 下载指引，绝不拿未校验语料出数）；两族语料对 corpora manifest 复核。"""
    from evals import longmemeval
    data = longmemeval.require_data()          # pinned：size+sha256 fail-closed
    corpus_manifest = json.loads(_CORPORA_MANIFEST.read_text(encoding="utf-8"))
    _check_frozen_family(corpus_manifest, "contradictions", _CONTRA_SRC)
    _check_frozen_family(corpus_manifest, "dream-delta", _DREAM_SRC)
    return {"longmemeval": longmemeval.load_questions(),
            "longmemeval_sha": _sha_of(data["corpus"]),
            "contradictions": json.loads(
                _CONTRA_SRC.read_text(encoding="utf-8")),
            "dream_delta": json.loads(_DREAM_SRC.read_text(encoding="utf-8")),
            "contradictions_sha": _sha_of(_CONTRA_SRC),
            "dream_sha": _sha_of(_DREAM_SRC)}


# ── ranker 蒸馏（检索日志实跑 → 特征行）──────────────────────────────

def _lme_items(qi: int, q: dict) -> list[dict]:
    """题 haystack → entry 形（evals/longmemeval.seed 同款规则：id=lme<qi>-sid、
    正文=[日期]\n逐轮对话、created=会话日期；题内 sid 重复加 -rN 后缀）。
    实现单源纪律：正文/命名规则与 ① 套件一致，漂移即检索宇宙漂移。"""
    from evals import harness_judge
    items, seen = [], {}
    for sid, date, session in zip(q["haystack_session_ids"],
                                  q["haystack_dates"], q["haystack_sessions"]):
        seen[sid] = seen.get(sid, 0) + 1
        eid = "lme%04d-%s" % (qi, sid) if seen[sid] == 1 \
            else "lme%04d-%s-r%d" % (qi, sid, seen[sid])
        items.append({
            "id": eid, "name": eid,
            "fm": {"id": eid, "created": "%sT12:00:00" % date},
            "body": "[%s]\n%s" % (date, harness_judge.render_dialogue(session)),
            "status": "active", "scope": q["question_id"], "type": "semantic"})
    return items


def distill_ranker(sources: dict) -> tuple[list[dict], list[dict], str]:
    """LongMemEval-S → (train_rows, heldout_rows, backend)。

    每非 abstention 题（官方口径：_abs 指涉不存在事件、无 ground truth）：
    生产 retrieve.search 实跑 → 基线名次（检索日志）；池=基线 top-POOL ∪
    全部金证据（重排不救 recall，lift 归因于排序）；rel=金证据 2、其余 0
    （官方标注）；feats=featurize_query（训练 recipe 特征面）。切分按题：
    i%RANKER_HELDOUT_EVERY==0 → heldout（训练面不可见）。"""
    from memory_ecology import fts_index
    from training import train_ranker   # 延迟 import：train_ranker 顶层反向
    # import 本模块（数据面），函数体内互引不成环。
    rows = {"train": [], "heldout": []}
    backend = ""
    conn = None
    qi = -1
    for q in sources["longmemeval"]:
        if q["question_id"].endswith("_abs"):
            continue
        qi += 1
        items = _lme_items(qi, q)
        if conn is None:
            conn = _fts_conn(items)
        else:
            fts_index.rebuild(conn, [{"id": it["id"], "kind": "semantic",
                                      "scope": it["scope"], "body": it["body"]}
                                     for it in items])
        rel = {"lme%04d-%s" % (qi, s): 2 for s in q["answer_session_ids"]}
        fr = train_ranker.featurize(items, q["question"], rel, conn)
        backend = fr["backend"] or backend
        rows["heldout" if qi % RANKER_HELDOUT_EVERY == 0 else "train"].append({
            "kind": "query", "qid": q["question_id"],
            "qtype": q["question_type"], "question": q["question"],
            "baseline": fr["baseline"], "pool": fr["pool"], "rel": rel,
            "feats": {p: [round(v, 9) for v in fr["feats"][p]]
                      for p in fr["pool"]}})
    if conn is not None:
        conn.close()
    if not rows["train"] or not rows["heldout"]:
        raise RuntimeError("ranker 蒸馏空 split（真源失账？）")
    return rows["train"], rows["heldout"], backend


def _fts_conn(items: list[dict]):
    """内存 FTS 连接（蒸馏语境）：:memory: 建虚表+重建——基线走生产 hybrid
    路径（fts+scan RRF 融合）而非 scan 降级档。"""
    import sqlite3
    from memory_ecology import fts_index
    conn = sqlite3.connect(":memory:")
    fts_index.ensure(conn)
    fts_index.rebuild(conn, [{"id": it["id"], "kind": "semantic",
                              "scope": it["scope"], "body": it["body"]}
                             for it in items])
    return conn


# ── decider 蒸馏（冻结审计语料 → 原始对）──────────────────────────────

def _fm_entry(src: dict, ctype: str | None = None) -> dict:
    """⑤ 语料条目 → 生产读回形 fm（evals/contradictions.py 种入口径同款：
    created=NOW_ANCHOR-days_ago 回填、occurrences=session_count=sources 双键
    ——≥2 独立来源印证前置的脚本代理、claim_type=场景 type 双键并种；负样
    本无 type，claim_type 不种——不虚构）。"""
    created = (_paths.parse_ts(NOW_ANCHOR)
               - datetime.timedelta(days=src["days_ago"]))
    fm = {"created": created.strftime("%Y-%m-%dT%H:%M:%S"),
          "occurrences": str(src["sources"]),
          "session_count": str(src["sources"])}
    if ctype:
        fm["claim_type"] = ctype
    return fm


def distill_decider(sources: dict) -> tuple[list[dict], list[dict]]:
    """⑤+⑧ 冻结审计语料 → (train_pairs, heldout_pairs)。

    三类映射（标签=冻结裁决语义，非本方生成）：
      · conflict（→ supersede）：⑤ 判例 expected.adjudication=auto-supersede
        （fact/decision ∧ 挑战者 ≥2 独立来源）；
      · keep（→ 审计不动/路由人审）：⑤ audit（单源孤证，F5）∧ human
        （identity/policy/convention 强制人审）∧ 异槽共现负样本（非矛盾）；
      · merge（→ fold）：⑤ 同值共现负样本（复述对）∧ ⑧ canonical×复述成员
        （重复面——重复组切分同题纪律：组内不跨 split）。
    ⑧ filler 无关共现对（词面高度相似、实体零关联——lint 误报即翻车的现实
    面）入 keep。"""
    sc = sources["contradictions"]
    pairs = []

    def add(pid: str, label: str, a: dict, b: dict, fm_a: dict, fm_b: dict):
        pairs.append({"pid": pid, "label": label,
                      "a": {"id": a["id"], "body": a["body"], "fm": fm_a},
                      "b": {"id": b["id"], "body": b["body"], "fm": fm_b}})

    for s in sc["scenarios"]:
        exp = s["expected"]
        label = "conflict" if exp["adjudication"] == "auto-supersede" else "keep"
        # type 挂在场景级（⑤ recipe §3），双侧同型并种
        fm_a, fm_b = _fm_entry(s["a"], s.get("type")), _fm_entry(s["b"],
                                                                 s.get("type"))
        add(s["id"], label, s["a"], s["b"], fm_a, fm_b)
    for n in sc["negatives"]:
        # 同文共现=复述（→fold）；异槽共现=非矛盾（→keep）。判定读正文同文
        # 性（语料构造规则 §3 的 F6 两形态），零本方自由度。
        label = "merge" if n["a"]["body"] == n["b"]["body"] else "keep"
        add(n["id"], label, n["a"], n["b"],
            _fm_entry(n["a"]), _fm_entry(n["b"]))

    dream = sources["dream_delta"]
    by_group: dict[str, list] = {}
    for e in dream["entries"]:
        if e.get("dup_group"):
            by_group.setdefault(e["dup_group"], []).append(e)
    groups = sorted(by_group)
    held_groups = {g for i, g in enumerate(groups)
                   if i % DECIDER_GROUP_OFFSET == 0}
    for g in groups:
        canon = [e for e in by_group[g] if e.get("role") == "canonical"]
        members = [e for e in by_group[g] if e.get("role") == "member"]
        if not canon or not members:
            raise RuntimeError("⑧ 重复组 %s 缺 canonical/member（真源失账）" % g)
        for m in members:   # ⑧ 语料无日期/类型字段——fm 留空，不虚构
            add("dd-%s-%s" % (g, m["id"]), "merge", canon[0], m, {}, {})
    fillers = sorted((e for e in dream["entries"]
                      if not e.get("dup_group")
                      and e["id"].startswith("ddr-fil")),
                     key=lambda e: e["id"])
    for k in range(0, len(fillers) - 1, 2):
        add("dd-fill-%02d" % (k // 2), "keep", fillers[k], fillers[k + 1],
            {}, {})

    def in_heldout(p: dict) -> bool:
        pid = p["pid"]
        if pid.startswith("dd-"):
            return pid.split("-")[1] in held_groups
        return int(pid.split("-")[1]) % DECIDER_HELDOUT_EVERY == 0

    tr = [p for p in pairs if not in_heldout(p)]
    he = [p for p in pairs if in_heldout(p)]
    for label in ("conflict", "merge", "keep"):
        if not any(p["label"] == label for p in tr) \
                or not any(p["label"] == label for p in he):
            raise RuntimeError("decider split 后 %s 类空（切分规则失账？）"
                               % label)
    return tr, he


# ── 冻结与校验 ────────────────────────────────────────────────────────

def _ranker_blob(rows: list[dict]) -> str:
    return "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True)
                     for r in rows) + "\n"


def _decider_blob(rows: list[dict]) -> str:
    return _ranker_blob(rows)


def build_manifest() -> tuple[dict, dict[str, str]]:
    """MANIFEST 装配：版本 + 真源锚（pinned sha / corpora manifest 复核）+
    切分规则 + 逐文件 sha256/行数（对账单源）。返回 (manifest, 文件名→内容)。"""
    sources = _require_sources()
    r_tr, r_he, backend = distill_ranker(sources)
    d_tr, d_he = distill_decider(sources)
    blobs = {"ranker_train.jsonl": _ranker_blob(r_tr),
             "ranker_heldout.jsonl": _ranker_blob(r_he),
             "decider_train.jsonl": _decider_blob(d_tr),
             "decider_heldout.jsonl": _decider_blob(d_he)}
    files = {name: {"sha256": hashlib.sha256(blob.encode("utf-8")).hexdigest(),
                    "lines": blob.count("\n")}
             for name, blob in blobs.items()}
    n_q = len(r_tr) + len(r_he)
    man = {
        "version": FREEZE_VERSION,
        "now_anchor": NOW_ANCHOR,
        "sources": {
            "ranker": {"dataset": "longmemeval-s", "version": "2024-10-14",
                       "sha256": sources["longmemeval_sha"],
                       "pin": "evals/datasets/fetch_longmemeval.py::PINNED"
                              "（audit_batch1.md §1 一批审计）",
                       "baseline_backend": backend,
                       "questions": n_q},
            "decider": {
                "contradictions": {"sha256": sources["contradictions_sha"],
                                   "scenarios": len(
                                       sources["contradictions"]["scenarios"]),
                                   "negatives": len(
                                       sources["contradictions"]["negatives"])},
                "dream_delta": {"sha256": sources["dream_sha"]},
            },
        },
        "splits": {"ranker": {"non_abs_questions": n_q,
                              "heldout_every": RANKER_HELDOUT_EVERY,
                              "heldout": len(r_he), "train": len(r_tr)},
                   "decider": {"heldout_every": DECIDER_HELDOUT_EVERY,
                               "group_offset": DECIDER_GROUP_OFFSET,
                               "heldout": len(d_he), "train": len(d_tr)}},
        "files": files,
    }
    return man, blobs


def write_all(data_dir: Path = DATA_DIR, *, force: bool = False) -> dict:
    """冻结落盘：4 份 jsonl + MANIFEST.json（原子写）。已有 MANIFEST 且未
    --force 时要求逐文件 sha 一致——冻结面不许被无声改写（改语义必须显式
    --force，MANIFEST version 随语义改动 bump 入账）。"""
    data_dir = Path(data_dir)
    old = None
    mpath = data_dir / "MANIFEST.json"
    if mpath.is_file() and not force:
        try:
            old = json.loads(mpath.read_text(encoding="utf-8"))
        except ValueError:
            old = None
    man, blobs = build_manifest()
    if old is not None and old.get("files") != man["files"]:
        raise RuntimeError(
            "冻结语料与既有 MANIFEST 不一致（%s）——语义改动必须显式 --force "
            "并 bump FREEZE_VERSION，不许无声重冻结" % mpath)
    data_dir.mkdir(parents=True, exist_ok=True)
    for name, blob in blobs.items():
        _paths.write_atomic(data_dir / name, blob)
    _paths.write_atomic(mpath, json.dumps(man, ensure_ascii=False, indent=2))
    return man


def verify(data_dir: Path = DATA_DIR) -> tuple[bool, list[str]]:
    """冻结对账：MANIFEST 在 ∧ 逐文件 sha256/行数一致 → (True, [])。
    MANIFEST 缺/坏/账不平 → (False, problems)——调用方（evals/model_tiers）
    拿 False 拒跑（重冻结走显式 --force）。"""
    data_dir = Path(data_dir)
    mpath = data_dir / "MANIFEST.json"
    if not mpath.is_file():
        return False, ["MANIFEST 缺失：%s" % mpath]
    try:
        man = json.loads(mpath.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        return False, ["MANIFEST 读不了：%s" % exc]
    problems = []
    for name, pin in (man.get("files") or {}).items():
        p = data_dir / name
        if not p.is_file():
            problems.append("%s 缺失" % name)
            continue
        blob = p.read_bytes()
        if hashlib.sha256(blob).hexdigest() != pin.get("sha256"):
            problems.append("%s sha256 不符" % name)
        elif blob.decode("utf-8").count("\n") != pin.get("lines"):
            problems.append("%s 行数不符" % name)
    return (not problems), problems


# ── 装载（train/eval 共用）────────────────────────────────────────────

def manifest(data_dir: Path = DATA_DIR) -> dict:
    """MANIFEST 读回（suite 的 dataset_meta/基线 backend 账单源；缺/坏即
    RuntimeError——回执不冒充有账）。"""
    mpath = Path(data_dir) / "MANIFEST.json"
    try:
        return json.loads(mpath.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise RuntimeError("冻结 MANIFEST 读不了：%s" % exc) from exc


def load_ranker(path: Path) -> dict:
    """ranker jsonl → {"queries": [特征行]}（蒸馏形态：特征已冻结，训练/评测
    零引擎依赖；特征实现单源=training/train_ranker.featurize）。"""
    queries = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if row.get("kind") == "query":
                queries.append(row)
    return {"queries": queries}


def load_decider(path: Path) -> list[dict]:
    """decider jsonl → [pair 行]（原始对：全文保留、可人工审计）。"""
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def combined_sha256(data_dir: Path = DATA_DIR) -> str:
    """四份冻结文件的整体摘要（receipts dataset_sha256——顺序钉死在
    DATA_FILES，可复算对账）。"""
    h = hashlib.sha256()
    for name in DATA_FILES:
        h.update((Path(data_dir) / name).read_bytes())
    return h.hexdigest()


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(
        description="记忆生态 · ㉛ 训练数据冻结（真源蒸馏；M7-G4-2）")
    ap.add_argument("--check", action="store_true",
                    help="只校验既有冻结数据与 MANIFEST，不写（离线可跑）")
    ap.add_argument("--force", action="store_true",
                    help="语义改动后强推新冻结（覆盖既有 MANIFEST；需真源在盘）")
    ap.add_argument("--data-dir", default=str(DATA_DIR))
    a = ap.parse_args()
    data_dir = Path(a.data_dir)
    if a.check:
        ok, problems = verify(data_dir)
        if ok:
            man = json.loads((data_dir / "MANIFEST.json").read_text(
                encoding="utf-8"))
            print("✓ 冻结对账通过（%s）：%s" % (man["version"],
                                               ", ".join(sorted(man["files"]))))
            return 0
        for p in problems:
            print("✗ %s" % p, file=sys.stderr)
        return 1
    man = write_all(data_dir, force=a.force)
    print("✓ 冻结完成（%s）→ %s" % (man["version"], data_dir))
    src = man["sources"]
    print("  ranker 真源：%s %s（sha %s…，基线 backend=%s）"
          % (src["ranker"]["dataset"], src["ranker"]["version"],
             src["ranker"]["sha256"][:12], src["ranker"]["baseline_backend"]))
    print("  decider 真源：contradictions %s… + dream-delta %s…（冻结审计语料）"
          % (src["decider"]["contradictions"]["sha256"][:12],
             src["decider"]["dream_delta"]["sha256"][:12]))
    for name, pin in sorted(man["files"].items()):
        print("  %-24s lines=%-5d sha256=%s…" % (name, pin["lines"],
                                                 pin["sha256"][:12]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
