"""dedup —— 去重流水线（M3-G2-1：蓝图 §4⑨ / 上限表·⑨ 的机制层）。

蓝图 ⑨ 目标原文：四段流水线——sha256 指纹（含 scope）→ 零 LLM 候选带 →
聚类（eco[vec] DBSCAN / core ngram 特征聚类分档）→ LLM 裁决（create/update/
fold）→ 单事务两段式合并（全回滚）。

run() 的实际落位是**三段+裁决**（合并事务执行挂后继批；2026-11-16 评审如实
登记——candidate_band 不在流水线内，见下）：
  1. content_fp()      sha256 内容指纹（**scope 参与哈希**）——精确档：同
                       指纹组即逐字节重复组（归一后），零误报可直判 fold；
  2. cluster()         聚类分档：embed 回调在场（eco[vec] 模型面供给）→
                       向量空间 DBSCAN（tier="vec"）；embed 缺席 → core
                       ngram 特征并查集聚类（tier="core"，阈值低于 merge
                       带——候选带不是裁决，与 dream._DREAM_CLUSTER_THRESHOLD
                       同值，接线批归一到本模块单源）；
  3. adjudicate()      裁决：每簇确定性选 canonical，逐成员出三值裁决
                       create/update/fold。裁决器**可插拔**：llm 回调在场走
                       LLM，缺席走脚本替身（分数分档；合成替身口径——替身
                       绝不假装是真裁决，生效面回执带 llm_wired，由调用方
                       如实传入，见 apply()）。

candidate_band() 是**独立函数、run() 不调用**（2026-11-16 评审：全仓零生产
调用点——把它算作流水线第二段是假账）：merge 带的逐对候选枚举原语（阈值
语义复用门① merge 带，缺省单源 config.MERGE_THRESHOLD；eco.toml 覆盖由
调用方读后传入，本模块不持有第二份读取口径），留给接线批按需接入或随其
落点裁决去留；聚类段 core 档自带逐对枚举，流水线不依赖它。

propose-only 纪律（同 dream，R4 账本纪律）：本模块**不新增账本动作枚举、
不写记忆条目**——fold 生效走生产原语 gates.supersede（取代不删文件、逐条
落账，apply() 薄封装）；update（成员内容并入 canonical）的单事务两段式合并
（BEGIN/COMMIT + sync_writes 屏障 + 全回滚，蓝图 ⑨ 机制句）是 ⑨ 的后继
工作项面，本批不含——apply() 对 update 裁决如实记 skipped，绝不越权改正文。

scope 红线（gates 有跨圈泄漏事故史）：**三段全部逐圈隔离**——指纹含 scope、
候选带跨圈对不枚举、聚类按圈分区后圈内聚类。同一句话在两个圈里是两条独立
记忆（store.candidate_fp 的 scope 口径、dream._band_pairs 的逐圈枚举同源）。

确定性：全输出同输入恒同输出——canonical 选取按 (created, id) 序、簇成员与
输出对全排序、并列先到先得与门① 同口径。O(n²) 已知边界同 dream._band_pairs
（PairIndex 的倒排只服务门① argmax 场景，带枚举的倒排优化挂 bench 批）。
"""
from __future__ import annotations

import hashlib
import math

from . import config, paths, similarity, store

# ── 档位与阈值（改语义 = 改这里 + 同步消费方注记）──────────────────────

FP_TIER = "fp"        # 第一段：sha256 精确档
VEC_TIER = "vec"      # 第二段·嵌入分档：DBSCAN（embed 在场才出）
CORE_TIER = "core"    # 第二段·ngram 分档：并查集（零依赖缺省档）
TIER_ORDER = (FP_TIER, VEC_TIER, CORE_TIER)   # 归属优先级：指纹 > 向量 > ngram
CLUSTER_THRESHOLD = 0.72        # 聚类带（低于门① merge 带——候选带不是裁决）
CLUSTER_EPS = 0.28              # DBSCAN cosine 距离邻域（=1-0.72，与 core 同带）
CLUSTER_MIN_SAMPLES = 2         # DBSCAN minPts=2：成对即核（去重聚类的自然档）
VERDICTS = ("create", "update", "fold")
DEFAULT_REASON = "dedup fold（⑨ 四段流水线 · M3-G2-1）"


# ── 条目形归一 ────────────────────────────────────────────────────────

def _norm_items(items: list[dict]) -> list[dict]:
    """条目形归一：id/scope/body/created/fp 五键定形。

    detail 行形（store.load_detail，id/scope 在 fm）与裸 dict 两可；缺 id 或
    body 即 ValueError（去重对着无主条目跑＝假账）。fp 在归一时一次算定
    （content_fp 单源），逐段复用不重算。
    """
    out = []
    for it in items:
        fm = it.get("fm") or {}
        eid = str(it.get("id") or fm.get("id") or "").strip()
        if not eid:
            raise ValueError("dedup 条目缺 id（name=%r）" % (it.get("name"),))
        if it.get("body") is None:
            raise ValueError("dedup 条目缺 body：%s" % eid)
        scope = store.norm_scope(it.get("scope") or fm.get("scope") or "global")
        body = str(it["body"])
        out.append({"id": eid, "scope": scope, "body": body,
                    "created": str(fm.get("created") or ""),
                    "fp": content_fp(scope, body)})
    return out


# ── 第一段：sha256 指纹（含 scope）────────────────────────────────────

def content_fp(scope: str, text: str) -> str:
    """⑨ 第一段指纹：sha256 over (scope, norm_text(body))。

    为什么不是 store.candidate_fp：candidate_fp 是门① 的 pending **消费判重**
    指纹（sha1 + BODY_MAX 截断，三处消费同源）；本指纹是 ⑨ **合并档**的
    sha256 内容寻址（上限表·⑨ memsearch 血统——蓝图钉死 hash 算法与 scope
    参与两者）。判重对象不同（候选消费 vs 在库条目合并），不互相替代、
    不互相冒充；两条指纹并存在库是设计态不是双源漂移（口径各自单源）。
    """
    h = hashlib.sha256()
    h.update(str(scope or "global").encode("utf-8", "replace"))
    h.update(b"\x00")
    h.update(paths.norm_text(text).encode("utf-8", "replace"))
    return h.hexdigest()


def fingerprint_groups(items: list[dict]) -> list[dict]:
    """第一段：同指纹分组（含 scope——跨圈同文不同组）。成员 >1 才出组，
    组内 cohesion 恒 1.0（逐字节同文，归一后）。"""
    norm = _norm_items(items)
    by: dict[tuple[str, str], list[str]] = {}
    for it in norm:
        by.setdefault((it["scope"], it["fp"]), []).append(it["id"])
    out = [{"tier": FP_TIER, "scope": scope, "members": sorted(members),
            "cohesion": 1.0, "fp": fp}
           for (scope, fp), members in by.items() if len(members) > 1]
    out.sort(key=lambda c: (c["scope"], c["members"]))
    return out


# ── 候选带原语（独立函数，run() 不调用——见模块 docstring）────────────

def candidate_band(items: list[dict],
                   threshold: float | None = None) -> list[tuple[str, str, float]]:
    """候选带枚举原语（**不在 run() 流水线内**，2026-11-16 评审登记）：逐圈
    枚举 similarity.ratio ≥ threshold 的对（跨圈对不枚举——scope 红线）；
    阈值缺省 = 门① merge 带默认值。
    返回 [(a, b, score)]，对内 id 字典序、全表按 (-score, a, b) 序（并列
    先到先得与门① 同口径）。O(n²) 已知边界同 dream._band_pairs。"""
    if threshold is None:
        threshold = config.MERGE_THRESHOLD
    norm = _norm_items(items)
    out = []
    for i, a in enumerate(norm):
        for b in norm[i + 1:]:
            if a["scope"] != b["scope"]:
                continue
            s = similarity.ratio(a["body"], b["body"])
            if s >= threshold:
                lo, hi = sorted((a["id"], b["id"]))
                out.append((lo, hi, s))
    out.sort(key=lambda p: (-p[2], p[0], p[1]))
    return out


# ── 第二段：聚类（eco[vec] DBSCAN / core ngram 分档）──────────────────

def _cos_dist(a, b) -> float:
    """向量 cosine 距离（1-cosine，截到 [0,2]）；零向量 → 1.0（最远）。"""
    num = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0.0 or nb == 0.0:
        return 1.0
    return 1.0 - max(-1.0, min(1.0, num / (na * nb)))


def _dbscan(ids: list[str], vecs: list, eps: float,
            min_samples: int) -> list[list[int]]:
    """确定性 DBSCAN（cosine 距离）。访问序 = ids 序（调用方已排序）——
    扩簇队列按序号升序处理，边界点归属固定，重放同结果。返回簇的**序号**
    成员列表（每簇升序；噪声点不出簇）。教科书四步：邻域 → 核判定 →
    密度可达扩簇 → 噪声落 -1。"""
    n = len(ids)
    dist = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            d = _cos_dist(vecs[i], vecs[j])
            dist[i][j] = dist[j][i] = d
    labels: list[int | None] = [None] * n     # None=未访，-1=噪声，≥0=簇号
    clusters: list[list[int]] = []
    for i in range(n):
        if labels[i] is not None:
            continue
        neigh = [j for j in range(n) if dist[i][j] <= eps]
        if len(neigh) < min_samples:
            labels[i] = -1
            continue
        cid = len(clusters)
        members = [i]
        labels[i] = cid
        queue = [j for j in neigh if j != i]
        queued = set(queue)
        qi = 0
        while qi < len(queue):
            j = queue[qi]
            qi += 1
            if labels[j] == -1:               # 噪声 → 边界点（不扩簇）
                labels[j] = cid
                members.append(j)
                continue
            if labels[j] is not None:
                continue
            labels[j] = cid
            members.append(j)
            nj = [k for k in range(n) if dist[j][k] <= eps]
            if len(nj) >= min_samples:        # 核点 → 密度可达继续扩
                for k in nj:
                    if k not in queued:
                        queued.add(k)
                        queue.append(k)
        clusters.append(sorted(members))
    return clusters


def cluster(items: list[dict], *, embed=None,
            cluster_threshold: float = CLUSTER_THRESHOLD,
            eps: float = CLUSTER_EPS,
            min_samples: int = CLUSTER_MIN_SAMPLES) -> list[dict]:
    """第二段：聚类分档（逐圈分区后圈内聚类）。

      · embed 在场 → tier="vec"：嵌入向量上的 DBSCAN（cosine 距离 ≤ eps
        视作邻域；eps 缺省与 core 档同带）。嵌入回调收正文批、回等长向量
        批（违约 ValueError——同 similarity.vec_backfill 的回调契约）；
        **本模块不 import 任何模型**，embed 由调用方供给（eco[vec] 模型面
        / 评测探针），无「向量可用」的假旗标。
      · embed 缺席 → tier="core"：ngram 特征并查集（单链贪心并入，阈值
        低于 merge 带——候选带不是裁决）。

    cohesion 取**簇内成员对**的最高相似度（1-最大内距 / 带内最高分）——
    不用全窗最大值冒充簇内凝聚度（dream._job_cluster 评审修复同款纪律）。
    簇成员 ≥2 才出簇。"""
    norm = _norm_items(items)
    by_scope: dict[str, list[dict]] = {}
    for it in norm:
        by_scope.setdefault(it["scope"], []).append(it)
    out: list[dict] = []
    for scope in sorted(by_scope):
        group = sorted(by_scope[scope], key=lambda x: x["id"])
        if embed is not None:
            vecs = list(embed([it["body"] for it in group]))
            if len(vecs) != len(group):
                raise ValueError("嵌入回调违约：要 %d 条向量，实得 %d 条"
                                 % (len(group), len(vecs)))
            for mem in _dbscan([it["id"] for it in group], vecs,
                               eps, min_samples):
                coh = 1.0 - max(_cos_dist(vecs[i], vecs[j])
                                for ai, i in enumerate(mem)
                                for j in mem[ai + 1:])
                out.append({"tier": VEC_TIER, "scope": scope,
                            "members": [group[i]["id"] for i in mem],
                            "cohesion": round(coh, 4)})
        else:
            parent = {it["id"]: it["id"] for it in group}

            def find(x: str) -> str:
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x

            pairs: list[tuple[str, str, float]] = []
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    s = similarity.ratio(a["body"], b["body"])
                    if s >= cluster_threshold:
                        pairs.append((a["id"], b["id"], s))
            for a, b, _s in pairs:
                # root=min 吸收：并入次序不影响分组与根名（确定性不靠排序）
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
            groups: dict[str, list[str]] = {}
            for it in group:
                groups.setdefault(find(it["id"]), []).append(it["id"])
            for root_name in sorted(groups):
                members = sorted(groups[root_name])
                if len(members) < 2:
                    continue
                # 凝聚度 = 簇内成员对的最高分：≥阈值的对全部并入过，两端必
                # 同簇（find(a)==root ⇒ b 同簇），归簇过滤即足够——不能用
                # 全窗最大值冒充簇内凝聚度（dream._job_cluster 评审修复同款）。
                coh = max(s for a, _b, s in pairs if find(a) == root_name)
                out.append({"tier": CORE_TIER, "scope": scope,
                            "members": members, "cohesion": round(coh, 4)})
    out.sort(key=lambda c: (TIER_ORDER.index(c["tier"]), c["scope"], c["members"]))
    return out


# ── 第三段：裁决（create / update / fold）────────────────────────────

def adjudicate(clusters: list[dict], items: list[dict], *, llm=None,
               band_threshold: float | None = None,
               cluster_threshold: float = CLUSTER_THRESHOLD) -> list[dict]:
    """第三段：逐簇裁决（create/update/fold）。

    canonical 确定性选取：min((created, id))——最早入账的条目是事实的锚。
    每个非 canonical 成员一纸裁决（脚本替身口径，llm 在场则全权交 llm）：
      · fold   冗余副本（指纹同 / 相似分 ≥ merge 带）——apply() 走
               gates.supersede 生效；
      · update 同一事实带增量信息（分 ≥ 聚类带但 < merge 带）——内容并入
               canonical 归单事务合并批（后继工作项），本批不越权改正文；
      · create 非重复（分 < 聚类带）——保持独立。

    llm 回调收 {"canonical","member","score","canonical_body","member_body"}
    （canonical/member 是 id），须返回 VERDICTS 之一——非法返回值 ValueError
    fail-closed（裁决是生效依据，垃圾返回不许静默降级成 create）。簇按
    TIER_ORDER 优先级处理（fp > vec > core），成员被高优先档认领后低优先
    档不再重复裁决（一对重复只归一档——分档 F1 的归属口径）。
    """
    by_id = {it["id"]: it for it in _norm_items(items)}
    if band_threshold is None:
        band_threshold = config.MERGE_THRESHOLD
    claimed: set[str] = set()
    out: list[dict] = []
    for c in sorted(clusters, key=lambda c: (TIER_ORDER.index(c["tier"]),
                                             c.get("scope", ""), c["members"])):
        members = [m for m in c["members"] if m not in claimed]
        if len(members) < 2:
            continue
        canon = min(members, key=lambda m: (by_id[m]["created"], m))
        for m in sorted(members):
            if m == canon:
                continue
            s = 1.0 if by_id[m]["fp"] == by_id[canon]["fp"] else \
                similarity.ratio(by_id[m]["body"], by_id[canon]["body"])
            if llm is not None:
                action = llm({"canonical": canon, "member": m, "score": s,
                              "canonical_body": by_id[canon]["body"],
                              "member_body": by_id[m]["body"]})
                if action not in VERDICTS:
                    raise ValueError("裁决回调违约：%r 不在 %s" % (action, VERDICTS))
            elif s >= band_threshold:
                action = "fold"
            elif s >= cluster_threshold:
                action = "update"
            else:
                action = "create"
            out.append({"tier": c["tier"], "scope": c.get("scope", "global"),
                        "canonical": canon, "member": m,
                        "action": action, "score": round(s, 4)})
        claimed.update(members)
    out.sort(key=lambda v: (v["tier"], v["scope"], v["canonical"], v["member"]))
    return out


# ── 流水线入口与生效面 ────────────────────────────────────────────────

def run(items: list[dict], *, band_threshold: float | None = None,
        cluster_threshold: float = CLUSTER_THRESHOLD, embed=None, llm=None,
        eps: float = CLUSTER_EPS, min_samples: int = CLUSTER_MIN_SAMPLES) -> dict:
    """三段流水线+裁决一次跑（确定性：同输入恒同输出；candidate_band 不在
    本流水线内——独立候选带原语，见模块 docstring）。返回分账 report：

      fingerprints  第一段同指纹组（tier=fp）
      clusters      第二段簇（分档 vec/core；embed 缺席恒 core）
      verdicts      第三段逐成员裁决（fold+update+create 全量）
      pairs         预测重复对（fold+update 裁决；canonical 在前；去重后
                    按 TIER_ORDER 归属——一对重复只归最高优先档）
      stats         逐段计数账

    本函数零写入（propose-only）；生效走 apply()。"""
    norm = _norm_items(items)
    fingerprints = fingerprint_groups(norm)
    clusters = cluster(norm, embed=embed, cluster_threshold=cluster_threshold,
                       eps=eps, min_samples=min_samples)
    verdicts = adjudicate(fingerprints + clusters, norm, llm=llm,
                          band_threshold=band_threshold,
                          cluster_threshold=cluster_threshold)
    pairs: dict[tuple[str, str], dict] = {}
    for v in verdicts:
        if v["action"] not in ("fold", "update"):
            continue
        a, b = sorted((v["canonical"], v["member"]))
        key = (a, b)
        if key not in pairs or TIER_ORDER.index(v["tier"]) \
                < TIER_ORDER.index(pairs[key]["tier"]):
            pairs[key] = {"a": a, "b": b, "tier": v["tier"], "score": v["score"]}
    actions: dict[str, int] = {}
    for v in verdicts:
        actions[v["action"]] = actions.get(v["action"], 0) + 1
    return {"fingerprints": fingerprints,
            "clusters": clusters,
            "verdicts": verdicts,
            "pairs": [pairs[k] for k in sorted(pairs)],
            "stats": {"items": len(norm),
                      "fp_groups": len(fingerprints),
                      "clusters": {t: sum(1 for c in clusters
                                          if c["tier"] == t)
                                   for t in TIER_ORDER},
                      "verdicts": actions,
                      "pairs": len(pairs)}}


def apply(root, verdicts: list[dict], reason: str = DEFAULT_REASON,
          *, llm_wired: bool = False) -> dict:
    """裁决生效面（**fold only**）：gates.supersede 逐条取代（不删文件、
    bi-temporal 落账）。update 裁决不在此生效——单事务两段式合并（全回滚）
    是 ⑨ 后继工作项，本批如实记 skipped；create 无生效动作。

    scope 断言在生效点（2026-11-16 评审，defensive depth 落执行面）：member/
    canonical 按 root.item 的在库 scope 复核（不信任裁决 dict 自带的 scope——
    gates.supersede 原语面不校验跨圈），不同圈一律拒并计入 failed——跨圈
    supersede 不许静默生效。

    llm_wired（调用方如实传入）：本调用链的裁决器是否接了真 LLM（run/
    adjudicate 收 llm 回调时置 True）。本函数只执行 fold、不接触裁决器，
    无法自证——缺省 False（合成替身口径）；传 False 而实接了 LLM = 调用方
    假旗，责任在调用侧。

    幂等：fate 已是 superseded 的成员跳过不写不记账（重放零新账行——
    evals.dream_delta._consolidate_supersede 同款纪律）。任何一条失败不静默：
    dict-not-ok 与**异常形态**都计入 failed 由调用方决定红绿（计划内成员
    静默漏折 = 假合并；一条炸不中断整批——剩余 verdicts 照常过账）。"""
    from . import gates                       # 惰性：写路径才载（同 fingerprint 口径）
    executed, skipped, failed = [], [], []
    for v in verdicts:
        if v["action"] == "fold":
            try:
                it = root.item(v["member"])
                fate = ((it or {}).get("fm") or {}).get("fate", "")
                if str(fate).strip().lower() == "superseded":
                    skipped.append(v["member"])
                    continue
                canon = root.item(v["canonical"])
                if it is None or canon is None:
                    failed.append({"id": v["member"], "error": "not-found",
                                   "detail": "member/canonical 不在库（生效点复核）"})
                    continue
                if it["scope"] != canon["scope"]:
                    failed.append({"id": v["member"], "error": "scope-mismatch",
                                   "detail": "member scope=%s vs canonical scope=%s"
                                             % (it["scope"], canon["scope"])})
                    continue
                out = gates.supersede(root, v["member"], v["canonical"], reason=reason)
            except Exception as exc:            # 单条炸不中断整批：异常也进 failed
                failed.append({"id": v["member"], "error": "exception",
                               "detail": str(exc)[:200]})
                continue
            (executed if out.get("ok") else failed).append(
                v["member"] if out.get("ok")
                else {"id": v["member"], "error": out.get("error"),
                      "detail": out.get("detail", "")})
        elif v["action"] == "update":
            skipped.append(v["member"])       # 后继批：单事务两段式合并
    return {"executed": executed, "skipped": skipped, "failed": failed,
            "llm_wired": bool(llm_wired)}
