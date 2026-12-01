#!/usr/bin/env python3
"""bench 护栏 2× 测试（M0-G3-2）—— 全局硬约束「bench.py 既有口径与达标线（护栏 2×）」
的可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §5.1「全局硬约束」条与 §6 硬约束
表；bench.py:NNN 行号锚随编辑漂移不再引——受约束的名单以 bench.TARGETS 与基线 JSON
互钉为准；M0-G3 基线测试钉死）。

用法：
    python tests/test_bench_guardrail.py            # 全部（实跑含默认 6 行，约 4 分钟）
    python tests/test_bench_guardrail.py -v
    ECO_BENCH_GUARDRAIL_LIVE=1 python tests/test_bench_guardrail.py
                                                    # 附带全量实跑对表（全基线行集，耗时不钉数）

判据（验收口径）：
  - 基线 = evals/baseline_20261113.json：2026-11-13 本机 `python tools/bench.py --json`
    实跑值归档（17 行 = 12 项 TARGETS 的全部 @变体；评审必改后用当前代码重归档——
    旧 20261112 版 note 内嵌实测计数与当时「计数进 stderr」的口径漂移。M0-G3 第 2
    轮：行注层改动越权（蓝图全局硬约束「既有 12 项 TARGETS 名单与 note 逐字不变」，
    docs/超越SOTA蓝图-v3.5.0-设计.md §5.1），三靶行注逐字回滚至 v3.4.2 冻结口径、
    基线三行 note 随之回填——circles/health 计数是冷路径逐字确定值，cli_startup
    行注内嵌裸解释器实测耗时（冻结口径如此），跨次漂移按裁决 A 方案值槽
    归一通配（2026-11-15：重归档-重跑流程经实证结构性不收敛——同机 6 次采样
    26.1-29.4ms 连续分布，NOTE_VALUE_SLOTS 注）；
  - 护栏规则：任一 target 实测 ms > 2× 基线 + abs_slack（按 0.001ms 网格向下取整）
    → 红；ms < 0（bench 对执行失败记 -1.0）一律红；实测行在基线无对应行 → 红
    （新 target 落地必须同步扩基线）。唯一例外 scale_curve@1M 斜率行：走专口
    （固定判据 <1 + 专口倍数，负值合法、失败以 ==-1.0 单判——理由见 SLOPE_*
    常量注与基线 guardrail.slope_row，评审必改：普通 2× 在亚毫秒 p50 拟合的
    斜率上噪声脆弱）；
  - 变异验证：对每行基线注入超 2× 的值，护栏逐行必红——证明护栏不是空转；
  - 新 target 落地（M1-G4-3/M7-G3-1 追加）：TARGETS 扩名 → T-Coverage 红直至补基线行，
    补行后 2× 护栏按行自动覆盖（本测试无需改判据代码）；
  - 负载敏感行（VARIANCE_TARGETS，M8-G1 第2轮评审必改⑥）：实跑对表走
    --variance 5——单轮中位受窗口负载支配、2× 硬护栏对该三行结构性不稳
    （评审窗全量门三连红而隔离复跑/stash 对照全绿）；merged 行 ms=中位与
    锚的 variance-5 归档口径同形。**裁决：该名单行再次破线（--variance 5
    中位仍超上限）走代码修复路径，锚值重归档路线就此关闭**——四日两热点
    锚累计上浮 48%/30%，再放宽即锚形同虚设；
  - 负载敏感行·窗级翻转红族（LOAD_SENSITIVE_ROWS，评审必改 2026-11-27 第二
    轮设制第三轮扩容、2026-11-28 第2轮扩入写面/CLI 三行；读侧为主体）：同
    命令多窗 1-3 绿 : 1-3 红的**窗级**翻转（翻转单位=
    窗口整段；50k/1M_warm 中位在负载窗持续 ~2.2× 而同窗 CPU 标定靶仅
    1.18-1.27×——非等比=非 CPU，⑪⑥ 同签名；三态 probe 同窗 0.127/0.138/
    0.141 证代码无罪）。判据面=红时确认口径（首跑红→CONFIRM 3 跑取中位
    重判，median-vs-median 同 VARIANCE_TARGETS 先例；中位仍红=照常红不吞）
    + 窗口诊断打印（报告面不放行）；标注面=本常量行注（基线 JSON note 受
    蓝图硬约束逐字冻结，不动）。

abs_slack 的存在理由：bench 输出四舍五入到 0.001ms，catalog_payload_parse_ts_per_row
实测 0.0——「2×0=0」会让任何噪声 tick 必红，护栏在零值微基准上退化为假警发生器；
abs_slack=0.01ms（10 个舍入 tick）只对 <0.01ms 的基线生效，对正常 target 无感。
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))

# GBK 缺省控制台裸跑必现 UnicodeEncodeError（评审必改 2026-11-28：红时确认/
# 窗口诊断报告面的六个 ⓘ 打印点在 GBK 管道下确定性炸 'gbk' codec can't encode
# '\u24d8'——判定丢失而非假绿，python -I 隐含 -E 使 PYTHONUTF8 也救不了）——
# 与 bench.py main / sync_sa_contract.py main 同款：输出无条件 reconfigure 成
# UTF-8，管道/pythonw 下没有 reconfigure 就放过（run_tests.py 起子进程显式按
# UTF-8 解码，本模块重配置不影响其捕获）。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001 - 管道/pythonw 下可能没有 reconfigure
    pass

BASELINE_PATH = REPO / "evals" / "baseline_20261113.json"
BENCH_PATH = REPO / "tools" / "bench.py"

FACTOR = 2.0          # 护栏倍数（与基线 JSON guardrail.factor 互钉）
ABS_SLACK_MS = 0.01   # 绝对余量：吸收 0.001ms 舍入 tick（见模块 docstring）
LIVE_ENV = "ECO_BENCH_GUARDRAIL_LIVE"   # 置 1 → 附带全量实跑对表（全基线行集，耗时不钉数）
# 默认实跑对表档（2026-11-20 评审必改 3）：原「3 个微基准」档放行了行级红与
# run_tests 全绿两轮长期并存（circles/gate1 行不在默认集=护栏自动拦截面缺口
# ——行级红只在本组 live 档可见，而 live 档全量 442.8s 超 run_tests 组
# timeout 300s 被杀，两道防线同时失守）。本批把两破线行纳入默认集：三微基准
# + cmd_circles_perscope_full_reread + gate1_pending_triple_reread +
# gate1_integrate_similarity_pairs（2026-11-19/20 两轮 live 红行全集；行注
# 内嵌对账计数轮内确定=单跑逐字稳定，_assert_notes_synced 照常断言）。
# 全量档（LIVE_ENV）保持基线行全集（行数以基线实值为准，注记不钉数防漂——
# M8-G4-4 组修第六轮②「一行式不再钉数」同款）；run_tests.py 本组 timeout 同步 300→900。
DEFAULT_ONLY = ("damage_reason_repeated_splitlines,config_toml_reparse_per_call,"
                "ledger_log_pragma_per_row,cmd_circles_perscope_full_reread,"
                "gate1_pending_triple_reread,gate1_integrate_similarity_pairs")
# 负载敏感行（M8-G1 第2轮评审必改⑥，2026-11-24 裁决）：锚值已按
# --variance 5 中位重归档的三行（基线 extension M5-G4/M7-G3②/M8-G1④——
# gate1_pending 230.813、gate1_integrate 546.897、circles 93.968）。评审窗
# 单轮全量门对表三连红而隔离 variance-5 复跑与 stash 对照全绿——单轮中位
# 受窗口负载支配，2× 硬护栏对这三行结构性不稳（四日内两热点锚累计上浮
# 48%/30% 的根源）。判据收口：**实跑对表时本名单行走 --variance 5**
# （merged 行 ms=中位，与锚同口径——median-vs-median 不再是单轮毛刺
# vs 多轮中位的不对称对表）；violations() 判据函数本体不动（ms 列语义
# 不变，护栏对基线仍逐行 2×）。
# **裁决（重归档路线就此关闭）**：本名单行再次破线（--variance 5 中位
# 仍超 2× 新锚）**必须走代码修复路径或靶口径修正**，不得再走锚值重归档
# ——四日两锚已上浮 48%/30%，再放宽即锚形同虚设；本名单即「重归档豁免
# 名单」的封闭枚举，新行入列须随批在基线 extension 登记 variance-5 归档
# 凭证（复跑极差 <3% 的稳定靶不进本名单）。
VARIANCE_TARGETS = ("gate1_integrate_similarity_pairs",
                    "cmd_circles_perscope_full_reread",
                    "gate1_pending_triple_reread")
VARIANCE_ROUNDS = 5
# 斜率行专口（评审必改 S_eff=80）：scale_curve 行 ms = 4 个亚毫秒 warm p50 的
# log-log 拟合斜率——单点 ±0.02ms 抖动即摆动斜率 ±0.07，普通 2× 在该行退化为
# 可红可绿的噪声骰子（三次独立测量 0.043/0.087/0.095 横跨旧 2× 上限 0.064 两侧；
# 本机修后单跑还实测到 -0.086 的合法负斜率——p50 全在抖动带内时斜率可过 0）。
# 专口：红 = ms==-1.0（bench 失败标记，与合法负值相撞处以标记值单判——斜率
# -1.000 在 0.001 舍入网格上物理不可达）∨ ms ≥ SLOPE_FIXED_MAX（registry ㉓
# 亚线性判据破）∨ > SLOPE_FACTOR×基线 + SLOPE_SLACK_MS（基线为 --variance 5
# 中位重归档，见基线 guardrail.slope_row 互钉）；其余负值是真实测量（平/降
# 仍亚线性）照常绿。p50 原值另有 fts_query@*_warm 四行普通 2× 逐行覆盖——
# 斜率行只拦「形状向线性化漂移」，拦不住的由 p50 行拦。
SLOPE_TARGET_PREFIX = "scale_curve@"
SLOPE_FACTOR = 4.0        # 4×0.031+0.01=上限 0.134：覆盖实测最坏 0.095 且余 40%
SLOPE_FIXED_MAX = 1.0     # 固定判据（亚线性），与倍数独立成双保险
SLOPE_SLACK_MS = 0.01     # 同 ABS_SLACK_MS 网格口径
# 负载敏感行（评审必改 2026-11-27 第二轮设制、第三轮扩容、2026-11-28 第2轮
# 扩入写面/CLI 物化三行）：**窗级翻转红族（读侧为主体）**
# ——同命令多窗实测 1-3 绿 : 1-3 红的窗级翻转（翻转单位=窗口整段，非单轮
# 毛刺；第三轮四个独立 live 全量窗 1 绿 3 红，50k/1M_warm 中位在负载窗持续
# ~2.2×，而同窗 CPU 标定靶仅 1.18-1.27×——非等比=非 CPU 因子，⑪⑥「持续性
# I/O 环境态」同签名）。**代码无罪凭证（2026-11-27 组修同窗三态 probe）**：
# 脏树/干净 HEAD(831a2b1)/基线期树(d5bbad5) 同窗 warm p50 实测
# 0.127/0.138/0.141ms——fts_index.search+retrieve.terms+paths.connect 自
# 基线期字节级未变（git diff 实证），红窗是窗口态不是任何代码状态的函数。
# **标注面**：敏感性登记在本常量（基线 JSON note 受蓝图硬约束逐字冻结，
# 不动；基线 JSON 不重归档——重归档路线已关闭）；**判据面**：实跑对表
# 首跑红时只对本名单行走多跑中位确认（见 median_confirm_rows）——负载窗的
# 单窗翻转不再假红，负载窗内**持续**超标（中位仍红）照常红（第三轮实证：
# correctness 窗 5k/500k_warm 翻绿、50k/1M_warm 中位持续红不被吞——确认
# 口径按设计工作）+ 窗口诊断打印（见 window_diagnostic_lines，报告面不
# 自动放行）。逐行入列凭证（红/绿同命令各 ≥1 轮在案）：
#   fts_query@{5k,50k,500k,1M}_warm —— 红: 首轮声明窗 2.09-2.29×（M8-G4-4）
#     + 第二轮 regression 窗 2.16×/2.22× + 第三轮 security/intent/regression
#     三窗中位红；绿: 第二轮 correctness 28/28 OK 599.446s + 组修单跑
#     0.109-0.133 回基线 + 第三轮 correctness 951.1s OK。
#   hybrid_query@50k_cold —— 红: ⑧ 评审窗 2.11×；绿: ⑧ 静置窗同五行全绿。
#   hybrid_query@50k_warm —— 红: 首轮声明窗轮换红 + 第三轮 intent/regression
#     2.05×；绿: correctness 两窗 OK。
#   hit_stats_groupby_growth —— 红: 第三轮 2.70×；绿: correctness 两窗 OK。
#   hit_stats_groupby_growth@50k —— 红: ⑧ 评审窗 2.55× + 第三轮 2.66×；
#     绿: ⑧ 静置窗 + correctness 两窗 OK。
#   vec_query@50k_partitioned —— 红: 第三轮 2.22×；绿: correctness 两窗 OK。
#   health_double_read_detail —— 红: 第三轮 2.16× + 2026-11-28 三独立评审窗
#     中位确认仍红 2.40×/2.16×/2.23×（correctness/robustness/security，
#     标定折算口径；raw×0.73/0.82 反算 1.58-1.83× 全 <2×——红源=标定收紧
#     侧失真，本批 calibration_factor 收紧侧钳制收口；评审必改 2026-11-28
#     第2轮①「树内凭证皆无」随批补此在案账，走代码修复通道不放行）；绿:
#     correctness 两窗 OK + 组修窗单跑 10.651ms（1.33×，上限 16.082 带内）。
#   gate3_distill_quadratic_reread —— 红: 首轮声明窗轮换红（观察位在案）+
#     2026-11-28 全量窗 2.34×（809s 窗六红之一）；绿: 组修窗单跑 85.455/
#     85.497ms（1.49×，上限 114.766 带内）——「再现即入」兑现（评审必改
#     2026-11-28：上批该观察行本窗再现而名单未扩容，自订规则被自己的批
#     搁置，本批补上）。
#   write_pipeline_endtoend_buffered@5k —— 红: 2026-11-28 三独立评审窗
#     2.12×/2.49×/2.19×（correctness/robustness/security，标定折算口径）；
#     绿: 组修窗单跑 880.315ms（1.33×，上限 1321.653 带内）——「再现即入」
#     兑现（评审必改 2026-11-28 第2轮②：三窗方向一致红而未入列，同型病灶
#     换行复发，本批补上；raw 反算全 <2× 见环境标定注——红源=收紧侧失真）。
#   cmd_materialize_perscope_rebuild —— 红: 同上三窗 2.07×/2.28×/2.02×；
#     绿: 组修窗单跑 100.023ms（1.27×，上限 158.049 带内）。
#   cmd_circles_perscope_full_reread（观察数据在案，**不入确认名单**——
#     评审必改 2026-11-30 S_eff=85 撤出）：本行是 VARIANCE_TARGETS 三行之
#     一，受 2026-11-24 封闭裁决管——variance-5 中位已是同形判（红即持续），
#     确认面的 2 次单轮会把 5 轮中位稀释成 3 值中位=裁决稀释，再次破线走
#     代码修复路径；且本行登记的红签名（探针比率先于窗态翻转）下确认跑
#     复用首跑同一对比率，确认机制对不上该签名。2026-11-29 组修批曾误入
#     一日（「再现即入」套到 VARIANCE_TARGETS 行=误读名单准入边界），修后
#     负向钉 test_variance_targets_excluded_from_confirm_face 拦再犯。
#     观察数据：红: 2026-11-29 本机慢窗三连红（default-6 live 201.888 标定
#     折算后=2.15× 锚 93.968，上限 187.946；--variance 5 复测中位 200.374=
#     2.13×）；绿: 同日组闸门全量窗 bench-guardrail 88.2s 组绿（同代码）。
#   inject_universe_catalog_sort —— 红: 同上三窗 2.28×/2.46×/2.13×；
#     绿: 组修窗单跑 83.179ms（1.30×，上限 128.141 带内）。
#   config_toml_reparse_per_call —— 红: 2026-11-28 组闸门两独立窗
#     test_cheap_targets_live_within_2x FAILED（traceback 0.103 > 上限
#     0.099 = 2.29× 名义，同窗 CPU 标定比率 ~1.0——stat 行单 CPU 靶零保护，
#     本run python -I run_tests.py -k bench-guardrail 复跑复现同一行同量级）；
#     绿: 组修窗同窗双靶探针 0.059ms（1.31×）+ 相邻窗 0.082ms（1.82×，上限
#     0.099 带内）——CPU 轴同窗 0.010-0.011（0.91-1.0×）不动，stat 轴分钟级
#     摆动，两轴解耦在案实证。入列同时兼任 I/O 侧标定靶（基线 calibration
#     块 calibration_io_target）：标定角色只给 run1→run2 同窗保护；标定靶
#     自身行的**持续**回归在 clamp 窗内（≤3×）被折回锚值照绿——探针读数与
#     自身行实测同源同涨，io_ratio 随回归同步放大、ms/比率恒等抵消，是折算
#     机制的结构性盲区（评审必改 2026-11-28 S_eff=78 如实登记；修前注释
#     「持续 ≥2× 对自身 run1 仍照红」与实现相反）。唯一兜底 = 比回归幅度
#     超出 clamp 上限 3× 出窗 → calibration_factor 报「环境异常」assertIsNone
#     红、raw 名义 2× 判据随之生效（见 CALIBRATION_IO_ONLY 块注）。default
#     档确认口径经 confirmable_red_targets 同源本名单生效。
#   观察位（凭证在案未入列，再现即入）：fts_ingest@279k（⑧ 2.08× 红/静置绿）
#     + hit_stats_groupby_growth@search_e2e（评审必改 2026-11-28 第2轮③
#     首红登记，流程前半步——correctness/robustness 两窗 2.23×/2.20× 标定
#     折算红，robustness raw×0.73≈1.63× 名义带内；绿: 组修窗单跑 85.172ms
#     （1.33×，上限 128.195 带内）；再现即入）。
#   衍生行确认（评审必改 S_eff=88 第五轮）：scale_curve@1M 是本名单四行
#   fts_query@*_warm 的 log-log 拟合派生行——同一窗态先推高输入 p50 再传导爆
#   斜率行（本窗实证：唯一红行 scale_curve@1M 0.154 > 上限 0.134，同跑
#   fts_query@1M_warm 中位确认翻绿 0.188——输入行确认面按设计工作，衍生行
#   却单轮红裸穿）；确认面经 DERIVED_OF_SENSITIVE 衍生行随输入行走同款中位
#   确认（输入行已全在册，不动基线锚，「重归档路线关闭」裁决不违）。
LOAD_SENSITIVE_ROWS = ("fts_query@5k_warm", "fts_query@50k_warm",
                       "fts_query@500k_warm", "fts_query@1M_warm",
                       "hybrid_query@50k_cold", "hybrid_query@50k_warm",
                       "hit_stats_groupby_growth",
                       "hit_stats_groupby_growth@50k",
                       "vec_query@50k_partitioned",
                       "health_double_read_detail",
                       "gate3_distill_quadratic_reread",
                       "write_pipeline_endtoend_buffered@5k",
                       "cmd_materialize_perscope_rebuild",
                       "inject_universe_catalog_sort",
                       "config_toml_reparse_per_call")
LOAD_SENSITIVE_CONFIRM_ROUNDS = 3   # 首跑 + 2 次确认跑，取中位重判
# 独立探针红时确认（评审必改 2026-12-01 S_eff=60 ⑤）：标定佐证探针出
# clamp 窗与负载敏感行同病——单窗读数立即 assertIsNone 红、无自身确认
# 协议（2026-12-01 21:19 实弹红在案：io 探针比率 3.73 超窗 [0.5,3.0] 当场
# 终止 test_cheap_targets_live_within_2x，同窗复测未在案，红不可复盘即
# 入账无门）；判据面 = 首跑出窗补跑确认取全轮中位重判（见
# blindspot_probe_confirmed），缺锚/测量失败类结构性 warn 不进确认面。
PROBE_CONFIRM_ROUNDS = 3   # 首跑 + 2 次确认跑，全轮取中位重判
# 冒烟离散带（组修必改 2026-12-02 S_eff=78 ②自 1.2 字面量提常量）：独立探针
# 同窗读数极差的可比性带；红时确认口径见 blindspot_probe_smoke_confirmed。
BLINDSPOT_SMOKE_BAND = 1.2
# live 冷批拆块大小（组修必改 2026-12-02 S_eff=78 ②）：慢窗单进程冷批撞死
# 900s 硬超时的修复面，见 TestLive._run_bench_chunked 块注。
BENCH_COLD_CHUNK = 8
# 衍生行 → 输入行映射（第五轮评审必改）：输入行**全部**在 LOAD_SENSITIVE_ROWS
# 的衍生行才随同确认——输入行任一不在册的衍生行不确认（其红可能是真实形状
# 回归，确认面不借名单扩权）。sensitive 名单参数化见 confirmable_red_targets。
DERIVED_OF_SENSITIVE = {
    "scale_curve@1M": ("fts_query@5k_warm", "fts_query@50k_warm",
                       "fts_query@500k_warm", "fts_query@1M_warm"),
}


def confirmable_red_targets(red_names: set[str],
                            sensitive: tuple = LOAD_SENSITIVE_ROWS) -> set[str]:
    """红时确认面（第五轮评审必改 S_eff=88）：负载敏感行 ∪ 输入行全在册的
    衍生行。sensitive 参数是测试缝（注入缩水名单验证负向面）。"""
    targets = set(red_names) & set(sensitive)
    for derived, inputs in DERIVED_OF_SENSITIVE.items():
        if derived in red_names and all(i in sensitive for i in inputs):
            targets.add(derived)
    return targets


def window_diagnostic_lines(rows: list[dict], baseline: dict,
                            ratio: float) -> list[str]:
    """窗口级诊断（⑪⑥/overnight 先例，评审必改 2026-11-27 第三轮）——
    **报告面，不是放行面**：确认后仍红的行，逐行给「实测/基线倍数 vs CPU
    标定比率」对照——读侧行 2×+ 而 CPU 比率 ~1× 的非等比分歧 = 「持续性
    I/O 环境态」签名（⑪⑥），处置仍按裁决（评审明示放行至多一次/代码
    修复），本函数只把分歧摆上台面供人裁决，绝不改判红绿。"""
    base_by = {r["target"]: r["ms"] for r in baseline["rows"]}
    out = []
    for v in violations(rows, baseline):
        name = v.split(":", 1)[0]
        row_ms = next((r["ms"] for r in rows if r["target"] == name), None)
        if row_ms is not None and name in base_by and base_by[name] > 0:
            out.append("%s：实测/基线 = %.2f× vs CPU 标定比率 %.2f%s"
                       % (v, row_ms / base_by[name], ratio,
                          "（非等比→窗口 I/O 态签名）" if ratio > 0
                          and row_ms / base_by[name] > 2 * ratio else ""))
    return out


def _load_bench():
    """加载 tools/bench.py 模块（无包形态，用 spec 直载；无模块级副作用）。"""
    spec = importlib.util.spec_from_file_location("eco_bench", BENCH_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_baseline() -> dict:
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def _row_factor(name: str) -> float:
    """行倍数：斜率行走专口倍数，其余行走普通 2×（名单前缀与基线 JSON 互钉）。"""
    return SLOPE_FACTOR if name.startswith(SLOPE_TARGET_PREFIX) else FACTOR


def _row_slack(name: str) -> float:
    """行余量：斜率行与普通行同网格口径（0.001ms 舍入 tick 的吸收窗）。"""
    return SLOPE_SLACK_MS if name.startswith(SLOPE_TARGET_PREFIX) else ABS_SLACK_MS


def _limit(name: str, base: float) -> float:
    """护栏上限：行倍数×基线 + 行余量，向下取整到 bench 输出的 0.001ms 网格——
    实跑值经 bench 四舍五入后，恰落在网格上限上=绿、高一个 tick=红，无浮动边界。"""
    return math.floor((_row_factor(name) * base + _row_slack(name)) * 1000) / 1000


# ── 环境标定（M8-G1 终审裁决 dwfq-8f05f1a3-1，2026-11-25）─────────────
# 事实面：同机不同窗三窗方向相反（hot 三行 1.45-2.55× 红 / 0.76-1.07× 绿 /
# 1.16-1.50× 中绿）且纯 CPU 微基准行跨零接触子系统等比上浮 1.7-3.3×——
# 等比=与代码无关=纯环境因子，单机负载漂移足以跨越 2× 线，纯代码面无法收口。
# 裁决：标定字段进基线 schema（基线 JSON calibration 块——锚值的出身证明），
# 门在实跑对表处按比率折算；判据常量侧不进系数（violations() 的上限语义
# 不变——折算在门读侧，不写进 _limit 的语义里）。折算上限 = 登记上限×比率，
# 比率 = 评审机标定靶实测 / 归档机登记值，钳制在 calibration.ratio_clamp
# （超出 = 环境异常，如实报不折算——不硬凑）；折算后仍红 = 回代码修复通道
# （第3轮裁决保持有效）。标定靶 = damage_reason_repeated_splitlines（纯 CPU、
# 零 IO、无预热依赖——bench 里最稳的行）。
# 收紧侧钳制（评审必改 2026-11-28 第2轮，calibration_factor 单点）：单 CPU
# 标定靶在混合窗（CPU 快/I/O 慢）对读侧行系统性失真——robustness 窗比率
# 0.73 下 7 红行 raw 反算全部 1.58-1.82×（<2×，评审批注实算）、security 窗
# 比率 0.82 下 5 红行 ×0.82 反算 1.66-1.83×（本批按评审批注倍数复算；
# correctness 窗比率未登记不可反算，如实登记）——÷比率收紧使 I/O 行有效
# 红线 ≈1.46× 锚，混合窗噪声常态性越线。快窗（比率<1，clamp 窗内合法）
# 不折算、按名义锚判（快窗是常态不是环境异常——不报 warn）；慢窗补偿
# （比率>1 放宽）保留；折算后仍红照旧回代码修复通道。
# I/O 侧标定靶（评审必改 2026-11-28 第2轮「标定块增 I/O 侧标定靶」落地面；
# 本批复跑把失真在 default 档也钉到实锤——组闸门 bench-guardrail 组两次
# 独立窗 test_cheap_targets_live_within_2x FAILED，traceback：
# config_toml_reparse_per_call 0.103 > 上限 0.099（2.29× 名义）而同窗 CPU
# 标定比率 ~1.0：config.get 单次成本 = 一次 stat + dict 查（bench.py:812-815
# /config.py:97-143 缓存口径），是 stat 延迟不是 CPU——单 CPU 靶对 stat 行
# 系统性零保护，与全量档读侧同根。I/O 靶 = config_toml_reparse_per_call
# （受判集内唯一 stat 延迟主导行；其「不稳」正是要测的信号轴，stat 延迟
# 翻倍时 stat 行上限就应同步放大——钳制沿用同一窗）。双角色自洽：作为
# 标定靶只给 run1→run2 同窗保护（同 damage_reason 的 CPU 靶双角色）。
# 标定靶自身行的盲区（评审必改 2026-11-28 S_eff=78 如实登记）：持续回归
# 同时抬高探针读数与自身行实测——io_ratio 同步放大、ms/比率折回锚值 ≡
# 恒绿，clamp 窗内（≤3×）的持续回归是折算机制结构性盲区（violations 为空
# → confirmable_red_targets 永不触发）；唯一兜底 = 超出 clamp 上限 3× 出窗
# → calibration_factor 报「环境异常」assertIsNone 红、比率回 1.0 后 raw
# 名义 2× 判据随之生效。CPU 靶 damage_reason 同构造同盲区（M8-G1 起既有，
# 探针自证自护——单靶探针分不开「代码变慢」与「机器变慢」）。**2026-12-01
# ④ 起主保护面换防**：独立非受判探针佐证坍缩（corroborated_ratio——无产品
# 代码的固定 stdlib 负载，见 BLINDSPOT_* 段）成为主保护面，clamp 出窗降为
# 兜底。route 见 _apply_calibration（stat 行 I/O 比率、其余 CPU 比率；斜率
# 行豁免不变）。
CALIBRATION_ONLY = "damage_reason_repeated_splitlines"
CALIBRATION_IO_ONLY = "config_toml_reparse_per_call"
RATIO_DEFAULT = 1.0   # 基线无标定块（旧 schema）或缺标定数据 → 不折算

# ── 独立非受判探针（评审必改 2026-12-01 ④——标定盲区替代保护面落地面）──
# 盲区构造（上方「标定靶自身行的盲区」段）：两标定靶都是受判行，标定靶自身
# 代码路径的持续回归把探针读数与自身行实测同步抬高——ms/比率折回锚值 ≡
# clamp 窗（≤3×）内恒绿，最坏慢窗有效上限 6× 锚。替代保护面：佐证探针换成
# **无产品代码**的固定纯 stdlib 工作负载（CPU=固定文本 splitlines×1e4/批、
# I-O=固定临时文件 stat×1e3/批——机制镜像两标定靶的主导成本原语，产品回归
# 在构造上进不了它的读数），锚值登记在基线 calibration 块 blindspot_* 字段
# （2026-12-01 同机归档，授权=评审必改 ④；**新增字段不动既有锚值**——
# 2026-11-24「不得再重归档锚值、走代码修复路径」禁令不破，探针也**不是**
# 基线行/TARGETS 项（非受判面有钉）。折算纪律（corroborated_ratio）：judged
# 比率 >1（慢窗）必须被独立探针佐证（judged ≤ independent×CORROBORATION_
# TOL 视为同窗证据相容）；无佐证 = 抬升来自标定靶自身代码路径（自证自护）
# → 比率坍缩 1.0 原样判——回归行按原始 2× 红进代码修复通道（重归档路线
# 已封闭，破线只走代码修复）。残余界（如实登记）：同倍率放慢纯 stdlib 原
# 语本身的回归（解释器级/全系统钩子级）探针在构造上分不开——该残余由
# clamp 出窗（>3× 环境异常、不折算）兜底，与既有语义合流。
BLINDSPOT_CPU_NAME = "blindspot-cpu-splitlines"
BLINDSPOT_IO_NAME = "blindspot-io-stat"
CORROBORATION_TOL = 1.25   # 佐证容差：judged ≤ independent×tol → 证据相容
BLINDSPOT_CPU_BATCH = 10_000   # 批内循环数（镜像 damage_reason 靶 per_batch）
BLINDSPOT_IO_BATCH = 1_000     # 镜像 config_toml 靶 per_batch
# 固定探针正文（~830 字符，与标定靶的「合法 detail 全文」同量纲；产品无关）。
_BLINDSPOT_TEXT = (
    "- [semantic] id=blindspot-probe\n"
    "  type: semantic\n"
    "  status: active\n"
) + "记忆生态标定独立探针固定正文行——纯 python 计算速度证据，不含产品代码。" * 19
_BLINDSPOT_IO_PATH: Path | None = None


def _blindspot_io_file() -> Path:
    """I/O 探针文件（固定名，stat-only 无删除——并发跑仅重写同字节内容）。

    建文件失败（OSError）**不静默降级、直接裸抛**（评审必改 2026-12-01
    第2轮①：原注释称「stat 落空也能跑（更慢，如实计）」与行为不符——文件
    缺席时 p.stat() 裸抛 FileNotFoundError 穿出探针，本轮实探复现；且降级
    路本身有害：miss-stat 比锚值归档的 hit-stat 偏慢，独立比率读数虚高会把
    慢窗**佐证得更容易**（保护面松向失真）。探针读数不可信时宁停不凑：裸抛
    由 _calibration_ratios 的 fail-loud 判红兜住。）"""
    global _BLINDSPOT_IO_PATH
    if _BLINDSPOT_IO_PATH is None:
        p = Path(tempfile.gettempdir()) / "eco-blindspot-io-probe.toml"
        p.write_text("[gate]\ngate_stale_days = 30\n", encoding="utf-8")
        _BLINDSPOT_IO_PATH = p
    return _BLINDSPOT_IO_PATH


def _blindspot_probe_ms(side: str) -> float:
    """独立探针单测（无产品代码，返回每操作毫秒）：预热 1 批 + 5 批取中位
    （与 bench.median_ms 同形口径）。工作负载固定：CPU=固定文本 splitlines、
    I-O=固定文件 stat——两标定靶（store.damage_reason / config.get stat 面）
    的主导成本原语，产品代码回归推不动读数。"""
    if side == "cpu":
        text = _BLINDSPOT_TEXT

        def batch() -> None:
            for _ in range(BLINDSPOT_CPU_BATCH):
                text.splitlines()
        per = BLINDSPOT_CPU_BATCH
    elif side == "io":
        p = _blindspot_io_file()

        def batch() -> None:
            for _ in range(BLINDSPOT_IO_BATCH):
                p.stat()
        per = BLINDSPOT_IO_BATCH
    else:
        raise AssertionError("unknown blindspot side: %r" % side)
    xs = []
    for i in range(6):
        t0 = time.perf_counter()
        batch()
        if i:   # 首轮预热不计
            xs.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(xs) / per


def blindspot_ratio(measured_ms: float, side: str) -> tuple[float, str | None]:
    """独立探针比率 = 实测 / 归档锚（blindspot_*_ms_at_archive），钳制语义
    与 calibration_factor 同款：ms<0 / 缺锚 / 出 clamp 窗 → (1.0, 异常说明)
    不折算不硬凑；快窗（<1）收紧侧钳制回 1.0 不报异常（常态不是异常）。"""
    cal = _load_calibration()
    key = ("blindspot_io_ms_at_archive" if side == "io"
           else "blindspot_cpu_ms_at_archive")
    if not cal or not cal.get(key):
        return RATIO_DEFAULT, "独立探针（%s）无归档锚（calibration 块缺 %s）" % (side, key)
    if measured_ms < 0:
        return RATIO_DEFAULT, "独立探针（%s）测量失败（ms<0）" % side
    ratio = measured_ms / float(cal[key])
    lo, hi = cal.get("ratio_clamp", (0.5, 3.0))
    if not (lo <= ratio <= hi):
        return RATIO_DEFAULT, ("独立探针（%s）比率 %.2f 超出 clamp 窗 %s（环境异常）"
                               % (side, ratio, cal.get("ratio_clamp")))
    if ratio < RATIO_DEFAULT:
        return RATIO_DEFAULT, None
    return ratio, None


def blindspot_probe_confirmed(side: str, measure=None,
                              rounds: int = PROBE_CONFIRM_ROUNDS,
                              ) -> tuple[float, str | None, str | None]:
    """独立探针红时确认口径（评审必改 2026-12-01 S_eff=60 ⑤，同
    LOAD_SENSITIVE_CONFIRM/median_confirm_rows 先例）：首跑出 clamp 窗
    → 补跑 rounds-1 轮，**全轮（含首跑）取中位**重算比率重判——
    median-vs-median，单窗毛刺不再假红；中位仍出窗照常红（持续环境异常
    不吞）。回执 (ratio, warn, note)：note 非空 = 确认翻转发生，调用面
    打印留账（报告面，不影响判定——翻转本身即重判结果）。缺锚/测量失败
    类结构性 warn 复跑无意义，不进确认面原样红（measure 只调一次——
    结构性错不靠重复采样掩盖）。measure 是测试缝（注入固定读数序列验证
    翻转/持续两面），缺省同窗实测 _blindspot_probe_ms。"""
    if measure is None:
        measure = _blindspot_probe_ms
    first_ms = measure(side)
    ratio, warn = blindspot_ratio(first_ms, side)
    if warn is None or "超出 clamp 窗" not in warn:
        return ratio, warn, None   # 绿或结构性错——确认面不接管
    xs = [first_ms]
    for _ in range(max(1, rounds) - 1):
        xs.append(measure(side))
    med_ms = statistics.median(xs)
    med_ratio, med_warn = blindspot_ratio(med_ms, side)
    if med_warn is not None:
        return med_ratio, med_warn, None
    return med_ratio, None, (
        "独立探针（%s）单窗出 clamp 窗确认翻转：%s → %d 轮（含首跑）中位"
        " %.4fms 回窗比率 %.2f（runs=%s）——确认口径重判，非放行持续异常"
        % (side, warn, len(xs), med_ms, med_ratio, xs))


def blindspot_probe_smoke_confirmed(side: str, sample=None,
                                    extra: int = PROBE_CONFIRM_ROUNDS,
                                    band: float = BLINDSPOT_SMOKE_BAND,
                                    ) -> tuple[float, str | None, str | None]:
    """冒烟离散红时确认口径（评审必改 2026-12-02 S_eff=78 ②，同
    LOAD_SENSITIVE_CONFIRM 先例）：首三窗 max/min 出带 → 补 extra 窗（共
    3+extra），**中位半区比**重判（读数排序后上/下半区各取中位相除——
    median-vs-median 同形，单窗毛刺不再假红）；仍出带照常红（持续离散
    不吞，锚值可比性失守是真红）。回执 (ratio, warn, note)——note 非空 =
    确认翻转，调用面打印留账。sample 是测试缝（注入固定窗读数序列验证
    翻转/持续两面），缺省同窗实测 _blindspot_probe_ms；band 参数只服务
    测试缝（缺省 BLINDSPOT_SMOKE_BAND 冻结带）。"""
    if sample is None:
        sample = _blindspot_probe_ms
    xs = [sample(side) for _ in range(3)]
    hi, lo = max(xs), min(xs)
    if hi / lo < band:
        return hi / lo, None, None
    xs += [sample(side) for _ in range(max(1, extra))]
    s = sorted(xs)
    half = len(s) // 2
    med_lo = statistics.median(s[:half])
    med_hi = statistics.median(s[half:half * 2])
    robust = med_hi / med_lo
    if robust < band:
        return robust, None, (
            "独立探针（%s）冒烟离散单窗毛刺确认翻转：首三窗极差 %.2f → %d 窗"
            "中位半区比 %.2f（带 %.2f）——确认口径重判，非放行持续离散"
            % (side, hi / lo, len(s), robust, band))
    return hi / lo, ("独立探针（%s）冒烟离散确认后仍超带：%d 窗中位半区比"
                     " %.2f（全窗极差 %.2f，带 %.2f）——锚值可比性失守"
                     "（持续离散）" % (side, len(s), robust, hi / lo, band)), None


def corroborated_ratio(judged: float, independent: float,
                       side: str) -> tuple[float, str | None]:
    """佐证坍缩（标定盲区替代保护面的判定原语）：judged ≤1（快窗收紧侧钳
    制后恒 ≤1）无从自证，原样返回；judged >1 且 independent×tol < judged
    （独立探针说机器没这么慢）→ 抬升来自标定靶自身代码路径（自证自护盲
    区）→ 坍缩 1.0 原样判（回归行按原始 2× 红进代码修复通道）；其余原样
    （慢窗被佐证 → 折算语义不变）。"""
    if judged <= RATIO_DEFAULT:
        return judged, None
    if independent * CORROBORATION_TOL < judged:
        return RATIO_DEFAULT, (
            "标定比率（%s 轴）%.2f 未被独立探针佐证（%.2f × tol %.2f）——"
            "判标定靶自身代码路径回归（自证自护盲区），坍缩 1.0 原样判"
            % (side, judged, independent, CORROBORATION_TOL))
    return judged, None


def _load_calibration() -> dict | None:
    return _load_baseline().get("calibration")


def calibration_factor(measured_ms: float | None = None,
                       side: str = "cpu") -> tuple[float, str | None]:
    """评审机标定比率：标定靶实测 / 归档机登记值，钳制在登记窗内。
    side="cpu"|"io" 选标定轴（评审必改 2026-11-28 第2轮两轴扩）：CPU 轴
    （damage_reason，纯 CPU 微基准）与 I/O 轴（config_toml，stat 延迟探针）
    各自归档值在基线 calibration 块（calibration_io_target/io_ms_at_archive，
    与行锚值互钉）——单 CPU 靶对 stat 行系统性零保护（组闸门 default 档
    traceback 实证：config 0.103 红/上限 0.099 而 CPU 比率 ~1.0）。
    返回 (比率, 异常说明或 None)——比率超出 clamp 窗 = 环境异常，如实报且
    比率回 1.0（不折算、不硬凑：异常窗里的任何数字都不可作折算依据）。
    收紧侧钳制（评审必改 2026-11-28 第2轮）：比率 <1（快窗，clamp 窗内
    合法）一律按 1.0 出——两轴同款：快窗（CPU 快或 stat 快）是常态不是
    环境异常（不报 warn——报了会被 assertIsNone 判成门红，与钳制目的正好
    相反）；慢窗补偿（比率>1 放宽）保留——M8-G1 裁决的原始目的。收紧侧
    让掉的额外敏感度 = 评审给定权衡，raw >2× 照红，原始 2× 契约不放松。"""
    cal = _load_calibration()
    if not cal or not cal.get("calibration_ms_at_archive"):
        return RATIO_DEFAULT, None
    if side == "io" and not cal.get("calibration_io_ms_at_archive"):
        return RATIO_DEFAULT, None   # 旧 schema 无 I/O 轴 → 原语义不折算
    if measured_ms is None:
        return RATIO_DEFAULT, None
    if measured_ms < 0:
        return RATIO_DEFAULT, "标定靶（%s）测量失败（ms<0）——不折算" % side
    archive = float(cal["calibration_io_ms_at_archive"] if side == "io"
                    else cal["calibration_ms_at_archive"])
    ratio = measured_ms / archive
    lo, hi = cal.get("ratio_clamp", (0.5, 3.0))
    if not (lo <= ratio <= hi):
        return RATIO_DEFAULT, ("标定比率（%s 靶）%.2f 超出 clamp 窗 %s（环境"
                               "异常）——不折算"
                               % (side, ratio, cal.get("ratio_clamp")))
    if ratio < RATIO_DEFAULT:
        return RATIO_DEFAULT, None   # 收紧侧钳制：快窗按名义锚判（docstring）
    return ratio, None


def _calibrated_limit(name: str, base: float, ratio: float) -> float:
    """折算上限：登记上限×比率，向下取整到 0.001ms 网格（_limit 同款）。"""
    return math.floor((_row_factor(name) * base + _row_slack(name))
                      * ratio * 1000) / 1000


def _calibrated_row(r: dict, ratio: float) -> dict:
    """单行标定折算（default 档/全量档/确认 _rerun 三处调用点经 _apply_
    calibration 共用的行级半边——评审必改 2026-11-30：原「_calibrated_rows
    三处共用」表述失实，该方法零调用已删，调用点各自 inline 比率获取+路由）：
    ms/比率 ≡ 折算上限×比率（_calibrated_limit 的恒等变形——上限
    语义逐字节不变）。斜率行豁免（评审必改 2026-11-28）：scale_curve 行
    ms 列=无量纲 log-log 斜率（形状判据），p50 等比变慢数学上不改 log-log
    斜率——环境时域比率乘在斜率上是语义错位：慢窗（ratio>1，clamp 窗内
    合法）把真实形状回归折成假绿（4× 专口上限实际放大 ratio 倍）、快窗
    反向假红；斜率的判红面由固定判据 <1 与专口倍数（SLOPE_*——形状判据
    与环境时域因子正交）自守，不参与折算。比率回 1.0（异常窗/旧 schema/
    快窗收紧侧钳制——calibration_factor）时全体原样，与既有语义一致。"""
    if ratio == RATIO_DEFAULT or r["target"].startswith(SLOPE_TARGET_PREFIX):
        return r
    return dict(r, ms=round(r["ms"] / ratio, 3))


def _apply_calibration(rows: list[dict], cpu_ratio: float,
                       io_ratio: float) -> list[dict]:
    """行级标定路由（评审必改 2026-11-28 第2轮两轴扩）：stat 延迟行
    （target 以 CALIBRATION_IO_ONLY 为前缀——裸名与 @no_toml 变体同一条
    config.get stat 机制，config.py:97-143/112-119）走 I/O 侧标定比率，
    其余行走 CPU 侧，斜率行豁免在 _calibrated_row 内不变。前缀匹配与
    --only 的 owner 子串口径同形，@变体不漏。"""
    return [_calibrated_row(
        r, io_ratio if r["target"].startswith(CALIBRATION_IO_ONLY)
        else cpu_ratio) for r in rows]


# 行注值槽（裁决 2026-11-15，A 方案「模板归一 + 数值守卫」）：内嵌**每轮必变
# 实测值**的行注吃通配槽位——固定文本段仍逐字节冻结，槽位只验「在且为带符号
# 合法数值形态」（bench 的 %.1f 形，可负——双独立中位在负载下可真实倒置出负
# 开销，数值真实性由行 ms 的 2× 护栏守；非数值文本/缺位不匹配即红）。范围收紧：
# 只有确有实测值内嵌的行注登记槽位——其余行注保持逐字断言，不许把通配当偷懒
# 借口扩大化。数值真实性由行 ms 的 2× 护栏（violations，先于 note 断言跑）与
# 槽位合法性双守。根因（裁决依据）：同机 6 次独立采样裸解释器中位 26.1/26.4/
# 26.6/26.7/26.9/29.4 连续分布、两值（中位+开销）跨次逐字复现概率≈0——
# 「重归档基线行注再重跑」的既定流程结构性不收敛（两轮实跑均红：27.5/5.2→
# 28.4/4.7）。
# 单一事实源（评审必改 S_eff=73）：登记表与归一函数**只活在 tools/variance.py**
# （NOTE_VALUE_SLOTS/normalize_note，含「每跑必变」/「轮内确定仅轮间漂」两档
# 语义）——本文件 spec 直载取用，不再各养一份（merge_rounds 轮间口径与护栏
# 单跑口径分叉即测试红）；registry 两档语义见该模块注。
def _load_variance():
    """加载 tools/variance.py（同 bench._load_variance 口径：tools/ 不进
    sys.path——目录前插会把未来落在 tools/ 的同名模块提到 stdlib/src 之前，
    spec 直载两种形态同解）。"""
    spec = importlib.util.spec_from_file_location(
        "eco_bench_variance", REPO / "tools" / "variance.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_VAR = _load_variance()
NOTE_VALUE_SLOTS = _VAR.NOTE_VALUE_SLOTS
_normalize_note = _VAR.normalize_note


def violations(rows: list[dict], baseline: dict) -> list[str]:
    """对 bench --json 输出行逐条过护栏，返回违规描述列表（空 = 绿）。

    这是护栏的唯一判据实现：T-Guardrail/T-Mutation/T-Live 全部走本函数，
    不存在第二份口径。普通行走 2× 基线；斜率行（SLOPE_TARGET_PREFIX）走专口
    （固定判据 + 专口倍数 + 负值合法性，理由见 SLOPE_* 常量注）。
    """
    base_by = {r["target"]: r["ms"] for r in baseline["rows"]}
    out: list[str] = []
    for r in rows:
        name, ms = r["target"], r["ms"]
        if name not in base_by:
            out.append("%s: 基线无此 target 行（新 target 落地必须同步扩基线）" % name)
        elif name.startswith(SLOPE_TARGET_PREFIX):
            # 斜率行专口（分支前置：负值合法性优先于通用 ms<0 失败分支）。
            # ms 列是无量纲斜率，4 个亚毫秒 p50 全在抖动带内时拟合斜率可合法
            # 为负（本机单跑实测 -0.086，仍满足 <1 亚线性判据）；bench 的失败
            # 标记恰好是 -1.0（main except 全局形状，见 row 调用）——与合法负值
            # 在 -1.0 处相撞，故以 ==-1.0 单独判失败（斜率 -1.000 要求 1M 档
            # p50 比 5k 档快 200×，0.001 舍入网格上物理不可达）。
            if ms == -1.0:
                out.append("%s: ms=-1.0（bench 执行失败也过不了护栏）" % name)
            elif ms >= SLOPE_FIXED_MAX:
                # 固定判据：亚线性判据破即红，不依附倍数上限（双保险——bench
                # 侧 ≥1.0 已先行抛错落失败行，这里拦的是绕过 bench 直构的行）
                out.append("%s: 斜率 %.3f ≥ %s（registry ㉓ 亚线性判据破）"
                           % (name, ms, SLOPE_FIXED_MAX))
            elif ms > _limit(name, base_by[name]):
                out.append("%s: %.3f > %s×基线 %.3f（上限 %.3f）"
                           % (name, ms, SLOPE_FACTOR, base_by[name],
                              _limit(name, base_by[name])))
        elif ms < 0:
            # bench 对执行失败记 -1.0（bench.py main 的 except 分支）——失败即红；
            # ms==0 是合法测量（微基准折算低于 0.001ms 网格，如 parse_ts）
            out.append("%s: ms=%s < 0（bench 执行失败也过不了护栏）" % (name, ms))
        elif ms > _limit(name, base_by[name]):
            out.append("%s: %.3f > %s×基线 %.3f（上限 %.3f）"
                       % (name, ms, _row_factor(name), base_by[name],
                          _limit(name, base_by[name])))
    return out


def load_sensitive_violations(rows: list[dict], baseline: dict) -> list[str]:
    """violations() 里落在负载敏感行（LOAD_SENSITIVE_ROWS）上的子集——
    首跑红面里只该对这些行走确认口径；其余行的红不确认、照常红。"""
    return [v for v in violations(rows, baseline)
            if v.split(":", 1)[0] in LOAD_SENSITIVE_ROWS]


def _is_bench_failure(target: str, ms: float) -> bool:
    """bench 执行失败行判别（violations() 判据的行级前置同口径）：普通行
    ms<0 即失败标记（bench main except 记 -1.0，护栏自订「ms<0 一律红」）；
    斜率行 ms 列=无量纲斜率，合法负值是真实测量照常绿，失败以 ==-1.0 单判
    ——与 violations() 斜率分支、bench._exit_bad 同一份语义，不养第二份。"""
    if target.startswith(SLOPE_TARGET_PREFIX):
        return ms == -1.0
    return ms < 0


def median_confirm_rows(rows: list[dict], red_targets: set[str], rerun,
                        rounds: int = LOAD_SENSITIVE_CONFIRM_ROUNDS
                        ) -> tuple[list[dict], dict]:
    """负载敏感行的红时确认口径（评审必改 2026-11-27 第二轮）：对首跑红的
    名单行补跑 rounds-1 次 rerun()（调用方给 owner 级 --only 实跑），全部
    rounds 轮取**中位**重判——median-vs-median 与 VARIANCE_TARGETS 的
    --variance 5 归档口径同形（单轮毛刺 vs 多轮中位不再不对称对表）。
    返回 (重判后的 rows, 翻转登记 {target: 记录})；中位仍红的行 ms 照实落
    回 judged rows，由 violations() 继续红——确认口径只吃「单轮毛刺」，
    不吞持续超标的真回归。rerun() 的行需与 rows 同口径（调用方负责标定
    折算一致）。
    bench 失败轮不是测量，不得当数值聚合（评审必改 2026-11-28）：ms<0
    （斜率行 ==-1.0，_is_bench_failure）的轮不进中位样本——失败值混进
    samples 可把持续超标翻绿（首跑红 0.246 + 确认轮 -1.0/0.11 → 中位
    0.11 假绿，与护栏「ms<0 一律红」及本函数「不吞真回归」直接矛盾）；
    任一轮失败即把该失败值原样落回 judged rows 由 violations() 判红
    （fail-loud，与 _calibration_ratios 对标定异常 assertIsNone 同款宁停不凑，
    不做「整轮作废重跑」的无界重试），runs 登记如实回显含失败轮。"""
    first = {r["target"]: r["ms"] for r in rows if r["target"] in red_targets}
    runs = {t: [first[t]] for t in red_targets}
    for _ in range(rounds - 1):
        more = rerun()   # 每轮一次（调用方的 --only 覆盖全部红行 owner），红行各自取值
        for t in red_targets:
            runs[t].append(next(r["ms"] for r in more if r["target"] == t))
    judged = [dict(r) for r in rows]
    idx = {r["target"]: i for i, r in enumerate(judged)}
    flips = {}
    for t in sorted(red_targets):
        failed = next((m for m in runs[t] if _is_bench_failure(t, m)), None)
        if failed is not None:
            judged[idx[t]]["ms"] = failed
            flips[t] = {"first_ms": first[t], "median": failed,
                        "runs": runs[t], "failed_round_ms": failed}
            continue
        med = round(statistics.median(runs[t]), 3)
        judged[idx[t]]["ms"] = med
        flips[t] = {"first_ms": first[t], "median": med, "runs": runs[t]}
    return judged, flips


class TestBaseline(unittest.TestCase):
    """T-Baseline 基线归档自洽：schema/元数据/行形状，与测试常量互钉。"""

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def test_schema_and_metadata(self):
        self.assertEqual(self.base["schema"], "eco-bench-baseline/1")
        # 基线必须是实跑归档：日期钉死 2026-11-13（评审必改后用当前代码重归档，
        # 文件名/日期/实测三者一致），命令钉死 bench --json
        self.assertTrue(self.base["measured_at"].startswith("2026-11-13"),
                        self.base["measured_at"])
        self.assertIn("tools/bench.py --json", self.base["command"])
        for key in ("os", "python", "sqlite"):
            self.assertTrue(self.base["environment"].get(key), key)

    def test_bench_module_level_deps_are_tracked(self):
        # 评审必改：bench.py 在模块级 spec 直载同目录 variance.py（bench._load_
        # variance，默认单轮口径也在 import 期执行）——只提交 bench.py 漏掉
        # variance.py，则全新 clone 上 bench.py import 即崩（test_bench_guardrail
        # 经 _load_bench 同样依赖），且测试环境（工作树两文件都在）拦不住这种
        # 漏提交。此处对 git 索引钉入库配对：两文件都必须已 tracked（staged 或
        # 已提交），提交漏一即红。git 不可用的环境（无 .git 的分发包）跳过。
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        for rel in ("tools/bench.py", "tools/variance.py"):
            p = subprocess.run(["git", "ls-files", "--", rel], cwd=str(REPO),
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn(rel, p.stdout.split(),
                          "%s 未入库（staged 或 committed 都算）——bench.py 模块级"
                          "直载同目录 variance.py，两文件必须同一 commit 入库" % rel)

    def test_bench_target_src_deps_are_tracked(self):
        # 评审必改 2026-11-28 入闸完整性（S_eff=78）：TARGETS 的 attachment_
        # ingest@20k / attachment_retention@20k 两行（基线在册）在靶函数内
        # from memory_ecology import attachment——attachment.py 未入库则全新
        # clone 上 bench 这两行 import 即崩（ms=-1 照红），模块级钉（上一测）
        # 拦不住函数级 import。同先例钉入库配对：staged 或 committed 都算，
        # 提交漏一即红。git 不可用的环境（无 .git 的分发包）跳过。
        if shutil.which("git") is None or not (REPO / ".git").exists():
            self.skipTest("git 不可用（非 git 环境）——入库配对改由提交流程自查")
        rel = "src/memory_ecology/attachment.py"
        p = subprocess.run(["git", "ls-files", "--", rel], cwd=str(REPO),
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(rel, p.stdout.split(),
                      "%s 未入库（staged 或 committed 都算）——bench TARGETS 的"
                      " attachment 两行靶函数级 import 依赖它，必须与 bench.py 同"
                      " commit 入库" % rel)

    def test_guardrail_block_pinned_to_constants(self):
        g = self.base["guardrail"]
        self.assertEqual(g["factor"], FACTOR)          # 攀倍数必同步改这里的判据
        self.assertEqual(g["abs_slack_ms"], ABS_SLACK_MS)
        self.assertIn("factor×baseline", g["rule"])   # 规则行与判据实现同源
        # 斜率行专口与基线 JSON 互钉（漂移即红——判据常量不许单方改）
        sr = g["slope_row"]
        self.assertEqual(sr["target_prefix"], SLOPE_TARGET_PREFIX)
        self.assertEqual(sr["factor"], SLOPE_FACTOR)
        self.assertEqual(sr["fixed_max"], SLOPE_FIXED_MAX)
        self.assertEqual(sr["abs_slack_ms"], SLOPE_SLACK_MS)
        self.assertIn("factor×baseline", sr["rule"])

    def test_calibration_block_pinned(self):
        """环境标定块与判据面互钉（M8-G1 终审裁决 (a)，dwfq-8f05f1a3-1 授权）：
        标定靶必须在基线行内且登记值 = 该行锚值（出身证明自洽）；clamp 窗、
        机器标识在场。折算逻辑（calibration_factor）按块内登记值计算——登记
        值漂移即钉红。"""
        cal = self.base.get("calibration")
        self.assertTrue(cal, "基线缺 calibration 块（终审裁决 (a) 的 schema 字段）")
        self.assertEqual(cal["calibration_target"], CALIBRATION_ONLY)
        target = next(r for r in self.base["rows"]
                      if r["target"] == cal["calibration_target"])
        self.assertEqual(cal["calibration_ms_at_archive"], target["ms"])
        lo, hi = cal["ratio_clamp"]
        self.assertEqual((lo, hi), (0.5, 3.0))
        self.assertTrue(cal["machine"]["os"])
        # 折算函数与块互钉：ratio=实测/登记值；出窗回 1.0 并带异常说明
        r, w = calibration_factor(cal["calibration_ms_at_archive"])
        self.assertEqual(r, 1.0, (r, w))
        r, w = calibration_factor(cal["calibration_ms_at_archive"] * 2.0)
        self.assertEqual(r, 2.0)
        self.assertIsNone(w)
        r, w = calibration_factor(cal["calibration_ms_at_archive"] * 5.0)
        self.assertEqual(r, 1.0)      # 出窗不折算、不硬凑
        self.assertIn("环境异常", w)
        r, w = calibration_factor(-1.0)
        self.assertEqual(r, 1.0)
        self.assertIn("失败", w)
        # 收紧侧钳制（评审必改 2026-11-28 第2轮负向钉）：快窗（比率<1，clamp
        # 窗内合法）不折算、不报异常——单 CPU 标定靶对混合窗读侧行系统性失
        # 真（robustness 窗比率 0.73 下 7 红行 raw 1.58-1.82× 全 <2×，÷0.73
        # 收紧是红源），按名义锚判；慢窗补偿（×2.0 → 2.0）保留不动；比率出
        # 窗（×0.45 < 下限 0.5）仍按环境异常如实报——快窗常态与异常窗的界线
        # 钉在这两个负向面上。
        r, w = calibration_factor(cal["calibration_ms_at_archive"] * 0.73)
        self.assertEqual(r, 1.0, (r, w))
        self.assertIsNone(w)
        r, w = calibration_factor(cal["calibration_ms_at_archive"] * 0.45)
        self.assertEqual(r, 1.0)
        self.assertIn("环境异常", w)
        # I/O 侧标定靶（评审必改 2026-11-28 第2轮两轴扩）：登记值 = 该行锚值
        # （出身证明自洽，与 CPU 靶同款互钉）；stat 行单次成本 = 一次 stat +
        # dict 查（bench.py:812-815），组闸门 default 档 traceback 实证 CPU
        # 单靶对其零保护（config 0.103 红/上限 0.099 而 CPU 比率 ~1.0）。
        # io 轴的快窗钳制/异常窗/失败语义与 CPU 轴逐款相同（两轴一份判据）。
        self.assertEqual(cal["calibration_io_target"], CALIBRATION_IO_ONLY)
        io_row = next(r for r in self.base["rows"]
                      if r["target"] == cal["calibration_io_target"])
        self.assertEqual(cal["calibration_io_ms_at_archive"], io_row["ms"])
        r, w = calibration_factor(io_row["ms"], side="io")
        self.assertEqual(r, 1.0, (r, w))
        self.assertIsNone(w)
        r, w = calibration_factor(io_row["ms"] * 0.73, side="io")
        self.assertEqual(r, 1.0, (r, w))
        self.assertIsNone(w)               # 快窗钳制两轴同款（不报异常）
        r, w = calibration_factor(io_row["ms"] * 0.45, side="io")
        self.assertEqual(r, 1.0)
        self.assertIn("环境异常", w)
        r, w = calibration_factor(-1.0, side="io")
        self.assertEqual(r, 1.0)
        self.assertIn("失败", w)
        # 行级路由钉（_apply_calibration）：stat 行（裸名与 @no_toml 变体，
        # 同一条 config.get stat 机制）走 I/O 比率，CPU 行走 CPU 比率。
        self.assertEqual(_apply_calibration([dict(io_row, ms=0.2)],
                                            1.0, 2.5)[0]["ms"], 0.08)
        self.assertEqual(_apply_calibration(
            [dict(io_row, target="config_toml_reparse_per_call@no_toml",
                  ms=0.2)], 1.0, 2.5)[0]["ms"], 0.08)
        dmg = next(r for r in self.base["rows"]
                   if r["target"] == cal["calibration_target"])
        self.assertEqual(_apply_calibration([dict(dmg, ms=0.2)],
                                            1.0, 2.5)[0]["ms"], 0.2)
        self.assertEqual(_calibrated_limit("damage_reason_repeated_splitlines",
                                           target["ms"], 2.0),
                         math.floor((FACTOR * target["ms"] + ABS_SLACK_MS)
                                    * 2.0 * 1000) / 1000)
        # 斜率行豁免折算（评审必改 2026-11-28 负向钉）：ms 列=无量纲 log-log
        # 斜率，折算对斜率行原样返回——慢窗 ratio（clamp 窗内合法）不得把
        # 真实形状回归折绿（修前 0.200/1.6=0.125 < 上限 0.134 假绿），快窗
        # 不得反向假红；普通行照常折算（豁免不扩大化）。
        slope = next(r for r in self.base["rows"]
                     if r["target"].startswith(SLOPE_TARGET_PREFIX))
        for ratio in (0.5, 1.6, 3.0):
            self.assertEqual(_calibrated_row(slope, ratio), slope,
                             "斜率行被标定折算（形状判据与环境时域因子错位）"
                             "：%s ratio=%s" % (slope["target"], ratio))
        self.assertEqual(_calibrated_row(dict(target, ms=0.2), 1.6)["ms"],
                         round(0.2 / 1.6, 3))

    def test_blindspot_probe_pinned(self):
        """独立非受判探针钉子（评审必改 2026-12-01 ④）：①锚值三面在位
        （基线 calibration 块 blindspot_* 字段 >0，_load_calibration 单源）；
        ②**非受判面**——探针名既不是基线行也不是 TARGETS 项（探针进受判集
        即重新自证自护，保护面失效，此处必红）；③比率语义与 calibration_
        factor 同款（1.0 基准/快窗钳制/出窗环境异常/失败不折算）；④佐证
        坍缩语义（corroborated_ratio）：judged≤1 原样、judged>1 须独立探针
        佐证（judged ≤ independent×tol 相容；无佐证坍缩 1.0 原样判——回归
        行按原始 2× 红进代码修复通道，重归档路线已封闭）。"""
        cal = self.base.get("calibration")
        self.assertTrue(cal, "基线缺 calibration 块")
        self.assertGreater(cal.get("blindspot_cpu_ms_at_archive") or 0, 0)
        self.assertGreater(cal.get("blindspot_io_ms_at_archive") or 0, 0)
        self.assertTrue(cal.get("blindspot_archived_at"))
        # ②非受判面：探针名不在基线行集，也不在 bench TARGETS（双面都查）。
        row_names = {r["target"] for r in self.base["rows"]}
        target_names = {name for name, _fn in _load_bench().TARGETS}
        for probe in (BLINDSPOT_CPU_NAME, BLINDSPOT_IO_NAME):
            self.assertNotIn(probe, row_names,
                             "独立探针 %s 混进基线行（非受判面破防）" % probe)
            self.assertNotIn(probe, target_names,
                             "独立探针 %s 混进 TARGETS（非受判面破防）" % probe)
        # ③比率语义（与 calibration_factor 同款四向）：锚值 → 1.0；快窗钳制
        # 不报异常；出窗报环境异常；ms<0 报测量失败。
        r, w = blindspot_ratio(cal["blindspot_cpu_ms_at_archive"], "cpu")
        self.assertEqual((r, w), (1.0, None))
        r, w = blindspot_ratio(cal["blindspot_cpu_ms_at_archive"] * 0.73, "cpu")
        self.assertEqual((r, w), (1.0, None), (r, w))
        r, w = blindspot_ratio(cal["blindspot_cpu_ms_at_archive"] * 5.0, "cpu")
        self.assertEqual(r, 1.0)
        self.assertIn("环境异常", w)
        r, w = blindspot_ratio(-1.0, "cpu")
        self.assertEqual(r, 1.0)
        self.assertIn("失败", w)
        r, w = blindspot_ratio(cal["blindspot_io_ms_at_archive"], "io")
        self.assertEqual((r, w), (1.0, None))
        r, w = blindspot_ratio(0.0, "io")   # 0 读数 < clamp 下限 → 环境异常面
        self.assertEqual(r, 1.0)
        self.assertIn("环境异常", w)
        # ④佐证坍缩（含边界）：快窗原样；慢窗被佐证保留；未佐证坍缩并带因；
        # 边界 judged == independent×tol 相容不坍缩（严格小于才坍缩）。
        r, w = corroborated_ratio(1.0, 1.0, "cpu")
        self.assertEqual((r, w), (1.0, None))
        r, w = corroborated_ratio(2.0, 2.0, "cpu")
        self.assertEqual((r, w), (2.0, None), "被佐证的慢窗不得坍缩（补偿语义保留）")
        r, w = corroborated_ratio(2.0, 1.0, "cpu")
        self.assertEqual(r, 1.0)
        self.assertIn("自证自护", w)
        r, w = corroborated_ratio(2.0, 1.6, "io")
        self.assertEqual((r, w), (2.0, None), (r, w))   # 1.6×1.25=2.0，边界相容
        r, w = corroborated_ratio(2.1, 1.6, "io")
        self.assertEqual(r, 1.0)
        self.assertIn("坍缩", w)
        r, w = corroborated_ratio(0.73, 1.0, "cpu")
        self.assertEqual((r, w), (0.73, None), (r, w))  # ≤1 原样（快窗上游已钳）

    def test_probe_confirm_median_flip_and_sustained_red(self):
        """探针出窗红时确认口径（评审必改 2026-12-01 S_eff=60 ⑤，同
        LOAD_SENSITIVE_CONFIRM 先例）三面钉：①单窗毛刺——首跑出窗、确认
        轮回窗 → 全轮中位重判翻绿 + note 留账（runs 含首跑）；②持续出窗
        ——中位仍出窗照常红不吞（确认口径不放行持续环境异常）；③结构性
        warn（测量失败）不进确认面——measure 只调一次，复跑无意义。measure
        测试缝注入固定读数，锚值取基线 calibration 块（同
        test_blindspot_probe_pinned 口径；首跑 3.73× = 2026-12-01 21:19
        实弹红同量级）。"""
        anchor = self.base["calibration"]["blindspot_io_ms_at_archive"]
        seq = [anchor * 3.73, anchor * 0.9, anchor * 1.1]
        calls: list[str] = []

        def seq_measure(side):
            calls.append(side)
            return seq[len(calls) - 1]

        ratio, warn, note = blindspot_probe_confirmed("io",
                                                      measure=seq_measure)
        self.assertIsNone(warn, warn)
        self.assertTrue(note and "确认翻转" in note, note)
        self.assertEqual(len(calls), PROBE_CONFIRM_ROUNDS, calls)

        def slow_measure(side):
            calls.append(side)
            return anchor * 3.73

        calls.clear()
        ratio2, warn2, note2 = blindspot_probe_confirmed("io",
                                                         measure=slow_measure)
        self.assertIsNone(note2)
        self.assertIsNotNone(warn2)
        self.assertIn("超出 clamp 窗", warn2)
        self.assertEqual(len(calls), PROBE_CONFIRM_ROUNDS, calls)

        def broken_measure(side):
            calls.append(side)
            return -1.0

        calls.clear()
        ratio3, warn3, note3 = blindspot_probe_confirmed(
            "io", measure=broken_measure)
        self.assertIsNone(note3)
        self.assertIsNotNone(warn3)
        self.assertIn("失败", warn3)
        self.assertEqual(len(calls), 1, calls)

    def test_blindspot_probe_smoke(self):
        """独立探针活体冒烟（同窗三测）：三窗读数互相在 ±20% 内（探针自身
        稳定性——锚值漂移判据的第一道哨）；不与归档锚判红绿（那是佐证坍缩
        的运行时职责，不在单测里翻倍计时）。离散红时确认口径（评审必改
        2026-12-02 S_eff=78 ②）：首三窗出带补跑取中位半区比重判（单窗毛刺
        不再当场假红，持续离散仍红——本窗实证 1.75/评审窗两见 1.24 均为
        窗口负载离散签名，见 blindspot_probe_smoke_confirmed）。"""
        for name in ("cpu", "io"):
            ratio, warn, note = blindspot_probe_smoke_confirmed(name)
            if note:
                print("ⓘ " + note)
            self.assertIsNone(warn, warn)

    def test_blindspot_probe_smoke_confirm_protocol(self):
        """冒烟离散确认口径三面钉（评审必改 2026-12-02 S_eff=78 ②，同
        LOAD_SENSITIVE_CONFIRM 先例）：①单窗毛刺——首三窗出带、确认窗
        回带 → 中位半区比重判翻绿 + note 留账；②持续离散——确认后仍出带
        照常红不吞；③带内首三窗零确认跑（sample 调 3 次即返）。sample
        测试缝注入固定窗读数，band 缺省冻结带。"""
        seq = [1.0, 1.5, 1.0, 1.0, 1.05, 1.1]   # 首三窗极差 1.5>带；确认窗回带
        calls: list[str] = []

        def seq_sample(side):
            calls.append(side)
            return seq[len(calls) - 1]

        ratio, warn, note = blindspot_probe_smoke_confirmed(
            "cpu", sample=seq_sample)
        self.assertIsNone(warn, warn)
        self.assertTrue(note and "确认翻转" in note, note)
        self.assertAlmostEqual(ratio, 1.1 / 1.0, places=6)   # 中位半区比
        self.assertEqual(len(calls), 6, calls)

        def wide_sample(side):
            calls.append(side)
            return [1.0, 1.5, 1.0, 1.4, 1.5, 1.3][min(len(calls) - 1, 5)]

        calls.clear()
        ratio2, warn2, note2 = blindspot_probe_smoke_confirmed(
            "cpu", sample=wide_sample)
        self.assertIsNone(note2)
        self.assertIsNotNone(warn2)
        self.assertIn("仍超带", warn2)
        self.assertEqual(len(calls), 6, calls)

        def quiet_sample(side):
            calls.append(side)
            return 1.0

        calls.clear()
        ratio3, warn3, note3 = blindspot_probe_smoke_confirmed(
            "cpu", sample=quiet_sample)
        self.assertIsNone(warn3)
        self.assertIsNone(note3)
        self.assertEqual(len(calls), 3, calls)

    def test_blindspot_io_file_fail_loud(self):
        """探针文件建不成 → 裸抛不静默降级（评审必改 2026-12-01 第2轮①：
        原实现 OSError→pass 后 stat 裸抛 FileNotFoundError 穿出探针，注释却
        称「stat 落空也能跑（更慢，如实计）」——声明与行为不符；失败方向钉
        死在 fail-loud：读数不可信宁停不凑，且降级路的 miss-stat 比锚值归档
        的 hit-stat 偏慢，独立比率虚高会把慢窗佐证松向失真）。"""
        global _BLINDSPOT_IO_PATH
        saved, _BLINDSPOT_IO_PATH = _BLINDSPOT_IO_PATH, None
        real_gettempdir = tempfile.gettempdir
        d = Path(tempfile.mkdtemp(prefix="eco-blindspot-pin-"))
        tempfile.gettempdir = lambda: str(d / "no-such-dir")
        try:
            with self.assertRaises(OSError):
                _blindspot_io_file()
        finally:
            tempfile.gettempdir = real_gettempdir
            globals()["_BLINDSPOT_IO_PATH"] = saved
            shutil.rmtree(d, ignore_errors=True)

    def test_row_shapes(self):
        self.assertTrue(self.base["rows"])
        for r in self.base["rows"]:
            self.assertEqual(set(r), {"target", "ms", "note"}, r["target"])
            self.assertTrue(r["target"], r)
            self.assertIsInstance(r["ms"], (int, float))
            self.assertGreaterEqual(r["ms"], 0, r["target"])   # 基线里不许有失败行
            self.assertTrue(r["note"], r["target"])
        # 同 target 两行异值会静默取末值、护栏上限取错行且无测试能拦。基线行
        # target 名唯一在此钉死，重复名进不了护栏判据。
        names = [r["target"] for r in self.base["rows"]]
        dups = sorted({n for n in names if names.count(n) > 1})
        self.assertEqual(dups, [], "基线行 target 名不唯一（violations 的 dict 收敛"
                                   "会静默取末值）：%s" % dups)

    def test_note_value_slots_cover_baseline(self):
        # 值槽规格与基线行注互钉（裁决 A 方案）：正则不命中基线固定文本即红
        # ——规格不许静默腐化成「永不命中、退化为逐字比对」或「错锚到别的
        # 数字段」的摆设；基线行注改口径文本必须同步改规格（两头一起红拦）。
        for target, (pat, _tmpl, _every_run) in NOTE_VALUE_SLOTS.items():
            note = next(r["note"] for r in self.base["rows"]
                        if r["target"] == target)
            self.assertTrue(re.search(pat, note),
                            "值槽正则不命中基线行注（规格腐化）：%s" % target)


class TestCoverage(unittest.TestCase):
    """T-Coverage 基线覆盖：TARGETS 每项至少 1 行；基线无幽灵行。

    新 target 落地（M1-G4-3/M7-G3-1 追加）：TARGETS 扩名后本组即红，
    补基线行是唯一解红路径——「同步补基线行」由此钉死。
    """

    @classmethod
    def setUpClass(cls):
        cls.bench = _load_bench()
        cls.base = _load_baseline()

    def _owner(self, target: str) -> str | None:
        """基线行 → 所属 TARGETS 名（@变体归主名）。"""
        for name, _fn in self.bench.TARGETS:
            if target == name or target.startswith(name + "@"):
                return name
        return None

    def test_every_target_has_baseline_row(self):
        rows = [r["target"] for r in self.base["rows"]]
        for name, _fn in self.bench.TARGETS:
            hit = [t for t in rows if t == name or t.startswith(name + "@")]
            self.assertTrue(hit, "TARGETS %r 无基线行——新 target 落地必须同步扩 "
                                 "evals/baseline_20261113.json" % name)

    def test_no_ghost_baseline_rows(self):
        for r in self.base["rows"]:
            self.assertIsNotNone(self._owner(r["target"]),
                                 "基线行 %r 不对应任何 TARGETS 项（口径已改名/删除？"
                                 "基线须随 bench.py 同步重归档）" % r["target"])


class TestGuardrail(unittest.TestCase):
    """T-Guardrail 2× 语义：边界（恰在上限=绿、超一个 tick=红）+ 失败行=红。"""

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def test_exact_baseline_passes(self):
        # 基线值原样回放（同机复跑的常态波动远小于 2×）必须全绿
        self.assertEqual(violations(self.base["rows"], self.base), [])

    def test_boundary_exact_limit_passes_tick_over_fails(self):
        # 边界钉死：ms == 行倍数×基线+行余量 恰好绿（「超上限」取严格大于），
        # 再高一个 bench 舍入 tick（0.001ms）必红——对每行基线逐行验证
        # （斜率行走专口倍数，_limit 按 target 名分流）
        for r in self.base["rows"]:
            base = r["ms"]
            at_limit = dict(r, ms=round(_limit(r["target"], base), 3))
            self.assertEqual(violations([at_limit], self.base), [],
                             "恰在上限不应红：%s" % r["target"])
            over = dict(r, ms=round(_limit(r["target"], base) + 0.001, 3))
            self.assertEqual(len(violations([over], self.base)), 1,
                             "超上限一个 tick 必红：%s" % r["target"])

    def test_bench_failure_row_is_red(self):
        # bench 对执行失败记 ms=-1.0（bench.py main 的 except 分支）——必须红
        for r in self.base["rows"]:
            failed = dict(r, ms=-1.0)
            self.assertEqual(len(violations([failed], self.base)), 1, r["target"])

    def test_unknown_target_is_red(self):
        ghost = {"target": "not_in_baseline", "ms": 1.0, "note": "幽灵行"}
        self.assertEqual(len(violations([ghost], self.base)), 1)


class TestLoadSensitiveConfirm(unittest.TestCase):
    """负载敏感行确认口径的纯逻辑钉（评审必改 2026-11-27 第二轮，零子进程）：
       确认=补跑取中位重判、单轮毛刺翻转不再假红；中位仍红照常红（确认
       口径不吞真回归）；非名单行的红不进确认面。"""

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()
        cls.row = next(r for r in cls.base["rows"]
                       if r["target"] == "fts_query@5k_warm")   # 基线 0.113
        cls.limit = _limit(cls.row["target"], cls.row["ms"])     # 0.236
        cls.slope_row = next(r for r in cls.base["rows"]
                             if r["target"] == "scale_curve@1M")  # 基线 0.031

    def _rows(self, ms: float) -> list[dict]:
        return [dict(self.row, ms=round(ms, 3))]

    def test_single_run_flip_green_after_median(self):
        # 单轮毛刺（首跑红）→ 2 次确认跑回基线 → 3 跑中位回绿 + 翻转登记在案
        judged, flips = median_confirm_rows(
            self._rows(self.limit + 0.01), {"fts_query@5k_warm"},
            rerun=lambda: self._rows(0.11))
        self.assertEqual(violations(judged, self.base), [])
        rec = flips["fts_query@5k_warm"]
        self.assertEqual(rec["first_ms"], round(self.limit + 0.01, 3))
        self.assertEqual(rec["median"], 0.11)
        self.assertEqual(rec["runs"], [rec["first_ms"], 0.11, 0.11])

    def test_sustained_median_red_stays_red(self):
        # 中位仍超上限 = 持续超标 → 照常红（确认口径不吞真回归）
        judged, _ = median_confirm_rows(
            self._rows(self.limit + 0.01), {"fts_query@5k_warm"},
            rerun=lambda: self._rows(self.limit + 0.01))
        red = violations(judged, self.base)
        self.assertEqual(len(red), 1)
        # 中位本身入判（重判后的 ms 就是中位，报因带中位值）
        self.assertIn("%.3f" % judged[0]["ms"], red[0])

    def test_failed_confirm_round_not_median_aggregated(self):
        # 评审必改 2026-11-28（fail-open 堵死）：确认轮的 bench 失败行
        # （ms=-1.0）不得当数值聚合——首跑红 0.246（上限 0.236）+ 确认轮
        # -1.0 / 0.11 修前中位=0.11 翻绿，与护栏「ms<0 一律红」及「不吞
        # 持续超标的真回归」直接矛盾。修后：失败轮不进样本，失败值原样
        # 落回 judged rows 判红（fail-loud，对照面 = _calibration_ratios 对
        # 标定异常 assertIsNone 同款）；runs 登记如实回显含失败轮。
        seq = iter([[dict(self.row, ms=-1.0)], [dict(self.row, ms=0.11)]])
        judged, flips = median_confirm_rows(
            self._rows(self.limit + 0.01), {"fts_query@5k_warm"},
            rerun=lambda: next(seq))
        red = violations(judged, self.base)
        self.assertEqual(len(red), 1)
        self.assertIn("ms=-1.0", red[0])
        rec = flips["fts_query@5k_warm"]
        self.assertEqual(rec["first_ms"], round(self.limit + 0.01, 3))
        self.assertEqual(rec["failed_round_ms"], -1.0)
        self.assertEqual(rec["runs"], [rec["first_ms"], -1.0, 0.11])

    def test_failed_first_run_not_rescued_by_green_confirms(self):
        # 同根对称面：首跑就是失败行（ms=-1.0，violations() 已红、名单行
        # 仍会进确认面）——两轮绿确认不许把它洗成中位绿；失败照失败判红。
        judged, flips = median_confirm_rows(
            [dict(self.row, ms=-1.0)], {"fts_query@5k_warm"},
            rerun=lambda: self._rows(0.11))
        self.assertEqual(len(violations(judged, self.base)), 1)
        self.assertEqual(flips["fts_query@5k_warm"]["failed_round_ms"], -1.0)

    def test_slope_row_legal_negative_confirm_sample_not_failure(self):
        # 斜率行失败判别收窄到 ==-1.0：合法负斜率（p50 全在抖动带内，实测
        # -0.086）在确认轮里是真实测量，必须照常进中位聚合——按普通行 ms<0
        # 判失败会把它剔出样本（中位 0.06 → 误剔后 0.107，两形都绿，钉的
        # 是聚合语义不走样）；failed_round_ms 缺席 = 无轮被误判成失败。
        seq = iter([[dict(self.slope_row, ms=-0.086)],
                    [dict(self.slope_row, ms=0.06)]])
        judged, flips = median_confirm_rows(
            [dict(self.slope_row, ms=0.154)], {"scale_curve@1M"},
            rerun=lambda: next(seq))
        self.assertEqual(violations(judged, self.base), [])
        rec = flips["scale_curve@1M"]
        self.assertNotIn("failed_round_ms", rec)
        self.assertEqual(rec["median"], 0.06)

    def test_slope_row_failed_confirm_round_stays_red(self):
        # 斜率行的失败标记（==-1.0，与合法负值相撞处以标记值单判）在确认
        # 轮里同样不作数值聚合——修前 median([0.154, -1.0, 0.06]) = 0.06 会
        # 把 bench 失败洗成中位绿。
        seq = iter([[dict(self.slope_row, ms=-1.0)],
                    [dict(self.slope_row, ms=0.06)]])
        judged, flips = median_confirm_rows(
            [dict(self.slope_row, ms=0.154)], {"scale_curve@1M"},
            rerun=lambda: next(seq))
        red = violations(judged, self.base)
        self.assertEqual(len(red), 1)
        self.assertIn("ms=-1.0", red[0])
        self.assertEqual(flips["scale_curve@1M"]["failed_round_ms"], -1.0)

    def test_non_sensitive_row_not_confirmed(self):
        # 非名单行的红不进确认面（load_sensitive_violations 过滤单侧）：
        # 同样的超标值落在 cold 行（基线 0.77）——不在 LOAD_SENSITIVE_ROWS，
        # 确认面为空、violations() 照红。
        cold_red = dict(next(r for r in self.base["rows"]
                             if r["target"] == "fts_query@5k_cold"),
                        ms=5.0)   # cold 行 2× 上限 1.55，5.0 明显超
        self.assertEqual(load_sensitive_violations([cold_red], self.base), [])
        self.assertEqual(len(violations([cold_red], self.base)), 1)

    def test_sensitive_rows_pinned_to_baseline(self):
        # 名单 ↔ 基线互钉防漂移：名单行都必须是基线在案的行名；首轮四行
        # fts warm 行与 2026-11-28 第2轮三行保持入列（扩容不撤哨）。
        rows = {r["target"] for r in self.base["rows"]}
        self.assertTrue(set(LOAD_SENSITIVE_ROWS) <= rows,
                        "LOAD_SENSITIVE_ROWS 出现基线外的行名——名单与基线漂移")
        for t in ("fts_query@5k_warm", "fts_query@50k_warm",
                  "fts_query@500k_warm", "fts_query@1M_warm",
                  "write_pipeline_endtoend_buffered@5k",
                  "cmd_materialize_perscope_rebuild",
                  "inject_universe_catalog_sort",
                  "config_toml_reparse_per_call"):
            self.assertIn(t, LOAD_SENSITIVE_ROWS)

    def test_derived_slope_row_confirmed_with_registered_inputs(self):
        # 衍生行确认面（评审必改 S_eff=88 第五轮）：scale_curve@1M 是
        # fts_query@*_warm 四行 p50 的 log-log 派生——同窗态先推高输入再传导
        # 爆斜率行（本窗反例：唯一红行 0.154 > 上限 0.134，输入行中位确认
        # 却翻绿）；输入行全在册时衍生行随同中位确认，单窗传导红不再假红；
        # 中位仍红照常红（确认口径不吞真回归，与普通敏感行同款）。
        slope = next(r for r in self.base["rows"]
                     if r["target"] == "scale_curve@1M")
        slope_limit = _limit("scale_curve@1M", slope["ms"])
        self.assertEqual(slope_limit, 0.134)   # 4×0.031+0.01 网格上限（本窗红行口径）
        first = round(slope_limit + 0.02, 3)   # 本窗反例带内（0.154）
        judged, flips = median_confirm_rows(
            [dict(slope, ms=first)], {"scale_curve@1M"},
            rerun=lambda: [dict(slope, ms=0.06)])
        self.assertEqual(violations(judged, self.base), [])
        self.assertEqual(flips["scale_curve@1M"]["median"], 0.06)
        # 中位仍超 = 传导窗持续 → 照常红（不吞）
        judged, _ = median_confirm_rows(
            [dict(slope, ms=first)], {"scale_curve@1M"},
            rerun=lambda: [dict(slope, ms=first)])
        self.assertEqual(len(violations(judged, self.base)), 1)

    def test_derived_row_needs_all_inputs_registered(self):
        # 负向面：输入行任一被摘出在册名单 → 衍生行不进确认面（确认面不借
        # 名单扩权——它的红可能是真实形状回归）；在册输入 + 衍生行红 →
        # 衍生行在确认面。
        red = {"scale_curve@1M", "fts_query@5k_warm", "fts_query@50k_warm"}
        self.assertIn("scale_curve@1M", confirmable_red_targets(red))
        shrunk = LOAD_SENSITIVE_ROWS[1:]   # 摘头行 fts_query@5k_warm
        self.assertNotIn("scale_curve@1M",
                         confirmable_red_targets(red, sensitive=shrunk))
        self.assertIn("fts_query@50k_warm",
                      confirmable_red_targets(red, sensitive=shrunk))

    def test_window_diagnostic_reports_divergence(self):
        # 窗口诊断纯逻辑：非等比（读侧 2×+ vs CPU 比率 ~1）带签名标注，
        # 等比（CPU 行自身 2.2× vs 比率 2.2）不带——报告面不改判红绿。
        base = self.base
        warm = next(r for r in base["rows"] if r["target"] == "fts_query@5k_warm")
        lines = window_diagnostic_lines([dict(warm, ms=0.26)], base, 1.1)
        self.assertEqual(len(lines), 1)
        self.assertIn("非等比", lines[0])
        self.assertIn("vs CPU 标定比率 1.10", lines[0])
        # 等比形态：比率与行同步膨胀（2.2× vs 2.2）→ 无签名标注
        lines = window_diagnostic_lines([dict(warm, ms=0.25)], base, 2.2)
        self.assertEqual(len(lines), 1)
        self.assertNotIn("非等比", lines[0])
        # 绿行不进诊断
        self.assertEqual(window_diagnostic_lines([warm], base, 1.0), [])

    def test_variance_targets_excluded_from_confirm_face(self):
        # 负向钉（评审必改 2026-11-30 S_eff=85）：VARIANCE_TARGETS 三行不得
        # 进 LOAD_SENSITIVE_ROWS/确认面——variance-5 中位已是同形判（红即
        # 持续），确认面的 2 次单轮会把 5 轮中位稀释成 3 值中位=裁决稀释
        # （2026-11-24 封闭裁决：再次破线走代码修复路径，不借确认面放宽）；
        # 且确认跑复用首跑同一对比率，对「探针比率先于窗态翻转」类红签名
        # 无矫正力。修前 cmd_circles_perscope_full_reread 曾误入一日（2026-
        # 11-29 组修批）——本钉拦注释腐化与误入再犯。
        overlap = set(VARIANCE_TARGETS) & set(LOAD_SENSITIVE_ROWS)
        self.assertEqual(overlap, set(),
                         "VARIANCE_TARGETS 行混入确认名单（5 轮中位被 3 值"
                         "中位稀释=封闭裁决反向）：%s" % sorted(overlap))


class TestMutation(unittest.TestCase):
    """T-Mutation 变异验证（验收口径）：注入超上限值，护栏逐行必红。

    注入量 = max((行倍数+1)×基线, 3×slack) + slack——对任何基线值都严格越过
    该行的上限（含 0.0 基线与微基准；斜率行走 SLOPE_FACTOR+1=5×），保证变异
    不是空转。
    """

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def test_injected_2x_value_always_red(self):
        for r in self.base["rows"]:
            base = r["ms"]
            injected = max((_row_factor(r["target"]) + 1.0) * base,
                           3.0 * ABS_SLACK_MS) + ABS_SLACK_MS
            mutant = dict(r, ms=round(injected, 3))
            hits = violations([mutant], self.base)
            self.assertEqual(len(hits), 1, "注入 %.3f 未触发护栏：%s"
                             % (injected, r["target"]))
            self.assertIn(r["target"], hits[0])

    def test_slope_row_fixed_criterion_red(self):
        # 斜率行固定判据独立成红：ms ≥ 1.0（亚线性判据破）即使逐轮抖动
        # 「侥幸」落在专口倍数上限之下也必红——判据不依附倍数（双保险，
        # 拦绕过 bench 直构的行；bench 侧 ≥1.0 已先抛错落失败行）
        slope = next(r for r in self.base["rows"]
                     if r["target"].startswith(SLOPE_TARGET_PREFIX))
        self.assertLess(_limit(slope["target"], slope["ms"]), SLOPE_FIXED_MAX)
        self.assertEqual(len(violations([dict(slope, ms=SLOPE_FIXED_MAX)],
                                        self.base)), 1)

    def test_slope_row_negative_measurement_is_green(self):
        # 斜率行负值合法（评审必改收口时的本机实跑：单轮斜率 -0.086——4 个
        # 亚毫秒 p50 全在抖动带内，拟合斜率可过 0；平/降仍满足 <1 亚线性判据，
        # p50 原值由 fts_query@*_warm 行覆盖）：≠ 失败标记 -1.0 的负值照常绿，
        # 通用 ms<0 失败分支不适用于本行。
        slope = next(r for r in self.base["rows"]
                     if r["target"].startswith(SLOPE_TARGET_PREFIX))
        self.assertEqual(violations([dict(slope, ms=-0.086)], self.base), [])


class TestLive(unittest.TestCase):
    """T-Live 实跑对表：子进程真跑 bench，输出行过同一护栏。

    默认跑 DEFAULT_ONLY 档（名单构成单源见该常量注）；全量档（基线行全集，
    行数/耗时不钉数——随扩行批与窗口负载浮动）由 ECO_BENCH_GUARDRAIL_LIVE=1
    显式开启，并额外断言实跑 target 集与基线行集一致（防 bench 侧改名/增删静默漂移）。
    两档都另断言 note 对表（评审必改：旧全量档只比 target 名集合，基线
    note 与 bench 口径文本漂移无测试拦截）。行注受蓝图全局硬约束逐字冻结
    （「既有 12 项 TARGETS 名单与 note 逐字不变」，docs/超越SOTA蓝图-v3.5.0-
    设计.md §5.1）——口径文本漂移即红；内嵌每轮实测值的行注（cli_startup）
    按 NOTE_VALUE_SLOTS 值槽模板归一：槽位须命中合法数值、其余文本逐字，
    跨次实测漂移不红（2026-11-15 裁决 A 方案——重归档-重跑流程经实证结构
    性不收敛；数值真实性由行 ms 的 2× 护栏与槽位合法性双守）。

    负载敏感行（VARIANCE_TARGETS，M8-G1 第2轮评审必改⑥）走 --variance 5：
    单轮中位受窗口负载支配、2× 硬护栏对该三行结构性不稳（评审窗全量门
    三连红 ×3 批，stash 对照/隔离复跑均证明红非本批回归）；variance-5
    merged 行 ms=中位，与锚的归档口径同形（median-vs-median）。两档实跑
    由此拆两路：hot 名单 --variance 5、其余单轮——两组行合并后过同一
    violations() 与 note 对表（merged 行的 note 取第 1 轮口径，_assert_
    notes_synced 的归一对表不变）。再次破线 = 走代码修复路径（裁决见
    VARIANCE_TARGETS 注，重归档路线已关闭）。fts_query@*_warm 四行为第二批
    负载敏感行（LOAD_SENSITIVE_ROWS，评审必改 2026-11-27 第二轮）——单轮红
    走多跑中位确认（median_confirm_rows，确认跑同窗同标定比率），不进
    hot/cold --variance 拆路（该拆路语义不变）。default 档
    （test_cheap_targets_live_within_2x）同享两轴标定与红时确认口径
    （2026-11-28 第2轮：标定靶一次同跑 CPU/I-O 两靶按资源轴路由折算——
    stat 行单 CPU 靶零保护已由组闸门 default 档 traceback 实锤；default
    档红行落 LOAD_SENSITIVE_ROWS 时补跑中位重判，confirmable_red_targets
    单源同名单，VARIANCE_TARGETS 三行 variance-5 中位已同形判不入确认面）。
    """

    @classmethod
    def setUpClass(cls):
        cls.base = _load_baseline()

    def _run_bench(self, only: str, variance: int = 1) -> list[dict]:
        cmd = [sys.executable, str(BENCH_PATH), "--json"]
        if only:
            cmd += ["--only", only]
        if variance > 1:
            cmd += ["--variance", str(variance)]
        # encoding 显式 UTF-8（同 run_tests.py 起子进程的做法）：子进程 bench.py
        # 无条件 reconfigure 成 UTF-8 输出中文，父侧按 locale（本机 cp936）解码
        # 会 UnicodeDecodeError → stdout/stderr=None → 下面断言的 msg 表达式再炸
        # TypeError，把真实错误遮掉——python -I/裸终端/CI（PYTHONUTF8 不生效）必现。
        # timeout 600→900（组修必改 2026-11-27）：owner 修复把 11 条真 @变体行
        # 首次纳入 live 全量档 cold 批（~21 主名靶，单独复量 704.2s）——600s 硬
        # 超时被确定性撞死（评审窗 subprocess.TimeoutExpired 799.7s/797s 两窗
        # 复现），护栏以炸栈代替红绿判定。900s 对齐 run_tests.py 本组预算
        # （DEFAULT_ONLY 注同源）；仍不够再拆冷批，不在红绿语义上让步。
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900,
                              encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, (proc.stderr or "")[-2000:])
        return json.loads(proc.stdout)

    def _run_bench_chunked(self, names: list[str],
                           chunk: int = BENCH_COLD_CHUNK) -> list[dict]:
        """冷批拆窗跑（组修必改 2026-12-02 S_eff=78 ②，落地 :1436 注的
        「仍不够再拆冷批」修复路）：慢窗 live 冷批单进程 ~704s 基线被 1.3×
        窗即确定性撞死 900s 硬超时（评审窗 live 三见实证之一，护栏以炸栈
        代替红绿判定）——拆批不拆语义：分块子进程各自完整跑所辖靶，行集
        按序拼接，逐行仍过护栏/note 对表。块大小取冷批实测 ~704s/~21 靶
        ≈ 33s/靶 → 8 靶/块 ≈ 265s 基线，2.7× 慢窗（本批 io 实测峰值）
        ~715s 仍在 900s 带内。"""
        rows: list[dict] = []
        for i in range(0, len(names), chunk):
            rows += self._run_bench(",".join(names[i:i + chunk]))
        return rows

    def _split_rows(self, rows: list[dict]) -> tuple[list[dict], list[dict]]:
        """基线行集 → (hot 行 target 名, cold 行 target 名)——hot=锚值按
        --variance 5 重归档的 VARIANCE_TARGETS（@变体归主名）。
        append 的必须是 owner（TARGETS 主名）而非行名 r["target"]（组修必改
        2026-11-26）：--only 是「s in name」子串对主名过滤（bench.py main 的
        TARGETS 循环），真 @变体行名（如 fts_query@5k_warm）不是任何主名的
        子串——进名单即静默失踪（`bench --only config_toml_reparse_per_call@
        no_toml --json` 实证输出 []），live 全量档集合对表结构性永不绿；主名
        本身含 @ 的靶（attachment_ingest@20k 等）行名=主名，照旧原样进名单。
        同主名多行（hit_stats_groupby_growth 四 @变体）→ 名单重复项无害：
        --only 只做存在性子串判断，同名 target 不会重复跑。"""
        bench = _load_bench()
        hot, cold = [], []
        for r in self.base["rows"]:
            owner = next((name for name, _fn in bench.TARGETS
                          if r["target"] == name
                          or r["target"].startswith(name + "@")), None)
            is_hot = owner in VARIANCE_TARGETS
            (hot if is_hot else cold).append(owner)
        return hot, cold

    def _assert_notes_synced(self, rows: list[dict]) -> None:
        """note 模板归一对表（裁决 2026-11-15 A 方案：模板归一 + 数值守卫）：
        行注**固定文本段**仍逐字节冻结（蓝图硬约束「既有 12 项 TARGETS 名单与
        note 逐字不变」——口径文本漂移一字即红）；内嵌**每跑必变实测值**的行注
        （NOTE_VALUE_SLOTS 每跑必变档，当前仅 cli_startup_import_chain）经
        _normalize_note 值槽归一后比对——槽位正则命中不了（文本漂移/数值形态
        违约，负数与缺位都不匹配）即红，命中则值通配（跨次实测漂移不再红：
        同机 6 次独立采样 26.1-29.4ms 连续分布、两值逐字复现概率≈0，重归档-
        重跑流程结构性不收敛，见 CHANGELOG 未发布节）。登记表里「轮内确定、
        仅 --variance 轮间漂」的槽位（health 计数）**不进本口径**——单跑对
        基线仍逐字钉死（计数值是修复判据的证据，不许通配），只由 merge_rounds
        的轮间口径归一（tools/variance.py 单源，两档语义见该模块注）。数值
        真实性不放松：行 ms 仍走 violations() 的 2× 护栏（先于本断言），槽位
        只通配带符号合法 %.1f 形——模板比对付责口径文本，护栏付责数字，两道
        防线各司其职。其余不内嵌实测值的行注保持逐字断言（不许把通配当偷懒
        借口扩大化）。
        前置：violations() 已过 → target 必在基线
        （缺行在护栏已红，这里不会 KeyError）。"""
        base_by = {r["target"]: r for r in self.base["rows"]}
        for r in rows:
            self.assertEqual(
                _normalize_note(r["target"], r["note"]),
                _normalize_note(r["target"], base_by[r["target"]]["note"]),
                "%s：note 与基线漂移（bench 口径文本改动未同步重归档基线）"
                % r["target"])

    def _live_rows(self, names: list[str]) -> list[dict]:
        """实跑一个 target 名集（hot 行 variance-5、cold 行单轮），返回行表。
        全 cold 的名集退化为单次 --only 调用（不白付两次进程启动）。"""
        only = ",".join(n for n in names if n)
        hot, cold = self._split_rows(self.base["rows"])
        hot_in = sorted(set(names) & set(hot))
        cold_in = sorted(set(names) & set(cold))
        if not hot_in:
            return self._run_bench(only)
        rows = self._run_bench(",".join(hot_in), variance=VARIANCE_ROUNDS)
        if cold_in:
            rows += self._run_bench(",".join(cold_in))
        return rows

    def _calibration_ratios(self) -> tuple[float, float]:
        """两轴标定比率（评审必改 2026-11-28 第2轮两轴扩）：一次 bench 调用
        同跑 CPU/I-O 两标定靶（微基准 ~秒级，不在受测靶的负载面内），各自
        对基线登记值出比率（calibration_factor side="cpu"/"io"）。标定行
        缺席 fail-loud（宁停不凑——旧 cal[0] 静默兜底会让标定块与靶名漂移
        成假绿）；比率超出 clamp 窗 = 环境异常如实报（assertIsNone 红，
        不硬凑折算）；基线无标定块（旧 schema）→ 比率 1.0 原语义。
        佐证坍缩（评审必改 2026-12-01 ④）：两轴比率各被独立非受判探针
        （无产品代码，_blindspot_probe_ms 同窗实测）佐证——judged>1 而独立
        探针不佐证 = 抬升来自标定靶自身代码路径（自证自护盲区），坍缩 1.0
        原样判（corroborated_ratio），回归行按原始 2× 红进代码修复通道；
        独立探针自身出窗/测量失败同样 assertIsNone 红（宁停不凑）——出窗
        红**先过探针自身确认口径**（评审必改 2026-12-01 S_eff=60 ⑤：
        blindspot_probe_confirmed 首跑出窗补跑取全轮中位重判，单窗毛刺
        不再当场终止；中位仍出窗照常红，翻转打印留账）。标定靶自身的
        出窗/测量失败 warn 同走确认口径（评审必改 2026-12-02 S_eff=78 ②
        同款原则——单窗异常不再当场假红，见下）。"""
        def _cal_ms() -> tuple[float, float]:
            cal = self._run_bench("%s,%s" % (CALIBRATION_ONLY,
                                             CALIBRATION_IO_ONLY))
            self.assertTrue(any(r["target"] == CALIBRATION_ONLY for r in cal),
                            "标定输出缺 CPU 靶行：%s" % cal)
            self.assertTrue(any(r["target"] == CALIBRATION_IO_ONLY
                                for r in cal),
                            "标定输出缺 I/O 靶行：%s" % cal)
            return (next(r["ms"] for r in cal
                         if r["target"] == CALIBRATION_ONLY),
                    next(r["ms"] for r in cal
                         if r["target"] == CALIBRATION_IO_ONLY))

        cpu_ms, io_ms = _cal_ms()
        ratio, warn = calibration_factor(cpu_ms)
        io_ratio, io_warn = calibration_factor(io_ms, side="io")
        # 标定出窗红时确认（评审必改 2026-12-02 S_eff=78 ②同款原则；本批复
        # 跑实证该形同病：io 靶 0.29 下探出 clamp 下限 0.5、半小时前同窗
        # 2.76 上探出上限——单窗读数当场 assertIsNone 红、无自身确认协议，
        # 而 bench 失败行 ms=-1.0 同走此面）。出窗/测量失败 warn → 补跑
        # PROBE_CONFIRM_ROUNDS-1 轮标定（微基准秒级），全轮含首跑取中位重算
        # 重判（失败行混样不救持续失败：中位仍 warn 照常红）；回窗翻转打印
        # 留账。
        if warn or io_warn:
            xs_cpu, xs_io = [cpu_ms], [io_ms]
            for _ in range(PROBE_CONFIRM_ROUNDS - 1):
                c2, i2 = _cal_ms()
                xs_cpu.append(c2)
                xs_io.append(i2)
            if warn:
                ratio, warn = calibration_factor(statistics.median(xs_cpu))
                if warn is None:
                    print("ⓘ 标定比率（cpu 靶）单窗异常确认翻转：%d 轮（含"
                          "首跑）中位 %.4fms 回窗比率 %.2f（runs=%s）"
                          % (len(xs_cpu), statistics.median(xs_cpu), ratio,
                             xs_cpu))
            if io_warn:
                io_ratio, io_warn = calibration_factor(
                    statistics.median(xs_io), side="io")
                if io_warn is None:
                    print("ⓘ 标定比率（io 靶）单窗异常确认翻转：%d 轮（含"
                          "首跑）中位 %.4fms 回窗比率 %.2f（runs=%s）"
                          % (len(xs_io), statistics.median(xs_io), io_ratio,
                             xs_io))
        self.assertIsNone(warn, warn)   # 环境异常（比率出窗）不许静默折算
        self.assertIsNone(io_warn, io_warn)
        # 独立探针佐证（同窗实测——与标定靶跑在同一窗口，机器态证据同源；
        # 出窗红走探针自身确认口径，见 PROBE_CONFIRM_ROUNDS 块注）：
        cpu_ind, ind_warn, cpu_pnote = blindspot_probe_confirmed("cpu")
        io_ind, io_ind_warn, io_pnote = blindspot_probe_confirmed("io")
        for n in (cpu_pnote, io_pnote):
            if n:
                print("ⓘ " + n)
        self.assertIsNone(ind_warn, ind_warn)
        self.assertIsNone(io_ind_warn, io_ind_warn)
        ratio, note = corroborated_ratio(ratio, cpu_ind, "cpu")
        io_ratio, io_note = corroborated_ratio(io_ratio, io_ind, "io")
        for n in (note, io_note):
            if n:
                print("ⓘ 标定盲区保护：" + n)
        return ratio, io_ratio

    def test_cheap_targets_live_within_2x(self):
        cpu_ratio, io_ratio = self._calibration_ratios()
        rows = _apply_calibration(self._live_rows(DEFAULT_ONLY.split(",")),
                                  cpu_ratio, io_ratio)
        self.assertTrue(rows)
        # 红时确认口径（default 档，评审必改 2026-11-28 第2轮收口）：首跑红
        # 且落在 LOAD_SENSITIVE_ROWS（confirmable_red_targets 与全量档同一
        # 单源名单——config_toml stat 行窗级翻转已随批入列）→ 补跑中位重判
        # （median-vs-median，单窗翻转不再假红）；中位仍红照常红（确认口径
        # 不吞持续超标的真回归）。VARIANCE_TARGETS 三行不在名单——它们
        # variance-5 中位已是同形判，红即持续，不借确认面稀释。确认跑与
        # 首跑同窗同标定比率（与全量档 _rerun 同假设，本方法首跑取的比率）。
        red_targets = confirmable_red_targets(
            {v.split(":", 1)[0] for v in violations(rows, self.base)})
        if red_targets:
            bench = _load_bench()
            owners = sorted({next(name for name, _fn in bench.TARGETS
                                  if t == name or t.startswith(name + "@"))
                             for t in red_targets})

            def _rerun():
                return _apply_calibration(self._run_bench(",".join(owners)),
                                          cpu_ratio, io_ratio)

            rows, flips = median_confirm_rows(rows, red_targets, _rerun)
            for t, rec in sorted(flips.items()):
                if "failed_round_ms" in rec:
                    print("ⓘ %s default 档确认轮遇 bench 失败（ms=%.1f）："
                          "失败不作数值聚合，照失败标记判红（runs=%s）"
                          % (t, rec["failed_round_ms"], rec["runs"]))
                    continue
                print("ⓘ %s default 档负载翻转确认：首跑 %.3f → %d 跑中位"
                      " %.3f（runs=%s）" % (t, rec["first_ms"],
                                            LOAD_SENSITIVE_CONFIRM_ROUNDS,
                                            rec["median"], rec["runs"]))
        self.assertEqual(violations(rows, self.base), [])
        self._assert_notes_synced(rows)          # 默认档 note 确定性（6 行逐字对表）

    @unittest.skipUnless(os.environ.get(LIVE_ENV) == "1",
                         "全量实跑（基线行全集，耗时不钉数）——设 %s=1 开启" % LIVE_ENV)
    def test_full_run_within_2x_and_covers_all_rows(self):
        cpu_ratio, io_ratio = self._calibration_ratios()
        hot, cold = self._split_rows(self.base["rows"])
        rows = _apply_calibration(
            self._run_bench(",".join(hot), variance=VARIANCE_ROUNDS)
            + self._run_bench_chunked(cold), cpu_ratio, io_ratio)
        # 负载敏感行的红时确认口径（评审必改 2026-11-27 第二轮）：首跑红且
        # 全部落在 LOAD_SENSITIVE_ROWS → 补跑确认取中位重判；其余红照常
        # （judged rows 里原样保留，assertEqual 照红）。确认跑与首跑同窗
        # 同标定比率（折算一致性——窗口内比率视为常量，与首跑对表同假设）。
        # 第五轮扩：确认面含输入行全在册的衍生行（confirmable_red_targets
        # ——scale_curve@1M 随 fts_query@*_warm 同窗传导红不再单轮假红）。
        red_targets = confirmable_red_targets(
            {v.split(":", 1)[0] for v in violations(rows, self.base)})
        if red_targets:
            bench = _load_bench()
            owners = sorted({next(name for name, _fn in bench.TARGETS
                                  if t == name or t.startswith(name + "@"))
                             for t in red_targets})

            def _rerun():
                return _apply_calibration(self._run_bench(",".join(owners)),
                                          cpu_ratio, io_ratio)

            rows, flips = median_confirm_rows(rows, red_targets, _rerun)
            for t, rec in sorted(flips.items()):
                if "failed_round_ms" in rec:
                    # bench 失败轮不作数值聚合（评审必改 2026-11-28）——照失败
                    # 标记判红，如实报失败不报「中位」。
                    print("ⓘ %s 确认轮遇 bench 失败（ms=%.1f）：失败不作数值"
                          "聚合，照失败标记判红（runs=%s）"
                          % (t, rec["failed_round_ms"], rec["runs"]))
                    continue
                print("ⓘ %s 负载翻转确认：首跑 %.3f → %d 跑中位 %.3f"
                      "（runs=%s）——多跑中位口径重判"
                      % (t, rec["first_ms"], LOAD_SENSITIVE_CONFIRM_ROUNDS,
                         rec["median"], rec["runs"]))
        # 窗口级诊断（评审必改 2026-11-27 第三轮，⑪⑥/overnight 先例）：
        # 确认后仍红（或非名单硬红）的行，逐行给「实测/基线倍数 vs CPU 标定
        # 比率」对照——非等比分歧=窗口 I/O 态签名。**报告面不放行**：判据
        # 语义不动（residual 照常进 assertEqual 红），分歧供评审明示处置。
        resid = violations(rows, self.base)
        if resid:
            for line in window_diagnostic_lines(rows, self.base, cpu_ratio):
                print("ⓘ 窗口诊断：" + line)
            print("ⓘ 窗口诊断口径：非等比分歧（读侧 2×+ 而 CPU ~1×）="
                  "⑪⑥「持续性 I/O 环境态」签名——判红不自动吞，处置走评审"
                  "明示放行（至多一次）或代码修复通道")
        self.assertEqual(violations(rows, self.base), [])
        self.assertEqual({r["target"] for r in rows},
                         {r["target"] for r in self.base["rows"]},
                         "实跑 target 集与基线行集不一致——基线须随 bench.py 同步重归档")
        self._assert_notes_synced(rows)          # 全量行集 note 逐字对表（行数以基线实值为准）


class TestVarianceFailureRow(unittest.TestCase):
    """T-Variance-Fail 回归（评审必改）：--variance N>1 下单点失败不丢整份报告。

    bench.py main 的 except 分支对失败 target 记 row(name,-1.0,…)（单轮形状，
    无 median/range 键）；variance 口径的人读表（_print_table rounds>1）读
    median/range 列——修复前 KeyError 令整份报告与其余 target 的测量全弃，
    与 except 分支自述不变量「单点失败不让整份基线缺失」直接矛盾。
    merge_rounds 轮间错位 ValueError（target 名单断言）走同一条 except
    失败行路径，同根一并覆盖。默认单轮口径（--json 与表格）不受影响：
    except 分支的补键以 args.variance>1 为闸，N=1 行形状逐字不变。
    """

    @classmethod
    def setUpClass(cls):
        cls.bench = _load_bench()

    def _run_main(self, fn, *argv: str) -> tuple[int, str]:
        """以单个假 target 进程内跑 bench main（沙盒/清理与真跑同路径，
        TARGETS 换成假名单避免触真测量），回 (exit 码, stdout 全文)。"""
        self.bench.TARGETS = [("fake_target", fn)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.bench.main(list(argv))
        return code, out.getvalue()

    def test_target_exception_keeps_variance_table(self):
        def boom():
            raise RuntimeError("Boom")

        code, out = self._run_main(boom, "--variance", "2")
        self.assertEqual(code, 1)                # 失败行 ms=-1.0 → bench 自身红
        self.assertIn("执行失败：RuntimeError: Boom", out)
        self.assertIn("总耗时", out)             # 表尾在——修复前 KeyError 到不了这里

    def test_failure_row_carries_median_range_in_variance_json(self):
        def boom():
            raise RuntimeError("Boom")

        code, out = self._run_main(boom, "--variance", "2", "--json")
        self.assertEqual(code, 1)
        (fail,) = json.loads(out)
        self.assertEqual(fail["target"], "fake_target")
        self.assertEqual(fail["ms"], -1.0)
        self.assertEqual(fail["median"], -1.0)   # 失败标记与 ms 同值（口径同形状）
        self.assertEqual(fail["range"], 0.0)     # 无轮可比，全距 0.0
        # 评审残余（S_eff=84）：失败行须与 merge_rounds 成功行同 8 键形状——
        # rounds/min/max 不补则 --json 第三方按 docstring 形状读失败行仍 KeyError。
        self.assertEqual(set(fail), {"target", "ms", "note", "rounds",
                                     "median", "min", "max", "range"})
        self.assertEqual(fail["rounds"], 2)      # 配置轮数如实回显
        self.assertEqual(fail["min"], -1.0)      # 无成功轮可计量，与失败标记同值
        self.assertEqual(fail["max"], -1.0)      # （max-min=0.0 与 range 自洽）

    def test_merge_rounds_mismatch_keeps_variance_table(self):
        # 同根：轮间 target 名单错位 → variance.merge_rounds ValueError
        # （target 名单断言），同样落 except 失败行，表不许丢。
        rounds = {"n": 0}

        def drift():
            rounds["n"] += 1
            name = "fake_target" if rounds["n"] == 1 else "fake_target_drift"
            return [{"target": name, "ms": 1.0, "note": "第 %d 轮" % rounds["n"]}]

        code, out = self._run_main(drift, "--variance", "2")
        self.assertEqual(code, 1)
        self.assertIn("执行失败：ValueError", out)
        self.assertIn("总耗时", out)

    def test_merge_rounds_mismatch_raises(self):
        # variance.merge_rounds 直测：轮间错位即抛错，宁停不凑。
        with self.assertRaises(ValueError):
            self.bench.variance.merge_rounds(
                [[{"target": "a", "ms": 1.0, "note": ""}],
                 [{"target": "b", "ms": 1.0, "note": ""}]])

    def test_merge_rounds_note_drift_raises(self):
        # 评审必改：note 此前一律取第 1 轮、2..N 轮静默丢弃——note 内嵌对账计数
        # （如 read_text=N）轮间漂移时合并行无告警、只报第 1 轮口径。升格为逐字
        # 一致断言（variance.merge_rounds），漂移即 ValueError 落 bench except
        # 失败行路径，与 target 错位同款宁停不凑。
        with self.assertRaises(ValueError) as cm:
            self.bench.variance.merge_rounds(
                [[{"target": "a", "ms": 1.0, "note": "read_text=3"}],
                 [{"target": "a", "ms": 2.0, "note": "read_text=4"}]])
        self.assertIn("note", str(cm.exception))
        self.assertIn("read_text=4", str(cm.exception))    # 漂移轮的口径回显

    def test_merge_rounds_identical_notes_merge(self):
        # 同锚的绿路径：note 逐字一致（bench 装配确定性的常态）必须照常聚合，
        # 不因新断言误红。
        merged = self.bench.variance.merge_rounds(
            [[{"target": "a", "ms": 1.0, "note": "read_text=3"}],
             [{"target": "a", "ms": 3.0, "note": "read_text=3"}]])
        self.assertEqual(merged[0]["target"], "a")
        self.assertEqual(merged[0]["ms"], 2.0)             # 中位
        self.assertEqual(merged[0]["note"], "read_text=3")

    def test_merge_rounds_round_volatile_slot_merges(self):
        # 评审必改 S_eff=73：轮内确定、仅轮间漂的槽位（health 计数——第 1 轮
        # 冷路径 1/300、第 2 轮起 scandir 签名缓存归零 0/0，实测轮间必漂）在
        # merge_rounds 按值槽归一后照常聚合——修复前逐字断言结构性 exit 1
        # （--only health_double_read_detail --variance 2 复现）。合并行 note
        # 取第 1 轮（冷路径计数与单跑口径逐字同形，重归档基线仍可对表）。
        r1 = self.bench.row("health_double_read_detail", 9.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=1 次、"
                            "detail 文件 read_text=300（修复判据 = 1 次 + 1×300）")
        r2 = self.bench.row("health_double_read_detail", 8.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=0 次、"
                            "detail 文件 read_text=0（修复判据 = 1 次 + 1×300）")
        merged = self.bench.variance.merge_rounds([[r1], [r2]])
        self.assertEqual(merged[0]["ms"], 8.5)             # 中位
        self.assertEqual(merged[0]["note"], r1["note"])    # 第 1 轮口径

    def test_merge_rounds_fixed_text_drift_still_raises(self):
        # 同锚的红路径：值槽只通配登记段，固定文本段（修复判据 = 1 次 + 1×300）
        # 漂移仍逐字失配——归一不许把「宁停不凑」放宽成「整行通配」。
        r1 = self.bench.row("health_double_read_detail", 9.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=1 次、"
                            "detail 文件 read_text=300（修复判据 = 1 次 + 1×300）")
        r2 = self.bench.row("health_double_read_detail", 8.0,
                            "预热跑（=计数轮，冷路径）对账 load_detail=0 次、"
                            "detail 文件 read_text=0（修复判据 = 2 次 + 2×300）")
        with self.assertRaises(ValueError) as cm:
            self.bench.variance.merge_rounds([[r1], [r2]])
        self.assertIn("2 次 + 2×300", str(cm.exception))   # 漂移轮口径回显

    def test_note_slot_scope_semantics_pinned(self):
        # 两档语义钉死（单源 tools/variance.py）：每跑必变档（cli_startup）在
        # 单跑口径就归一；轮内确定档（health）单跑口径**逐字返回**（护栏对基线
        # 仍钉死计数值），只在 cross_round=True（merge_rounds 口径）归一。
        health = "对账 load_detail=1 次、detail 文件 read_text=300"
        self.assertEqual(_normalize_note("health_double_read_detail", health),
                         health, "轮内确定槽位漏进单跑口径（护栏对基线的逐字钉死被通配）")
        self.assertNotEqual(
            _normalize_note("health_double_read_detail", health,
                            cross_round=True),
            health, "轮间口径没吃轮内确定槽位（--variance 会再 exit 1）")
        self.assertNotEqual(
            _normalize_note("cli_startup_import_chain",
                            "裸解释器 `python -c pass` 中位 27.5 ms → "
                            "CLI 自身开销 ≈ 5.2 ms"),
            "裸解释器 `python -c pass` 中位 27.5 ms → CLI 自身开销 ≈ 5.2 ms",
            "每跑必变槽位在单跑口径没归一（重归档-重跑流程再不收敛）")

    def test_print_table_survives_single_round_failure_row(self):
        # 评审复现路径直打：单轮形状失败行进 rounds>1 的表，回退单轮格式，
        # 不再 KeyError（主路径失败行已由 main except 补齐，此处兜底行形状）。
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.bench._print_table(
                [self.bench.row("fake_target", -1.0,
                                "执行失败：RuntimeError: Boom")], 1.0, rounds=2)
        self.assertIn("fake_target", buf.getvalue())
        self.assertIn("-1.000", buf.getvalue())

    def test_legal_negative_slope_row_does_not_fail_exit_gate(self):
        # 斜率行专口的 bench 侧半边（2026-11-15 收口）：合法负斜率（p50 全在
        # 抖动带内时拟合可过 0，护栏 ==-1.0 单判失败、其余负值照常绿）不得把
        # bench exit 闸门打成 1——修复前 exit 闸门 all(ms>=0) 把合法负斜率与
        # 失败行同判，T-Live 的 returncode 断言先于 violations() 红，负值合法
        # 口径到不了判据（实测间歇 flakes）。失败行（-1.0）照旧 exit 1。
        self.bench.TARGETS = [("scale_curve@1M", lambda: [
            self.bench.row("scale_curve@1M", -0.086, "合法负斜率（抖动带内）")])]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.bench.main(["--json"])
        self.assertEqual(code, 0, "合法负斜率行被 exit 闸门拦成 bench 红")
        self.assertEqual(json.loads(out.getvalue())[0]["ms"], -0.086)


if __name__ == "__main__":
    unittest.main(verbosity=2)
