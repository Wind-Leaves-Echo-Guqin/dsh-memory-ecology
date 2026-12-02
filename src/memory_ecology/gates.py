"""gates —— 四道门（记忆治理流水线）。**本模块就是 v3.2.0 的核心交付**。

为什么旧项目的三个门空转（这一次全部查清了，不再靠猜）：

  门② `promote` 恒为 0 —— 两个前置条件在生产数据下**结构性不可满足**：
      ① 快路径要求 `occurrences>=3 且 session_count>=2`，但 detail 的真实分布是
         **228/229 条 occurrences=1、1 条 =2**（本次实测）。这两个字段只有「同一事实
         被再次写入且命中相似合并」才会增长，而相似合并本身依赖词面层命中 —— 环。
      ② 慢路径（稳路径）要求 L2 条目在 `<root>/memories/MEMORY.md`（L1 文本）里
         **有同源条目**才可提升；旧实现的 L1 是「只被挤出、从不被写入」的单向漏斗，
         所以慢路径同样空转。
      → 本实现把「稳路径」重定义为**与 L1 文本无关**：`status=active + 驻留 ≥14 天
        + 被检索命中 ≥2 次（或 occurrences/session 达标）`。有使用证据即可提升，
        这是"记忆被用过才算数"的正面判据，而不是"必须先在 L1 里"。

  门③ `promote` 恒为 0 —— 64 个候选**全部** `status: observing`、`created` 全是
      10-05..10-25（最新距今 2 天），而 `OBSERVE_DAYS=30`，所以**没有一条通过观察期**。
      这不是 bug，是"30 天观察期 + 只跑了 20 天"。真正的问题是**没有任何旁路**：
      一条被 3 个独立会话反复印证的事实也要干等 30 天。
      → 本实现保留观察期，但加**交叉印证旁路**（`corroborate>=2` 个不同来源 ⇒ 可提前
        晋升），并把"为什么没晋升"写成 `blocked_by` 字段落账（GUI G2 直接显示）。

  门④ 两个月 2 行 —— 它在 cron 里是"每月 1 号"，而 `last_verified` 从不刷新，
      一旦超期就永久超期；更糟的是**最活跃的记忆反被归档**（它没被"验证"过）。
      → 本实现：① 频率改事件驱动（每次会话/维护都跑）；② `last_verified` 由
        「被检索命中 / 被加载」自动刷新（有使用即视为已验证）；③ 窗口内被用过
        的条目免降级（旧实现有这条但只认 `last_hit`，且写在本文件外）。

  **永不物理删除**：门④ 只把 `status` 改成 `archived`（文件留在原处，进目录时被过滤）。
      `quarantine/` 只做**移动**，从不 unlink。
"""
from __future__ import annotations

import json
from pathlib import Path

from . import config, decay, ledger, paths, pii, retrieve, similarity, store
from . import kinds   # noqa: F401 —— 门① 词汇表注册点（M4-G1-2，蓝图 ⑫
# 「tool-trace=门① kind」）：import 即完成原生 kind 注册（tool-result 进 store
# 词汇表），import 副作用保证注册先于门① 任何 norm_type 调用（机制与已知
# 边界见 kinds 模块 docstring）。

# ── 门① 写入整合 ─────────────────────────────────────────────────────

def integrate(root, archive: bool = True, dry_run: bool = False,
              limit: int = 500, session: str = "", scope_judge=None) -> dict:
    """候选 → detail。指纹去重 → 同源判定 → 类型归一 → 新旧取代（superseded + 隔离区）。

    幂等：同一候选跑两次结果一致（指纹是主键，`candidate` 表 + 磁盘 fp 双查）。
    **永不物理删除**：被取代的旧条目只改 frontmatter（status/fate/superseded_by），
    文件原地保留，`quarantine` 只收"候选与既有条目冲突且无法判定谁新"的副本。

    `scope_judge`（多生态圈 · 两层筛选的第 2 层，设计文档 §5）：可插拔判圈终审，
    签名 `judge(body, current_scope, options) -> scope | None`。`options` 是
    已声明圈 id + global；返回 None/未知值/抛错 → 保持投递 scope（fail-open，
    判圈绝不丢内容，只挪归属）。核心保持纯 stdlib——LLM judge 由调用方注入
    （与 `distill(llm=…)` 同模式）。dry_run 不调 judge（不能为预演花钱）。
    """
    cfg = config.load(root.path)
    merge_th = float(cfg.get("MERGE_THRESHOLD", config.MERGE_THRESHOLD))
    body_max = int(cfg.get("BODY_MAX", config.BODY_MAX))
    # 判圈 options：声明圈 + global（每次门① 现算——circles.json 可能刚改过）
    circle_options = ["global"]
    for c in store.load_circles(root.path).get("circles", []):
        cid = store.norm_scope(c.get("id"))
        if cid and cid not in circle_options:
            circle_options.append(cid)
    judge_name = getattr(scope_judge, "__name__", "judge")

    items = root.items()
    known: set[str] = set()
    by_fp = {}
    for it in items:
        # **fallback 指纹必须与 candidate_fp 同口径（含 scope）**：
        # 老库（迁移来的）detail 里没有 fp 字段，若这里漏了 scope，则同样的内容
        # 再投一次会走"相似合并"而不是"指纹去重"——语义不同，且 occurrences 会被
        # 无谓自增（实测：有 fp 时 dups=1 merged=0，无 fp 时 new=0 dups=0 merged=1）。
        sc = it.get("scope") or "global"
        fp = it["fm"].get("fp") or store.candidate_fp(sc, it["body"], body_max)[0]
        known.add(fp)
        by_fp[fp] = it
    conn = root.connect()
    try:
        for (fp,) in conn.execute("SELECT fp FROM candidate"):
            known.add(fp)

        # 轮内相似索引（门① 绝对热点）：条目正文在本轮只读不改 → 每条的
        # 2-gram/改写特征只准备一次；候选经倒排表累加点积取 argmax，与下面
        # 旧逐对 `similarity.ratio` **逐位同值**（含并列先到先得；difflib/
        # embedding 后端在 PairIndex 内部自动退回逐对路径）。旧写法每对都
        # 重建 Counter 与 canon token 集——100 候选×300 条目 ≈4.7s、占
        # reconcile 91%，500 候选/轮足以撞穿插件 20s 超时（目录停止更新）。
        scope_index: dict[str, similarity.PairIndex] = {}
        scope_items: dict[str, list] = {}
        for it in items:
            if it.get("status") != "active":
                continue
            sc = it.get("scope") or "global"
            idx = scope_index.get(sc)
            if idx is None:
                idx = scope_index[sc] = similarity.PairIndex()
                scope_items[sc] = []
            idx.add(it["body"])
            scope_items[sc].append(it)

        scanned = new = dup = merged = superseded = 0
        pii_rejected = 0   # 写入面凭据拒收计数（>0 时才进报告——happy path 逐字节不动）
        pii_quarantine_errors: list[str] = []   # 隔离写失败缺口（同款增量字段）
        # QUARANTINE 审计账行没写成的候选（ledger=unavailable，fail-open 收账）
        # ——「拒收无审计」缺口必须进报告现身（评审必改 2026-11-21 旗标透传）。
        pii_ledger_unavailable: list[str] = []
        ids, blocked, rescoped = [], [], []
        per_file: dict[str, int] = {}
        # **本轮写缓冲**（v3.4.2 热点 write_atomic_fsync_per_item）：dup/merge
        # 对同一条目的多次重写、以及"新建后又被 dup 印证"，都在这里按条目名
        # 合并成最终一次落盘（内存里 fm 本来就链式累加，中间态从不需要可见）；
        # 统一 flush 点在候选循环之后、mark_consumed 之前——见下方 flush 处注释。
        deferred: dict[str, tuple[dict, str]] = {}

        # **在读文件只读一遍**（v3.4.2 热点 9 收口）：iter_candidates 本轮读过的
        # 候选正文都留在 file_text 里，归档段据此复用，不再回磁盘重读。
        file_text: dict = {}
        for f, lineno, ctype, text, scope, sess in store.iter_candidates(
                root.pending, text_cache=file_text):
            if scanned >= limit:
                blocked.append({"reason": "limit", "at": "%s:%d" % (f.name, lineno)})
                break
            scanned += 1
            # **指纹/正文截断的唯一口径**：store.candidate_fp（含 scope + body_max）
            fp, body = store.candidate_fp(scope, text, body_max)
            # M5-G1-1 授权（蓝图⑯指定挂点「写入面拒收挂 deposit 与 pack
            # integrate」，文件白名单笔误修正）：门① 写入面高危凭据拒收——候选
            # 不入 detail/candidate，原文复制进 quarantine 留账（pii.write_reject
            # 单源实现，store.deposit 同款）；账行骑门① 事务同批提交。指纹进
            # known：本候选按已消费归档，下轮门① 不再重整、不重复隔离。
            # dry_run 只探不写（与判圈 judge 同款）；PII_WRITE_REJECT=false
            # 显式关闭 → 逐字节旧行为。
            vr = pii.write_reject(root, body, "integrate", source=f.name,
                                  conn=None if dry_run else conn, dry_run=dry_run)
            if vr.get("rejected"):
                pii_rejected += 1
                # 隔离写失败（盘满 OSError）缺口如实聚合（2026-11-18 二轮评审
                # 必改）：此时三无——内容没进库、隔离文件没写成、账行没落，
                # 调用方必须能区分「已隔离留账」与「隔离写失败缺口」（deposit
                # 回执同款 quarantine_error，pii.write_reject 的 fail-open 收账
                # 纪律在 integrate 侧不断半截）。回执不回显凭据本体。
                if vr.get("quarantine_error"):
                    pii_quarantine_errors.append(
                        "%s: %s" % (f.name, vr["quarantine_error"]))
                if vr.get("ledger") == "unavailable":
                    pii_ledger_unavailable.append(f.name)
                known.add(fp)
                continue
            if fp in known or fp in by_fp:
                dup += 1
                # **重复不等于"什么都不用做"**：完全相同的句子被另一个会话再写一次，
                # 是"这件事又被印证了"的直接证据（session_count / occurrences 的唯一
                # 真实来源）。旧实现直接 continue，于是：
                #   · session_count 永远是 1 → 门② 的 A 判据（sess>=2）结构性不可达；
                #   · 门③ 的交叉印证（corroborate）没有数据来源。
                # 注意：这不是"重复入库"，detail 里仍然只有一条。
                if not dry_run and fp in by_fp:
                    it = by_fp[fp]
                    if it.get("status") == "active":
                        fm = dict(it["fm"])
                        fm["occurrences"] = str(_int(fm.get("occurrences")) + 1)
                        fm["session_count"] = str(_bump_sessions(fm, sess or session))
                        fm["last_seen"] = paths.today()
                        fm["last_verified"] = paths.today()
                        deferred[it["name"]] = (fm, it["body"])
                        it["fm"] = fm
                        ledger.gate_log(conn, "REFER", it["name"],
                                        "重复印证 session=%s" % (sess or session or "anon"))
                continue

            # 同源判定**只在同圈内**做：同一个词在两个项目里可能指不同东西（A2A §6-A1 坑）
            # same 必须逐候选重置（漏了它会让上一候选的命中泄漏到下一候选）
            same, best, best_score = None, None, 0.0
            idx = scope_index.get(scope)
            if idx is not None:
                pos, s = idx.best_match(body)
                if pos >= 0:
                    best, best_score = scope_items[scope][pos], s
            if best is not None and best_score >= merge_th:
                same = best

            if same is not None:
                merged += 1
                # **H3：相似合并也算"这个候选被消费了"**。
                # 旧实现在 `continue` 前什么都不记，于是：
                #   · `unconsumed_in_file` 永远认为该候选还在 → pending 卡住不空；
                #   · 下一次 reconcile 看到同一句话仍是"未知指纹" → 再 +1 occurrences。
                # 结果是不新增任何候选也能无限灌水，而门② 拿 occurrences
                # 当提升判据 → `hits=0` 的条目照样进 L1（实测 2→5 并 promote）。
                # 指纹必须在这里进 `known`——它是"这个候选已落账"的唯一凭据。
                known.add(fp)
                if not dry_run:
                    fm = dict(same["fm"])
                    occ = _int(fm.get("occurrences")) + 1
                    fm["occurrences"] = str(occ)
                    fm["session_count"] = str(_bump_sessions(fm, sess or session))
                    fm["last_seen"] = paths.today()
                    fm["last_verified"] = paths.today()
                    fm["status"] = "active"
                    deferred[same["name"]] = (fm, same["body"])
                    same["fm"] = fm
                    ledger.gate_log(conn, "UPDATE", same["name"],
                                    "同源合并 score=%.3f from=%s session=%s"
                                    % (best_score, f.name, sess or session or "anon"))
                continue

            mid_out = "mem-%s-%s" % (paths.today().replace("-", ""), fp[:8])
            # **判圈终审（fail-open）**：judge 抛错/返回 None/给了不在 options 里的
            # 圈名 → 一律保持投递 scope。dry_run 不调（预演不为判圈花钱）。
            final_scope = scope
            if scope_judge is not None and not dry_run:
                try:
                    verdict = scope_judge(body, scope, circle_options)
                    v = store.norm_scope(verdict) if isinstance(verdict, str) else ""
                    if v and v != store.norm_scope(scope) and v in circle_options:
                        final_scope = v
                        rescoped.append({"id": mid_out, "from": scope, "to": v})
                except Exception:  # noqa: BLE001 - judge 是外挂能力，坏了不挡门①
                    pass
            meta = {
                "id": mid_out, "type": ctype, "status": "active", "fate": "retained",
                "scope": final_scope, "created": paths.now(), "first_seen": paths.today(),
                "last_seen": paths.today(), "last_verified": paths.today(),
                "occurrences": "1", "session_count": "1",
                "sessions": _session_hash("", sess or session),
                "fp": fp, "source": f.name,
                "superseded_by": "", "superseded_reason": "", "superseded_at": "",
                "invalid_from": "",
            }
            if not dry_run:
                deferred[mid_out] = (meta, body)
                conn.execute(
                    "INSERT OR IGNORE INTO candidate VALUES (?,?,?,?,?,?,?)",
                    (fp, mid_out, ctype, final_scope, body, sess or session or f.name, paths.now()))
                ledger.gate_log(conn, "ADD", mid_out,
                                "type=%s scope=%s file=%s" % (ctype, final_scope, f.name))
                if final_scope != scope:
                    ledger.gate_log(conn, "RESCOPE", mid_out,
                                    "from=%s to=%s judge=%s" % (scope, final_scope, judge_name))
            known.add(fp)
            ids.append(mid_out)
            new += 1
            # **本轮新增的条目也要进 by_fp**：否则同一批候选里"同一句话出现两次"
            # 只会命中 `known`（走 dup 分支但 by_fp 里没有它 → 什么也不记）。
            by_fp[fp] = {"name": mid_out, "fm": meta, "body": body, "status": "active",
                         "type": ctype, "scope": scope}
            per_file[f.relative_to(root.pending).as_posix()] = \
                per_file.get(f.relative_to(root.pending).as_posix(), 0) + 1

        # **读失败留痕**（H2：损坏必须可见）：iter_candidates 对读不了的候选
        # 文件不再吞成空串（空串会让归档段判「无未消费候选」→ mark_consumed
        # 静默改名 .done.md，候选无声丢失），而是留 None 哨兵并把文件留在
        # pending 原地。这里把哨兵如实落账（与 load_detail/scan_damaged 的
        # 「读不了」清单同口径）；顺带复检一次区分瞬时/持续——复检成功的文件
        # 下轮门① 自然重整，持续失败的每轮都留痕，不会被翻篇。
        damaged: list[dict] = []
        for p in sorted(file_text):
            if file_text[p] is not None:
                continue
            try:
                # 复检必须走 vault 感知挂点（2026-11-19 复审必改，与当轮读同
                # 一口径）：裸 paths.read_text 在 vault 根上「读得动密文字节」
                # ——密钥缺失/换钥的持续解密失败会被误判成「瞬时错误，文件留
                # 在 pending 下轮重整」，而该文件永远不会被重整，每轮重复落同
                # 一行假诊断（评审实测复现）。改走 store._md_read（plain 根
                # 逐字节同形，零行为变化；解密失败同抛 VaultKeyError=OSError
                # 家族，被下方 except 如实接住）。
                store._md_read(p, p, strict=True)
                why = "读不了：门① 当轮读失败、复检成功（瞬时错误，文件留在 pending 下轮重整）"
            except OSError as exc:
                why = "读不了：%s" % str(exc)[:80]
            damaged.append({"id": p.stem, "path": str(p), "why": why})
        if damaged and not dry_run:
            for d in damaged:
                ledger.event(conn, "gate1.pending-read-failed", d["id"],
                             "%s %s" % (d["path"], d["why"]))

        # 显式取代（外部调用 `supersede` 落账；此处只统计供报告）
        superseded = int(conn.execute(
            "SELECT count(*) FROM gate_log WHERE action='SUPERSEDE'").fetchone()[0] or 0)

        # **写缓冲统一落盘 + fsync 屏障**（v3.4.2 热点）：候选循环里攒的
        # detail 写在这里一次性写出；sync_writes() 必须在 mark_consumed 改
        # 候选文件名**之前**——一旦改名，detail 就是唯一副本，落盘顺序不能倒
        # （语义见 paths.sync_writes）。dry_run 时缓冲为空，两行都是 no-op。
        for _name, (_fm, _body) in deferred.items():
            root.write_item(_name, _fm, _body)
        deferred.clear()
        paths.sync_writes()

        if archive and not dry_run:
            # 只消费"里面的每一条都能在 detail/candidate 里找到指纹"的文件。
            # `only` 用**相对路径**（不是文件名）：同名不同圈的两个候选文件必须分别判，
            # 否则只整合了一个却把另一个也改名 → 那个圈的记忆永久丢失（实测复现）。
            live = [p for p in root.pending.rglob("*.md")
                    if "archive" not in p.relative_to(root.pending).parts
                    and "quarantine" not in p.relative_to(root.pending).parts
                    and store.is_pending_active(p.name)]
            # **单遍归档判定**（v3.4.2 热点 9 收口：在读文件只读一遍）：
            #   · 只看主循环真正读过的文件（file_text 的键）——limit 截断后的文件
            #     本轮没读过，也不判消费（它们的候选下轮门① 按同样口径处理，
            #     顺带消掉"未整合先归档"的边界）；不再对 149 个没上场的文件各读一遍；
            #   · 判「消费完没有」与收集 H3 待剔除指纹共用 file_text 里那遍读 +
            #     store.unconsumed_counts，不再各自回磁盘；
            #   · 顺带修 H3 的时序 bug：旧代码在 mark_consumed 改名**之后**才回读
            #     `pending/<rel>`（此时已是 .done.md，读失败落空）→ known.discard
            #     全程 no-op，防回退实际没生效；现在指纹在改名前收集，剔除真正发生。
            #   · 读失败的文件在 file_text 里是 **None 哨兵**（iter_candidates 已
            #     strict 化）——与 limit 截断的"没读过"一样不判消费：宁可留在
            #     pending 下轮重整，绝不把读不了的文件当"全部已消费"改名归档
            #     （损坏留痕见上方 damaged 段）。
            consumable: set[str] = set()
            consumed_fps: set[str] = set()
            for p in live:
                raw = file_text.get(p)
                if raw is None:
                    continue   # 没读过（limit 截断）或读失败哨兵——都不判消费
                unconsumed, fps = store.unconsumed_counts(
                    raw, store.scope_of_file(p, root.pending), known, body_max)
                if unconsumed == 0:
                    consumable.add(p.relative_to(root.pending).as_posix())
                    consumed_fps.update(fps)
            # conn+fps 显式传参（M1-G4-3 接线前收口 ③ 裁决方案②）：消费指纹先归集
            # candidate_consumed 并提交、再改名（「已改名必已归集」）——replay 的
            # 窄扫（不读历史 .done/.rejected）以此为前提。fps 用主循环单遍读的
            # 产出（v3.4.2 热点 9：归集不回读文件付第二遍）；无 conn 的调用方
            # 退回纯改名（fail-open，已知边界见 store.replay_pending docstring）。
            n = (store.mark_consumed(root.pending, only=consumable, conn=conn,
                                     fps=consumed_fps)
                 if consumable else 0)
            # **H3 防回退**：已消费文件里的候选指纹，不能再留在 `known` 里参与判重。
            # 否则同一句话只要被投递第二次（改标点就够），就会再次以 "dup" 身份
            # 去 `+1 occurrences`，于是"不新增任何候选、连跑 reconcile"也能无限灌水
            # （实测 2→3→4→5），而门② 拿 occurrences 当提升判据 → hits=0 也进 L1。
            # 它们既已在 detail 里（走 known 会重复计数），也不该再进本轮统计，
            # 所以直接剔除：等价于"这个文件已经彻底处理完，翻篇"。
            known -= consumed_fps
        else:
            n = 0
        # **FTS 索引增量更新**（v3.5.1 修复：此前核心写入路径从不更新索引，
        # 导致 CLI search 恒降级 scan，`degraded:true` 永远为真）。
        #
        # 为什么挂在这里而不是 gates 的别处：本段是"新条目已落 detail、账已记、
        # 尚未 commit"的唯一收敛点，conn 在事务内、ids 是本次新增条目的 id 集。
        # 旧实现里 fts_index.upsert 只被 attachment.py 调用（附件 caption 面），
        # 而 detail 条目的索引只在 evals/tools/bench/tests 里被 rebuild——
        # 生产路径从来没有建过 FTS 表，这是审计实测的根因。
        #
        # 口径（与 fts_index 契约一致）：
        #   · 配置门控（2026-12-02 评审必改，键见 config.FTS_INCREMENTAL_MAINTAIN）：
        #     挂钩一上 search 通道分野即变（FTS 通道由缺席转在场，融合分变），
        #     sa 契约 no-role #7 search golden 逐字节红（实测 3 轮连红，score
        #     0.2236→0.0328）——先重抓 golden[7]（2026-12-02，hybrid 融合档
        #     wire 形）再翻转默认，既定流程履行完毕，现在默认开（关闭=eco.toml
        #     显式 false；授权链见 config.py 该键注记）。
        #   · 只 upsert 本次新增的 id（增量，不做全量 rebuild）——rebuild 是
        #     O(全库)，不能按门跑；全量重建入口留给显式 reindex
        #   · 同事务：索引行与 detail 落盘/账行一起提交，回滚即一起回滚
        #   · 失败不阻塞门①（索引缺席是合法降级态，与 retrieve._fts_channel
        #     的 fail-open 同款）但**不静默**（2026-12-02 评审必改：原
        #     except:pass 使钩子效果非确定、回归 8 轮里 1 轮绿异常不可归因；
        #     ensure 返 False=FTS5 缺席/只读连接同样记错，不静默跳过——
        #     第3轮评审必改②的半边残形收口）：errors 进
        #     out["fts_incremental_errors"]（增量字段，同 damaged 形态：happy
        #     path 输出逐字节不动，调用方按未知字段忽略）。
        fts_errs: list[str] = []
        _fts_on = cfg.get("FTS_INCREMENTAL_MAINTAIN", True)
        if isinstance(_fts_on, str):   # pii._flag 同款容错（手写 "false"/"off" 形态）
            _fts_on = _fts_on.strip().lower() in ("1", "true", "on", "yes", "y")
        if not dry_run and ids and _fts_on:
            try:
                from . import fts_index
                if fts_index.ensure(conn):
                    by_id = {it.get("fm", {}).get("id") or it.get("name"): it
                             for it in by_fp.values()}
                    for mid in ids:
                        it = by_id.get(mid)
                        if it is None:
                            continue
                        fts_index.upsert(conn, {
                            "id": mid,
                            "kind": it.get("type") or "semantic",
                            "scope": it.get("scope") or "global",
                            "body": it.get("body") or "",
                        })
                else:
                    fts_errs.append(
                        "fts5-unavailable:mem_fts 建表失败（FTS5 缺席/只读连接）"
                        "——增量索引跳过，search 维持降级档")
            except Exception as exc:   # noqa: BLE001 — 索引面故障不阻塞写入，但必须可见
                fts_errs.append("%s: %s" % (type(exc).__name__, str(exc)[:120]))
        if not dry_run:
            conn.commit()
        out = {"ok": True, "scanned": scanned, "new": new, "dups": dup,
               "merged": merged, "superseded_total": superseded,
               "consumed_files": n, "ids": ids[:50],
               "rescoped": rescoped[:50],
               "blocked": blocked[:10], "dry_run": dry_run}
        if damaged:
            # **增量字段，仅损坏时出现**：happy path 输出形态逐字节不动
            # （契约 golden 钉着 gate1），调用方按"未知字段忽略"消化。
            out["damaged"] = damaged
        if fts_errs:
            # **增量字段，仅 FTS 增量挂钩失败时出现**（同 damaged 形态；
            # 2026-12-02 评审必改：静默跳过的可见化出口）
            out["fts_incremental_errors"] = fts_errs[:10]
        if pii_rejected:
            out["pii_rejected"] = pii_rejected   # 同款增量字段（V7/⑯ 写入面拒收）
        if pii_quarantine_errors:
            out["pii_quarantine_errors"] = pii_quarantine_errors[:10]
            # 截断账（评审必改 2026-11-21）：[:10] 只是展示面，失败总量必须
            # 可数——total 键让「报告里 10 条 + 盘外还有多少」不再靠猜。
            out["pii_quarantine_errors_total"] = len(pii_quarantine_errors)
        if pii_ledger_unavailable:
            out["pii_ledger_unavailable"] = pii_ledger_unavailable[:10]
            out["pii_ledger_unavailable_total"] = len(pii_ledger_unavailable)
        return out
    finally:
        conn.close()


def supersede(root, old_id: str, new_id: str, reason: str = "",
              invalid_from: str = "") -> dict:
    """把 `old_id` 标记为被 `new_id` 取代（**不删文件**，只改 frontmatter + 落账）。

    **bi-temporal（有效/失效双时间轴）**：
      · `superseded_at` = 记账时间（transaction time）——"我们**何时发现并登记**了取代"；
      · `invalid_from`  = 有效时间（valid time）——"旧事实**在现实中从何时起**不再成立"。
    两者可以不同：比如"端口上周就换了，今天才记进记忆"。`invalid_from` 缺省 =
    记账当天（发现即失效），SUPERSEDE 账行会记 `invalid_from=… defaulted`，让
    "这条的失效时间是推断的"这件事可溯源，而不是两种语义混在一个字段里。

    入参同是自由文本注入面（`reason`/`invalid_from` 都逐行落 frontmatter +
    账行 note）：两者都过 `store.one_line`；`invalid_from` 另做 YYYY-MM-DD
    日期形校验（rel 触发器按定长 10 取日期），垃圾入参报 `bad-invalid-from`。

    回滚：`restore_superseded()` 把 fate 改回 retained / status 改回 active。
    """
    if str(old_id) == str(new_id):
        return {"ok": False, "error": "self-reference",
                "detail": "不能让一条记忆取代它自己（会把 status 改成 archived 且 superseded_by 指向自己）"}
    old = root.item(old_id)
    if old is None:
        return {"ok": False, "error": "not-found", "id": old_id}
    new = root.item(new_id)
    if new is None:
        return {"ok": False, "error": "not-found", "id": new_id}
    at = paths.today()
    # invalid_from 同面收口（2026-11-16 评审第 2 条）：inv 逐行写 frontmatter
    # （下文 fm.update）+ 拼账行 note，与 reason 同是注入面——reason 过了
    # one_line 而 inv 没过，"2026-01-01\nscope: global" 即双 scope 行、后键
    # 覆盖前键 → 条目被越权放宽（评审实测跨圈越权）。故 inv 先过 one_line
    # 剥 \r\n/控制字符，再做日期形校验：rel 触发器按 substr(note, +13, 10)
    # 定长取日期（rel.py），非 YYYY-MM-DD 会取错段——垃圾入参显式报错，不
    # 静默回退成记账当天。
    inv = store.one_line(invalid_from)
    if not inv:
        inv = at
    else:
        from datetime import datetime
        try:
            datetime.strptime(inv, "%Y-%m-%d")
            if len(inv) != 10:
                raise ValueError(inv)
        except ValueError:
            return {"ok": False, "error": "bad-invalid-from", "invalid_from": inv,
                    "detail": "invalid_from 必须是 YYYY-MM-DD（rel 触发器按定长 10 "
                              "取日期）；留空 = 记账当天（发现即失效）"}
    # reason 边界收口（2026-11-16 评审）：\r\n/控制字符剥净（store.one_line，
    # frontmatter 键注入防线——superseded_reason 同样逐行落盘）；'invalid_from='
    # 标记串剥掉——reason 拼进账行 note 后，rel 触发器与 _parse_supersede 都取
    # 首次出现，reason 里带标记串会取错 valid_at（已知边界的输入面收口）。
    # 零正则口径（tests/test_r4_runner.py TZeroRegex）：str.find 循环剥标记段。
    reason = store.one_line(reason)
    while True:
        i = reason.find("invalid_from=")
        if i < 0:
            break
        j = reason.find(" ", i)
        reason = store.one_line(reason[:i] + (" " + reason[j:] if j >= 0 else ""))
    fm = dict(old["fm"])
    fm.update({"fate": "superseded", "status": "archived",
               "superseded_by": str(new["fm"].get("id") or new["name"]),
               "superseded_reason": (reason or "manual")[:80],
               "superseded_at": at,
               "invalid_from": inv})
    root.write_item(old["name"], fm, old["body"])
    conn = root.connect()
    try:
        ledger.gate_log(conn, "SUPERSEDE", old["name"],
                        "by=%s reason=%s invalid_from=%s%s"
                        % (new["fm"].get("id") or new["name"], reason[:60], inv,
                           "" if invalid_from else " (defaulted)"))
        paths.sync_writes()   # detail 重写已攒账：ledger 落库前先落盘
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "superseded": old["name"], "by": new["name"]}


def restore_superseded(root, name: str) -> dict:
    """回滚取代（C4：反向操作本身也要可测）。

    **只对"被取代"的条目有效**：对一条被门④ `archived`（遗忘曲线归档）的条目调用
    restore，会把门④的归档决定抹掉——那是另一个门的状态迁移，不是"取代"的回滚
    （实测：对 archived 条目 restore 会直接复活成 active，门④的历史痕迹消失）。
    真要复活归档条目，用 `bring_back()`，它会留下明确的账。
    """
    it = root.item(name)
    if it is None:
        return {"ok": False, "error": "not-found", "name": name}
    fate = (it["fm"].get("fate") or "").strip().lower()
    if fate != "superseded":
        return {"ok": False, "error": "not-superseded", "name": name, "fate": fate,
                "detail": "这条不是被取代状态（fate=%s）；复活归档条目请用 bring_back"
                          % (fate or "(空)")}
    fm = dict(it["fm"])
    fm.update({"fate": "retained", "status": "active",
               "superseded_by": "", "superseded_reason": "", "superseded_at": "",
               "invalid_from": ""})
    root.write_item(it["name"], fm, it["body"])
    conn = root.connect()
    try:
        ledger.gate_log(conn, "RESTORE", it["name"], "回滚取代")
        paths.sync_writes()   # detail 重写已攒账：ledger 落库前先落盘
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "restored": it["name"]}


def bring_back(root, name: str, reason: str = "") -> dict:
    """把归档/休眠的条目**显式**恢复成 active（留一笔账，不伪装成"没被归档过"）。"""
    it = root.item(name)
    if it is None:
        return {"ok": False, "error": "not-found", "name": name}
    fm = dict(it["fm"])
    was = fm.get("status")
    fm.update({"status": "active", "fate": "retained",
               "last_verified": paths.today(), "bring_back_at": paths.today(),
               "bring_back_reason": (reason or "manual")[:80]})
    root.write_item(it["name"], fm, it["body"])
    conn = root.connect()
    try:
        ledger.review_log(conn, "bring_back", it["name"],
                          "was=%s reason=%s" % (was, reason[:60]))
        paths.sync_writes()   # detail 重写已攒账：ledger 落库前先落盘
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "restored": it["name"], "was": was}


def quarantine_copy(root, name: str, reason: str) -> dict:
    """把条目**复制**到隔离区（不是移动、不是删除）——用于"判不清谁新"的冲突。"""
    it = root.item(name)
    if it is None:
        return {"ok": False, "error": "not-found", "name": name}
    root.quarantine.mkdir(parents=True, exist_ok=True)
    target = root.quarantine / ("%s.%s.md" % (name, paths.stamp()))
    paths.write_atomic(target, store.dump_frontmatter(
        dict(it["fm"], quarantine_reason=reason[:120], quarantined_at=paths.now()),
        it["body"]))
    conn = root.connect()
    try:
        ledger.gate_log(conn, "QUARANTINE", name, reason[:200])
        paths.sync_writes()   # 隔离副本已攒账：ledger 落库前先落盘
        conn.commit()
    finally:
        conn.close()
    return {"ok": True, "quarantined": str(target)}


# ── 门② 配额巩固 ─────────────────────────────────────────────────────

def quota(root, dry_run: bool = False) -> dict:
    """L1 视图由核心计算：**提升 L2→L1** 与 **超限挤出 L1→L2**。

    关键修复（相对旧实现）：提升判据不再要求"L1 里已有同源条目"——那让慢路径永远空转。
    新判据（任一成立即可，且 status=active 且非冷却期）：
      A. occurrences>=3 且 session_count>=2（旧快路径，保留）
      B. 驻留 premium_days>=14 且 被检索命中>=2（**新**：有使用证据就够）
      C. occurrences>=2 且 驻留>=14（**新**：被重申过且沉淀够久）
    防震荡（照抄旧实现的三条，实测有效）：
      1) 挤出时优先排非高价值条目；2) 挤出落 L1 的条目有冷却期；3) 本轮刚提升的
         条目在同轮挤出里被保护；若仍超限则撤销本轮提升。
    """
    cfg = config.load(root.path)
    mem_quota = int(cfg.get("MEMORY_QUOTA", store.MEMORY_QUOTA))
    ratio = float(cfg.get("QUOTA_TRIGGER_RATIO", store.QUOTA_RATIO))
    trigger = int(mem_quota * ratio)
    min_occ = int(cfg.get("PROMOTE_MIN_OCCURRENCES", 3))
    min_sess = int(cfg.get("PROMOTE_MIN_SESSIONS", 2))
    promo_types = tuple(cfg.get("PROMOTE_TYPES", ("semantic", "procedural")))
    stable_days = int(cfg.get("PROMOTE_STABLE_DAYS", 14))
    min_hits = int(cfg.get("PROMOTE_MIN_HITS", 2))
    cooldown = int(cfg.get("EXTRUDE_COOLDOWN_DAYS", 30))
    promo_max = int(cfg.get("PROMOTE_MAX_PER_RUN", 8))

    conn = root.connect()
    try:
        stats = _hit_stats(conn)
        items = root.items()

        # ---- 提升候选 ----
        cands, blocked = [], []
        for it in items:
            fm = it["fm"]
            if it.get("status") != "active":
                continue
            if it.get("type") not in promo_types:
                blocked.append({"id": it["name"], "why": "type-not-promotable"})
                continue
            if fm.get("origin_session_id") == "extrude-from-L1":
                age = paths.days_between(fm.get("created") or fm.get("first_seen") or "")
                if age is not None and age < cooldown:
                    blocked.append({"id": it["name"], "why": "cooldown"})
                    continue
            occ = _int(fm.get("occurrences"))
            sess = _int(fm.get("session_count"))
            hits = int(stats.get(_hit_key(it), (0, ""))[0])
            age = paths.days_between(fm.get("first_seen") or fm.get("created") or "") or 0.0
            why = []
            if occ >= min_occ and sess >= min_sess:
                why.append("A:occurrences")
            if age >= stable_days and hits >= min_hits:
                why.append("B:used")
            if occ >= 2 and age >= stable_days:
                why.append("C:reaffirmed")
            if not why:
                blocked.append({"id": it["name"], "why": "no-criterion",
                                "occ": occ, "sess": sess, "hits": hits,
                                "age_days": round(age, 1)})
                continue
            cands.append((it, why, hits, age))
        cands.sort(key=lambda x: (-x[2], -x[3]))
        cands = cands[:promo_max]

        # ---- 计算新 L1 视图 ----
        entries, nl = _read_l1(root.memory_md)
        before_chars = store.chars_of(entries)
        promoted, skipped = [], []
        # 同源保护：本轮被提升的条目在挤出阶段豁免
        promoted_previews = set()
        for it, why, hits, age in cands:
            preview = paths.norm_text(it["body"])[:120]
            if any(store.is_same_source(it["body"], e) for e in entries):
                skipped.append({"id": it["name"], "why": "already-in-L1"})
                continue
            entries.append(preview)
            promoted_previews.add(paths.norm_key(preview)[:30])
            promoted.append({"id": it["name"], "why": ",".join(why),
                             "hits": hits, "chars": len(preview)})

        # ---- 挤出 ----
        extruded = []
        if store.chars_of(entries) > trigger:
            hi_value, pinned = set(), set()
            for it in items:
                if _is_promotable(it, stats, promo_types, min_occ, min_sess,
                                  stable_days, min_hits):
                    hi_value.add(paths.norm_key(it["body"])[:30])
                if is_pinned(it):
                    # **pin 保留区**：与 protect 同级豁免（v17 对照 · 缺口 2）。
                    # 挤出按"近似 LRU"排序，pin 是人对这个排序的否决。
                    pinned.add(paths.norm_key(it["body"])[:30])
            entries, extruded = _extrude(
                root, items, entries, trigger, dry_run,
                protect=promoted_previews, hi_value=hi_value, pinned=pinned)
            # 仍超限且有提升 → 撤销本轮提升（旧实现的有效做法）
            if store.chars_of(entries) > trigger and promoted:
                reverted = [p["id"] for p in promoted]
                entries, _ = _read_l1(root.memory_md)
                # 撤销路径同样尊重 pin（否则"提升被撤销"会变成 pin 的旁路）
                extruded = _extrude(root, items, entries, trigger, dry_run,
                                    protect=set(), hi_value=set(), pinned=pinned)[1]
                promoted = []
                blocked.append({"why": "promote-reverted-over-quota", "ids": reverted})

        after_chars = store.chars_of(entries)

        if not dry_run:
            if promoted or extruded:
                # 挤出的 detail 副本必须先落盘再动 L1：L1 行一旦写没，detail
                # 就是唯一副本（屏障语义见 paths.sync_writes）。
                paths.sync_writes()
                paths.backup_before_write(
                    root.memory_md, tag="配额前",
                    keep=int(cfg.get("BACKUP_KEEP", config.BACKUP_KEEP)))
                paths.write_atomic(root.memory_md, store.serialize_l1(entries, nl))
            for p in promoted:
                ledger.quota_log(conn, "promote", p["id"],
                                 _line_of(items, p["id"]), "why=%s hits=%d" % (p["why"], p["hits"]))
            for e in extruded:
                ledger.quota_log(conn, "extrude", e["slug"], e["preview"], e["reason"])
            paths.sync_writes()   # L1 重写已攒账：ledger 落库前先落盘
            if not promoted and not extruded:
                ledger.quota_log(conn, "idle", "", "",
                                 "heartbeat 零动作（门在跑） chars=%d/%d" % (after_chars, trigger))
            conn.commit()
        return {"ok": True, "trigger": trigger, "quota": mem_quota,
                "chars_before": before_chars, "chars_after": after_chars,
                "promoted": promoted, "extruded": extruded,
                "skipped": skipped, "blocked_sample": blocked[:20],
                "blocked_count": len(blocked), "dry_run": dry_run}
    finally:
        conn.close()


def _is_promotable(it, stats, promo_types, min_occ, min_sess, stable_days, min_hits) -> bool:
    if it.get("status") != "active" or it.get("type") not in promo_types:
        return False
    fm = it["fm"]
    occ = _int(fm.get("occurrences"))
    sess = _int(fm.get("session_count"))
    hits = int(stats.get(_hit_key(it), (0, ""))[0])
    age = paths.days_between(fm.get("first_seen") or fm.get("created") or "") or 0.0
    return ((occ >= min_occ and sess >= min_sess)
            or (age >= stable_days and hits >= min_hits)
            or (occ >= 2 and age >= stable_days))


def _extrude(root, items, entries, trigger, dry_run, protect: set, hi_value: set,
             pinned: set | None = None):
    """按序挤出直到 ≤ trigger：①非高价值同源 → ②非高价值历史日期 → ③非高价值靠后。

    第 ③ 类的排序语义是**近似 LRU**：L1 是 append-only 的，**尾部就是最新条目**，
    所以"靠后 = 最新"应当**最后**才被挤出。旧写法用 `-idx` 把它排到最前
    （索引大的先挤），语义正好反了——那会把刚写进去的记忆立刻挤出去。
    正确排序键：同类内 `idx` 升序（文件里越靠前 = 越老 = 越先被挤出）。

    `pinned`（`pin: true` 的 detail 同源键）：与 protect 同级豁免——**永不挤出**。
    pin 是人对"越老越先挤"的显式否决；极端配额下 pin 条目宁可贵 L1 超限，
    也不能把人和约定挤出去（超额本身会由 health/门② 的账目可见，内容不丢）。

    每条被挤出的条目先保证 detail 里有同源副本（没有就现写一条），**绝不静默丢弃**。
    """
    cur = list(entries)
    extruded = []
    pinned = pinned or set()

    def norm30(s):
        return paths.norm_key(s)[:30]

    # v3.4.0（审计 01-P1-3）：只收 active 曾让「dormant/superseded 的圈条目
    # 被挤出」时查不到归属 → 以 scope=global 新建 active 副本——跨圈泄漏 +
    # 记忆重复（挤出泄漏的第三种状态形态，实测复现）。圈归属不随活性变化：
    # 收全部 status 的条目（already=True → 不新建副本，原条目仍在）。
    detail_pref = {norm30(it["body"]): (it.get("scope") or "global")
                   for it in items}
    order = []
    for idx, e in enumerate(cur):
        key = norm30(e)
        if key in protect or key in pinned:
            continue
        already = key in detail_pref
        prio = 0 if already else (1 if _has_hist_date(e) else 2)
        # 同类内：越靠前（越老）越先挤出 —— 这才是"近似 LRU"
        order.append((prio, idx, key, already))
    order.sort()
    for _prio, idx, key, already in order:
        if store.chars_of(cur) <= trigger:
            break
        if key in hi_value:
            continue
        entry = cur[idx]
        if not already and not dry_run:
            # 圈归属：能查到就沿用，查不到才 glob-al（不猜）
            _write_extruded_detail(root, entry, detail_pref.get(key, "global") or "global")
            detail_pref[key] = "global"
        cur[idx] = None
        extruded.append({"slug": _slug_of(entry), "preview": entry[:80],
                         "reason": "挤出-%s → 写入detail%s"
                                   % ("同源" if already else "近似LRU",
                                      "" if already else "（已落盘）")})
    return [e for e in cur if e is not None], extruded


_HIST_SEPS = frozenset("-/.年")


def _dec10(c: str) -> int | None:
    r"""ASCII 数字位 → 值；其余（含全角数字）→ None。

    原正则的 `[0-2]`/`[0-5]` 是 ASCII 字面字符类，而 `\d` 位认 Unicode 数字
    （isdecimal）——两种位型必须分开判，这里就是那个"ASCII 位"的判据。
    """
    return int(c) if "0" <= c <= "9" else None


def _has_hist_date(text: str) -> bool:
    r"""L1 条目里是否出现「历史日期」（决定挤出优先级：带历史日期的先挤）。

    零正则口径（R4 · runner 零正则）：四门 runner 里不许留正则解析面，本判定
    改为纯字符扫描，断言语义与原正则逐条对齐——
      · 分支 A：四位年份后跟「年」。年份 = 任意 19xx，或 20[0-2]x（2000-2029）；
      · 分支 B：四位年份后跟 `-`/`/`/`.`/`年` 之一，且再跟至少一位数字。
        年份收紧为 19xx 或 2000-2025（更远的 2026-2029 不算"历史"日期）。
    位型口径与旧正则逐位一致：世纪前缀 `19`/`20` 是 ASCII 字面（全角
    `１９９８年` 旧实现也不认）；`\d` 位认 Unicode 数字（`isdecimal`）；20xx
    的十位/个位上限（`[0-2]`/`[0-5]`）是 ASCII 字面类（`_dec10`）。从每个
    下标起扫、命中即真，与旧 search 的起点枚举一致。
    """
    s = text or ""
    for i in range(len(s) - 4):
        if s[i:i + 2] not in ("19", "20"):
            continue
        c3, c4 = s[i + 2], s[i + 3]
        if not (c3.isdecimal() and c4.isdecimal()):
            continue   # 两位年份尾必须是数字（\d 的 Unicode 口径）
        if s[i] == "1":                     # 19\d{2}：两个分支都认
            year_a = year_b = True
        else:                               # 20 …：十位是 ASCII [0-2]
            d3, d4 = _dec10(c3), _dec10(c4)
            year_a = d3 in (0, 1, 2)
            # 分支 B 收紧为 2000-2025：202x 档的个位是 ASCII [0-5]
            year_b = d3 in (0, 1) or (d3 == 2 and d4 is not None and d4 <= 5)
        nxt = s[i + 4]
        if year_a and nxt == "年":
            return True
        if year_b and nxt in _HIST_SEPS and i + 5 < len(s) and s[i + 5].isdecimal():
            return True
    return False


def _write_extruded_detail(root, entry: str, scope: str = "global") -> None:
    """把被挤出 L1 的条目落回 detail。

    **scope 必须由调用方传**：L1 是纯文本、不带圈元数据，但"这条属于哪个圈"
    在挤出时是已知的（它来自某个圈的 detail 或提升时的圈）。硬编码成 `global`
    会把 proj-a 的条目变成所有圈可见——实测：proj-a 经 L1 挤出后，
    `catalog(scope="proj-b")` 能看到它。
    找不到归属时才退回 global（保守：至少不丢内容）。
    """
    slug = _slug_of(entry)
    p = root.detail / (slug + ".md")
    if p.exists():
        return
    fm = {"id": slug, "type": "semantic", "status": "active", "fate": "retained",
          "scope": store.norm_scope(scope), "created": paths.now(),
          "first_seen": paths.today(), "last_seen": paths.today(),
          "last_verified": paths.today(),
          "occurrences": "1", "session_count": "1",
          "origin_session_id": "extrude-from-L1", "superseded_by": ""}
    root.write_item(slug, fm, entry)


def _slug_of(text: str) -> str:
    """条目 → 文件名安全的 slug。

    **必须只产出 `[A-Za-z0-9._-]`**：`root.write_item` 会校验名字（因为名字会拼进
    文件路径，而 `memory_load` 的 id 来自模型）。旧实现允许中文，于是 slug 里带
    中文 → 被校验拒掉（实测：门② 挤出时 `ValueError: 不安全的条目名`）。
    现在统一成 `e-<哈希6>`（可读性交给 frontmatter 的 body，不靠文件名）。
    """
    return "e-" + paths.fingerprint(paths.norm_text(text))[:12]


def _read_l1(path: Path) -> tuple[list[str], str]:
    return store.parse_l1(paths.read_text(path))


def _line_of(items, ident: str) -> str:
    # **匹配口径必须与调用方一致**（质量门①审查 P2）：quota 传的 ident 是
    # `it["name"]`（文件名），旧写法只认 `fm.id or name`——手写 detail 里
    # fm.id ≠ 文件名时 preview 记成空串，promote 声称对 l1_reconcile 失明。
    for it in items:
        if it["name"] == ident or (it["fm"].get("id") or it["name"]) == ident:
            return paths.norm_text(it["body"])[:80]
    return ""


def _hit_stats(conn) -> dict:
    """与 retrieve.hit_stats 单源（v3.4.2：读 hit_agg 汇总表，别再各写一份全表聚合）。"""
    return retrieve.hit_stats(conn)


def _hit_key(it: dict) -> str:
    """hit 统计的读取键——与落账口径（cli.py: fm.id or name）单源对齐。

    v3.4.0（审计 01-P2-3 / REVIEW S7）：门侧曾一律按文件名查、hit 表按 fm.id
    记——迁移条目「用了也被降级」（门④免降级、门②B 判据、检索加权三处同失准，
    这正是 v3.2.0 立项要修的核心病）。"""
    return str((it.get("fm") or {}).get("id") or it.get("name") or "")


def _int(v) -> int:
    # **YAML 合法引号数字**：`occurrences: "3"` 是合法 frontmatter，旧写法
    # `int('"3"')` 静默返回 0 → 该条目永远 no-criterion（v17 对照 §4 实测坑）。
    # 先剥一层成对引号再转。裸数字（现网 200/200 抽样全裸）行为不变。
    try:
        s = str(v).strip()
        if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
            s = s[1:-1].strip()
        return int(s)
    except (TypeError, ValueError):
        return 0


def is_pinned(it: dict) -> bool:
    """detail 的 `pin: true` 保留区标记（v17 对照 · 缺口 2）。

    pin 的语义是**人对淘汰系统的否决**：这条记忆不许被挤出 L1、不许被门④
    降级——"越老越先挤"的近似 LRU 对人和约定是错的（交接口中的例子）。
    宽松取值：`true/1/yes/on` 都算（frontmatter 是人手编辑的面，别苛刻）。
    """
    v = (it or {}).get("fm", {}).get("pin")
    if isinstance(v, bool):
        return v
    return str(v or "").strip().strip("\"'").lower() in ("true", "1", "yes", "on")


# ── session_count 的正确口径 ─────────────────────────────────────────
#
# **旧实现（以及本文件的第一版）把 session_count 写成
#   `max(现有, 1)` —— 它永远是 1。**
# 后果极严重：门② 的 A 判据要求 `session_count>=2`，于是这条判据在自己的实现里
# 结构性不可达——正是本项目立项要修的那个病（"门② 恒为 0"）被原样复刻了一遍。
#
# 正确做法：记录**出现过的会话集合的指纹**（`sessions` 字段存排序去重后的
# session 名的 sha1 前缀），每次合并把新会话并进去，`session_count` = 集合大小。
# 为什么不直接存会话名列表：frontmatter 是单行 `key: value`，列表会破坏格式；
# 而存哈希前缀足够判"是不是新会话"（碰撞概率可忽略），且不泄漏会话名。

def _session_hash(existing: str, session: str) -> str:
    """把 session 并入已有的会话集合指纹。空 session 不参与（匿名投递不算一次会话）。"""
    cur = set(x for x in str(existing or "").split(",") if x)
    s = (session or "").strip()
    if s:
        cur.add(paths.fingerprint("sess", s)[:10])
    return ",".join(sorted(cur))


def _bump_sessions(fm: dict, session: str) -> int:
    """把 session 并入 fm 的会话集合，返回新的 session_count。"""
    merged = _session_hash(fm.get("sessions") or "", session)
    fm["sessions"] = merged
    n = len([x for x in merged.split(",") if x])
    # 老库没有 sessions 字段但 session_count 已经是 N：取 max，别把历史计数抹掉
    return max(n, _int(fm.get("session_count")), 1)


# ── 门③ 画像蒸馏 ─────────────────────────────────────────────────────

def distill(root, dry_run: bool = False, llm=None) -> dict:
    """跨会话稳定事实 → USER 画像候选 → （观察期/交叉印证）→ USER.md。

    判稳**由规则做**，LLM 只做措辞（`llm=None` 时用原文截断，绝不因为没网就不动）。
    三个来源都落账：
      · `candidate`（新候选）
      · `promote`（晋升）
      · `blocked`（**为什么没晋升**——旧项目正是缺这一行，导致 89/0 无人能解释）
    """
    cfg = config.load(root.path)
    min_occ = int(cfg.get("DISTILL_MIN_OCCURRENCES", 2))
    min_sess = int(cfg.get("DISTILL_MIN_SESSIONS", 2))
    stable_days = int(cfg.get("DISTILL_STABLE_DAYS", 14))
    observe = int(cfg.get("DISTILL_OBSERVE_DAYS", 30))
    corroborate = int(cfg.get("DISTILL_CORROBORATE", 2))
    watermark = float(cfg.get("DISTILL_USER_WATERMARK", 0.90))
    max_trait = int(cfg.get("DISTILL_MAX_TRAIT", 80))
    max_promote = int(cfg.get("DISTILL_MAX_PROMOTE", 3))
    replace_ratio = float(cfg.get("DISTILL_REPLACE_RATIO", 0.80))
    user_quota = int(cfg.get("USER_QUOTA", store.USER_QUOTA))

    conn = root.connect()
    try:
        user_entries, nl = _read_l1(root.user_md)
        user_chars = store.chars_of(user_entries)
        stats = _hit_stats(conn)
        items = root.items()
        # 查重/活性索引（性能）：候选文件与 detail 各**只读一遍**。旧实现每个
        # 强条目都把全部候选重读解析一遍查重（`_candidate_exists`）、每个
        # observing 候选都把全部 detail 重读一遍查源活性（`_source_still_active`
        # → root.items()），两层 O(强条目×候选) 的文件 I/O——300 detail + 299
        # 候选实测一轮 13 万+ 次 read_text、~18s（同规模门②/门④ 各 ~60ms）。
        cand_idx = _load_candidate_index(root)
        src_status = _source_status_index(items)

        made, promote, rejected, blocked = 0, [], [], []
        if user_chars > user_quota * watermark:
            ledger.distill_log(conn, "skip", "", "USER 占用水位 %.0f%% > %.0f%%"
                               % (user_chars / max(1, user_quota) * 100, watermark * 100))
            conn.commit()
            return {"ok": True, "skipped": "user-watermark", "user_chars": user_chars,
                    "candidates": 0, "promoted": 0, "blocked": []}

        # ---- 阶段 1：产候选（规则判稳）----
        for it in items:
            fm = it["fm"]
            if it.get("status") != "active" or it.get("type") != "semantic":
                continue
            occ = _int(fm.get("occurrences"))
            sess = _int(fm.get("session_count"))
            hits = int(stats.get(_hit_key(it), (0, ""))[0])
            age = paths.days_between(fm.get("first_seen") or fm.get("created") or "") or 0.0
            strong = (occ >= min_occ and sess >= min_sess) or (age >= stable_days and hits >= 1)
            if not strong:
                blocked.append({"id": it["name"], "why": "not-stable",
                                "occ": occ, "sess": sess, "age_days": round(age, 1)})
                continue
            # trait 先算——**查重与写入用同一个 trait**（审计 01-P1-2：旧实现
            # 写入用 trait(80)、查重用完整正文(60)，低词密度正文两边永不相等，
            # 于是观察期归零 + 垃圾 trait 重复晋升）。
            trait = _trait_of(it["body"], max_trait, llm)
            # **归一后为空的 trait 不许进候选**：正文全是 `-`、标点、空格时
            # （`"- - - ..."`），截断后的 trait 可能一个词字符都不剩。这种"画"进
            # USER.md 毫无信息量，而且它的 `_cand_key` 是空串——会与所有其它
            # 空键互相碰撞（fail-open 方向错了）。记一笔 skip 便于观测。
            if not _cand_key(trait):
                if not dry_run:
                    ledger.distill_log(conn, "skip", it["name"],
                                       "trait 归一后为空（正文无词字符）：%r" % trait[:40])
                blocked.append({"id": it["name"], "why": "empty-trait"})
                continue
            if _candidate_exists(cand_idx, trait):
                # **同一事实被更多会话印证 → 提升 corroborate**
                # 旧实现只写死 `corroborate: "1"`，从来没有任何自增点，于是
                # "交叉印证可提前晋升"这条旁路实际上只能靠手工改文件触发
                # （实测：7 个会话重申同一句，corroborate 仍是 1）。
                if not dry_run:
                    _corroborate_candidate(root, it, conn, trait, cand_idx)
                continue
            cname = _slug_of(trait) + ".md"
            # **corroborate 的初值 = 实际看到过这条事实的独立会话数**（数 `sessions`
            # 集合，不是 `session_count` 字段）。这是"交叉印证旁路"的数据来源：
            #   · 写死 1 → "5 个会话都印证过"和"只见过 1 次"长得一样，旁路永远等不到 2；
            #   · 用 session_count → 手工把计数改成 2 就能绕过观察期，
            #     而"session_count=2"完全可能只是同一个会话内被重申了两次。
            seen = [x for x in str(it["fm"].get("sessions") or "").split(",") if x]
            n_seen = max(1, len(seen))
            meta = {"source": it["name"], "created": paths.today(),
                    "status": "observing", "sessions": str(max(1, sess)),
                    "occurrences": str(occ),
                    "corroborate": str(n_seen),
                    "sessions_seen": ",".join(seen)}
            # 索引先登记（dry_run 也登记）：同轮再有同 trait 的强条目要走上面
            # 的查重/印证分支——与真实跑一遍的可见性口径一致，dry_run 只挡落盘。
            cand_idx.setdefault(_cand_key(trait),
                                {"path": root.user_candidates / cname,
                                 "fm": meta, "body": trait})
            # **dry_run 不写候选文件**：此处的 write_atomic 曾不受 dry_run 保护，
            # 一次预演能净增几百个候选文件，下一轮重读面继续变大（性能放大器
            # 兼语义副作用——预演本该与门① 同契约：什么都不落盘）。
            if not dry_run:
                root.user_candidates.mkdir(parents=True, exist_ok=True)
                paths.write_atomic(root.user_candidates / cname,
                                   store.dump_frontmatter(meta, trait))
                ledger.distill_log(conn, "candidate", it["name"],
                                   "trait=%s" % trait[:60])
            made += 1

        # ---- 阶段 2：候选 → USER.md（观察期满 或 交叉印证）----
        # 阶段 1 新写/印证加码的候选先落盘，再进入改名标记——改名后候选文件
        # 就是该 trait 的唯一副本（屏障语义见 paths.sync_writes）。
        paths.sync_writes()
        for cf in sorted(root.user_candidates.glob("*.md")):
            if _is_marked_candidate(cf.name):
                continue
            fm, body = store.parse_frontmatter(paths.read_text(cf))
            if (fm.get("status") or "").strip().lower() not in ("observing", ""):
                continue
            age = paths.days_between(fm.get("created") or "") or 0.0
            corr = _int(fm.get("corroborate"))
            src_ok = _source_still_active(root, fm.get("source") or "", src_status)
            if not src_ok:
                rejected.append({"cand": cf.name, "why": "source-gone"})
                ledger.distill_log(conn, "rejected", cf.name, "源条目已降级/被取代")
                if not dry_run:
                    # **必须改名**，否则下一轮还会重复 rejected（实测：连带 4 轮
                    # 全在刷同一条，账本被噪音淹没——正是 ledger 自己批评的那类问题）
                    _mark_candidate(cf, "rejected")
                continue
            if age < observe and corr < corroborate:
                blocked.append({"cand": cf.name, "why": "observing",
                                "age_days": round(age, 1), "need_days": observe,
                                "corroborate": corr, "need_corroborate": corroborate})
                continue
            if len(promote) >= max_promote:
                blocked.append({"cand": cf.name, "why": "batch-limit"})
                continue
            trait = paths.norm_text(body)[:max_trait]
            if not trait:
                continue
            # 同义替换（≥ replace_ratio）→ 整块替换；否则追加
            hit_idx, best = None, 0.0
            for i, e in enumerate(user_entries):
                s = similarity.ratio(trait, e)
                if s > best:
                    hit_idx, best = i, s
            if hit_idx is not None and best >= replace_ratio:
                old = user_entries[hit_idx]
                user_entries[hit_idx] = trait
                promote.append({"cand": cf.name, "mode": "replace", "ratio": round(best, 3),
                                "old": old[:60], "trait": trait})
            elif hit_idx is not None and best >= 0.6:
                # 相似但非同义 → 不替换（防误伤行为规则），留候选
                blocked.append({"cand": cf.name, "why": "similar-not-same",
                                "ratio": round(best, 3)})
                continue
            else:
                user_entries.append(trait)
                promote.append({"cand": cf.name, "mode": "append", "ratio": round(best, 3),
                                "trait": trait})
            if not dry_run:
                _mark_candidate(cf, "promoted")
                ledger.distill_log(conn, "promote", cf.name, "mode=%s ratio=%.3f"
                                   % (promote[-1]["mode"], best))

        if not dry_run and promote:
            paths.backup_before_write(root.user_md, tag="蒸馏前",
                                      keep=int(cfg.get("BACKUP_KEEP", config.BACKUP_KEEP)))
            paths.write_atomic(root.user_md, store.serialize_l1(user_entries, nl))
        if not dry_run:
            if not made and not promote:
                ledger.distill_log(conn, "idle", "", "heartbeat 零动作（门在跑）")
            paths.sync_writes()   # USER.md 重写已攒账：ledger 落库前先落盘
            conn.commit()
        return {"ok": True, "candidates": made,
                "promoted": len(promote), "promote": promote,
                "rejected": rejected, "blocked": blocked[:20],
                "blocked_count": len(blocked),
                "user_chars": store.chars_of(user_entries),
                "user_quota": user_quota, "dry_run": dry_run}
    finally:
        conn.close()


# 候选终态的**动作枚举**（R4 · runner 零正则）：门③ 对一个候选的全部处置只有
# 这三种落点。旧实现把枚举值编码进文件名、再用正则解析回来——现在枚举即约束：
# `_mark_candidate` 只接受枚举内的动作，`_is_marked_candidate` 按点号段做成员
# 测试，不再有正则解析面。
_CAND_TERMINAL = frozenset({"promoted", "rejected", "approved"})


def _is_marked_candidate(name: str) -> bool:
    """候选文件是否已被标记终态（promoted / rejected / approved）。

    **不能用 `endswith(".promoted.md")`**（审计 01-P1-2 的放大器）：`_mark_candidate`
    在目标名已存在时走 `"%s.%s.%s.md" % (cf.name, status, stamp_ms())`，
    产出 `xxx.promoted.1730000000000.md`——不以 `.promoted.md` 结尾，于是
    下一轮又把它当活候选再晋升一次、再改名一次，文件与账本无界增长。

    零正则口径：终态标记是动作枚举（`_CAND_TERMINAL`），判定 = 文件名按点号
    切段后对枚举做成员测试。**首段必须跳过**——它是不带点号前缀的 slug 本身，
    一个恰好叫 `promoted.md.bak` 的普通文件不能因为首段同名字被误判成终态
    （活候选被误判 → 永远不会被晋升，test_core 钉着这条反例）。
    """
    return any(seg in _CAND_TERMINAL for seg in str(name or "").split(".")[1:])


def _mark_candidate(cf: Path, status: str) -> None:
    """给候选文件改名标记终态（`promoted` / `rejected`）。

    这是**候选标记的改名**，不是记忆删除：内容已在 `.promoted.md` / `.rejected.md` 里。
    `load_candidates` / 阶段 2 都按后缀跳过它们，所以不会再重复处理。

    动作枚举约束（R4 · runner 零正则）：`status` 必须落在 `_CAND_TERMINAL` 里，
    枚举外的动作在此就地拒绝——不再靠调用方自律，改名文件名与判定口径永远
    由同一份枚举背书。
    """
    if status not in _CAND_TERMINAL:
        raise ValueError("非法候选终态动作：%r（枚举=%s）"
                         % (status, ",".join(sorted(_CAND_TERMINAL))))
    try:
        target = cf.with_name("%s.%s.md" % (cf.name, status))
    except (ValueError, OSError):
        return
    if target.exists():
        target = cf.with_name("%s.%s.%s.md" % (cf.name, status, paths.stamp_ms()))
    try:
        cf.rename(target)
    except OSError:
        pass


def _cand_key(trait: str) -> str:
    """候选「是不是同一个事实」的**唯一判定口径**（单源）。

    为什么必须是单源（审计 01-P1-2）：
      旧实现两头口径错位——写入时候选正文是 `norm_text(body)[:80]`（trait，
      80 字符），而查重时拿 `norm_key(条目完整正文)[:60]` 去比候选正文。
      只要正文前 80 个 norm_text 字符里词字符不足 60（正文含大量 `-`、标点、
      空格，例如 `"- - - ... 用户只在意简洁"`），两个键**永不相等** →
      `_candidate_exists` 每轮都判"不存在" → 重写同名候选（`created` 归零，
      30 天观察期结构性失效）→ 若 `sessions` ≥2 还当轮走交叉印证旁路把垃圾
      trait 晋升进 USER.md，同时每轮多一个 `.promoted.<stamp>.md` 文件。

    口径：先把 trait 归一成 key（去空白/标点/下划线），再截 60。
    两端都调这一个函数，任何一端要改都必须同时改这里。
    """
    return paths.norm_key(trait)[:60]


def _fm_observing(fm: dict) -> bool:
    """候选 frontmatter 是否处于观察态（缺 status 视为 observing——空态放行）。"""
    return (fm.get("status") or "").strip().lower() in ("observing", "")


def _load_candidate_index(root) -> dict:
    """user_candidates **一次读全** → {_cand_key(正文): {path, fm, body}}。

    这是门③ 查重/印证的唯一读取面（性能：旧实现把它们做成每个强条目重读
    全部候选的 O(强条目×候选) 文件 I/O）。同键多文件时**优先 observing 状态
    的文件**，没有才取 glob 序第一个——与旧逐文件扫描的命中语义一致：
    `_candidate_exists` 任何状态都算"存在"（键在即真），`_corroborate_candidate`
    只更新 observing 的那个。已标记终态的改名文件（`xxx.promoted.md`）也进
    索引：改名不改内容，旧扫描同样读它们。
    """
    idx: dict[str, dict] = {}
    d = root.user_candidates
    if not d.is_dir():
        return idx
    for cf in d.glob("*.md"):
        cfm, cbody = store.parse_frontmatter(paths.read_text(cf))
        k = _cand_key(cbody)
        cur = idx.get(k)
        if cur is None or (_fm_observing(cfm) and not _fm_observing(cur["fm"])):
            idx[k] = {"path": cf, "fm": cfm, "body": cbody}
    return idx


def _corroborate_candidate(root, it: dict, conn, trait: str = "",
                           idx: dict | None = None) -> int:
    """把条目**真实见过的会话集合**并入对应的 observing 候选，返回新的 corroborate。

    **不能用条目名的哈希冒充会话**：那会凭空多算一个来源，于是"单会话反复重申"
    也会被当成"交叉印证"，直接绕过观察期（实测：单会话候选被提前晋升）。
    正确来源是条目的 `sessions` 字段（由门① 按候选文件名里的真实 session 累加）。
    `idx` 是 distill 预读的候选索引（`_load_candidate_index`）；不传则现读一遍
    （单次调用正确，循环里调必须传，否则退回 O(强条目×候选) 重读）。
    """
    fm = it["fm"]
    real = [x for x in str(fm.get("sessions") or "").split(",") if x]
    if not real:
        return 0
    # 键必须与写入候选时**同一个来源**（候选正文就是 trait），见 `_cand_key`。
    key = _cand_key(trait) if trait else _cand_key(_trait_of(it["body"], 80))
    ent = (idx if idx is not None else _load_candidate_index(root)).get(key)
    if ent is None or not _fm_observing(ent["fm"]):
        return 0
    cfm, cbody = ent["fm"], ent["body"]
    seen = set(x for x in str(cfm.get("sessions_seen") or "").split(",") if x)
    seen |= set(real)
    cfm["sessions_seen"] = ",".join(sorted(seen))
    new_c = max(len(seen), _int(cfm.get("corroborate")))
    cfm["corroborate"] = str(new_c)
    paths.write_atomic(ent["path"], store.dump_frontmatter(cfm, cbody))
    return new_c


def _source_status_index(items) -> dict:
    """detail 条目列表 → {name|id: status}（**先到先得**，等价旧逐条匹配的顺序）。

    候选 fm 的 `source` 两种都可能写（条目名或 fm.id），所以双键都收；
    列表序在前的先占键——与旧 `_source_still_active` 逐条扫、命中即返回一致。
    """
    idx: dict[str, str] = {}
    for it in items:
        idx.setdefault(it["name"], it.get("status") or "")
        sid = it["fm"].get("id")
        if sid:
            idx.setdefault(sid, it.get("status") or "")
    return idx


def _source_still_active(root, source: str, status_index: dict | None = None) -> bool:
    """source 对应的源条目是否仍 active（`status_index` 不传则现读一遍 detail，
    循环里调必须传——见 `_load_candidate_index` 同因）。"""
    if not source:
        return True
    if status_index is None:
        status_index = _source_status_index(root.items())
    st = status_index.get(source)
    if st is None:
        return True   # 源不在了（历史迁移）→ 不因缺证据而否决
    return st == "active"


def _candidate_exists(cand_idx: dict, trait: str) -> bool:
    """该 trait 是否已有候选（与写入口径同源，见 `_cand_key`）。

    `cand_idx` 由 `_load_candidate_index` 预建；任何状态（含已标记终态的
    改名文件）都算"存在"——与旧逐文件扫描一致，只是不再每个强条目重读全目录。
    """
    key = _cand_key(trait)
    return bool(key) and key in cand_idx


def _trait_of(body: str, max_trait: int, llm=None) -> str:
    """LLM 只做措辞；失败/未接 → 原文截断（**绝不因为没网就不动**）。

    **"截断"按词字符含量算，不是按位置截**（审计 01-P1-2）：机械 `text[:max_trait]`
    在正文以大量 `-`/标点开头时（`"- - - ..."` 铺满前 80 字符）会得到一个
    一个词字符都没有的"画像"，既毫无信息量、又让候选匹配键变成空串。
    这里把截断点挪到"前 max_trait 个字符里至少有内容"的位置：
    先看 `[:max_trait]`，若其中无词字符，则退到**首个含词字符的窗口**。
    """
    text = paths.norm_text(body)
    if llm is not None:
        try:
            out = llm(text)
            if out and out.strip():
                text = out.strip()
        except Exception:   # noqa: BLE001 - fail-open 是承诺
            pass
    head = text[:max_trait]
    if paths.norm_key(head):
        return head
    # 窗口里全是标点/空白：把窗口起点右移到第一个有内容的位置，长度仍受 max_trait 约束。
    # 找不到任何有内容的位置（整篇全是标点）→ 原样返回，由调用方按 empty-trait 拒收。
    for start in range(1, len(text)):
        window = text[start:start + max_trait]
        if paths.norm_key(window):
            return window
    return text[:max_trait]


# ── 门④ 复核降级 ─────────────────────────────────────────────────────

def review(root, dry_run: bool = False) -> dict:
    """遗忘曲线降级：active → dormant → archived（**永不物理删除**）。

    两个修复：
      1. `last_verified` 由「被使用」刷新（检索命中/加载即视为已验证）——旧实现
         "从不刷新"，导致最活跃的记忆反而被归档；
      2. 窗口内被命中的条目免降级（使用驱动休眠）。

    门④ salience 排序联动（M3-G3-3）：全库条目按三因子 salience **升序**处理
    （decay.review_order，最不显著的先走）——每条的降级/归档判定本身逐条独立、
    结论不因排序改变，改变的是载荷序与"配额压力下谁先被遗忘"的语义（见
    decay 模块 docstring）。稳定排序：salience 相等保持原读序（sa 契约
    golden[6] gate4 载荷顺序靠这条逐字节不动）。
    """
    cfg = config.load(root.path)
    days_sem = int(cfg.get("REVIEW_DAYS_SEMANTIC", 90))
    days_epi = int(cfg.get("REVIEW_DAYS_EPISODIC", 30))
    use_window = bool(cfg.get("REVIEW_USE_WINDOW", True))
    conn = root.connect()
    try:
        stats = _hit_stats(conn)
        demoted, archived, refreshed, kept = [], [], [], []
        # access 读面单源 hit_agg（键口径单源 _hit_key，本处不复制第二份规则）
        for it in decay.review_order(
                root.items(),
                lambda x: int(stats.get(_hit_key(x), (0, ""))[0] or 0), cfg):
            fm = dict(it["fm"])
            mtype = it.get("type") or "semantic"
            threshold = days_epi if mtype == "episodic" else days_sem
            status = (fm.get("status") or "active").strip().lower()
            if status == "archived":
                # 终态：**只能靠显式 `bring-back` 恢复**（那条路会留一笔账）。
                # 一次偶然的检索命中不足以把已归档记忆自动拉回目录——
                # 撤销系统的最终判断需要人的意图，不能是副作用。
                continue
            if is_pinned(it):
                # **pin 保留区（门④ 永不降级）**：`pin: true` 是人对遗忘曲线的
                # 否决。已归档的 pin 不自动复活（终态仍归 bring-back 管，
                # 上面的 continue 已跳过）；active/dormant 的 pin 则跳过全部
                # 降级/归档判定，落一笔 kept 账让 GUI 能看到"为什么它不动"。
                kept.append({"id": it["name"], "why": "pinned"})
                continue
            last_hit = stats.get(_hit_key(it), (0, ""))[1] or fm.get("last_hit") or ""
            verified = fm.get("last_verified") or fm.get("last_seen") or ""
            age_v = paths.days_between(verified)
            age_h = paths.days_between(last_hit) if last_hit else None

            used_recently = bool(use_window and age_h is not None and age_h <= threshold)
            if used_recently:
                # 使用驱动：刷新 last_verified（这就是"最活跃的反被归档"的修法）
                #
                # **但只刷新 last_verified 是不够的**（2026-10-29 实测）：
                # 条目一旦降级成 dormant，目录（`catalog_payload`）只收 active，
                # 于是"被反复检索命中 → last_verified 天天刷新 → 却永远不在目录里"。
                # 而 `bring_back()` 当时没有任何 CLI 入口，用户没有恢复通道 →
                # 目录只会单向收缩。门④ 长期不跑（H1）时这个缺陷被掩埋，
                # H1 修好立刻变成"记忆用着用着就消失了、还救不回来"。
                # 所以"被使用"必须包含**复活**：dormant → active（退一步，可逆）。
                revived = status == "dormant"
                dirty = (fm.get("last_verified") or "") != paths.today() or revived
                if dirty:
                    fm["last_verified"] = paths.today()
                    if revived:
                        fm["status"] = "active"
                        fm["fate"] = "retained"
                        fm["revived_at"] = paths.today()
                        fm["revived_reason"] = "used-within-%dd-window" % threshold
                    if not dry_run:
                        root.write_item(it["name"], fm, it["body"])
                        if revived:
                            ledger.review_log(
                                conn, "revive", it["name"],
                                "被使用（%.0f 天内命中 %d 次）→ 回 active"
                                % (age_h or 0, stats.get(_hit_key(it), (0, ""))[0]))
                    if not revived:
                        refreshed.append(it["name"])
                kept.append({"id": it["name"], "why": "used-within-window",
                             "age_hit_days": round(age_h or 0, 1),
                             "revived": revived})
                continue
            overdue = age_v is None or age_v > threshold
            if not overdue:
                kept.append({"id": it["name"], "why": "not-overdue",
                             "age_days": round(age_v, 1), "threshold": threshold})
                continue
            why = ("last_verified 缺失/不可解析" if age_v is None
                   else "超期 %.0f 天（阈值 %d）" % (age_v, threshold))
            if status == "dormant":
                fm["status"] = "archived"
                fm["fate"] = "archived"
                fm["archived_at"] = paths.today()
                archived.append({"id": it["name"], "why": why})
                if not dry_run:
                    root.write_item(it["name"], fm, it["body"])
                    ledger.review_log(conn, "archive", it["name"], why)
            else:
                fm["status"] = "dormant"
                fm["dormant_at"] = paths.today()
                fm["last_verified"] = paths.today()   # 给足观察期
                demoted.append({"id": it["name"], "why": why})
                if not dry_run:
                    root.write_item(it["name"], fm, it["body"])
                    ledger.review_log(conn, "demote", it["name"], why)
        if not dry_run:
            if not demoted and not archived:
                ledger.review_log(conn, "verify", "", "全库复核零降级（%d 条未超期）"
                                  % len(kept))
            paths.sync_writes()   # 本轮 detail 重写已攒账：ledger 落库前先落盘
            conn.commit()
        return {"ok": True, "demoted": demoted, "archived": archived,
                "refreshed": refreshed[:50], "refreshed_count": len(refreshed),
                "kept_count": len(kept),
                # kept 样本（前 50）：pin 豁免（why=pinned）要在 GUI 可见——
                # "为什么这条记忆不降级"必须能被回答，否则 pin 是个黑箱。
                "kept": kept[:50],
                "dry_run": dry_run}
    finally:
        conn.close()


# ── 一次跑全部门（runMaintenance 的落点）────────────────────────────

def _auto_prune(root) -> dict:
    """hit/circle_hit/inject_event 账本与备份的**自动归档调度**（ARCHITECTURE
    §12 已知边界 4 收口）。

    零 cron 的口径：四门顺跑（插件 turn-stopping 维护链）本来就周期性发生，
    在它收尾**每天至多一次**顺手归档——水位文件 `.eco/prune.watermark` 记上次
    自动归档日期，同一天内的后续四门只付一次「读一个小文件」的成本。读写
    水位或归档本身失败都 fail-open（维护性工作不能反过来挡住四门）。人工
    `prune` 子命令不走这里（随时可跑、不受水位约束）。
    """
    info = {"skipped": "watermark-today", "hit_rows_deleted": 0,
            "circle_hit_rows_deleted": 0, "backups_archived": 0}
    try:
        wm = root.path / ".eco" / "prune.watermark"
        if wm.is_file() and paths.read_text(wm).strip() == paths.today():
            return info
        conn = root.connect()
        try:
            info["hit_rows_deleted"] = ledger.prune_hit(
                conn, keep_days=int(config.get(root.path, "HIT_KEEP_DAYS",
                                               config.HIT_KEEP_DAYS)))
            info["circle_hit_rows_deleted"] = ledger.prune_circle_hit(
                conn, keep_days=int(config.get(root.path, "CIRCLE_HIT_KEEP_DAYS",
                                               config.CIRCLE_HIT_KEEP_DAYS)))
            # inject_event 归档照跑（评审 R2），但 **计数不进 auto_prune 载荷**：
            # sa 契约把 gate all 的 stdout 逐字节钉死（tests/test_sa_contract.py
            # golden[6]，加键即红——实测）。行数走 prune 的 sys 账备注出账；
            # 人工 `eco prune` 的载荷不受 golden 约束，带全量计数。
            n_inject = ledger.prune_inject_event(
                conn, keep_days=int(config.get(root.path, "INJECT_KEEP_DAYS",
                                               config.INJECT_KEEP_DAYS)))
            info["backups_archived"] = sum(
                len(paths.prune_backups(t, config.BACKUP_KEEP))
                for t in (root.memory_md, root.user_md))
            ledger.event(conn, "prune", "auto",
                         "hit=%d circle_hit=%d inject_event=%d moved_backups=%d"
                         % (info["hit_rows_deleted"], info["circle_hit_rows_deleted"],
                            n_inject, info["backups_archived"]))
            conn.commit()
        finally:
            conn.close()
        paths.write_atomic(wm, paths.today() + "\n")
        info["skipped"] = ""
        return info
    except Exception as exc:  # noqa: BLE001 - fail-open：归档失败不挡四门
        info["skipped"] = "error:%s" % str(exc)[:80]
        return info


def maintain(root, dry_run: bool = False, llm=None, scope_judge=None) -> dict:
    """四门顺跑（每次调用都幂等；没有任何 cron 依赖）。

    顺序有讲究：先整合（门①产条目）→ 再巩固（门②挑得出来的）→ 再蒸馏（门③挑稳定的）
    → 最后复核（门④降级用不到的）。反过来会把刚进来的条目当场降级。

    非 dry-run 收尾顺带 `_auto_prune`（每天至多一次，hit/circle_hit 账本与备份
    归档的自动调度——见该函数 docstring）；再顺带 ⑪ SLO 契约实测（slo.survey，
    只读）：各段 p50/p95 落 `<root>/.eco/slo_receipts.json`（fail-open——证明物
    写不了不挡四门），**有违反才带 `sla-violated` 键**（条件出现键：无违反零新增
    键，sa 契约 golden[6] gate all 逐字节前提）。dry-run 全跳（零副作用面）。
    """
    g1 = integrate(root, archive=True, dry_run=dry_run, scope_judge=scope_judge)
    g2 = quota(root, dry_run=dry_run)
    g3 = distill(root, dry_run=dry_run, llm=llm)
    g4 = review(root, dry_run=dry_run)
    rep = {"ok": True, "gate1": g1, "gate2": g2, "gate3": g3, "gate4": g4,
           "dry_run": dry_run,
           "auto_prune": None if dry_run else _auto_prune(root)}
    if not dry_run:
        from . import slo   # 惰性（仓库惯例）：slo→gates（_read_l1 单源复用）
        try:
            sla = slo.survey(root)
            wr = slo.write_receipts(root, sla)
            if not wr.get("ok"):
                # 证明物写盘失败（盘满/权限）必须可见（M8-G1 第3轮评审必改，
                # 2026-11-25）：write_receipts 是 fail-open 回执不外抛，忽略
                # 返回值时失败路零痕迹（只有异常路带 sla-error）——routes.
                # recorded / evolve_config.ledger_error 的失败可见面同款纪律。
                rep["sla-error"] = "receipts-write-failed:%s" % wr.get("error", "")
            if sla.get("violations"):
                rep["sla-violated"] = {
                    "status": sla["status"],
                    "count": sla["violations"],
                    "segments": [s["segment"] for s in sla["segments"]
                                 if s["violated"]]}
        except Exception as exc:  # noqa: BLE001 - SLO 实测失败不挡四门，留账可见
            rep["sla-error"] = str(exc)[:120]
    return rep


# ── L1 消费端对账（v17 对照 · 第 10 步思路：账实核对）──────────────────

def l1_reconcile(root, conn, window_days: float = 90.0) -> dict:
    """账本声称 promote 进 L1 的条目，必须"还在 L1"或"有挤出账"。

    promote 行是**声称**："这条内容此刻在 MEMORY.md 里"。之后它有三种命运：
      ① 仍在 L1（正常）；② 被后续挤出挤回 detail（合法——有 `extrude` 账）；
      ③ 被人手编辑 / 半截写 / bug 弄丢（**静默丢失**，无任何账）。
    本对账只抓第 ③ 种。"L1 无人读"修好之后（catalog/search/注入都读 L1），
    这是 L1 剩下的唯一失真通道：写了、账上有、但读者读不到——而且没有
    这道核对的话，谁也不会发现。

    口径：
      - 匹配键 = `norm_key(文本)[:30]`（与 promote/extrude 的同源判定同口径）；
        promote 行的 l1_preview 被账本截到 80 字符、L1 行是 120 字符预览，
        前 30 个规范化字符不受截断影响
      - 同一 slug 多次 promote 取**最近一次**（旧声称被新声称取代）
      - 只读，绝不改任何文件；账本打不开/查询失败 → 如实报 `ok:False`
        （health 会把它记成 note，**绝不静默装作对过账**）
    """
    if conn is None:
        return {"ok": False, "checked": 0, "missing": [], "why": "no-ledger"}
    try:
        rows = conn.execute(
            "SELECT slug, l1_preview, ts FROM quota_log WHERE action='promote'").fetchall()
    except Exception as exc:  # noqa: BLE001 - 坏库不该让 health 崩
        return {"ok": False, "checked": 0, "missing": [],
                "why": "promote-query:%s" % str(exc)[:80]}
    latest: dict[str, tuple[str, object]] = {}
    for slug, preview, ts in rows:
        slug = str(slug or "").strip()
        preview = str(preview or "").strip()
        dt = paths.parse_ts(str(ts or ""))
        if not slug or not preview or dt is None:
            continue
        if window_days:
            age = paths.days_between(str(ts or ""))
            if age is None or age > window_days:
                continue
        prev = latest.get(slug)
        if prev is None or dt > prev[1]:
            latest[slug] = (preview, dt)
    try:
        extruded_keys = {paths.norm_key(str(r[0] or ""))[:30]
                         for r in conn.execute(
                             "SELECT l1_preview FROM quota_log "
                             "WHERE action='extrude'").fetchall()
                         if str(r[0] or "").strip()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "checked": len(latest), "missing": [],
                "why": "extrude-query:%s" % str(exc)[:80]}
    l1_keys = {paths.norm_key(e)[:30] for e in _read_l1(root.memory_md)[0]}
    l1_keys.discard("")
    extruded_keys.discard("")
    missing = []
    for slug, (preview, dt) in sorted(latest.items()):
        key = paths.norm_key(preview)[:30]
        if key and key not in l1_keys and key not in extruded_keys:
            missing.append({"id": slug, "preview": preview[:80],
                            "last_ts": dt.strftime("%Y-%m-%d %H:%M:%S")})
    return {"ok": True, "checked": len(latest), "missing": missing,
            "window_days": window_days}



