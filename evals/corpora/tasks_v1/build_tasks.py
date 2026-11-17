#!/usr/bin/env python3
"""build_tasks —— ⑱ 内部任务集 v1 语料构造器（M4-G3-1 重做版 · 冻结物本体）。

本脚本**是冻结物的一部分**（与 tasks.json / recipe.md 同目录随 corpus sha 入史）：
蓝图 ⑱（docs/超越SOTA蓝图 §4 行 527-545）/ audit_batch1.md §4「⑱ 任务集源」——
自建冻结 N≥50 确定性多步工具任务 + 脚本判定，pinned = 任务集 + 判定脚本 sha256
入 receipts。构造要求按 recipe_spec R1-R6 执行（R1 确定性=字面量直书：本文件
不含任何随机量/时间量，重跑逐字节一致；R3 可复现命令见 recipe.md §2）。

重做口径（用户裁决「按验收口径从头再来」）：构造**整体重写**，不复用上一版
交付的域表与模板；任务解剖保持 recipe 公开的同一套骨架（会话一 5 步 ×
{tool,cmd,out,mem} + 3 续跑问 + 2 干扰 + 8 条共享底档），域换为 5 域 × 12
实例 = 60 任务。

任务解剖（recipe.md §3 详述）：
  · 一个任务 = 会话一（5 步工具调用）+ 续跑问（3 问）+ 干扰条目（2 条）。
  · `out` = 工具原始输出（冷臂全量重放的面），`mem` = 记忆条目正文（带记忆臂
    注入的面，kind=tool-result，即工具输出的蒸馏形）——两者的差就是「记忆蒸馏
    vs 全量重放」的 token 账来源，判据面在 evals/task_continuation.py。
  · 金标答案（current.answer）只出现在 expect 条目的 mem 正文，绝不出现在
    query / 干扰 / 底档里（防送分；构造期校验，判定脚本侧按同一冻结 JSON 再校验）。
  · **关键词互斥设计**：每步 mem 只带本步的关键词面（同任务五步互不共享查询
    词），查询只用任务主键 + 金标步关键词——这是「检索名次判定可判定」的构造
    保证，实测面（warm 命中率）由判定脚本套件出数验证。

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

# ── 通用底档（两臂都种的库内既有记忆；不含任何实例主键与金标答案）────────

BASE_ENTRIES = [
    {"id": "base-01", "body": "协作规约：会话收尾必须落交接，承接会话动手前"
                              "先查交接与台账。"},
    {"id": "base-02", "body": "值班规约：告警先认领再处置，处置动作与结论都"
                              "要留痕可查。"},
    {"id": "base-03", "body": "变更规约：生产变更要有预案与观察期，观察期"
                              "未过不收口。"},
    {"id": "base-04", "body": "存档规约：定期留存要带校验和并演练恢复，"
                              "演练不过视同没有存档。"},
    {"id": "base-05", "body": "安全规约：高危项处置不过夜，凭据换版要留"
                              "双版本记录。"},
    {"id": "base-06", "body": "实验规约：作业产物随带配置快照，成本按作业"
                              "记入台账。"},
    {"id": "base-07", "body": "作业规约：异常个案要限期复核，到期不修即"
                              "除名。"},
    {"id": "base-08", "body": "记录规约：收口当日记入台账，过期条目标注修订"
                              "版本。"},
]

# ── 实例字面量（每域 12 个；R1：全部直书，零随机自由度）───────────────────

# (cluster, node, standby, lag_s, backup_id, backup_gb, conn_max, window,
#  failover_s, rpo_min)
DBOPS = [
    ("pg-paycore", "node-p1", "node-s1", "0.8", "bk-0311-pay", "12.4", 400,
     "周六02:00-04:00", "41", "5"),
    ("pg-usercore", "node-p2", "node-s2", "1.2", "bk-0311-usr", "8.7", 350,
     "周六03:00-05:00", "38", "10"),
    ("pg-payroll", "node-p3", "node-s3", "2.6", "bk-0312-prl", "5.1", 200,
     "周日01:00-03:00", "55", "15"),
    ("pg-invcore", "node-p4", "node-s4", "0.5", "bk-0312-inv", "21.9", 500,
     "周六01:30-03:30", "33", "5"),
    ("pg-session", "node-p5", "node-s5", "3.1", "bk-0313-ses", "14.2", 600,
     "周日02:30-04:30", "62", "10"),
    ("pg-logsink", "node-p6", "node-s6", "0.3", "bk-0313-log", "30.6", 300,
     "周六04:00-06:00", "29", "5"),
    ("pg-geoindex", "node-p7", "node-s7", "1.9", "bk-0314-geo", "17.3", 250,
     "周日03:30-05:30", "47", "15"),
    ("pg-cartstore", "node-p8", "node-s8", "0.9", "bk-0314-crt", "9.8", 450,
     "周六05:00-07:00", "36", "10"),
    ("pg-msgbus", "node-p9", "node-s9", "2.2", "bk-0315-msg", "11.5", 380,
     "周日04:00-06:00", "58", "20"),
    ("pg-metricstore", "node-p10", "node-s10", "4.4", "bk-0315-mtr", "44.0", 320,
     "周六06:00-08:00", "71", "30"),
    ("pg-admin", "node-p11", "node-s11", "0.6", "bk-0316-adm", "3.2", 150,
     "周日05:00-07:00", "27", "5"),
    ("pg-imgstore", "node-p12", "node-s12", "1.5", "bk-0316-img", "26.8", 280,
     "周六07:00-09:00", "44", "10"),
]

# (svc, cve, cvss, scan_id, patch_ver, key_id, rotate_at, findings, deadline)
SECOPS = [
    ("pay-api", "CVE-2026-3141", "9.1", "scan-1103", "base-4.2.7",
     "key-pay-01", "2026-12-01", "3", "2026-12-05"),
    ("auth-gate", "CVE-2026-1187", "8.6", "scan-1103", "base-4.2.7",
     "key-auth-02", "2026-12-03", "1", "2026-12-08"),
    ("cart-svc", "CVE-2026-3340", "7.5", "scan-1104", "base-4.2.8",
     "key-cart-01", "2026-12-04", "2", "2026-12-10"),
    ("file-gw", "CVE-2026-3810", "8.2", "scan-1104", "base-4.2.8",
     "key-file-03", "2026-12-06", "4", "2026-12-12"),
    ("notify-hub", "CVE-2026-9117", "6.9", "scan-1105", "base-4.2.9",
     "key-ntf-01", "2026-12-08", "2", "2026-12-15"),
    ("search-api", "CVE-2026-6603", "7.8", "scan-1105", "base-4.2.9",
     "key-srch-02", "2026-12-09", "5", "2026-12-16"),
    ("img-resize", "CVE-2026-0455", "5.4", "scan-1106", "base-4.3.0",
     "key-img-01", "2026-12-11", "1", "2026-12-18"),
    ("sched-core", "CVE-2026-5229", "8.9", "scan-1106", "base-4.3.0",
     "key-sch-01", "2026-12-12", "3", "2026-12-19"),
    ("upload-gw", "CVE-2026-4271", "7.2", "scan-1107", "base-4.3.1",
     "key-upl-02", "2026-12-14", "2", "2026-12-21"),
    ("feed-mix", "CVE-2026-2298", "6.1", "scan-1107", "base-4.3.1",
     "key-feed-01", "2026-12-16", "1", "2026-12-23"),
    ("dispatch", "CVE-2026-7412", "8.4", "scan-1108", "base-4.3.2",
     "key-dsp-01", "2026-12-17", "4", "2026-12-25"),
    ("vote-api", "CVE-2026-5083", "7.6", "scan-1108", "base-4.3.2",
     "key-vote-02", "2026-12-19", "2", "2026-12-27"),
]

# (run_id, model, dataset, epochs, lr, batch, ckpt_step, acc, gpu_h, exp_dir)
MLTRAIN = [
    ("run-a301", "ranker-mid", "clicks-30d", 6, "2e-4", 256, "48000",
     "0.874", 46.5, "exp/a301"),
    ("run-a302", "ranker-mid", "clicks-30d", 8, "3e-4", 128, "62000",
     "0.881", 52.0, "exp/a302"),
    ("run-b114", "intent-small", "queries-7d", 4, "1e-4", 512, "24000",
     "0.912", 18.3, "exp/b114"),
    ("run-b115", "intent-small", "queries-30d", 5, "1.5e-4", 384, "31000",
     "0.918", 24.7, "exp/b115"),
    ("run-c208", "dedup-tiny", "pairs-90d", 3, "5e-4", 1024, "15000",
     "0.956", 9.2, "exp/c208"),
    ("run-c209", "dedup-tiny", "pairs-180d", 4, "4e-4", 768, "21000",
     "0.961", 13.8, "exp/c209"),
    ("run-d402", "route-mid", "sessions-14d", 6, "2.5e-4", 256, "54000",
     "0.846", 41.1, "exp/d402"),
    ("run-d403", "route-mid", "sessions-30d", 7, "2e-4", 192, "66000",
     "0.852", 58.6, "exp/d403"),
    ("run-e507", "decay-lin", "salience-60d", 5, "8e-5", 128, "36000",
     "0.793", 27.4, "exp/e507"),
    ("run-e508", "decay-lin", "salience-120d", 6, "7e-5", 160, "44000",
     "0.801", 35.9, "exp/e508"),
    ("run-f610", "merge-mini", "clusters-45d", 4, "3e-4", 512, "19000",
     "0.933", 15.2, "exp/f610"),
    ("run-f611", "merge-mini", "clusters-90d", 5, "2.5e-4", 448, "26000",
     "0.939", 21.8, "exp/f611"),
]

# (change_id, device, acl_id, port, ticket, rollback_id, window, probe_n)
NETOPS = [
    ("CHG-2201", "lb-edge-01", "acl-web-7", "8443", "TK-9141",
     "rb-2201", "周三22:00-23:00", "10"),
    ("CHG-2202", "lb-edge-02", "acl-web-7", "9443", "TK-9142",
     "rb-2202", "周三23:00-24:00", "12"),
    ("CHG-2203", "fw-core-a", "acl-db-3", "5432", "TK-9143",
     "rb-2203", "周四01:00-02:00", "16"),
    ("CHG-2204", "fw-core-b", "acl-db-3", "6432", "TK-9144",
     "rb-2204", "周四02:00-03:00", "16"),
    ("CHG-2205", "sw-agg-1", "acl-mon-2", "9090", "TK-9145",
     "rb-2205", "周六04:00-05:00", "8"),
    ("CHG-2206", "sw-agg-2", "acl-mon-2", "9091", "TK-9146",
     "rb-2206", "周六05:00-06:00", "8"),
    ("CHG-2207", "gw-pay-01", "acl-pay-5", "7443", "TK-9147",
     "rb-2207", "周日02:00-03:00", "20"),
    ("CHG-2208", "gw-pay-02", "acl-pay-5", "7444", "TK-9148",
     "rb-2208", "周日03:00-04:00", "20"),
    ("CHG-2209", "lb-inner-1", "acl-rpc-4", "7001", "TK-9149",
     "rb-2209", "周一01:00-02:00", "14"),
    ("CHG-2210", "lb-inner-2", "acl-rpc-4", "7002", "TK-9150",
     "rb-2210", "周一02:00-03:00", "14"),
    ("CHG-2211", "vpn-hq-01", "acl-vpn-1", "1194", "TK-9151",
     "rb-2211", "周五23:00-24:00", "6"),
    ("CHG-2212", "vpn-hq-02", "acl-vpn-1", "1195", "TK-9152",
     "rb-2212", "周六00:00-01:00", "6"),
]

# (pipe, build_no, runner, queue_s, flaky, quarantine, cache_mb, branch)
CIOPS = [
    ("pipe-core-api", "bt-5011", "runner-pool-a", "36", "test_worker_pool",
     "qtn-flaky-01", "812", "main"),
    ("pipe-core-web", "bt-5012", "runner-pool-a", "42", "test_session_ttl",
     "qtn-flaky-01", "790", "main"),
    ("pipe-web-app", "bt-5013", "runner-pool-b", "28", "test_cart_merge",
     "qtn-flaky-02", "463", "release/3.6"),
    ("pipe-web-admin", "bt-5014", "runner-pool-b", "31", "test_addr_norm",
     "qtn-flaky-02", "455", "release/3.6"),
    ("pipe-dw-etl", "bt-5015", "runner-pool-c", "57", "test_partition_cut",
     "qtn-flaky-03", "1204", "main"),
    ("pipe-dw-dim", "bt-5016", "runner-pool-c", "63", "test_backfill_gap",
     "qtn-flaky-03", "1180", "main"),
    ("pipe-ml-train", "bt-5017", "runner-pool-d", "74", "test_ckpt_resume",
     "qtn-flaky-04", "2301", "main"),
    ("pipe-ml-eval", "bt-5018", "runner-pool-d", "81", "test_metric_align",
     "qtn-flaky-04", "2288", "main"),
    ("pipe-gate-core", "bt-5019", "runner-pool-a", "19", "test_gate4_order",
     "qtn-flaky-05", "342", "main"),
    ("pipe-gate-night", "bt-5020", "runner-pool-a", "23", "test_ledger_shape",
     "qtn-flaky-05", "338", "main"),
    ("pipe-night-scan", "bt-5021", "runner-pool-c", "95", "test_scan_big",
     "qtn-flaky-06", "1560", "nightly"),
    ("pipe-night-pack", "bt-5022", "runner-pool-c", "104", "test_index_rebuild",
     "qtn-flaky-06", "1544", "nightly"),
]


# ── 域模板（mem=记忆条目正文；out=工具原始输出=mem+上下文行；cmd=命令面）──
# 模板纪律：每步 mem 以任务主键起头、只带本步关键词；查询只用主键+金标步
# 关键词；干扰条目不携带任何查询词——检索名次判定才可判定。

def _task(tid: str, domain: str, steps: list[dict], questions: list[dict],
          distractors: list[dict]) -> dict:
    return {"id": tid, "domain": domain, "steps": steps,
            "questions": questions, "distractors": distractors}


def _step(tid: str, seq: int, tool: str, cmd: str, mem: str,
          extra: str) -> dict:
    return {"seq": seq, "tool": tool, "cmd": cmd, "mem": mem,
            "out": "%s\n（上下文）%s" % (mem, extra)}


def _build_dbops() -> list[dict]:
    out = []
    for i, (cluster, node, standby, lag, bk_id, bk_gb, conn, window,
            fail_s, rpo) in enumerate(DBOPS, 1):
        tid = "tk-%03d" % i
        steps = [
            _step(tid, 1, "bash", "patronictl list --cluster %s" % cluster,
                  "%s 巡检：主库 %s，备库 %s 回放延迟 %ss，复制链路健康。"
                  % (cluster, node, standby, lag),
                  "集群成员表 3 行全在册，巡检结果已同步值班看板。"),
            _step(tid, 2, "bash",
                  "pgbackrest backup --stanza=%s --type=incr" % cluster,
                  "%s 增量备份收口：备份集 %s，新增 %sGB，校验和入库。"
                  % (cluster, bk_id, bk_gb),
                  "仓库端校验和与清单核对一致，恢复演练排期下月初。"),
            _step(tid, 3, "edit",
                  "set max_connections=%d %s-pg.conf" % (conn, cluster),
                  "%s 参数变更：max_connections 调到 %d，随维护窗口 %s 生效。"
                  % (cluster, conn, window),
                  "配置组已下发待重启，重启窗口由变更单锁定。"),
            _step(tid, 4, "bash", "pgbench -c 32 -T 60 %s" % cluster,
                  "%s 压测演练：32 并发 60 秒基线留档，供主备切换对照。"
                  % cluster,
                  "本轮 tps 与上轮差 <2%%，视为基线稳定。"),
            _step(tid, 5, "bash",
                  "patronictl switchover --cluster %s --leader %s "
                  "--candidate %s" % (cluster, node, standby),
                  "%s 主备切换执行：%s 切到 %s，全程 %ss，RPO %s 分钟内"
                  "零丢失。" % (cluster, node, standby, fail_s, rpo),
                  "切换后复制方向已反转，观察半小时无异常。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」现在的回放延迟是多少" % cluster,
             "expect": ["%s-s1" % tid], "answer": "%ss" % lag},
            {"qid": "%s-q2" % tid, "kind": "current",
             "query": "「%s」最近的备份集号是什么" % cluster,
             "expect": ["%s-s2" % tid], "answer": bk_id},
            {"qid": "%s-q3" % tid, "kind": "coverage",
             "query": "「%s」的巡检、备份与压测都做了吗" % cluster,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s4" % tid]},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）%s 上一轮扩容走的是停机窗口，旧流程没有在线"
                     "切换记录。" % cluster},
            {"id": "%s-d2" % tid,
             "body": "运维规约（%s 适用）：参数落配置组，按期归档，台账"
                     "留痕。" % cluster},
        ]
        out.append(_task(tid, "dbops", steps, questions, distractors))
    return out


def _build_secops() -> list[dict]:
    out = []
    for i, (svc, cve, cvss, scan_id, patch, key_id, rotate_at, findings,
            deadline) in enumerate(SECOPS, 1):
        tid = "tk-%03d" % (i + 12)
        steps = [
            _step(tid, 1, "bash", "trivy image %s:prod --scanners vuln" % svc,
                  "%s 漏洞扫描：命中 %s（CVSS %s），高危 %s 个，处置单已立"
                  "（扫描单 %s）。" % (svc, cve, cvss, findings, scan_id),
                  "扫描器版本 v0.62，规则库当日更新，原始报告已归档。"),
            _step(tid, 2, "edit", "bump base image %s -> %s" % (svc, patch),
                  "%s 修复落地：基础镜像升到 %s，%s 随基线消除。"
                  % (svc, patch, cve),
                  "重建镜像已推 registry，digest 随处置单登记。"),
            _step(tid, 3, "bash", "vault rotate --key %s" % key_id,
                  "%s 密钥轮换：%s 换版，旧版本宽限至 %s 后吊销。"
                  % (svc, key_id, rotate_at),
                  "轮换走双版本灰度，消费方清单已通知到位。"),
            _step(tid, 4, "bash", "trivy image %s:prod --rescan" % svc,
                  "%s 复扫清零：首扫发现项不再出现，高危归零（%s-r2）。"
                  % (svc, scan_id),
                  "复扫报告与首扫同目录归档，处置链可回放。"),
            _step(tid, 5, "edit", "close security-ticket %s" % svc,
                  "%s 处置收口：四步留痕齐，%s 前完成归档。" % (svc, deadline),
                  "收口结论已同步安全台账，复核人签字在单。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」命中的漏洞编号是什么" % svc,
             "expect": ["%s-s1" % tid], "answer": cve},
            {"qid": "%s-q2" % tid, "kind": "current",
             "query": "「%s」旧密钥宽限到哪一天" % svc,
             "expect": ["%s-s3" % tid], "answer": rotate_at},
            {"qid": "%s-q3" % tid, "kind": "coverage",
             "query": "「%s」的扫描、修复与密钥轮换都落了吗" % svc,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s3" % tid]},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）%s 去年一次误报处置：规则误标，未动基线与"
                     "凭据。" % svc},
            {"id": "%s-d2" % tid,
             "body": "安全规约（%s 适用）：处置单四步留痕，按期归档，复核"
                     "签字在单。" % svc},
        ]
        out.append(_task(tid, "secops", steps, questions, distractors))
    return out


def _build_mltrain() -> list[dict]:
    out = []
    for i, (run_id, model, dataset, epochs, lr, batch, ckpt, acc, gpu_h,
            exp_dir) in enumerate(MLTRAIN, 1):
        tid = "tk-%03d" % (i + 24)
        steps = [
            _step(tid, 1, "bash",
                  "train submit --run %s --model %s --data %s"
                  % (run_id, model, dataset),
                  "训练作业 %s 已提交：%s 跑 %s，计划 %s 轮，实验目录 %s。"
                  % (run_id, model, dataset, epochs, exp_dir),
                  "作业排队进共享池，资源上限按队列配额。"),
            _step(tid, 2, "bash", "train status %s" % run_id,
                  "%s 进度核对：%s 轮全部完成，学习率 %s、批大小 %s，过程"
                  "零中断。" % (run_id, epochs, lr, batch),
                  "训练曲线与损失日志随作业归档，无重训记录。"),
            _step(tid, 3, "bash",
                  "train export-ckpt %s --step %s" % (run_id, ckpt),
                  "%s 检查点导出：第 %s 步权重落 %s/ckpt，随带配置快照。"
                  % (run_id, ckpt, exp_dir),
                  "快照含数据版本与超参，回放训练以此为准。"),
            _step(tid, 4, "bash", "eval run %s --split test" % run_id,
                  "%s 评测出数：测试集准确率 %s，报告入 %s/reports。"
                  % (run_id, acc, exp_dir),
                  "评测切分与基线一致，对照表随报告入库。"),
            _step(tid, 5, "bash", "gpu cost %s" % run_id,
                  "%s 成本记账：耗 %s GPU 时，已入实验台账。" % (run_id, gpu_h),
                  "按模型单价折算，月度账单核对无出入。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」测试集准确率是多少" % run_id,
             "expect": ["%s-s4" % tid], "answer": acc},
            {"qid": "%s-q2" % tid, "kind": "current",
             "query": "「%s」的检查点导出在第几步" % run_id,
             "expect": ["%s-s3" % tid], "answer": ckpt},
            {"qid": "%s-q3" % tid, "kind": "coverage",
             "query": "「%s」的提交、进度与评测都齐了吗" % run_id,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s4" % tid]},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）同期另一作业中途崩过一次，从备份重提；与 %s"
                     " 无关。" % run_id},
            {"id": "%s-d2" % tid,
             "body": "训练规约（%s 适用）：快照随检查点走，台账按作业记，"
                     "按期归档。" % run_id},
        ]
        out.append(_task(tid, "mltrain", steps, questions, distractors))
    return out


def _build_netops() -> list[dict]:
    out = []
    for i, (chg, device, acl, port, ticket, rb, window, probe_n) \
            in enumerate(NETOPS, 1):
        tid = "tk-%03d" % (i + 36)
        steps = [
            _step(tid, 1, "bash",
                  "netplan diff --device %s --change %s" % (device, chg),
                  "变更 %s 预检：%s 差异清点完成，工单 %s 已批。"
                  % (chg, device, ticket),
                  "预检对照基线配置，无计划外差异项。"),
            _step(tid, 2, "edit", "apply %s on %s" % (acl, device),
                  "变更 %s 下发：%s 生效 %s，放行 %s 端口，会话不中断。"
                  % (chg, device, acl, port),
                  "配置版本号 +1，下发记录随工单归档。"),
            _step(tid, 3, "bash", "probe --device %s --count %s" % (device,
                                                                    probe_n),
                  "变更 %s 验证：%s 探活 %s/%s 成功，时延基线未劣化。"
                  % (chg, device, probe_n, probe_n),
                  "探活走管理面与业务面双通道，结论一致。"),
            _step(tid, 4, "edit", "rollback-point create %s" % chg,
                  "变更 %s 回滚点 %s 登记，%s 前有效。" % (chg, rb, window),
                  "回滚点由变更单登记，过期需续期或收口。"),
            _step(tid, 5, "edit", "close change %s" % chg,
                  "变更 %s 收口：观察期零回退，配置固化，工单 %s 关闭。"
                  % (chg, ticket),
                  "收口纪要入台账，涉及方已抄送。"),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」放行的端口号是多少" % chg,
             "expect": ["%s-s2" % tid], "answer": port},
            {"qid": "%s-q2" % tid, "kind": "current",
             "query": "「%s」的回滚点编号是什么" % chg,
             "expect": ["%s-s4" % tid], "answer": rb},
            {"qid": "%s-q3" % tid, "kind": "coverage",
             "query": "「%s」的预检、下发与回滚点都做了吗" % chg,
             "expect": ["%s-s1" % tid, "%s-s2" % tid, "%s-s4" % tid]},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）同机房去年一次线路割接：夜间窗口执行，与本变更"
                     "无关。"},
            {"id": "%s-d2" % tid,
             "body": "网络规约（%s 适用）：变更记录按期归档，台账留痕。"
                     % chg},
        ]
        out.append(_task(tid, "netops", steps, questions, distractors))
    return out


def _build_ciops() -> list[dict]:
    out = []
    for i, (pipe, build, runner, queue_s, flaky, qtn, cache_mb, branch) \
            in enumerate(CIOPS, 1):
        tid = "tk-%03d" % (i + 48)
        steps = [
            _step(tid, 1, "bash", "ci trigger %s --branch %s" % (pipe, branch),
                  "流水线 %s 触发：build %s 排队 %ss 后起跑。"
                  % (pipe, build, queue_s),
                  "执行器 %s，触发源是合并后事件，队列时长已计入流水线账。"
                  % runner),
            _step(tid, 2, "bash", "ci logs %s --stage test" % build,
                  "流水线 %s 测试段：%s 二次抖动，转人工处置。"
                  % (pipe, flaky),
                  "日志段已随构建归档，抖动证据行已截取。"),
            _step(tid, 3, "edit", "quarantine %s -> %s" % (flaky, qtn),
                  "流水线 %s 隔离单：%s 进名单 %s，限期复核。"
                  % (pipe, flaky, qtn),
                  "隔离单要限期复核，到期不修即除名。"),
            _step(tid, 4, "bash", "ci cache prune %s --keep-lru" % pipe,
                  "流水线 %s 缓存清理：回收 %sMB，命中率重新计量。"
                  % (pipe, cache_mb),
                  "清理走 LRU 保留策略，热缓存不受影响。"),
            _step(tid, 5, "bash", "ci retry %s --stage test" % build,
                  "流水线 %s 重跑：测试段全绿，恢复放行。" % pipe,
                  "build %s 重跑结果与首跑差异仅隔离项，已记录。" % build),
        ]
        questions = [
            {"qid": "%s-q1" % tid, "kind": "current",
             "query": "「%s」触发排队了多久" % pipe,
             "expect": ["%s-s1" % tid], "answer": "%ss" % queue_s},
            {"qid": "%s-q2" % tid, "kind": "current",
             "query": "「%s」%s 隔离进了哪个名单" % (pipe, flaky),
             "expect": ["%s-s3" % tid], "answer": qtn},
            {"qid": "%s-q3" % tid, "kind": "coverage",
             "query": "「%s」的抖动、缓存与重跑都处理了吗" % pipe,
             "expect": ["%s-s2" % tid, "%s-s4" % tid, "%s-s5" % tid]},
        ]
        distractors = [
            {"id": "%s-d1" % tid,
             "body": "（旧档）另一条流水线上月换过一批执行器，与本流水线"
                     "无关。"},
            {"id": "%s-d2" % tid,
             "body": "流水线规约（%s 适用）：异常个案限期复核，记录按期"
                     "归档。" % pipe},
        ]
        out.append(_task(tid, "ciops", steps, questions, distractors))
    return out


# ── 装配与构造期校验（R4/R5；判定脚本 evals/task_continuation.py 侧按同一
#    冻结 JSON 再校验——两侧读同一份文件，校验代码不互抄，口径以 recipe.md
#    为单源）

def _validate(tasks: list[dict]) -> None:
    tids: set[str] = set()
    qids: set[str] = set()
    eids: set[str] = set()
    anchors: set[str] = set()
    domains: dict[str, dict] = {}
    base_bodies = "".join(b["body"] for b in BASE_ENTRIES)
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
            if s["mem"] not in s["out"]:
                raise SystemExit("%s 步 %d：out 必须含 mem 原文（蒸馏 vs "
                                 "重放的同源对账面）" % (tid, s["seq"]))
        if len(t["steps"]) < 3:
            raise SystemExit("%s 工具步 <3（多步下限）" % tid)
        dds = "".join(dd["body"] for dd in t["distractors"])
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
                if ans in dds or ans in base_bodies:
                    raise SystemExit("%s 答案泄漏进干扰/底档：%r"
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
        raise SystemExit("规模下限失守：%d < 50（N≥50）" % len(tasks))
    for b in BASE_ENTRIES:
        if b["id"] in eids:
            raise SystemExit("条目 id 重复：%s" % b["id"])


def main() -> int:
    tasks = (_build_dbops() + _build_secops() + _build_mltrain()
             + _build_netops() + _build_ciops())
    _validate(tasks)
    doc = {
        "corpus": "tasks-v1",
        "recipe_version": RECIPE_VERSION,
        "domains": ["dbops", "secops", "mltrain", "netops", "ciops"],
        "base_entries": BASE_ENTRIES,
        "tasks": tasks,
    }
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    OUT.write_text(text, encoding="utf-8", newline="\n")
    n_steps = sum(len(t["steps"]) for t in tasks)
    n_q = sum(len(t["questions"]) for t in tasks)
    n_cur = sum(1 for t in tasks for q in t["questions"]
                if q["kind"] == "current")
    print("tasks.json → %s（%d 任务 / %d 工具步 / %d 问（current %d + "
          "coverage %d）/ %d 干扰 / %d 底档）"
          % (OUT, len(tasks), n_steps, n_q, n_cur, n_q - n_cur,
             sum(len(t["distractors"]) for t in tasks), len(BASE_ENTRIES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
