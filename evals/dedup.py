#!/usr/bin/env python3
"""evals.dedup —— ⑨ 记忆去重与合并 · P/R+分档 F1 eval（M3-G2-1）。

蓝图 §4 ⑨（行 386-394）/ 上限表·⑨：四段去重流水线（机制层 =
src/memory_ecology/dedup.py，本套件是它的验收面）。验收口径（挂上限表 ⑨
判据，上一轮反馈钉定）：

    0/10/30% 重复率固定种子 P/R 曲线 + 分档 F1。

**语料构造 recipe（公开——注水阀约束的上位纪律，同 evals/recipe_spec.md
§2 口径；固定种子生成器在 generate_corpus，同参数恒同语料）**：

  · 底料：N_BASE 条合成事实句（主语×时间×动词×宾语×交接人槽位组合，
    全局唯一 (主语,时间) 与唯一 (动词,宾语) 抽样——任何两条**不同事实**
    至少差一个重内容槽位，负难例（同模板压精确率的面）实测相似度
    ≤0.687，压在聚类带 0.72 之下——margin 是 recipe 的一部分，不是运气）；
  · **单号锚码**：每条事实带唯一单号（KFQZWSVN 前缀轮转+事件序 hex），
    重复组内共享、跨组不同——单号 gram 是真值对的共享质量、负难例的
    不共享质量，把判别 margin 拉开（复述 ≥0.761 / 负难例 ≤0.687，聚类带
    0.72 从中穿过）；同实体记忆在真实库里有单号/链接/人名锚，这是构造
    的现实面不是送分阀；
  · 重复组：按重复率 r 取 D=round(r/(1-r)·N_BASE) 条底料各配 1 条**重复
    副本**，三风味掷签：风味 C（逐字节原样重存→fp 精确档）/ 风味 A（动词
    同义替换→fold 带 [0.86,1.0)）/ 风味 B（动词同义替换+增量从句→update
    带 [0.72,0.86)）——三档（fp/fold/update）全被真值覆盖，分档 F1 三档
    都可算。重复率口径 = 副本占全库比 D/(N+D)（回执如实记实际值）；组真值
    = (canonical, 副本) 一对一组。**注水阀**（同 dream-delta §4 的防注水
    纪律，上限改钉）：真值对内逐字节相同的平凡占比 ≤0.5——精确档是第一段
    的设计职能必须覆盖，但平凡副本过半即注水语料，加载时机器断言拒跑。
  · scope 陷阱档：每率 2 对**逐字节同文、异圈**（team-a/team-b）条目——
    指纹含 scope 与候选带逐圈隔离的判据面：跨圈同文**不是**重复（真值
    空集），预测出来即误报；
  · 重复率 0 档：同构造器零重复组——纯负难例池，专压误报（「合并一切」
    式机制在此翻车，同 ⑧ sparse 档的下界约束纪律）。

**分档口径**：预测对的归属档按 TIER_ORDER（fp > vec > core），一对重复只
归最高优先档；分档 F1 = 每档各自对全量真值的 P/R/F1。vec 档需要 embed
（eco[vec] 模型面）——本套件以**特征哈希嵌入探针**驱动 DBSCAN 路径出数
（确定性、非模型嵌入，回执如实带 probe 标）：探针只证明 DBSCAN 档可跑、
行为同向，**不冒充真向量档成绩**（V5 词面冒充向量禁令同款）；判据只挂
fp/core 两档，vec 探针行单列。

**裁决替身条款（合成替身口径，同 evals 三套件 answerer / dream-delta
engine_wired 适配条款）**：第四段裁决器 llm 回调缺席 → 脚本替身
（score 分档），回执如实带 llm_wired=false；接真裁决模型后换回调重跑，
两份数字并留（归因对照）。fold 生效走生产原语 gates.supersede（取代不删
文件、逐条落账）——执行账平（executed = fold 裁决数 = SUPERSEDE 账行数）
与跨批幂等（第二遍 apply 零执行零新账行）入判据；update 裁决的单事务
两段式合并是 ⑨ 后继工作项，本套件如实记 skipped 不冒充已生效。

**语料冻结状态（如实声明）**：本套件语料=固定种子生成器（SEED 钉死），
**未冻结**为 evals/corpora/dedup/ 文件——工作项 files[] 限制（只许
dedup.py 两文件），冻结交付（freeze.py FAMILIES 已注册 dedup 族）挂
M3 后继批；回执带 corpus_sha256（生成语料的确定性 sha，同参数可复算对账）
与 SEED/生成参数，recipe 本 docstring 即公开形态。

红线（同 tools/eval.py / evals.dream_delta）：进程启动即摘 MEMORY_ECOLOGY_*
根指针 + 临时 DSH_HOME；沙盒临时目录、atexit 兜底清理；既有 .eco 根拒绝；
receipts 字段契约单源 evals/schema.json，不过契约的回执不落地；commit
必填，git 不可得在跑题之前 fail-fast。
"""
from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import random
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

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    config, dedup, ledger, paths, root as rootmod, similarity, store)

_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")           # 同 bench/eval/dream-delta：
                                                     # 宿主旗标会把流水线拖进
                                                     # 档位外的未知面——启动即摘
RUN_BASE: Path | None = None
RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "dedup-pr-tierf1/1"
RECIPE_VERSION = "v1"                     # 生成 recipe 版本（冻结交付时随族落账）
SEED = 20261116                           # 固定种子（语料确定性的根）
RATES = ((0.0, "r0"), (0.10, "r10"), (0.30, "r30"))
N_BASE = 60                               # 每档底料事实数（limit 可切片，开发自验）
N_TRAP_PAIRS = 2                          # 每档跨圈逐字节同文陷阱对数
CURVE_TAUS = (1.0, 0.95, 0.90, 0.86, 0.80, 0.75, 0.72, 0.60, 0.30, 0.0)
TH_F1 = 0.90                              # 10%/30% 档 operating-point F1 下限
TH_FP0 = 0                                # 0% 档误报对上限（纯净库零误报）
FOLD_REASON = "dedup fold（⑨ P/R eval · M3-G2-1）"
ADJUDICATOR = "script-threshold"          # 裁决替身（llm_wired=false，见 docstring）

# ── 固定种子语料生成器（recipe 公开；同参数恒同语料）──────────────────

_SUBJ = ("小张", "运维组", "数据组", "老王", "平台组", "客服组", "风控组", "测试组")
_TIME = ("一月", "二月", "三月", "四月", "五月", "六月",
         "七月", "八月", "九月", "十月", "十一月", "十二月")
_VERB = ("部署", "迁移", "升级", "回滚", "维护", "巡检", "调试", "重启")
_OBJ = ("Postgres 集群", "Redis 缓存", "消息队列", "网关服务", "日志平台",
        "监控面板", "备份任务", "定时脚本", "对象存储", "搜索引擎")
_WHO = ("小刘", "小陈", "小赵", "小周", "小吴", "小郑", "小冯", "小唐")
# 改写词典（复述的动词面）：替换后指纹必不同（送分重复占比恒 0）；替换词
# 刻意不入 _VERB——复述与任何底料的动词面永不重合（跨组危险面收口）
_PARA = {"部署": "上线", "迁移": "搬迁", "升级": "更新", "回滚": "退回",
         "维护": "保养", "巡检": "检查", "调试": "排查", "重启": "重开"}
_TAIL = "，运维台账已同步。"      # 复述风味 B 的增量从句（update 带难度面）


def _sample_combos(rng: random.Random, need: int) -> list[tuple]:
    """槽位组合抽样（recipe 的判别质量锚，缺一不可）：
      · 全局唯一 (主语, 时间)、全局唯一 (动词, 宾语)——任何两条**不同事实**
        至少差一个重内容槽位（构造性负难例上界：实测相似度 ≤0.687，压在
        聚类带 0.72 之下——margin 是 recipe 的一部分，不是运气）；
    组合域 8×12×8×10×8=7680，need ≤64 远在域内。"""
    combos = [(s, t, v, o, w) for s in _SUBJ for t in _TIME
              for v in _VERB for o in _OBJ for w in _WHO]
    rng.shuffle(combos)
    used_st: set[tuple] = set()
    used_vo: set[tuple] = set()
    out: list[tuple] = []
    for c in combos:
        st, vo = (c[0], c[1]), (c[2], c[3])
        if st in used_st or vo in used_vo:
            continue
        used_st.add(st)
        used_vo.add(vo)
        out.append(c)
        if len(out) == need:
            return out
    raise RuntimeError("语料构造域不足：只采到 %d/%d 组合" % (len(out), need))


def _body(c: tuple, code: str, *, para: bool = False, tail: bool = False) -> str:
    s, t, v, o, w = c
    if para:
        v = _PARA[v]
    return "%s在%s%s了%s，单号 %s，交接给%s%s" % (
        s, t, v, o, code, w, "。" if not tail else _TAIL)


def generate_corpus(rate: float, prefix: str, *, seed: int = SEED,
                    n_base: int = N_BASE,
                    n_traps: int = N_TRAP_PAIRS) -> dict:
    """固定种子语料：{"entries": [{"id","scope","body"}…], "truth_pairs": […]。

    重复率口径 = 副本占全库比（D/(N+D)，D=round(r/(1-r)·N_BASE)）；组真值 =
    (canonical, 副本) 一对一组。**单号锚码**（KFQZWSVN 前缀轮转 + 事件序
    hex）组内共享、跨组不同——单号 gram 是真值对的共享质量、负难例的不共享
    质量，把判别 margin 拉开（改写副本 ≥0.761 / 负难例 ≤0.687，聚类带 0.72
    从中穿过——margin 是 recipe 的一部分）。三风味掷签：C（逐字节原样→fp
    精确档）/ A（动词改写→fold 带 [0.86,1.0)）/ B（动词改写+增量从句→
    update 带 [0.72,0.86)）——平凡副本占比由注水阀钉 ≤0.5。陷阱对
    （跨圈同文）真值空集。同参数恒同输出（rng 种子串含 SEED+prefix）。"""
    rng = random.Random("%s:%s" % (seed, prefix))
    n_dup = int(round(rate / (1.0 - rate) * n_base)) if rate > 0 else 0
    if n_dup > n_base:
        raise ValueError("重复率 %r 超出构造域（复述数 %d > 底料 %d）"
                         % (rate, n_dup, n_base))
    picks = _sample_combos(rng, n_base + n_traps)
    dup_at = set(rng.sample(range(n_base), n_dup))
    entries, truth = [], []
    for i, c in enumerate(picks[:n_base]):
        code = "%s%04X" % ("KFQZWSVN"[i % 8], i)
        eid = "%s-f%02d" % (prefix, i)
        entries.append({"id": eid, "scope": "global", "body": _body(c, code)})
        if i in dup_at:
            dice = rng.random()
            # 三风味掷签：C=逐字节原样（fp 精确档）/ A=动词改写（fold 带）/
            # B=动词改写+增量从句（update 带）——平凡副本占比由注水阀钉 ≤0.5
            para = _body(c, code) if dice < 1 / 3 else \
                _body(c, code, para=True, tail=dice >= 2 / 3)
            cid = "%s-c%02d" % (prefix, i)
            entries.append({"id": cid, "scope": "global", "body": para})
            truth.append([eid, cid])
    # scope 陷阱：同正文两圈各一份——真值空集，预测出来即误报
    for k in range(n_traps):
        c = picks[n_base + k]
        code = "%s%04X" % ("KFQZWSVN"[(n_base + k) % 8], n_base + k)
        body = _body(c, code)
        entries.append({"id": "%s-t%da" % (prefix, k), "scope": "team-a",
                        "body": body})
        entries.append({"id": "%s-t%db" % (prefix, k), "scope": "team-b",
                        "body": body})
    return {"entries": entries, "truth_pairs": truth,
            "rate_nominal": rate,
            "rate_actual": round(len(truth) / len(entries), 4)}


def corpus_sha256() -> str:
    """三档生成语料的确定性 sha256（回执 dataset_sha256——同参数可复算对账）。"""
    h = hashlib.sha256()
    for rate, prefix in RATES:
        h.update(json.dumps(generate_corpus(rate, prefix), ensure_ascii=False,
                            sort_keys=True).encode("utf-8"))
    return h.hexdigest()


def _watering_caps(corpus: dict) -> dict:
    """注水阀机器断言（防注水纪律同 dream-delta §4，上限改钉）：真值对内
    「正文逐字节相同」的平凡副本占比 ≤0.5——精确档（fp）是第一段的设计职能
    必须被真值覆盖，但平凡副本过半即注水语料。超限 RuntimeError 拒跑。"""
    by_id = {e["id"]: e for e in corpus["entries"]}
    ident = 0
    for a, b in corpus["truth_pairs"]:
        if by_id[a]["body"] == by_id[b]["body"]:
            ident += 1
    pairs = len(corpus["truth_pairs"])
    if pairs == 0:
        return {"pairs": 0, "identical_byte_ratio": None, "cap": 0.5}
    ratio = ident / pairs
    if ratio > 0.5:
        raise RuntimeError("注水阀超限（上限=0.5）：真值对内逐字节相同对 %d/%d"
                           % (ident, pairs))
    return {"pairs": pairs, "identical_byte_ratio": ratio, "cap": 0.5}


# ── DBSCAN 探针档的确定性嵌入（特征哈希——非模型嵌入，回执如实带 probe 标）─

_EMBED_DIM = 256


def hash_embed(texts: list[str]) -> list[list[float]]:
    """特征哈希嵌入探针：2-gram 计数哈希到 _EMBED_DIM 维 + L2 归一。

    cosine 距离与 ngram cosine 单调同向（同 gram 共享面），足以驱动 dedup
    cluster() 的 DBSCAN 分档出数。**不是模型嵌入**——只证明 DBSCAN 档可跑，
    不冒充真向量档成绩（V5 纪律）。确定性：sha1 桶位，同文恒同向量。"""
    out = []
    for text in texts:
        vec = [0.0] * _EMBED_DIM
        for gram, cnt in similarity.ngram_counter(text, 2).items():
            idx = int(hashlib.sha1(gram.encode("utf-8")).hexdigest()[:8], 16) \
                % _EMBED_DIM
            vec[idx] += float(cnt)
        n2 = sum(v * v for v in vec) ** 0.5
        out.append([v / n2 for v in vec] if n2 else vec)
    return out


# ── P/R / 分档 F1 记账 ────────────────────────────────────────────────

def _prf(tp: int, fp: int, fn: int) -> dict:
    p = round(tp / (tp + fp), 4) if (tp + fp) else None
    r = round(tp / (tp + fn), 4) if (tp + fn) else None
    f1 = round(2 * p * r / (p + r), 4) if (p is not None and r is not None
                                           and p + r) else None
    return {"precision": p, "recall": r, "f1": f1,
            "tp": tp, "fp": fp, "fn": fn}


def _score_report(report: dict, truth: set[frozenset]) -> dict:
    """流水线预测对 × 真值对 → operating-point 记账 + 阈值扫描 P/R 曲线 +
    分档 F1（预测对按 TIER_ORDER 已归属单档）。

    分档 F1 的记账口径（如实声明）：各档**对全量真值**各自计——tp=该档检出
    的真值对、fp=该档的误报、fn=全量真值中该档未检出数（含其它档检出的），
    档间不归一；各档 tp 之和（去重后）= overall tp，overall 才是流水线级
    结论，分档行回答「每档各自贡献多少」。档空（该率档无此档预测，如
    r10 恰无逐字节副本）→ 指标 None 不编 0。"""
    predicted = [(frozenset((p["a"], p["b"])), p) for p in report["pairs"]]
    hit = {pair for pair, _p in predicted if pair in truth}
    overall = _prf(len(hit), len(predicted) - len(hit), len(truth - hit))
    tiers: dict[str, dict] = {}
    for tier in dedup.TIER_ORDER:
        t_pred = [(pair, p) for pair, p in predicted if p["tier"] == tier]
        t_hit = {pair for pair, _p in t_pred if pair in truth}
        row = _prf(len(t_hit), len(t_pred) - len(t_hit), len(truth - t_hit))
        if not t_pred:
            row.update({"precision": None, "recall": None, "f1": None,
                        "tp": 0, "fp": 0, "fn": len(truth - t_hit)})
        tiers[tier] = row
    curve = []
    for tau in CURVE_TAUS:
        sel = {pair for pair, p in predicted if p["score"] >= tau}
        tp = len(sel & truth)
        row = _prf(tp, len(sel) - tp, len(truth) - tp)
        curve.append({"tau": tau, "pairs": len(sel),
                      "precision": row["precision"], "recall": row["recall"]})
    return {"overall": overall, "tiers": tiers, "curve": curve,
            "cross_scope_fp": sum(1 for pair, _p in predicted
                                  if pair not in truth)}


# ── 沙盒种入 / fold 执行 ──────────────────────────────────────────────

def _seed(root: Path, entries: list[dict], created: str) -> None:
    """语料 → detail 文件（生产形态 frontmatter；dream_delta._seed 同款——
    backdate 过门③ 判 strong；created 跨档同值）。"""
    detail_dir = root / "memories" / "detail"
    for e in entries:
        fm = harness_judge.entry_fm(e["id"], e["scope"], e["body"],
                                    created=created, source="eval-seed")
        paths.write_atomic(detail_dir / (e["id"] + ".md"),
                           store.dump_frontmatter(fm, e["body"]))


def _supersede_rows(conn) -> int:
    """ledger 里 SUPERSEDE 账行数（执行账平与幂等的第二基准）。"""
    row = conn.execute(
        "SELECT count(*) FROM gate_log WHERE action='SUPERSEDE'").fetchone()
    return int(row[0]) if row else 0


def _load_items(root: Path) -> list[dict]:
    """detail → 流水线条目形（dream_delta._load_universe 同款 id/kind 补形）。"""
    items = store.load_detail(root / "memories" / "detail")
    for it in items:
        it.setdefault("id", (it.get("fm") or {}).get("id") or it.get("name") or "")
        it.setdefault("kind", it.get("type") or it.get("kind") or "semantic")
    return items


# ── 单率档对账（种入 → 流水线 → P/R/F1 → fold 执行账平 → 幂等）────────

def _run_rate(tag: str, rate: float, doc: dict, root: Path,
              n_base: int) -> dict:
    """单率档：种入 → core 档流水线（+vec 探针档）→ 记账 → fold 执行 →
    幂等。返回本率全部账。"""
    rr = rootmod.init_root(root)
    entries = doc["entries"]
    created = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 30 * 86400))
    _seed(root, entries, created)
    items = _load_items(root)
    if len(items) != len(entries):
        raise RuntimeError("%s 档种入失账：detail %d ≠ 语料 %d"
                           % (tag, len(items), len(entries)))
    truth = {frozenset(p) for p in doc["truth_pairs"]}

    # 主判据跑：零 LLM 全流水线（core ngram 聚类分档；脚本裁决替身）
    report = dedup.run(items)
    scoring = _score_report(report, truth)
    overall, tiers, curve = scoring["overall"], scoring["tiers"], scoring["curve"]

    # vec 探针档（特征哈希嵌入驱动 DBSCAN——probe 标，不入判据）
    probe = dedup.run(items, embed=hash_embed)
    probe_scoring = _score_report(probe, truth)
    probe_row = {"tier": "vec-probe", "embed": "hashing-probe(dim=%d)" % _EMBED_DIM,
                 "dbscan_clusters": probe["stats"]["clusters"]["vec"],
                 "overall": probe_scoring["overall"]}

    # 注水阀（真值对内逐字节相同的平凡副本占比 ≤0.5）——加载即断言，超限拒跑
    caps = _watering_caps(doc)

    # scope 陷阱断言：跨圈同文对（真值空集）绝不入预测——指纹含 scope 与
    # 候选带逐圈隔离的判据面
    trap_ids = {e["id"] for e in entries if e["scope"] != "global"}
    trap_pass = not any(a in trap_ids or b in trap_ids
                        for p in report["pairs"]
                        for a, b in ((p["a"], p["b"]),))

    # fold 生效（生产原语 gates.supersede）+ 执行账平 + 跨批幂等
    fold_verdicts = [v for v in report["verdicts"] if v["action"] == "fold"]
    conn = ledger.open_rw(root / "eco.db")
    try:
        rows0 = _supersede_rows(conn)
        applied = dedup.apply(rr, report["verdicts"], reason=FOLD_REASON)
        rows1 = _supersede_rows(conn)
        again = dedup.apply(rr, report["verdicts"], reason=FOLD_REASON)
        rows2 = _supersede_rows(conn)
    finally:
        conn.close()
    fold_exec_ok = (len(applied["executed"]) == len(fold_verdicts)
                    and not applied["failed"]
                    and rows1 - rows0 == len(fold_verdicts)
                    and not again["executed"] and not again["failed"]
                    and rows2 == rows1)
    update_skipped = sum(1 for v in report["verdicts"] if v["action"] == "update")

    # verdict 动作计数（create/update/fold 全量——回执 verdict_counts）
    vcounts: dict[str, int] = {}
    for v in report["verdicts"]:
        vcounts[v["action"]] = vcounts.get(v["action"], 0) + 1

    return {"rate_nominal": doc["rate_nominal"], "rate_actual": doc["rate_actual"],
            "entries": len(entries), "truth_pairs": len(truth),
            "overall": overall, "tiers": tiers, "curve": curve,
            "probe": probe_row, "watering_caps": caps,
            "scope_trap_pass": trap_pass,
            "verdict_counts": vcounts,
            "fold": {"verdicts": len(fold_verdicts),
                     "executed": len(applied["executed"]),
                     "supersede_rows": rows1 - rows0,
                     "update_skipped": update_skipped,
                     "idempotent_second_apply": not again["executed"]
                     and not again["failed"],
                     "exec_ok": fold_exec_ok},
            "sandbox_root": str(root)}


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑨ P/R+分档 F1 eval 的编程入口（分发契约同 evals.dream_delta.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/fold 是就地写，误传
      生产根=写坏面，同 tools/eval.py 护栏）；三率档沙盒建在其下（r0/r10/r30）。
    - ``out_dir``：receipts 落盘目录（receipts-dedup-<stamp>.json）。
    - ``limit``：**每档底料数**切片（开发自验；None=正式口径 N_BASE 全量，
      limit 随回执入账）。
    - 返回 receipts record（判据账在 ``criteria``，P/R 曲线与分档 F1 表在
      ``rate_table`` / ``tier_table``）。
    """
    root, out_dir = Path(root), Path(out_dir)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/fold"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None and int(limit) < 2:
        raise ValueError("limit 必须 ≥2 或 None（全量 %d 底料），实得 %r"
                         % (N_BASE, limit))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast

    n_base = N_BASE if limit is None else min(N_BASE, int(limit))
    rates = {}
    for rate, prefix in RATES:
        doc = generate_corpus(rate, prefix, n_base=n_base)
        rates[prefix] = _run_rate(prefix, rate, doc, root / prefix, n_base)

    # 判据（挂上限表 ⑨ 判据：P/R 曲线 + 分档 F1；阈值常数见上）
    r0, r10, r30 = rates["r0"], rates["r10"], rates["r30"]
    criteria = {
        "version": CRITERIA_VERSION,
        "rate0_fp": r0["overall"]["fp"],
        "rate0_fp_threshold": TH_FP0,
        "rate0_fp_pass": r0["overall"]["fp"] is not None
                        and r0["overall"]["fp"] <= TH_FP0,
        "f1@10pct": r10["overall"]["f1"],
        "f1@10pct_threshold": TH_F1,
        "f1@10pct_pass": r10["overall"]["f1"] is not None
                        and r10["overall"]["f1"] >= TH_F1,
        "f1@30pct": r30["overall"]["f1"],
        "f1@30pct_threshold": TH_F1,
        "f1@30pct_pass": r30["overall"]["f1"] is not None
                        and r30["overall"]["f1"] >= TH_F1,
        "scope_trap_pass": all(t["scope_trap_pass"] for t in rates.values()),
        "fold_exec_pass": all(t["fold"]["exec_ok"] for t in rates.values()),
        "watering_caps": {k: rates[k]["watering_caps"] for k in rates},
        "adjudicator": {"name": ADJUDICATOR, "llm_wired": False,
                        "note": "脚本替身（score 分档）；接真裁决模型后换 llm "
                                "回调重跑，两份数字并留（适配条款）"},
        "vec_tier": {"status": "probe",
                     "note": "DBSCAN 档以特征哈希嵌入探针出数（非模型嵌入）；"
                             "真向量档挂 eco[vec] 模型面接线批，判据只挂 "
                             "fp/core 两档"},
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    # 分档 F1 汇总表（core/fp 两档 × 10%/30% 率档；vec 探针单列不入判据）
    tier_table = []
    for tier in dedup.TIER_ORDER:
        for prefix in ("r10", "r30"):
            t = rates[prefix]["tiers"][tier]
            tier_table.append({"tier": tier, "rate": prefix,
                               "precision": t["precision"], "recall": t["recall"],
                               "f1": t["f1"], "tp": t["tp"], "fp": t["fp"],
                               "fn": t["fn"]})

    notes = (
        "⑨ P/R+分档 F1 口径（M3-G2-1，%s）：四段流水线"
        "（src/memory_ecology/dedup.py：sha256 指纹含 scope → 零 LLM 候选带"
        "（merge 带阈值）→ 聚类分档（core ngram 并查集；DBSCAN 以特征哈希"
        "嵌入探针出数，非模型嵌入）→ 裁决替身（script-threshold，"
        "llm_wired=false——接真裁决模型后换回调重跑并留）。语料=固定种子"
        "（SEED=%d）生成器（recipe 本模块 docstring 公开）：底料 %d 事实句"
        "+改写复述（0/10/30%% 重复率档，实际复述占比如实记账）+每档 %d 对"
        "跨圈逐字节同文陷阱（真值空集）。判据：0%% 档误报 ≤%d；10%%/30%% 档 "
        "F1 ≥%.2f；scope 陷阱零误报；fold 执行账平（executed=fold 裁决数="
        "SUPERSEDE 账行数）+跨批幂等（第二遍 apply 零执行零新账行）。"
        "P/R 曲线=CURVE_TAUS 阈值扫描（%s），operating point=流水线缺省"
        "阈值（merge=%.2f/cluster=%.2f）。语料未冻结为 corpora 文件"
        "（工作项 files[] 限制），corpus sha256=生成语料确定性摘要（可复算"
        "对账），冻结交付挂 M3 后继批。update 裁决归单事务两段式合并（⑨ "
        "后继工作项），本套件如实记 skipped 不冒充已生效。合成替身口径："
        "固定种合成语料（dataset_placeholder=true）+ 脚本判定（非 LLM，"
        "answering_model_placeholder=true）。limit=%s（每档底料数切片；"
        "None=全量 %d）。"
        % (CRITERIA_VERSION, SEED, n_base, N_TRAP_PAIRS, TH_FP0, TH_F1,
           ",".join(str(t) for t in CURVE_TAUS),
           _merge_threshold(), dedup.CLUSTER_THRESHOLD,
           limit, N_BASE))

    record = harness_judge.base_record(
        suite="dedup", dataset="dedup", dataset_version="dedup-fixed-seed/%s"
        % RECIPE_VERSION, dataset_sha=corpus_sha256(), mode=_mode(),
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 固定种合成语料
    m10, m30 = r10["overall"], r30["overall"]
    record["metrics"] = {
        "precision@10pct": m10["precision"], "recall@10pct": m10["recall"],
        "f1@10pct": m10["f1"],
        "precision@30pct": m30["precision"], "recall@30pct": m30["recall"],
        "f1@30pct": m30["f1"],
        "fp@0pct": r0["overall"]["fp"],
    }
    record["criteria"] = criteria
    record["rate_table"] = [
        {"rate": p, "rate_nominal": t["rate_nominal"],
         "rate_actual": t["rate_actual"], "entries": t["entries"],
         "truth_pairs": t["truth_pairs"],
         "precision": t["overall"]["precision"],
         "recall": t["overall"]["recall"], "f1": t["overall"]["f1"],
         "tp": t["overall"]["tp"], "fp": t["overall"]["fp"],
         "fn": t["overall"]["fn"], "curve": t["curve"],
         "tiers": t["tiers"], "probe_vec": t["probe"],
         "fold": {k: v for k, v in t["fold"].items()},
         "scope_trap_pass": t["scope_trap_pass"]}
        for p, t in rates.items()]
    record["tier_table"] = tier_table
    record["limit"] = limit
    record["verdict_counts"] = {p: rates[p]["verdict_counts"] for p in rates}
    record["platform"] = {
        "system": sys.platform, "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "dedup")
    return {**record, "receipts_path": str(out)}


def _merge_threshold() -> float:
    """门① merge 带缺省值（dedup.candidate_band 的缺省来源同款）。"""
    return config.MERGE_THRESHOLD


def _mode() -> str:
    """运行档位：流水线相似后端（实跑自证——similarity.backend()）。"""
    return "dedup:%s" % similarity.backend()


def render_markdown(record: dict) -> str:
    """rate 表 → markdown（人工可读档；None 记 '-'，不编 0——
    evals.dream_delta.render_markdown 同款纪律）。"""
    lines = ["| rate | 实际重复率 | 条目 | 真值对 | P | R | F1 | TP | FP | FN |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in record["rate_table"]:
        fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                               else str(v))
        o = r["overall"] if "overall" in r else r
        lines.append("| %s | %.4f | %d | %d | %s | %s | %s | %d | %d | %d |" % (
            r["rate"], r["rate_actual"], r["entries"], r["truth_pairs"],
            fmt(o["precision"]), fmt(o["recall"]), fmt(o["f1"]),
            o["tp"], o["fp"], o["fn"]))
    lines += ["", "| tier | rate | P | R | F1 |", "|---|---|---|---|---|"]
    for t in record["tier_table"]:
        fmt = lambda v: "-" if v is None else "%.4f" % v
        lines.append("| %s | %s | %s | %s | %s |" % (
            t["tier"], t["rate"], fmt(t["precision"]), fmt(t["recall"]),
            fmt(t["f1"])))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:202-214 / evals/dream_delta.py 同款口径——tools 非
    package、跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；
    排序按 mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。"""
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
        description="记忆生态 · ⑨ 去重 P/R+分档 F1 eval（0/10/30%% 重复率；"
                    "M3-G2-1）")
    ap.add_argument("--out", default=None,
                    help="receipts 输出目录（默认 evals/receipts/；不过契约校验的"
                         "回执一律不落地）")
    ap.add_argument("--keep", action="store_true",
                    help="调试：保留沙盒目录并打印路径（同 bench.py --keep）")
    ap.add_argument("--json", action="store_true", help="receipts 同时打到 stdout")
    ap.add_argument("--limit", type=int, default=None,
                    help="开发自验**每档底料数**切片（缺省=None=全量 %d——"
                         "正式口径）" % N_BASE)
    a = ap.parse_args()

    global RUN_BASE
    for key in _ENV_ROOT_KEYS:
        os.environ.pop(key, None)
    RUN_BASE = Path(tempfile.mkdtemp(prefix="eco-dedup-"))
    os.environ["DSH_HOME"] = str(RUN_BASE)
    atexit.register(_cleanup_run_base)
    sandbox = RUN_BASE / "sandbox"
    out_dir = Path(a.out) if a.out else REPO / "evals" / "receipts"
    try:
        record = run(root=sandbox, out_dir=out_dir, limit=a.limit)
    except (RuntimeError, ValueError) as exc:   # 语料失账/账不平/契约违约：转 ❌
        print("❌ %s" % exc, file=sys.stderr)
        if a.keep:
            # 早退分支同样尊重 --keep（evals/dream_delta main 同款）
            atexit.unregister(_cleanup_run_base)
            print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
        return 1

    print("⑨ 去重 P/R+分档 F1（0/10/30%% 重复率）· 语料 %s（sha %s…，SEED=%d）"
          % (record["dataset_version"], record["dataset_sha256"][:12], SEED))
    print(render_markdown(record))
    for r in record["rate_table"]:
        print("  [%s] 曲线：%s" % (
            r["rate"], " ".join("τ%.2f:P=%s,R=%s" % (
                c["tau"], "-" if c["precision"] is None else "%.3f" % c["precision"],
                "-" if c["recall"] is None else "%.3f" % c["recall"])
                for c in r["curve"])))
    c = record["criteria"]
    print("  判据（%s）：0%%档误报 %d≤%d %s ｜ F1@10%% %s（阈 ≥%.2f）%s ｜ "
          "F1@30%% %s（阈 ≥%.2f）%s"
          % (c["version"], c["rate0_fp"], TH_FP0,
             "✓" if c["rate0_fp_pass"] else "✗",
             "-" if c["f1@10pct"] is None else "%.4f" % c["f1@10pct"], TH_F1,
             "✓" if c["f1@10pct_pass"] else "✗",
             "-" if c["f1@30pct"] is None else "%.4f" % c["f1@30pct"], TH_F1,
             "✓" if c["f1@30pct_pass"] else "✗"))
    print("  scope 陷阱 %s ｜ fold 执行账平+跨批幂等 %s ｜ 注水阀 %s ｜ "
          "裁决 %s（llm_wired=%s） ｜ vec 档 %s"
          % ("✓" if c["scope_trap_pass"] else "✗",
             "✓" if c["fold_exec_pass"] else "✗",
             "✓（平凡副本上限=0.5 已断言）",
             c["adjudicator"]["name"], c["adjudicator"]["llm_wired"],
             "探针档（%s）" % c["vec_tier"]["status"]))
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
        print("沙盒保留在：%s" % RUN_BASE, file=sys.stderr)
    if a.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0 if c["passed"] else 1


def _cleanup_run_base() -> None:
    if RUN_BASE is not None and RUN_BASE.exists():
        shutil.rmtree(RUN_BASE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
