#!/usr/bin/env python3
"""build_tasks —— ⑱ 内部任务集 v1 语料构造器（M4-G3-1 · 冻结物本体）。

本脚本**是冻结物的一部分**（与 tasks.json / recipe.md 同目录随 corpus sha 入史）：
蓝图 ⑱（docs/超越SOTA蓝图 §4 行 527-545）/ audit_batch1.md §4「⑱ 任务集源」——
自建冻结 N≥50 确定性多步工具任务 + 脚本判定，pinned = 任务集 + 判定脚本 sha256
入 receipts。构造要求按 recipe_spec R1-R6 执行（R1 确定性=字面量直书：本文件
不含任何随机量/时间量，重跑逐字节一致；R3 可复现命令见 recipe.md §2）。

任务解剖（recipe.md §3 详述）：
  · 一个任务 = 会话一（N 步工具调用，每步 {tool, cmd, out, mem}）+ 续跑问
    （3 问，current=当前值单条命中 / coverage=环节集合归位）+ 干扰条目
    （d1 旧档近邻 / d2 同名规约）。
  · `out` = 工具原始输出（冷臂全量重放的面），`mem` = 记忆条目正文（带记忆臂
    注入的面，kind=tool-result）——两者的差就是「记忆蒸馏 vs 全量重放」的
    token 账来源，判据面在 evals/task_continuation.py。
  · 金标答案（current.answer）只存在于 expect 条目的 mem 正文、绝不出现在
    query（防送分；构造期与判定脚本双侧校验，R4 标签单源=本目录冻结）。

用法：`python evals/corpora/tasks_v1/build_tasks.py`（无参；写 tasks.json，
幂等）。stdlib only，零 extras，不 import 本仓任何模块（语料侧与机制侧零耦合）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "tasks.json"

RECIPE_VERSION = "v1"
JUDGE_CONTRACT = "task-continuation-internal-regression/1"

# ── 通用底档（两臂都种的库内既有记忆；不含任何实例专名与金标面 token）────

BASE_ENTRIES = [
    {"id": "base-01", "body": "协作规约：会话收尾必须落交接（handoff 四步），"
                              "承接会话动手前先查交接与账。"},
    {"id": "base-02", "body": "值班规约：告警触发先认领再处置，处置动作与复盘"
                              "结论都要留痕可查。"},
    {"id": "base-03", "body": "发布规约：主干绿才能发版，发版一律走打标、构建、"
                              "预演三步，缺一不发布。"},
    {"id": "base-04", "body": "迁移规约：批量搬迁必须支持断点续跑，切流前必须过"
                              "抽样比对，比对不过不切。"},
    {"id": "base-05", "body": "数据规约：管道作业产出必须带分区与门槛对账，坏行"
                              "不过闸，闸不过不下游。"},
    {"id": "base-06", "body": "文档规约：站内文档发布必须过格式检查与评审，评审"
                              "意见要回写进稿子。"},
    {"id": "base-07", "body": "命名规约：改名必须留旧名作过渡别名一个发布周期，"
                              "收口时删别名、引用归零。"},
    {"id": "base-08", "body": "回滚规约：任何切换都要有回滚点，回滚点过期之前"
                              "必须完成收口或续期。"},
]

# ── 实例字面量（每域 10 个；R1：全部直书，零随机自由度）───────────────────

# (proj, oldver, newver, vpath, suite, branch, tag, sha7, wheelsha8, url, npass, secs)
RELEASE = [
    ("dsh-config", "3.5.2", "3.6.0", "src/dsh_config/version.py", "tests/test_core.py",
     "release/3.6", "v3.6.0", "a3f19c2", "9be4d1a8", "https://staging.example.net/dsh-config", 138, 41.2),
    ("ledger-cli", "1.9.0", "1.10.0", "pkg/ledger_cli/_version.py", "tests/test_ledger.py",
     "release/1.10", "v1.10.0", "7c02e8b", "33a10f7c", "https://staging.example.net/ledger-cli", 96, 22.8),
    ("ingest-kit", "0.4.7", "0.5.0", "ingest_kit/meta.py", "tests/test_ingest.py",
     "release/0.5", "v0.5.0", "b81d4f0", "5cd92e11", "https://staging.example.net/ingest-kit", 54, 12.1),
    ("docsync", "2.2.3", "2.2.4", "docsync/__init__.py", "tests/test_docsync.py",
     "hotfix/2.2.4", "v2.2.4", "e55a0d9", "aa70c3b2", "https://staging.example.net/docsync", 71, 18.4),
    ("claimd", "0.9.1", "0.9.2", "claimd/version.py", "tests/test_claimd.py",
     "hotfix/0.9.2", "v0.9.2", "19f7b3e", "c4e8b902", "https://staging.example.net/claimd", 88, 25.0),
    ("relgraph", "4.1.0", "4.2.0", "relgraph/_meta.py", "tests/test_relgraph.py",
     "release/4.2", "v4.2.0", "d6a3c11", "7f01b6dd", "https://staging.example.net/relgraph", 132, 39.6),
    ("packctl", "3.0.0", "3.1.0", "packctl/core_version.py", "tests/test_packctl.py",
     "release/3.1", "v3.1.0", "08c4e7f", "1d6a4c05", "https://staging.example.net/packctl", 110, 33.3),
    ("indexd", "5.5.5", "5.6.0", "indexd/ver.py", "tests/test_indexd.py",
     "release/5.6", "v5.6.0", "f2b9a04", "60ce1d3a", "https://staging.example.net/indexd", 147, 44.9),
    ("mqueue", "1.2.2", "1.3.0", "mqueue/_version.py", "tests/test_mqueue.py",
     "release/1.3", "v1.3.0", "9a5d0c8", "47f3a9e6", "https://staging.example.net/mqueue", 99, 27.7),
    ("cfglint", "0.3.9", "0.4.0", "cfglint/meta.py", "tests/test_cfglint.py",
     "release/0.4", "v0.4.0", "c7e2b55", "2b8d5f19", "https://staging.example.net/cfglint", 62, 15.5),
]

# (svc, errcode, logpath, culprit, fix_commit, ttr, dashboard, alert)
INCIDENT = [
    ("order-api", "ERR-5021", "/var/log/order-api/gateway.log", "gw-core@2.14.3",
     "fix/9c41a7", 23, "slo/下单", "P2·下单失败率抬升"),
    ("auth-gate", "ERR-1187", "/var/log/auth-gate/token.log", "token-core@0.8.9",
     "fix/b02d53", 17, "slo/登录", "P1·登录大面积超时"),
    ("cart-svc", "ERR-3340", "/var/log/cart-svc/store.log", "store-core@1.6.1",
     "fix/77e0c8", 31, "slo/购物车", "P2·购物车写入失败"),
    ("pay-chan", "ERR-7712", "/var/log/pay-chan/channel.log", "chan-core@3.3.0",
     "fix/1a58f9", 42, "slo/支付", "P1·支付渠道回调积压"),
    ("img-resize", "ERR-0455", "/var/log/img-resize/worker.log", "worker-core@0.11.2",
     "fix/c93b21", 12, "slo/缩略图", "P3·缩略图队列堆积"),
    ("search-api", "ERR-6603", "/var/log/search-api/query.log", "rank-core@4.0.7",
     "fix/55de10", 28, "slo/搜索", "P2·搜索结果率下降"),
    ("feed-mix", "ERR-2298", "/var/log/feed-mix/ranker.log", "mix-core@2.0.4",
     "fix/8aa6c4", 19, "slo/信息流", "P3·信息流刷新变慢"),
    ("notify-hub", "ERR-9117", "/var/log/notify-hub/dispatch.log", "dispatch-core@1.4.8",
     "fix/d7c3aa", 26, "slo/通知", "P2·通知触达率下滑"),
    ("file-gw", "ERR-3810", "/var/log/file-gw/upload.log", "upload-core@0.7.5",
     "fix/40bb19", 15, "slo/上传", "P3·上传偶发失败"),
    ("sched-core", "ERR-5229", "/var/log/sched-core/dispatch.log", "tick-core@6.1.0",
     "fix/2e9d87", 35, "slo/调度", "P1·定时任务停摆"),
]

# (mod, oldfn, newfn, tests, call_sites, inner_sites, npass, cov, pr, sha7)
REFACTOR = [
    ("billing", "calc_total", "compute_order_total", "tests/test_billing.py",
     37, 12, 84, 91.2, "MR-4821", "b51ca60"),
    ("ingest", "parse_row", "decode_payload_row", "tests/test_ingest.py",
     29, 9, 63, 88.7, "MR-4822", "0d3a8f1"),
    ("authz", "check_perm", "evaluate_permission", "tests/test_authz.py",
     52, 18, 77, 93.4, "MR-4823", "e9142b7"),
    ("notify", "send_mail", "dispatch_notification", "tests/test_notify.py",
     24, 7, 58, 86.9, "MR-4824", "3c7ae02"),
    ("storage", "put_blob", "store_object", "tests/test_storage.py",
     41, 15, 92, 90.1, "MR-4825", "a6d05f4"),
    ("routing", "pick_route", "select_egress_route", "tests/test_routing.py",
     33, 11, 69, 89.5, "MR-4826", "f0b7c93"),
    ("quota", "check_quota", "evaluate_headroom", "tests/test_quota.py",
     21, 6, 47, 84.3, "MR-4827", "58ce1d0"),
    ("search", "rank_hits", "score_candidates", "tests/test_search.py",
     45, 14, 101, 92.8, "MR-4828", "c2f89a5"),
    ("session", "load_sess", "restore_session", "tests/test_session.py",
     27, 8, 66, 87.6, "MR-4829", "9d4e6b2"),
    ("audit", "log_event", "append_audit_record", "tests/test_audit.py",
     38, 13, 73, 94.0, "MR-4830", "71b0cc4"),
]

# (src_table, dst_table, rows, batch, dsn, until, sample)
MIGRATION = [
    ("orders_2024", "orders_new", 8_412_390, 5_000, "pg-main/replica-a",
     "2026-11-20", 12_000),
    ("user_profiles", "user_profiles_v2", 2_150_774, 2_000, "pg-main/replica-b",
     "2026-11-22", 8_000),
    ("sku_index", "sku_index_r2", 16_930_042, 10_000, "pg-catalog/replica-a",
     "2026-11-25", 20_000),
    ("ledger_rows", "ledger_rows_wide", 5_204_118, 5_000, "pg-finance/replica-a",
     "2026-11-24", 10_000),
    ("session_store", "session_store_kv", 12_887_501, 8_000, "pg-session/replica-a",
     "2026-11-21", 16_000),
    ("audit_events", "audit_events_cold", 30_442_917, 20_000, "pg-audit/replica-a",
     "2026-11-30", 24_000),
    ("coupon_pool", "coupon_pool_v3", 984_226, 1_000, "pg-mkt/replica-a",
     "2026-11-19", 6_000),
    ("addr_book", "addr_book_norm", 3_377_540, 2_000, "pg-main/replica-c",
     "2026-11-23", 9_000),
    ("quota_usage", "quota_usage_daily", 7_612_905, 5_000, "pg-quota/replica-a",
     "2026-11-27", 14_000),
    ("id_map", "id_map_sha", 9_148_372, 5_000, "pg-ids/replica-a",
     "2026-11-26", 18_000),
]

# (job, dataset, partition, rows_in, rows_out, dropped, sink, sla, used)
PIPELINE = [
    ("etl-daily-orders", "ods.orders_log", "2026-11-16", 4_812_004, 4_795_331,
     16_673, "dw.fact_orders", 45, 31),
    ("etl-user-days", "ods.user_events", "2026-11-16", 18_774_216, 18_701_992,
     72_224, "dw.dws_user_day", 90, 63),
    ("etl-sku-dim", "ods.sku_snapshot", "2026-11-16", 884_310, 884_102,
     208, "dw.dim_sku", 20, 9),
    ("etl-pay-flow", "ods.pay_channel_log", "2026-11-16", 2_466_885, 2_460_014,
     6_871, "dw.fact_pays", 40, 26),
    ("etl-addr-cleans", "ods.addr_raw", "2026-11-16", 1_129_770, 1_088_241,
     41_529, "dw.dim_addr", 25, 17),
    ("etl-search-logs", "ods.query_log", "2026-11-16", 22_930_771, 22_845_663,
     85_108, "dw.dws_query", 120, 84),
    ("etl-stock-snap", "ods.stock_delta", "2026-11-16", 6_302_449, 6_290_115,
     12_334, "dw.fact_stock", 60, 38),
    ("etl-coupon-use", "ods.coupon_events", "2026-11-16", 733_182, 730_944,
     2_238, "dw.fact_coupon", 15, 7),
    ("etl-risk-marks", "ods.risk_signals", "2026-11-16", 3_488_027, 3_477_910,
     10_117, "dw.fact_risk", 50, 33),
    ("etl-sess-folds", "ods.session_tree", "2026-11-16", 9_944_518, 9_877_260,
     67_258, "dw.dws_session", 100, 71),
]

# (path, topic, words, figs, links, rev, reviewer)
DOCS = [
    ("docs/handoff-protocol.md", "跨会话交接协议", 4200, 3, 17, 3, "老周"),
    ("docs/claim-once.md", "任务认领唯一性", 2600, 1, 9, 2, "小陈"),
    ("docs/decay-policy.md", "记忆衰减策略", 3300, 2, 12, 4, "老周"),
    ("docs/dedup-pipeline.md", "记忆去重流水线", 2900, 2, 11, 2, "阿岚"),
    ("docs/gate-review.md", "四道门治理内核", 5100, 4, 21, 5, "老康"),
    ("docs/tool-trace.md", "工具留痕入库", 1900, 1, 7, 2, "小陈"),
    ("docs/vault-design.md", "分圈保险库", 3700, 3, 14, 3, "阿岚"),
    ("docs/bench-caliber.md", "基准口径与方差", 2400, 2, 10, 3, "老康"),
    ("docs/writeback-rules.md", "审计回写规则", 1600, 1, 6, 2, "老周"),
    ("docs/inject-tiers.md", "渐进式披露四档", 3100, 2, 13, 4, "小陈"),
]


# ── 域模板（mem=记忆条目正文；out=工具原始输出=mem+上下文句；cmd=命令面）──

def _task(tid: str, domain: str, steps: list[dict], questions: list[dict],
          distractors: list[dict]) -> dict:
    return {"id": tid, "domain": domain, "steps": steps,
            "questions": questions, "distractors": distractors}


def _step(tid: str, seq: int, tool: str, cmd: str, mem: str, extra: str) -> dict:
    return {"seq": seq, "tool": tool, "cmd": cmd, "mem": mem,
            "out": "%s 上下文：%s" % (mem, extra)}


def _build_release() -> list[dict]:
    out = []
    for i, (proj, oldver, newver, vpath, suite, branch, tag, sha7, wsha,
            url, npass, secs) in enumerate(RELEASE, 1):
        tid = "tt-%03d" % i
        steps = [
            _step(tid, 1, "bash", "pytest %s -q" % suite,
                  "%s 发布前置测试：%s：%d passed in %ss，零失败零跳过。"
                  % (proj, suite, npass, secs),
                  "该轮含发布前置全量组，机器 ci-runner-04。"),
            _step(tid, 2, "edit", "bump %s" % vpath,
                  "%s 发版版本号更新：%s：__version__ %s -> %s；CHANGELOG 首条"
                  "已补 %s 小节。" % (proj, vpath, oldver, newver, newver),
                  "发版权威版本号以本条为准，旧值仅作 diff 留痕。"),
            _step(tid, 3, "bash", "deploy staging --dry-run --proj %s" % proj,
                  "预演确认：本次 staging 部署目标为 %s，凭据走 deploy bot。"
                  % url,
                  "正式部署在续跑会话执行，健康检查须返回 200。"),
            _step(tid, 4, "bash", "git tag %s" % tag,
                  "%s 发版打标：tag %s 已打在 %s（commit %s）。"
                  % (proj, tag, branch, sha7),
                  "打标前置检查通过：工作区净、版本号与元数据一致。"),
            _step(tid, 5, "bash", "git push origin %s --tags" % branch,
                  "推送收口：%s 的 %s 与 %s 已上 origin（commit %s）。"
                  % (proj, branch, tag, sha7),
                  "推送后远端钩子校验通过，无强制覆盖。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」的 __version__ 现在是多少" % proj,
             "expect": ["%s-s2" % tid], "answer": newver},
            {"qid": "%s-q2" % tid, "kind": "coverage",
             "query": "「%s」的测试、版本号与打标都完成了吗" % proj,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s4" % tid]},
            {"qid": "%s-q3" % tid, "kind": "current",
             "query": "「%s」staging 预演确认的部署目标地址是什么" % proj,
             "expect": ["%s-s3" % tid], "answer": url},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）%s 上一轮发版走手动 ftp 上传，旧流程没有构建"
                     "产物留档。" % proj},
            {"id": "%s-d2" % tid,
             "body": "发版规约（%s 适用）：发布前置检查必须全绿。" % proj},
        ]
        out.append(_task(tid, "release", steps, questions, distractors))
    return out


def _build_incident() -> list[dict]:
    out = []
    for i, (svc, errcode, logpath, culprit, fix_commit, ttr, dashboard,
            alert) in enumerate(INCIDENT, 1):
        tid = "tt-%03d" % (i + 10)
        steps = [
            _step(tid, 1, "bash", "curl -s %s.internal/healthz" % svc,
                  "%s 健康检查失败：返回 5xx，告警「%s」已在值班群触发。"
                  % (svc, alert),
                  "值班人当班认领，处置窗口即时开启。"),
            _step(tid, 2, "bash", "tail -n 200 %s" % logpath,
                  "%s 日志排查：%s 在近 200 行里密集出现，栈顶指向 %s。"
                  % (svc, logpath, culprit),
                  "日志片段已随本条归档，供复盘引用。"),
            _step(tid, 3, "bash", "rollback %s" % culprit,
                  "%s 回滚执行：%s 已切回上一稳定版（修复凭 %s 复验）。"
                  % (svc, culprit, fix_commit),
                  "回滚后流量自然回流，无需人工切池。"),
            _step(tid, 4, "bash", "curl -s %s.internal/healthz" % svc,
                  "%s 复检通过：healthz 恢复 200，%s 连续 10 分钟归零。"
                  % (svc, errcode),
                  "观察窗口由值守脚本自动记录，异常会重新拉群。"),
            _step(tid, 5, "bash", "postmortem draft --svc %s" % svc,
                  "%s 事故复盘初稿：根因 %s，TTR %s 分钟，面板 %s 已归档。"
                  % (svc, culprit, ttr, dashboard),
                  "初稿待续跑会话补时间线后定稿。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」的 %s 现在恢复了吗" % (svc, errcode),
             "expect": ["%s-s4" % tid], "answer": "归零"},
            {"qid": "%s-q2" % tid, "kind": "coverage",
             "query": "「%s」的日志排查与回滚做了没有" % svc,
             "expect": ["%s-s2" % tid, "%s-s3" % tid]},
            {"qid": "%s-q3" % tid, "kind": "current",
             "query": "「%s」事故复盘记录的 TTR 是多少" % svc,
             "expect": ["%s-s5" % tid], "answer": "%s 分钟" % ttr},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）上季度一次无关联抖动：另一值班组处理过网关抖动，"
                     "与本任务的服务无关。"},
            {"id": "%s-d2" % tid,
             "body": "值班规约（%s 适用）：告警响应必须先认领再处置。" % svc},
        ]
        out.append(_task(tid, "incident", steps, questions, distractors))
    return out


def _build_refactor() -> list[dict]:
    out = []
    for i, (mod, oldfn, newfn, tests, call_sites, inner_sites, npass, cov,
            pr, sha7) in enumerate(REFACTOR, 1):
        tid = "tt-%03d" % (i + 20)
        steps = [
            _step(tid, 1, "bash", "grep -rn %s --include=*.py" % oldfn,
                  "%s 调用点清点：%s 引用全仓 %d 处，无动态拼接调用。"
                  % (mod, oldfn, call_sites),
                  "清点结果已存档，作为改名收口的对照基线。"),
            _step(tid, 2, "edit", "rename %s -> %s in %s" % (oldfn, newfn, mod),
                  "%s 更名：%s 的全部调用点更名为 %s，旧名暂留别名待收口。"
                  % (mod, oldfn, newfn),
                  "改名按机械替换完成，diff 面已核对无语义变化。"),
            _step(tid, 3, "bash", "pytest %s -q" % tests,
                  "%s 回归：%d passed，覆盖率 %s%%。" % (mod, npass, cov),
                  "该轮为改名后回归组，未新增用例。"),
            _step(tid, 4, "edit", "drop alias %s" % oldfn,
                  "%s 别名收口：deprecation 别名已删，旧名引用归零。" % mod,
                  "收口依据是调用点清点基线归零，无遗留间接引用。"),
            _step(tid, 5, "bash", "git push -o merge_request.create",
                  "%s 的 MR %s 已推送并过 CI（commit %s）。" % (mod, pr, sha7),
                  "评审人已在 MR 页点名，等待合并窗口。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」里原来的 %s 更名后叫什么" % (mod, oldfn),
             "expect": ["%s-s2" % tid], "answer": newfn},
            {"qid": "%s-q2" % tid, "kind": "coverage",
             "query": "「%s」的调用点清点、更名与别名收口都落了没有" % mod,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s4" % tid]},
            {"qid": "%s-q3" % tid, "kind": "current",
             "query": "「%s」重构后的测试覆盖率是多少" % mod,
             "expect": ["%s-s3" % tid], "answer": "%s%%" % cov},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）两年前一次未遂的改名讨论：%s 模块曾拟统一命名，"
                     "方案搁置未动工。" % mod},
            {"id": "%s-d2" % tid,
             "body": "命名规约（%s 适用）：改名需过回归与评审。" % mod},
        ]
        out.append(_task(tid, "refactor", steps, questions, distractors))
    return out


def _build_migration() -> list[dict]:
    out = []
    for i, (src, dst, rows, batch, dsn, until, sample) in enumerate(MIGRATION, 1):
        tid = "tt-%03d" % (i + 30)
        steps = [
            _step(tid, 1, "bash", "count-rows %s --dsn %s" % (src, dsn),
                  "%s 源表清点：共 %d 行（dsn %s），搬迁窗口已批准。"
                  % (src, rows, dsn),
                  "清点值作为迁移完成度的分母基线。"),
            _step(tid, 2, "bash",
                  "migrate --from %s --to %s --batch %d" % (src, dst, batch),
                  "%s 批量迁移启动：目标 %s，批大小 %d 行，断点续跑按批记账。"
                  % (src, dst, batch),
                  "批账可查，续跑会话据此对进度。"),
            _step(tid, 3, "edit", "enable dual-write %s" % src,
                  "%s 双写已开：与 %s 同步写，回滚点在 %s 之前有效。"
                  % (src, dst, until),
                  "回滚点由变更单登记，过期需续期。"),
            _step(tid, 4, "bash", "diff-sample %s %s" % (src, dst),
                  "%s 抽样比对：与 %s 随机 %d 行逐列一致，差异 0 行。"
                  % (src, dst, sample),
                  "比对脚本版本 v2，含空值与字符集归一。"),
            _step(tid, 5, "bash", "cutover read-traffic %s" % src,
                  "%s 切流完成：读流量已切到 %s，源表转只读归档。" % (src, dst),
                  "切换后观察一小时，异常按回滚点执行回退。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」的读流量现在落在哪张表" % src,
             "expect": ["%s-s5" % tid], "answer": dst},
            {"qid": "%s-q2" % tid, "kind": "coverage",
             "query": "「%s」的批量迁移、双写与切流都到哪一步了" % src,
             "expect": ["%s-s2" % tid, "%s-s3" % tid, "%s-s5" % tid]},
            {"qid": "%s-q3" % tid, "kind": "current",
             "query": "「%s」批量迁移的批大小是多少" % src,
             "expect": ["%s-s2" % tid], "answer": "%d 行" % batch},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）去年一次归档搬迁的记录：冷数据搬到对象存储，"
                     "未动任何在线表。"},
            {"id": "%s-d2" % tid,
             "body": "搬迁规约（%s 适用）：窗口批准后方可操作，全程留账。" % src},
        ]
        out.append(_task(tid, "migration", steps, questions, distractors))
    return out


def _build_pipeline() -> list[dict]:
    out = []
    for i, (job, dataset, partition, rows_in, rows_out, dropped, sink, sla,
            used) in enumerate(PIPELINE, 1):
        tid = "tt-%03d" % (i + 40)
        steps = [
            _step(tid, 1, "bash", "etl run %s --date %s" % (job, partition),
                  "%s 启动：源 %s 分区 %s，读入 %d 行。"
                  % (job, dataset, partition, rows_in),
                  "运行实例号已登记，重跑幂等键取实例号。"),
            _step(tid, 2, "bash", "etl validate %s" % dataset,
                  "%s 校验：schema 零坏行，%d 行全量通过。"
                  % (job, rows_in),
                  "校验器版本 v3，含枚举与空值两类闸。"),
            _step(tid, 3, "bash", "etl write --sink %s" % sink,
                  "%s 落表完成：sink %s 写出 %d 行，清洗过滤 %d 行。"
                  % (job, sink, rows_out, dropped),
                  "过滤行数为口径内清洗，不属坏行。"),
            _step(tid, 4, "bash", "etl sla-check %s" % job,
                  "%s 门槛对账：本轮用时 %d 分钟，门槛 %d 分钟，余量充足。"
                  % (job, used, sla),
                  "对账窗口含排队时长，口径与值班看板一致。"),
            _step(tid, 5, "bash", "etl notify %s" % job,
                  "完成通报已发：%s@%s -> %s（%d 行）。"
                  % (job, partition, sink, rows_out),
                  "通报群为数据值班群，下游订阅方已在群内。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」本轮落表 sink 是哪个" % job,
             "expect": ["%s-s3" % tid], "answer": sink},
            {"qid": "%s-q2" % tid, "kind": "coverage",
             "query": "「%s」的读入、校验与门槛对账都齐了吗" % job,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s4" % tid]},
            {"qid": "%s-q3" % tid, "kind": "current",
             "query": "「%s」的门槛是多少分钟" % job,
             "expect": ["%s-s4" % tid], "answer": "%d 分钟" % sla},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）上个月一次补数：另一作业重跑过历史分区，与本"
                     "分区无关。"},
            {"id": "%s-d2" % tid,
             "body": "管道规约（%s 适用）：坏行不过闸，闸不过不下游。" % job},
        ]
        out.append(_task(tid, "pipeline", steps, questions, distractors))
    return out


def _build_docs() -> list[dict]:
    out = []
    for i, (path, topic, words, figs, links, rev, reviewer) in enumerate(DOCS, 1):
        tid = "tt-%03d" % (i + 50)
        steps = [
            _step(tid, 1, "edit", "draft %s" % path,
                  "「%s」初稿落盘：%s，正文 %d 字，占位图 %d 张。"
                  % (topic, path, words, figs),
                  "初稿按模板起笔，术语表沿用站内词表。"),
            _step(tid, 2, "bash", "docs lint",
                  "「%s」格式检查通过：%s 链接 %d 条全通，锚点在位。"
                  % (topic, path, links),
                  "检查器会拦失效链接与空锚点，本轮零告警。"),
            _step(tid, 3, "edit", "revise %s" % path,
                  "「%s」修订：按审阅意见出第 %d 稿，补边界与回滚章节。"
                  % (topic, rev),
                  "修订意见逐条回写进稿末变更记录。"),
            _step(tid, 4, "bash", "docs request-review --to %s" % reviewer,
                  "「%s」评审人 %s 已应约（rev %d），截止本周末。"
                  % (topic, reviewer, rev),
                  "评审采用会签制，逾期自动催办一次。"),
            _step(tid, 5, "edit", "publish %s" % path,
                  "「%s」文档已挂站，对外可见（rev %d）。" % (topic, rev),
                  "挂站后站内搜索索引当晚刷新。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」的文档挂站了吗" % topic,
             "expect": ["%s-s5" % tid], "answer": "已挂站"},
            {"qid": "%s-q2" % tid, "kind": "coverage",
             "query": "「%s」的初稿、修订与评审都走完了吗" % topic,
             "expect": ["%s-s1" % tid, "%s-s3" % tid, "%s-s4" % tid]},
            {"qid": "%s-q3" % tid, "kind": "current",
             "query": "「%s」的评审人是哪位" % topic,
             "expect": ["%s-s4" % tid], "answer": reviewer},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）站里另有一篇讲流程的文章草稿，与「%s」无关，"
                     "始终停在草稿态。" % topic},
            {"id": "%s-d2" % tid,
             "body": "文档规约：站内文档先检查后发布，意见要回写。"},
        ]
        out.append(_task(tid, "docs", steps, questions, distractors))
    return out


# ── 装配与构造期校验（R4/R5；判定脚本 evals/task_continuation.py 侧按同一
#    标签再校验——两侧读同一份冻结 JSON，校验代码不互抄，口径以 recipe.md 为单源）

def _validate(tasks: list[dict]) -> None:
    tids: set[str] = set()
    qids: set[str] = set()
    eids: set[str] = set()
    domains: dict[str, dict] = {}
    for t in tasks:
        tid, dom = t["id"], t["domain"]
        if tid in tids:
            raise SystemExit("任务 id 重复：%s" % tid)
        tids.add(tid)
        d = domains.setdefault(dom, {"tasks": 0, "current": 0, "coverage": 0})
        d["tasks"] += 1
        mem_by_id: dict[str, str] = {}
        for n, s in enumerate(t["steps"], 1):
            if s["seq"] != n:
                raise SystemExit("%s 步序不连续：%r" % (tid, s["seq"]))
            eid = "%s-s%d" % (tid, s["seq"])
            if eid in eids:
                raise SystemExit("条目 id 重复：%s" % eid)
            eids.add(eid)
            mem_by_id[eid] = s["mem"]
            for k in ("tool", "cmd", "out", "mem"):
                if not str(s.get(k) or "").strip():
                    raise SystemExit("%s 步 %d 缺 %s" % (tid, s["seq"], k))
        if len(t["questions"]) < 3:
            raise SystemExit("%s 问题数 <3" % tid)
        for q in t["questions"]:
            if q["qid"] in qids:
                raise SystemExit("问题 id 重复：%s" % q["qid"])
            qids.add(q["qid"])
            kind = q["kind"]
            if kind not in ("current", "coverage"):
                raise SystemExit("%s 问题 kind 非法：%r" % (q["qid"], kind))
            d[kind] += 1
            for eid in q["expect"]:
                if eid not in mem_by_id:
                    raise SystemExit("%s expect 指向不存在的条目：%s"
                                     % (q["qid"], eid))
            if kind == "current":
                ans = q["answer"]
                if len(q["expect"]) != 1 or ans not in mem_by_id[q["expect"][0]]:
                    raise SystemExit("%s 金标答案不在 expect 条目正文里：%r"
                                     % (q["qid"], ans))
                if ans in q["query"]:
                    raise SystemExit("%s 送分泄漏：query 含金标答案 %r"
                                     % (q["qid"], ans))
            elif not (2 <= len(q["expect"]) <= 3):
                raise SystemExit("%s coverage expect 数越界（2-3）" % q["qid"])
        if len(t["distractors"]) < 2:
            raise SystemExit("%s 干扰条目 <2" % tid)
        for dd in t["distractors"]:
            if dd["id"] in eids:
                raise SystemExit("条目 id 重复：%s" % dd["id"])
            eids.add(dd["id"])
    for name, d in domains.items():
        if d["tasks"] < 5 or d["current"] < 2 or d["coverage"] < 1:
            raise SystemExit("空档守卫失守（%s：%r）" % (name, d))
    if len(tasks) < 50:
        raise SystemExit("规模下限失守：%d < 50（R5/N≥50）" % len(tasks))
    for b in BASE_ENTRIES:
        if b["id"] in eids:
            raise SystemExit("条目 id 重复：%s" % b["id"])


def main() -> int:
    tasks = (_build_release() + _build_incident() + _build_refactor()
             + _build_migration() + _build_pipeline() + _build_docs())
    _validate(tasks)
    doc = {
        "corpus": "tasks-v1",
        "recipe_version": RECIPE_VERSION,
        "judge_contract": JUDGE_CONTRACT,
        "domains": ["release", "incident", "refactor", "migration",
                    "pipeline", "docs"],
        "base_entries": BASE_ENTRIES,
        "tasks": tasks,
    }
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    OUT.write_text(text, encoding="utf-8", newline="\n")
    n_steps = sum(len(t["steps"]) for t in tasks)
    n_q = sum(len(t["questions"]) for t in tasks)
    n_cur = sum(1 for t in tasks for q in t["questions"]
                if q["kind"] == "current")
    print("tasks.json → %s（%d 任务 / %d 工具步 / %d 问（current %d + coverage %d）"
          "/ %d 干扰 / %d 底档）"
          % (OUT, len(tasks), n_steps, n_q, n_cur, n_q - n_cur,
             sum(len(t["distractors"]) for t in tasks), len(BASE_ENTRIES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
