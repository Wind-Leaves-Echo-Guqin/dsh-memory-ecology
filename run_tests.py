#!/usr/bin/env python3
"""run_tests.py —— 一条命令跑完全部测试（任一失败 → 退出码非 0）。

分组（与交付物一一对应）：
  1. core         tests/test_core.py          核心：四门/圈/包/数据安全
     （已知 flake 形态，2026-12-01 登记一次、定性有界（评审必改）：当日组
      闸门一次红（90/91、余组全绿），定性 flake 须**两见**——隔离复跑绿
      且同窗全量门复跑绿；单凭隔离复跑绿不得洗白（隔离脱离全量门并发负
      载，core 是 ①红线必杀探针所在组，负载敏感的真回归可能只在门内现
      形）。本登记以一次红为限：core 第二次组红不得再引用本条，必须凭组
      红诊断面（组红时打印 FAIL:/ERROR: 行 + 原始输出末段，且完整输出自动
      落盘 gate_fail_<组>_<时戳>.log——gitignored 审计物）归因到用例闭环，
      不得再以「明细丢失」结案。）
  2. plugin       plugin/test_plugin.mjs      插件：目录稳定/fail-open/多圈/渲染一致
     （已知 flake 形态，2026-11-17 评审登记：T11 `gate 1` 曾在全量门内一次
      失败、隔离复跑两遍均绿（-k plugin 与 node test_plugin.mjs 30/30），
      判环境性抖动非回归——复现时先隔离复跑本组，绿即按 flake 处理，
      别当回归追。）
  3. compat       tests/test_compat.py        与旧 Hermes 线数据面的兼容/只读挂载
  4. sa-contract  tests/test_sa_contract.py   sa 兼容契约：no-role 基线逐字节重放 + role 套件 enforcement（必绿，M0-G3-3）
  5. regress      tests/test_regressions.py   回归（含多生态圈）
  6. equiv        tests/test_scanner_equivalence.py  版本扫描器 vs re/json 的等价 harness
  7. concurrency  tests/test_concurrency.py   多进程并发只追加（--fast 跳过）
  8. stability    tests/test_stability.py     稳定性
  9. mutation     tests/test_mutation.py      变异测试（证明前几套真的能抓 bug）——默认跑，`--no-mutation` 跳过
  10. eval-receipts tests/test_eval_receipts.py  评测回执契约：必填/锚点/星号 + 判不可得回写队列（㊴/㉓）
  11. eval-registry tests/test_eval_registry.py  评测注册表契约：registry.json 与 schema/常量互证
  11b. eval-harness tests/test_eval_harness.py   eval harness 契约：判定原语/种子幂等/分发拒绝矩阵/env 红线（M0-G1）
  12. eval-freeze    tests/test_freeze_manifest.py    冻结协议契约：装配/幂等/漂移判据（M0-G2-3）
  13. eval-batch2    evals/datasets/fetch_batch2.py --check  二批 pinned sha256 + 回写队列断言（M0-G2-2）
  14. eval-batch1    evals/datasets/fetch_longmemeval.py / fetch_halumem.py --check
                                                  一批 pinned sha256 + 审计表↔PINNED 逐行断言（M0-G2-1）
  15. bench-guardrail tests/test_bench_guardrail.py  bench 护栏 2×：基线钉死/超限必红/新 target 必补基线行（M0-G3-2）
  16. r4-ledger    tests/test_r4_ledger.py     R4 五账一形：五账查询走单一事件表 + sa 门语义钉子（M1-G1）
  17. r4-migrate   tests/test_r4_migrate.py    R4 迁移：守恒断言/chain 重建/未知 legacy 动作 fail-closed（M2a）
  18. r4-runner    tests/test_r4_runner.py     R4 门运行器契约（M1-G1）
  19. fts-index    tests/test_fts_index.py     FTS5 词面索引：重建逐位一致/行形对齐/fail-open 分界（M1-G2）
  20. multilingual tests/test_multilingual.py  多语言分词：span 往返/terms 互证/词桥（M1-G2）
  21. vec-tier     tests/test_vec_tier.py      向量分层：eco[vec] 门/回填幂等/KNN=暴力/重放（M1-G2-4）
  22. write-pipeline tests/test_write_pipeline.py  写入管线：崩溃注入零丢失/重放幂等/durable 分列（M1-G2-5）
  23. serve        tests/test_serve.py         eco serve 常驻薄壳：壳开销/协议 e2e/仅绑回环（M1-G3-1）
  24. inject-tiers tests/test_inject_tiers.py  注入两通道：V4 前缀封存/预算路由/四档披露（M1-G3-2）
  25. recipe       tests/test_recipe.py        检索配方：解析矩阵/参数面还原/解释账（M1-G3-3）
  25b. pii-planes  tests/test_pii_planes.py    PII 双面防护：写入面拒收留账/注入面掩码网关（inject+全 wire 面）（M5-G1）
  31. ledger-chain tests/test_ledger_chain.py  哈希链审计账：落账必入链/翻转必红/rebase 注记（M5-G3）
  32. wal          tests/test_wal.py           WAL 意图账：先日志后执行崩溃窗零丢失/幂等键 168h（M5-G3）
  33. backup       tests/test_backup.py        backup/restore 恢复演练：diff 为空/越界 fail-closed/轮转（M5-G3）
  33b. root-registry tests/test_root_registry.py  root registry/ACL 启动校验器四类拒启+circles fail-closed（M5-G4-1）
  33c. isolation-matrix tests/test_isolation_matrix.py  隔离矩阵：角色×圈×操作 135 格/混合根/capability 撤销（M5-G4-2）
  33d. leak-matrix tests/test_leak_matrix.py   泄漏矩阵：三租户×角色×操作=0/vault per-tenant 直读得密文（M5-G4-2）
  33e. bundle      tests/test_bundle.py        C7 可携带：开放格式导出/三边界校验/导入走门① roundtrip/vault 交叉透明（M5 收口批）
  33f. gitops      tests/test_gitops.py        git 时间旅行：auto_commit 账行 ref↔HEAD/travel 逐位回昨日/vault 受限/只读阀/env 配置注入剥离/账行缺口回填（M6-G1）
  33g. vfs         tests/test_vfs.py           虚拟视图：golden 逐字节/rebuild 逐位一致/路径 fail-closed 含 realpath 包围与链接拒下探/vault 透明读（M6-G1）
  33h. federation  tests/test_federation.py    联邦同步：双克隆推拉/字段级三路合并/冲突入隔离/C2 quarantine 不出快照/恶意树名词法闸（M6-G2-1）
  33i. importers   tests/test_importers.py     ⑳/㊸ 导入器：.af fixture 导入/secrets 硬闸/license 互钉/上一 MINOR 回归闸（M6-G2-3）
  26. handoff      tests/test_handoff.py       跨会话交接协议：四步 e2e/claim-once/只读投影（M4-G1）
  27. coord        tests/test_coord.py         协调四原语四场景套：互斥恰一/送达/接管/崩溃回收（M4-G2-1）
  28. tool-surface tests/test_tool_surface.py  工具面 ≤15 口径：三张面表互钉+--help golden（M4-G2-3）
  29. freeze-check evals/freeze.py --check    真实树冻结对账：manifest ↔ 磁盘语料逐字节（M4-G3 评审收口）
  30. eval-ab-agent tests/test_ab_agent.py    ⑱ A/B 框架面契约：判据边界 + pin 门 fail-closed（M4-G3 评审收口）
  30b. eval-bootstrap tools/eval.py --suite bootstrap  ㊵ 冷启动自举 bench+pack roundtrip（M6-G2-4）
  30c. eval-skills    tools/eval.py --suite skills     ⑬ 技能蒸馏闭环判据：蒸馏 P/R+任务重放降幅（M7-G1-1）
  30d. eval-curriculum tools/eval.py --suite curriculum ㊼ 自动课程判据：闭合率+claim-once（M7-G1-2）
  30e. eval-persona    tools/eval.py --suite persona     ⑭ 工作区画像判据：p50/provenance/QA（M7-G2-1）
  30f. eval-instinct   tools/eval.py --suite instinct    ㊷ 习惯置信度判据：Δpp/ECE/日落 e2e（M7-G2-2）
  30g. eval-poignancy  tools/eval.py --suite poignancy   ㊻ 显著性判据：矩阵/敏感性/A-B/dream 优先（M7-G2-3）
  30h. persona         tests/test_persona.py     persona 机制契约：review 锁/UPDATE 归属通道/timeline（M7-G2 评审必改）
  30i. poignancy       tests/test_poignancy.py   poignancy 机制契约：只读阀/写者锁/部分账/幂等（M7-G2 评审必改）
  30j. instinct        tests/test_instinct.py    instinct 机制契约：id 形状闸负面/miss ts 口径/两臂同形/读面单行化（M7-G2 第2轮评审必改）
  30k. eval-multimodal tools/eval.py --suite multimodal  ⑫ 跨模态记忆判据：caption hit@1+六模态 roundtrip（M7-G3-1）
  30l. eval-screenqa   tools/eval.py --suite screenqa    ㊳ 屏幕活动判据：qa_accuracy（M7-G3-2）
  30m. attachment      tests/test_attachment.py      attachment 机制契约：只读阀/未知模态/pii·scope 阀/caption/reindex/保留期（M7-G3 评审必改）
  30n. screenforensics tests/test_screenforensics.py screenforensics 机制契约：只读阀/写序孤儿屏/清理异常契约/fid 闸/keep_days（M7-G3 评审必改）
  30p. patch           tests/test_patch.py           patch 四级生命周期契约：分级校验/DSL/L4 电池/红线防御（M8-G2 评审必改）
  30q. patch-ci        tests/test_patch_ci.py        patch_ci 隔离执行器契约：红线五禁令/隔离跑套/apply+自动回滚（M8-G2 评审必改）
  30r. review          tests/test_review.py          review inbox 契约：CAS/terminal/高危人审/延迟窗/patch-only 生效（M8-G2 评审必改）
  30s. eval-selfimprove tools/eval.py --suite selfimprove ㊹ 自改进判据：≥70% 接受+红线零违例+对抗必拒（M8-G2 评审必改）
  30t. metrics        tests/test_metrics.py        Prometheus /metrics 端点契约：格式校验/账实同向/fail-open/Host 阀 GET（M8-G3-3）
  30u. eval-skill-refresh tools/eval.py --suite skill-refresh ⑬续 技能翻新量化门七判据：漂移劣化/回落带/退役零误杀/幂等 diff/崩溃续跑（M9-G2 组修批评审必改）
  30v. groups-integrity tests/test_groups_integrity.py  GROUPS 注册面 × git 索引对账：注册组引用的判据面未入库即红（2026-12-01 评审必改①建议项，test_metrics.py 同型债防再漏）
  30w. gui-logs    <companion>/tests/test_gui_logs_anchor.py
       collector.eco_logs 对账锚契约：earliest/window/缺表 fail-open（M8-G3 观测舱组，跨仓）
  30x. gui-views   <companion>/integrations/gui-v3/tests/test_views_contract.mjs
       视图指标源契约 + SSR 必红 e2e（companion 仓，npm test 同文）
  30y. gui-perf    <companion>/integrations/gui-v3/tests/test_perf_budget.mjs
       chunk 预算/双主题快照/确认抽屉契约（companion 仓，npm test 同文）

用法：
    python run_tests.py                    # 全量
    python run_tests.py --fast             # 跳过变异与并发（改一行代码时的快反馈）
    python run_tests.py --no-mutation      # 只跳过变异组
    python run_tests.py --no-cov           # 再关掉 ③coverage 追面（对照计时）
    python run_tests.py -k core            # 只跑名字含 core 的组

**假绿治理（S18，2026-11-05）**：「通过」与「没跑成」严格分开——
  - `-k` 匹配 0 组 → 红；
  - 交付组文件缺失 / 没有 node → 红（环境缺失不是合法跳过，打出 ✅ 就是撒谎）；
  - unittest 输出 `Ran 0 tests` → 红（整文件被 skip 的假绿拦截）；
  - 汇总横幅的版本号从 src/memory_ecology/__init__.py 读取，不再硬编码。

**六轴报告（蓝图 §4㉗ 工程成熟度，M8-G4-1）**：汇总行之后追加六轴块——
  数量 ≥3,000（pytest collect 口径 + 门内 unittest 执行面 Ran 合计双注）/
  ①红线清单 v1 冻结·变异必杀 100% / ②crash 全写路径（×1,000 property 入门内）/
  ③coverage ≥90%（门内实测：stdlib-only 追面，见 COV_*）/ ④历史缺陷回归 100% /
  ⑤方差协议（≥5 轮中位+全距）/ ⑥fresh-clone ≤30min。
  轴状态是**声明面**（不翻全量门退出码），唯一硬闸是**红线清单冻结对账**
  （下方 REDLINE_V1_*：redline.py 清单漂移或守卫组被摘注册 → 红）——「红线
  清单冻结执行」的兑现面。③coverage 第 7 次重做裁决（2026-12-03）起门内
  实测：每个 Python 子进程经 sitecustomize 注入 stdlib 追面器
  （sys.monitoring，3.11 退 settrace），统计 src/memory_ecology 的代码对象
  行表覆盖；**计时判据组豁免追面**（COV_EXEMPT_GROUPS——追线会改判据量的
  墙钟），豁免面在 ③ 行如实注记；测量值≥阈值 ✅，不足如实 ❌ 不粉饰，
  回执落 evals/receipts/receipts-gate-coverage-*.json（差距注记入 receipts
  的落笔面）；❌ 差距=实测/pp/补齐行数三件齐，扩容去向=v3.5.1 扩容批首笔
  账（owner 裁决 2026-12-03，与数量轴同批同指针；收分母凑百分比与为本项
  扩测试均裁决拒）；数量轴现值差距如实列出不粉饰（≥3,000 扩容批落地前 ❌
  是诚实值，不是故障；差距注记带「扩容列入 v3.5.1 候选」，按降档协议测量
  值照发）；⑥ 行的墙钟代理口径按跑法分标：全量跑标「当前树全量门墙钟」，
  -k 过滤跑只许标「子集口径（-k: …，非全量）」——子集墙钟冒充全量门墙钟
  是口径失真（第 3 次重做裁决 2026-11-27，唯一必改点）。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
PY = sys.executable
# 观测舱真源仓（companion 镜像仓）：GUI 不在本仓（历史见 GROUPS 尾注），M8-G3
# 起 gui-* 三组跨仓挂进本门——合流点全量门重放从此覆盖 GUI 验收面（M8-G3 组修
# 评审必改 2026-12-02：本门此前无任何 gui 组，提交点树重放拦不住观测舱回归）。
# 路径可用 ECO_COMPANION_ROOT 改指（多机摆位），缺省与工作流编排器的
# COMPANION_ABS 同址；对账钉（tests/test_groups_integrity.py）从本模块导入此
# 常量对 companion 索引对账，不另写第二份路径字面量。
COMPANION = Path(os.environ.get("ECO_COMPANION_ROOT")
                 or "C:/Users/qy160/dsh-memory-ecology")


def _bootstrap() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw/管道下可能没有 reconfigure
            pass


def child_env(cov_dir: Path | None = None) -> dict:
    """子进程环境：UTF-8 + **摘掉宿主 MEMORY_ECOLOGY_* 指针**。

    测试全部自带沙盒；宿主的全局根反而可能把子进程指到真实生态根（那是最坏的一种
    "测试通过但写坏了生产数据"）。2026-10-26 起强制摘除。
    v3.5.0 起同摘检索后端旗标（同 tools/bench.py:135 的 _ENV_ROOT_KEYS 名单）：
    宿主 export SIM/SEARCH_BACKEND 会流入全部子进程——read_latency 系靶静默测成
    降级档、sa golden 逐字节重放按宿主档位出字，契约假红/漂移（评审必改：三个
    runner 已钉、两个闸门运行器漏钉，同一红线必须同步）。TOKENIZER/MODELS 读取
    面已存在而消费方未接线，接线当天会复刻同款失败类——随 SEARCH_BACKEND 一并
    预摘净（五 runner 同批，见 bench/eval/ablation 的 _ENV_ROOT_KEYS）。

    cov_dir 非 None（③coverage 追面开启、组不在豁免集）时注入追面引导：
    临时目录置 PYTHONPATH 首位（sitecustomize 自动导入）+ ECO_COV_DIR/ECO_COV_SRC
    两个消费键；非追面调用完全不设这些键——引导文件自身惰性（无键零行为），
    门外的 python 进程行为零变化。
    """
    env = os.environ.copy()
    env.pop("MEMORY_ECOLOGY_ROOT", None)
    env.pop("MEMORY_ECOLOGY_CONFIG", None)
    env.pop("MEMORY_ECOLOGY_SIM_BACKEND", None)
    env.pop("MEMORY_ECOLOGY_SEARCH_BACKEND", None)
    env.pop("MEMORY_ECOLOGY_TOKENIZER", None)
    env.pop("MEMORY_ECOLOGY_MODELS", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(REPO / "src")
    if cov_dir is not None:
        env["ECO_COV_DIR"] = str(cov_dir)
        env["ECO_COV_SRC"] = str(COV_SRC)
        env["PYTHONPATH"] = str(cov_dir) + os.pathsep + env["PYTHONPATH"]
    return env


GROUPS = [
    # 行形状 = (组名, 命令, cwd, 超时秒)。曾有第 5 元「always」标记是否必跑，
    # 但解包后从未被引用（--fast 跳过集另按组名硬编码）——形似开关实为死字段，
    # 2026-11-12 清掉：可跳过的组只在下方 slow/fast_skipped 点名，不藏元组位。
    ("core", [PY, str(REPO / "tests" / "test_core.py")], REPO, 300),
    ("plugin", ["node", str(REPO / "plugin" / "test_plugin.mjs")], REPO / "plugin", 300),
    ("compat", [PY, str(REPO / "tests" / "test_compat.py")], REPO, 300),
    # sa 兼容契约（M0-G3-3，与 C 仓 core/tests/test_sa_contract.py 同源）：no-role 基线
    # 逐字节重放现在必须全绿 + role 套件按真契约 enforcement（ROLE_PENDING 已翻
    # False）——「逐字节向后兼容」的受控执行点，任何实现改动后都要过这一关。
    ("sa-contract", [PY, str(REPO / "tests" / "test_sa_contract.py")], REPO, 300),
    ("regress", [PY, str(REPO / "tests" / "test_regressions.py")], REPO, 300),
    # R4 五账一形契约（M1-G1）：sa 门语义钉子/chain 重建/迁移 fail-closed 只有
    # 这三套能拦——不注册进来，python run_tests.py 拦不住统一账表漂移（与
    # eval-*/bench-guardrail 条目同款理由：契约测试必须入组，全量门才拦得住）。
    ("r4-ledger", [PY, str(REPO / "tests" / "test_r4_ledger.py")], REPO, 300),
    ("r4-migrate", [PY, str(REPO / "tests" / "test_r4_migrate.py")], REPO, 300),
    ("r4-runner", [PY, str(REPO / "tests" / "test_r4_runner.py")], REPO, 300),
    # M1-G2 混合检索核与写入管线契约：崩溃注入零丢失/重放幂等/重建逐位一致/分词
    # 互证只有这四套能拦——不注册进来，python run_tests.py 拦不住（与上方 r4-*
    # 条目同款理由：契约测试必须入组，全量门才拦得住）。
    ("fts-index", [PY, str(REPO / "tests" / "test_fts_index.py")], REPO, 300),
    ("multilingual", [PY, str(REPO / "tests" / "test_multilingual.py")], REPO, 300),
    ("vec-tier", [PY, str(REPO / "tests" / "test_vec_tier.py")], REPO, 300),
    ("write-pipeline", [PY, str(REPO / "tests" / "test_write_pipeline.py")], REPO, 600),
    # M1-G3 常驻 serve / 注入通道 / 检索配方契约：壳开销 <1ms、协议错误分层、
    # 仅绑 127.0.0.1、V4 前缀 hash 封存、预算路由器、四档披露、配方解析矩阵
    # 与参数面还原只有这三套能拦——不注册进来，python run_tests.py 拦不住
    # （与上方 r4-*/fts-* 条目同款理由：契约测试必须入组，全量门才拦得住）。
    ("serve", [PY, str(REPO / "tests" / "test_serve.py")], REPO, 300),
    ("inject-tiers", [PY, str(REPO / "tests" / "test_inject_tiers.py")], REPO, 300),
    ("recipe", [PY, str(REPO / "tests" / "test_recipe.py")], REPO, 300),
    # PII 双面防护契约（M5-G1-1/2 评审必改补钉）：写入面拒收（deposit/integrate、
    # quarantine 留账、指纹幂等/OSError 回执）与注入面掩码网关（inject + 全
    # wire 面 catalog/search/load、V4 前缀封存稳定、v2 七族真阳真阴）只有这套
    # 能拦——未注册进 GROUPS 时全量门绿不含该文件，机制钉子只在有人记得
    # 手跑时才执行（S18-a 实证：python -I run_tests.py -k pii 报 0 组匹配；
    # 组数口径以 GROUPS 实数为准，本注释不落具体数字——落地即过时（2026-12-01
    # 评审必改④），原注「全量 33/33 绿」是旧树组数的过时基线，勿再引用）。
    # 与上方 r4-*/fts-* 条目同款理由：契约测试必须入组，全量门才拦得住。
    ("pii-planes", [PY, str(REPO / "tests" / "test_pii_planes.py")], REPO, 300),
    # vault 根模式契约（M5-G2-1）：store 写读挂点透明（密文落盘明文进内存）、
    # 错误密钥拒读/损坏清单、无 extra fail-closed、密钥 0600、git 受限声明、
    # recover 演练与 vault 根并发不丢行只有这套能拦——未注册进 GROUPS 时全量
    # 门跑不到（与 pii-planes 同款 S18-a 教训：契约测试必须入组）。
    ("vault", [PY, str(REPO / "tests" / "test_vault.py")], REPO, 300),
    # keyring / crypto-shred 契约（M5-G2-2）：per-item 密钥 sealing、真擦除
    # （全根钥材料扫描零命中）、tombstone 账面永留、shred 幂等收敛、memories/
    # 文件集销毁前后一致——最后这条恰是 test_core unlink 红线例外的补偿断言
    # （红线例外先行、护栏未入闸 = 门禁缺口，2026-11-19 评审必改 4）。
    ("crypto-shred", [PY, str(REPO / "tests" / "test_crypto_shred.py")], REPO, 300),
    # 哈希链审计账契约（M5-G3-1）：凡 ledger.log 落账必入链（账行/链行同事务
    # 同生同死）、翻转必红三形（账行改/链值改/账行删）、rebase 注记、fail-open
    # 不炸账写只有这套能拦——不注册进来，python run_tests.py 拦不住链口径漂移
    # （与上方 vault/crypto-shred 条目同款理由：契约测试必须入组，全量门才拦得住）。
    ("ledger-chain", [PY, str(REPO / "tests" / "test_ledger_chain.py")], REPO, 300),
    # WAL 意图账契约（M5-G3-2）：先日志后执行两段崩溃窗（真进程 os._exit(67)
    # 注入）零丢失、幂等键三向 fail-closed、replay lossy 降级不外抛只有这套
    # 能拦（真子进程注入 ~10s）——同上：契约测试必须入组，全量门才拦得住。
    ("wal", [PY, str(REPO / "tests" / "test_wal.py")], REPO, 300),
    # backup/restore 恢复演练契约（M5-G3-3）：restore 后 diff 为空、manifest
    # 越界/盘符段/reparse 目标 fail-closed 零写入、IO 失败收回执与快照轮转
    # 只有这套能拦——同上：契约测试必须入组，全量门才拦得住。
    ("backup", [PY, str(REPO / "tests" / "test_backup.py")], REPO, 300),
    # root registry / 隔离矩阵 / 泄漏矩阵契约（M5-G4-1/2）：启动校验器四类
    # 损毁必拒启（含 schema 等值洞与拒启阀 wal-replay/执行器钉子）、圈域授权
    # 135 格矩阵、三租户泄漏矩阵=0 只有这三套能拦——本组交付时漏注册（评审
    # 必改 2026-11-21：grep 实证三套测试单跑全绿但全量门拦不住其回归，与
    # pii-planes 同款 S18-a 教训：契约测试必须入组，全量门才拦得住）。
    # ⑮ 尾隔离 bench（evals/tenancy.py）**不在此列**：它是出数 bench 不是
    # 契约测试，方差敏感（多轮中位判据）且全量门内跑会拖长时长——运行面归
    # 属在 CHANGELOG 登记（python evals/tenancy.py 直跑出数，receipts 留痕）。
    ("root-registry", [PY, str(REPO / "tests" / "test_root_registry.py")], REPO, 300),
    ("isolation-matrix", [PY, str(REPO / "tests" / "test_isolation_matrix.py")], REPO, 600),
    ("leak-matrix", [PY, str(REPO / "tests" / "test_leak_matrix.py")], REPO, 600),
    # C7 可携带契约（M5 收口批）：eco-bundle 开放格式导出（secrets 置 null/
    # quarantine 不出包）、三边界校验（手植坏包逐景拒载）、导入走门①
    # （provenance 随行/l1 不投）、vault 交叉透明（密文根导出读回明文）——
    # bundle 机制钉子只有这套能拦；不注册进来全量门跑不到（同上：契约测试
    # 必须入组，全量门才拦得住）。
    ("bundle", [PY, str(REPO / "tests" / "test_bundle.py")], REPO, 300),
    # git 时间旅行契约（M6-G1-1，评审必改 2026-11-21）：auto_commit 账行
    # ref↔HEAD 映射、travel 逐位一致/脏树拒绝零突变、vault GIT_RESTRICTED
    # 炸响、只读根全阀拒绝（checkout+back 透传）、commit pathspec 快照面、
    # _log_commit fail-open 只有这套能拦——本组交付时漏注册（评审实证
    # -k gitops 0 组匹配），test_core 红线例外（gitops f.unlink）引用的补偿
    # 断言（tree_state 对账/B3 清账）全量门就跑不到（与 pii-planes/
    # root-registry 同款 S18-a 教训：契约测试必须入组，全量门才拦得住）。
    ("gitops", [PY, str(REPO / "tests" / "test_gitops.py")], REPO, 300),
    # 虚拟视图契约（M6-G1-2）：ls/tree/read/grep golden 逐字节、rebuild 逐位
    # 一致、路径 fail-closed、vault 透明读与错钥 unreadable 可见（H2，含
    # 嵌套 errors 行全虚拟路径）只有这套能拦——同上：契约测试必须入组，
    # 全量门才拦得住。
    ("vfs", [PY, str(REPO / "tests" / "test_vfs.py")], REPO, 300),
    # 联邦同步契约（M6-G2-1，收口评审必改 2026-11-22）：双克隆推拉闭环、
    # 字段级三路合并断言、冲突入隔离、quarantine C2 不出快照面、恶意远端
    # 树名词法闸（../、win32 反斜杠段、三级 .. 出根、quarantine stem 逃逸）
    # 只有这套能拦——本组交付时漏注册（评审实证 -k federation 0 组匹配，
    # gitops/vfs 刚按上轮评审补注册而同批新文件重犯，S18-a 教训：契约测试
    # 必须入组，全量门才拦得住）。
    ("federation", [PY, str(REPO / "tests" / "test_federation.py")], REPO, 300),
    # ⑳/㊸ 导入器契约（M6-G2-3，收口评审必改）：.af fixture 导入行形/
    # secrets 硬闸整体拒载/注入零容忍/license↔M0 审计表互钉/上一 MINOR
    # 回归闸（semver 演进契约）只有这套能拦——同上：契约测试必须入组，
    # 全量门才拦得住。
    ("importers", [PY, str(REPO / "tests" / "test_importers.py")], REPO, 300),
    # M4 协调原语契约（M4-G1/G2）：handoff 四步 claim-once、coord 四原语
    # 四场景套、工具面 ≤15 三张面表互钉与 --help golden 只有这三套能拦——
    # 不注册进来，python run_tests.py 拦不住（与上方 r4-*/eval-* 条目同款
    # 理由：契约测试必须入组，全量门才拦得住）。
    ("handoff", [PY, str(REPO / "tests" / "test_handoff.py")], REPO, 300),
    ("coord", [PY, str(REPO / "tests" / "test_coord.py")], REPO, 300),
    ("tool-surface", [PY, str(REPO / "tests" / "test_tool_surface.py")], REPO, 300),
    ("equiv", [PY, str(REPO / "tests" / "test_scanner_equivalence.py")], REPO, 300),
    ("concurrency", [PY, str(REPO / "tests" / "test_concurrency.py")], REPO, 300),
    ("stability", [PY, str(REPO / "tests" / "test_stability.py")], REPO, 900),
    ("mutation", [PY, str(REPO / "tests" / "test_mutation.py")], REPO, 1800),
    # 评测 harness 契约（M0-G1）：schema/registry 漂移只有这两套能拦，必须随
    # 全量门跑——不注册进来，python run_tests.py 就拦不住契约漂移。
    ("eval-receipts", [PY, str(REPO / "tests" / "test_eval_receipts.py")], REPO, 300),
    ("eval-registry", [PY, str(REPO / "tests" / "test_eval_registry.py")], REPO, 300),
    # eval harness 判定/分发契约（M0-G1 评审必改补钉）：判定原语（covered/
    # hit_in_top/abstained）、种子幂等、外部分发拒绝矩阵、SEARCH_BACKEND env
    # 红线——评测核此前零测试面，JUDGE_VERSION 口径漂移只有这套拦（与上方
    # eval-* 条目同款理由：契约测试必须入组，全量门才拦得住）。
    ("eval-harness", [PY, str(REPO / "tests" / "test_eval_harness.py")], REPO, 300),
    # ⑱ A/B 框架面契约（M4-G3 评审必改补钉）：evaluate_ab 判据边界（Δpp 恰
    # +15 / token 比恰 0.70 / 1/6 未取整原值边界）与 run() pin 门两个方向
    # （非 pinned 必红 + trial_run=true，其余判据全绿也不放行）——阈值被人
    # 改动或取整回潮时只有这套翻红；不注册进来，python run_tests.py 拦不住
    # 判据漂移（与上方 eval-* 条目同款理由：契约测试必须入组，全量门才拦得住）。
    ("eval-ab-agent", [PY, str(REPO / "tests" / "test_ab_agent.py")], REPO, 300),
    # 冻结协议契约（M0-G2-3）：manifest 装配/幂等/漂移判据只有这套能拦。
    ("eval-freeze", [PY, str(REPO / "tests" / "test_freeze_manifest.py")], REPO, 300),
    # 真实树冻结对账（M4-G3 评审必改）：test_freeze_manifest 只在临时目录测
    # 协议机制，真实树的 manifest ↔ 磁盘语料漂移（曾因 CRLF 磁盘字节上算出
    # 的旧 manifest 自提交起即假）只有 --check 对真实 corpora/ 跑才拦得住——
    # 不注册进来，全量门照样绿（与上方 eval-* 条目同款理由）。
    ("freeze-check", [PY, str(REPO / "evals" / "freeze.py"), "--check"], REPO, 120),
    # 二批 pinned + 回写队列断言（M0-G2-2）：--check 离线，UNAVAILABLE ↔
    # writeback_queue.jsonl ↔ audit_batch2.md ↔ evals/receipts.DATASETS
    # 四处一致性漂移必红。exit 2=数据未下载（新克隆先跑一次下载）同样拦——
    # 门要的是「语料在位且账平」。
    ("eval-batch2", [PY, str(REPO / "evals" / "datasets" / "fetch_batch2.py"), "--check"],
     REPO, 120),
    # 一批 pinned（M0-G2-1）：--check 离线，2/2 sha256 + 审计表↔PINNED 逐行断言
    # （执行抄本↔判定源漂移必红；评审必改：该断言此前只有手工 --check 才跑，
    # 全量门拦不住批1 漂移，与批2 口径不对称）。exit 2=数据未下载（新克隆先跑
    # 一次下载）同样拦——门要的是「语料在位且账平」，与 eval-batch2 同款。
    ("eval-batch1-longmemeval",
     [PY, str(REPO / "evals" / "datasets" / "fetch_longmemeval.py"), "--check"],
     REPO, 120),
    ("eval-batch1-halumem",
     [PY, str(REPO / "evals" / "datasets" / "fetch_halumem.py"), "--check"],
     REPO, 120),
    # 一批 V2 pinned（2026-11-14 回写）：--check 离线，3/3 sha256 + §2↔PINS/
    # PIN_SIZES 双向断言——不注册进来，单方改 audit_batch1.md §2 或本侧抄本，
    # 全量门仍全绿（同 eval-batch1 注册时自己写的理由，评审必改）。脚本路径形
    # 可过 runner 的 cmd[1] 文件预检（-m 形会被 S18-b 判「文件不存在」红掉）；
    # 脚本直跑能活靠 longmemeval_v2.py 自己把 REPO 补进了 sys.path。exit 2=
    # 数据未下载同样拦（门要的是「语料在位且账平」，与 eval-batch1 两行同款）。
    ("eval-batch1-v2", [PY, str(REPO / "evals" / "longmemeval_v2.py"), "--check"],
     REPO, 120),
    # ㊵ 团队冷启动 eval（M6-G2-4，收口评审必改）：--suite bootstrap 分发
    #（tools/eval.py._EXTERNAL_SUITE_MODULES 的 registry ㊵ 正名命令）——自举
    # bench+pack roundtrip 的判据账只有真跑才翻牌；不注册进来，判据漂移
    # （ingest 账平/hit@5/pack 三段账平）全量门拦不住（同 eval-* 条目理由）。
    # 回执落 evals/receipts/（gitignore 面），轮换窗口套件自管（50 keep）。
    ("eval-bootstrap", [PY, str(REPO / "tools" / "eval.py"),
                        "--suite", "bootstrap"], REPO, 600),
    # ⑬/㊼ 判据套件（M7-G1-1/2，评审必改 2026-11-22）：--suite skills /
    # --suite curriculum 分发（tools/eval.py._EXTERNAL_SUITE_MODULES 的
    # registry ⑬/㊼ 正名命令）——蒸馏 P/R、重放降幅、闭合率等验收判据只有
    # 真跑才翻牌，判据漂移全量门拦不住（同上方 eval-bootstrap 条目理由）。
    # 两套件交付时未注册（skills 侧 ⑬ CHANGELOG 条目有「缓注册随批登记」
    # 声明属显式留账，curriculum 侧连声明都缺），-k skills/-k curriculum
    # 实证 0 组匹配——S18-a「契约测试必须入组」第三次重犯，本批按评审必改
    # 条目补注册（注册授权=该条目本身）。判据未达时套件 criteria.passed=
    # False → exit 1（分发出口据此置败，全量门拦得住挂账虚报）；回执落
    # evals/receipts/（gitignore 面），轮换窗口套件自管（50 keep）。
    ("eval-skills", [PY, str(REPO / "tools" / "eval.py"),
                     "--suite", "skills"], REPO, 600),
    ("eval-curriculum", [PY, str(REPO / "tools" / "eval.py"),
                         "--suite", "curriculum"], REPO, 600),
    # ⑭/㊷/㊻ 判据套件（M7-G2 评审必改，2026-11-23）：--suite persona /
    # --suite instinct / --suite poignancy 分发（tools/eval.py.
    # _EXTERNAL_SUITE_MODULES 的 registry ⑭/㊷/㊻ 正名命令）——三套判据
    # （p50 ≤50ms、Δ≥+15pp、ECE<0.1、Δ≥+10pp、QA≥0.9、矩阵 golden+敏感性
    # 扫描）此前只能手跑，判据漂移全量门拦不住。三套件交付时均未注册
    # （㊷ 条目有「随接线批或评审必改登记」留账、⑭/㊻ 连声明都缺）——
    # S18-a「契约测试必须入组」第 4 次重犯，本批按评审必改条目补注册
    # （注册授权=该条目本身，eval-skills/eval-curriculum 同款先例）。判据
    # 未达时套件 criteria.passed=False → exit 1；回执落 evals/receipts/
    # （gitignore 面），轮换窗口套件自管（50 keep）。
    ("eval-persona", [PY, str(REPO / "tools" / "eval.py"),
                      "--suite", "persona"], REPO, 600),
    ("eval-instinct", [PY, str(REPO / "tools" / "eval.py"),
                       "--suite", "instinct"], REPO, 600),
    ("eval-poignancy", [PY, str(REPO / "tools" / "eval.py"),
                        "--suite", "poignancy"], REPO, 600),
    # ⑫/㊳ 判据套件（M7-G3 评审必改，2026-11-23）：--suite multimodal /
    # --suite screenqa 分发（tools/eval.py._EXTERNAL_SUITE_MODULES 的
    # registry ⑫/㊳ 正名命令）——caption hit@1、六模态 roundtrip、屏幕
    # qa_accuracy 等验收判据此前只能手跑，判据漂移全量门拦不住。两套件
    # 交付时均未注册，-k multimodal/-k screenqa 实证 0 组匹配——S18-a
    # 「契约测试必须入组」第 5 次重犯（本批 diff 刚给 6 套补注册并自记
    # 第 4 次），本批按评审必改条目补注册（注册授权=该条目本身，
    # eval-skills/eval-curriculum/eval-persona 三代同款先例）。判据未达时
    # 套件 criteria.passed=False → exit 1；回执落 evals/receipts/
    # （gitignore 面），轮换窗口套件自管（50 keep）。
    ("eval-multimodal", [PY, str(REPO / "tools" / "eval.py"),
                         "--suite", "multimodal"], REPO, 600),
    ("eval-screenqa", [PY, str(REPO / "tools" / "eval.py"),
                       "--suite", "screenqa"], REPO, 600),
    # ㊲ 判据套件（M8-G1 第3轮评审必改，2026-11-25）：--suite evolve 分发
    # （tools/eval.py._EXTERNAL_SUITE_MODULES 的 registry ㊲ 正名命令）——
    # train recall 增益/held-out 零回归/propose-only 默认/五步账行全套验收
    # 判据此前只能手跑（M8-G1 落库批与第 2 轮评审批两窗 -k eval-evolve
    # 实证 0 组匹配），train recall 增益判据漂移全量门拦不住——S18-a
    # 「契约/判据测试必须入组」家族敞口（同批 eval-* 十二套件先例，本批
    # 按评审必改条目补注册，注册授权=该条目本身）。判据未达时套件
    # criteria.passed=False → exit 1；回执落 evals/receipts/（gitignore
    # 面），轮换窗口套件自管（50 keep）。
    ("eval-evolve", [PY, str(REPO / "tools" / "eval.py"),
                     "--suite", "evolve"], REPO, 600),
    # ㉛/㊺/㊶ 判据套件（M7-G4 评审必改，2026-11-24）：--suite model-tiers /
    # --suite xafs / --suite multilingual 分发（tools/eval.py.
    # _EXTERNAL_SUITE_MODULES 的 registry ㉛/㊺/㊶ 正名命令）——三档对照表、
    # xAFS ≥6× token 效率、三语 recall 保留等验收判据此前只能手跑，判据漂移
    # 全量门拦不住。三套件交付时均未注册（-k model-tiers/-k xafs/
    # -k multilingual 实证 0 组匹配）——S18-a「契约测试必须入组」第 6 次
    # 重犯（同批 diff 自记教训五次仍重犯），本批按评审必改条目补注册（注册
    # 授权=该条目本身，eval-multimodal 等四代同款先例）。判据未达时套件
    # criteria.passed=False → exit 1；回执落 evals/receipts/（gitignore 面），
    # 轮换窗口套件自管（50 keep）。
    ("eval-model-tiers", [PY, str(REPO / "tools" / "eval.py"),
                          "--suite", "model-tiers"], REPO, 600),
    ("eval-xafs", [PY, str(REPO / "tools" / "eval.py"),
                   "--suite", "xafs"], REPO, 600),
    ("eval-multilingual", [PY, str(REPO / "tools" / "eval.py"),
                           "--suite", "multilingual"], REPO, 600),
    # ⑬/㊼ 机制契约（M7-G1 第2次评审必改，2026-11-23）：id 形状闸/damaged
    # 可见性/键注入防线/数值容错/只读阀/写者锁（skills）与三源探测/
    # handoff_available 可见位/evidence 截断/连接账/generate 幂等+锁
    # （curriculum）只有这两套能拦——此前 tests/ 对 skills/curriculum/
    # extract_tool_trace 零引用（grep 实证），防御面全裸（S18-a「契约测试
    # 必须入组」同族敞口，本批按评审必改条目补注册）。
    ("skills", [PY, str(REPO / "tests" / "test_skills.py")], REPO, 300),
    ("curriculum", [PY, str(REPO / "tests" / "test_curriculum.py")], REPO, 300),
    # ⑭/㊻ 机制契约（M7-G2 评审必改，2026-11-23）：assign_root 只读阀/
    # 写者锁/部分账回执/幂等（poignancy）与 review 写者锁/幂等判据全文
    # 相等/gate1 UPDATE 归属变更通道/冷重建 timeline 延续/晋升账前缀边界
    # （persona）只有这两套能拦——此前 tests/ 对 persona/poignancy 零引用
    # （grep 实证），防御面全裸（与上方 skills/curriculum 同族敞口，本批
    # 按评审必改条目补注册）。
    ("persona", [PY, str(REPO / "tests" / "test_persona.py")], REPO, 300),
    ("poignancy", [PY, str(REPO / "tests" / "test_poignancy.py")], REPO, 300),
    # ㊷ 机制契约（M7-G2 第2轮评审必改，2026-11-23）：伪造 id（../../x 合法
    # schema 文件）写面拒写/读面拦载的负面探针、miss 信号 ts=注入锚点口径
    # （calibrate 分桶两段独立）、两臂对零事件会话同形（observe anchor）、
    # session_start 读面 statement 单行化——instinct 此前是三件中唯一无
    # tests/ 钉的（S18-a 同族敞口，本批按评审必改条目补注册）。
    ("instinct", [PY, str(REPO / "tests" / "test_instinct.py")], REPO, 300),
    # ⑫/㊳ 机制契约（M7-G3 评审必改，2026-11-23）：只读阀/未知模态 exit 5/
    # pii·scope 阀在 FTS 直插面同形/caption 列写入与 reindex 再投影/复活与
    # 保留期双面账行/孤儿与 fts 词面清理（attachment），写序孤儿帧/清理异常
    # 契约/fid 形状闸/enabled OSError 收敛（screenforensics）只有这两套能拦
    # ——此前 tests/ 对 attachment.py/screenforensics.py 零引用（grep 实证，
    # 仅 test_core.py unlink 白名单注释命中），防御面全裸（S18-a 同族敞口，
    # 本批按评审必改条目补注册）。
    ("attachment", [PY, str(REPO / "tests" / "test_attachment.py")], REPO, 300),
    ("screenforensics", [PY, str(REPO / "tests" / "test_screenforensics.py")],
     REPO, 300),
    # ㉛/㊺ 机制契约（M7-G4 评审必改，2026-11-24）：id 形状闸/损坏拒装/license
    # 审计 fail-closed/tier 锁定闸/pull 幂等与失败路零残留/写者锁（models），
    # 掩码网关/ls·tree·read·grep 路由联动 golden/只读阀/坏声明面拒载（views）
    # 只有这两套能拦——此前 tests/ 对 models.py/views.py 零引用（grep 实证，
    # 仅 test_core.py unlink 白名单注释命中 models.py），防御面全裸（S18-a
    # 「契约测试必须入组」同族敞口，本批按评审必改条目补注册）。同批三套
    # 判据套件（㉛/㊺/㊶）随 eval-model-tiers/eval-xafs/eval-multilingual
    # 一并入组（见上方 eval-multimodal 后的条目）。
    ("models", [PY, str(REPO / "tests" / "test_models.py")], REPO, 300),
    ("views", [PY, str(REPO / "tests" / "test_views.py")], REPO, 300),
    # bench 护栏 2×（M0-G3-2）：基线/护栏判据漂移只有这套能拦——ms<0 失败行、
    # 超 2× 基线+slack、实测行在基线无对应行（新 target 未同步扩基线）都必红；
    # 不注册进来，python run_tests.py 拦不住基线与护栏漂移（护栏只能靠手工跑）。
    # timeout 300→900（2026-11-20 评审必改 3）：默认实跑档扩入 circles/gate1
    # 三破线行（原 3 微基准档放行了行级红与全绿并存；全量 live 档 442.8s 本
    # 就超 300 组超时被杀——两道防线同时失守的机制缺口）。
    ("bench-guardrail", [PY, str(REPO / "tests" / "test_bench_guardrail.py")], REPO, 900),
    # M8-G1 三机制契约（M8-G1 第1轮评审必改，2026-11-24）：SLO 违反必红/
    # 遍历对账/无库根降级（slo）、三态断言/成本落账/坏条目带 note（routes）、
    # 夹界去噪/写回 diff 测试/propose-only 默认阀/账面裁定（evolve_config）
    # 只有这三套能拦——此前 tests/ 对 slo.py/routes.py/evolve_config.py 零
    # 引用（grep 实证），防御面全裸（S18-a「契约测试必须入组」同族敞口，
    # 本组第 7 次重犯，本批按评审必改条目补注册）。
    ("slo", [PY, str(REPO / "tests" / "test_slo_contract.py")], REPO, 300),
    ("routes", [PY, str(REPO / "tests" / "test_routes.py")], REPO, 300),
    # timeout 300→900（2026-11-29 组闸门：evolve-config 全量门 >300s 超时一次，
    # 而同轮 bench-guardrail 88.2s 组绿=机器不在慢窗）：本组热态实测 5.8s/32 测
    # （独立单文件/runner -k/前置组切片三处复测同值），代码面全部有界等待
    # （git 60s/次预算 gitops.py GIT_TIMEOUT、append 锁 30s deadline paths.py
    # _append_lock、sqlite busy_timeout 15s）——>300s 只能是有界调用链在机器
    # 瞬态（git spawn 链逐次烧 60s 预算）下的慢化，不是代码红。300s 预算把
    # 这种链拦死在「超时+杀进程」，既不给绿也不给真实红栈——900 对齐
    # bench-guardrail 先例（2026-11-20 评审必改 3 同款理由：护栏要的是判定，
    # 不是炸在超时）。
    ("evolve-config", [PY, str(REPO / "tests" / "test_evolve_config.py")], REPO, 900),
    # M8-G2 四机制契约（M8-G2 评审必改，2026-11-25）：patch 四级生命周期
    # （分级校验/DSL 白名单/L4 隔离电池/红线防御）、patch_ci 隔离执行器
    # （红线五禁令/隔离跑套/apply+自动回滚）、review inbox（CAS/terminal/
    # 高危人审/延迟窗/patch-only 生效契约）只有这三套能拦——此前 tests/
    # 对 patch.py/patch_ci.py/review.py 有契约测试但零注册（`python
    # run_tests.py -k patch`/`-k review` 实证 0 组匹配），防御面全裸——
    # S18-a「契约测试必须入组」第 8 次重犯，本批按评审必改条目补注册
    # （注册授权=该条目本身，evolve-config 三组同款先例）。
    ("patch", [PY, str(REPO / "tests" / "test_patch.py")], REPO, 300),
    ("patch-ci", [PY, str(REPO / "tests" / "test_patch_ci.py")], REPO, 300),
    ("review", [PY, str(REPO / "tests" / "test_review.py")], REPO, 300),
    # ㊹ 判据套件（M8-G2 评审必改，2026-11-25，同上方四组）：--suite
    # selfimprove 分发（tools/eval.py._EXTERNAL_SUITE_MODULES 的 registry ㊹
    # 正名命令）——N≥10 种子任务 ≥70% 接受率、红线零违例、对抗补丁必拒
    # 留账、propose-only 默认、自动回滚演示全套验收判据此前只能手跑。
    # 判据未达时套件 criteria.passed=False → exit 1；回执落 evals/receipts/
    # （gitignore 面），轮换窗口套件自管（50 keep）。
    ("eval-selfimprove", [PY, str(REPO / "tools" / "eval.py"),
                          "--suite", "selfimprove"], REPO, 600),
    # Prometheus 端点契约（M8-G3-3，2026-11-26 评审必改）：/metrics 格式校验
    # （自写 exposition v0.0.4 语法校验器）/账实同向对表（C2）/fail-open 降级
    # （无库只剩 eco_ledger_up=0）/Host 阀对 GET 同样生效/默认不挂（--metrics
    # 才有）只有这套能拦——同批 slo/routes 均已入组、独漏 metrics（实跑
    # `python run_tests.py -k metrics` 报 0 组匹配），S18-a「契约测试必须
    # 入组」第 9 次重犯，本批按评审必改条目补注册（授权=该条目本身）。
    ("metrics", [PY, str(REPO / "tests" / "test_metrics.py")], REPO, 300),
    # M8-G4 三件验收工具（评审必改 2026-11-27）：冒烟矩阵（9 宿主形态+zipapp/
    # pip-editable 两判据行，㉕）、QUICKSTART 机器自验（三段：journey 计时/
    # 错误码 golden/帮助分层快照）、zipapp 构建+import 校验+冷启动判据——
    # 三件是发版门的自证面，交付时未注册（`python run_tests.py -k smoke`/
    # `-k quickstart`/`-k zipapp` 实证 0 组匹配），S18-a「契约/判据测试必须
    # 入组」第 10 次重犯敞口，本批按评审必改条目补注册（注册授权=该条目
    # 本身，metrics 等 9 代先例）。超时给足：smoke 含 venv+pip install -e .
    # 装机面，quickstart 含 clone+install 装机面（慢机慢盘，同 pip-editable
    # 的 PIP_TIMEOUT_S 口径）。
    ("smoke-matrix", [PY, str(REPO / "tools" / "smoke_matrix.py")], REPO, 900),
    ("quickstart-check", [PY, str(REPO / "tools" / "quickstart_check.py")],
     REPO, 600),
    ("build-zipapp", [PY, str(REPO / "tools" / "build_zipapp.py")], REPO, 300),
    # M9-G1 技能健康对账契约（评审必改 2026-11-27）：效用三因子/stale 判定/
    # 幂等 diff/窗口边界与 ts 归一收口（skill_health 机制层）、注册位/增量
    # 触发/lease 防并发/kill 续跑（skill-health 注册面）、五作业名单钉子
    # （dream 契约面——M9-G1-2 注册制「不翻钉」论证所依赖的钉子）只有这三
    # 套能拦——三文件此前均未注册（grep -n 'test_skill_health\|test_dream'
    # run_tests.py 空命中），S18-a「契约测试必须入组」第 11 次重犯，本批
    # 按评审必改条目补注册（注册授权=该条目本身，metrics 等 10 代先例）。
    ("skill-health", [PY, str(REPO / "tests" / "test_skill_health.py")], REPO, 300),
    ("skill-health-registry",
     [PY, str(REPO / "tests" / "test_skill_health_registry.py")], REPO, 300),
    ("dream", [PY, str(REPO / "tests" / "test_dream.py")], REPO, 300),
    # M9-G2 技能翻新三叉契约（M9-G2-3 文档与注册收口，2026-11-28）：①redistill
    # 归档+supersede 账行/幂等零写/无漂移与 verify 闸跳过/只读阀+写者锁、
    # ②revise 提案零状态变更+不堆叠+中断续收敛、③retire 零采纳 evicted 搬档
    # +poignancy 保护+pending 避让+判据 fail-closed+revive 复活回环/id 形状闸、
    # run 三叉编排与 stale 面空库，只有这套能拦——交付方 skill_refresh.py
    # docstring 已知边界明言「run_tests.py 不在本项 files[]、注册随批」，本组
    # 注册即本工作项（M9-G2-3）的授权面（skill-health/skill-health-registry
    # 同族位置，metrics 等 11 代先例；S18-a：契约测试必须入组，全量门才拦得住）。
    ("skill-refresh", [PY, str(REPO / "tests" / "test_skill_refresh.py")], REPO, 300),
    # ⑬续 量化门判据套件（M9-G2 组修批评审必改，2026-11-28）：--suite
    # skill-refresh 分发（tools/eval.py._EXTERNAL_SUITE_MODULES 的 ⑬续 正名
    # 命令）——漂移劣化 ≥20%/翻新回落 ±10% 且成功率不降/退役零误杀/幂等
    # diff 空/崩溃注入可续跑七判据此前只能手跑（M9-G2-2 交付时「套件未注册」
    # 显式留账随接线批），判据漂移全量门拦不住——S18-a「契约/判据测试必须
    # 入组」家族敞口（本批按评审必改条目补注册，注册授权=该条目本身，
    # eval-skills/eval-persona 等十二套件同款先例）。判据未达时套件
    # criteria.passed=False → exit 1（分发出口据此置败）；回执落
    # evals/receipts/（gitignore 面），轮换窗口套件自管（50 keep）。
    ("eval-skill-refresh", [PY, str(REPO / "tools" / "eval.py"),
                            "--suite", "skill-refresh"], REPO, 600),
    # M2-G1 两面契约（M2-G1 组修批评审必改，2026-11-30）：rel 双时态图（五边
    # 触发器产边/账行重放逐位一致/双时态三列语义钉/true_at 有效时间轴）与
    # 记忆海（零并行存储/is_sea 双钉/海不进 catalog universe/sink·bring_up
    # 移动非复制）只有这两套能拦——交付组提交 9234785 未注册（`-k rel`/
    # `-k sea` 实证 0 组匹配，而该提交组闸门声明「全量+契约 过」：声明与
    # 实际执行面不符的未申报敞口），S18-a「契约测试必须入组」第 12 次重犯，
    # 本批按评审必改条目补注册（注册授权=该条目本身，skill-refresh 等
    # 11 代先例）。
    ("rel-bi-temporal", [PY, str(REPO / "tests" / "test_rel_bi_temporal.py")], REPO, 300),
    ("sea", [PY, str(REPO / "tests" / "test_sea.py")], REPO, 300),
    # M2-G2 两面契约（M2-G2 组修批评审必改，2026-11-30）：PPR graph-deep 深检索
    # 配方（局部性/确定性/scope 宇宙/superseded 边不遍历/limit≤0 空/fail-open
    # 账面/deep 缓存/预算硬闸）与 ③ 双对照判据套件（--suite multihop 分发，
    # tools/eval.py._EXTERNAL_SUITE_MODULES 的 registry ③ 正名命令：vs dense/
    # vs BM25-only 双对照、时点断言、trace e2e、双延迟判据）只有这两套能拦——
    # 交付组提交 34f1a22 均未注册（`-k graph`/`-k multihop` 实证 0 组匹配，
    # tools/eval.py 分发注册 ≠ 全量门注册，而该提交组闸门声明「全量+契约 过」），
    # S18-a「契约/判据测试必须入组」第 13 次重犯，本批按评审必改条目补注册
    # （注册授权=该条目本身，rel-bi-temporal/sea 同组同款先例）。判据未达时
    # 套件 criteria.passed=False → exit 1；回执落 evals/receipts/（gitignore
    # 面），轮换窗口套件自管（50 keep）。
    ("graph-deep", [PY, str(REPO / "tests" / "test_graph_deep.py")], REPO, 300),
    ("eval-multihop", [PY, str(REPO / "tools" / "eval.py"),
                       "--suite", "multihop"], REPO, 600),
    # M2-G3 两面判据套件（组修批评审必改，2026-11-30）：① blast-closure/2
    #（--suite blast-radius 分发 evals/blast.py，GOLDEN_CLOSURE/GOLDEN_REPORT
    # 金标闭包 + 重物化 e2e）与 ② sea-ablation-on-off/1（--suite sea-ablation
    # 分发 evals/sea_ablation.py，Δrecall@5≥+50pp 开关对照）只有这两套能拦
    # ——交付组提交均未注册（`-k blast`/`-k sea-ablation` 实证 0 组匹配，
    # tools/eval.py 分发注册 ≠ 全量门注册，判据/阈值漂移全量门拦不住），而
    # 组闸门声明「全量+契约 过」，S18-a「判据测试必须入组」第 14 次重犯，
    # 本批按评审必改条目补注册（注册授权=该条目本身，eval-multihop 同款
    # 先例）。判据未达时套件 criteria.passed=False → exit 1；回执落
    # evals/receipts/（gitignore 面），轮换窗口套件自管（50 keep，按套件
    # 前缀收窄）。
    ("eval-blast", [PY, str(REPO / "tools" / "eval.py"),
                    "--suite", "blast-radius"], REPO, 600),
    ("eval-sea-ablation", [PY, str(REPO / "tools" / "eval.py"),
                           "--suite", "sea-ablation"], REPO, 600),
    # sea-ablation 不落 evals/registry.json 维度行（2026-11-30 评审登记的显式
    # 搁置，非静默缺席）：蓝图 §9 r3 无此维，恰 47 维是冻结对账面
    # （registry.validate+test_eval_registry 拦增删维，落行=解冻）——待蓝图
    # 升级批次合轴；evals/registry.json note 字段同款留账。
    # GROUPS 注册面 × git 索引对账钉（2026-12-01 评审必改①建议项）：任何注册
    # 组引用的 tests/*.py 未入库即红——「注册先行、判据面滞留 ??」同型债
    # （test_metrics.py 先例：fresh-clone 树必走 689-693 env_missing）在门内
    # 拦截，不再靠评审 clone 探针事后发现（人扫曾漏数 8 实为 13）。
    ("groups-integrity",
     [PY, str(REPO / "tests" / "test_groups_integrity.py")], REPO, 120),
    # 观测舱三组（M8-G3 组修评审必改 2026-12-02：本门此前无任何 gui 组——
    # GUI 验收面全量门重放覆盖不到，观测舱回归只有人肉记得手跑时才拦得住）。
    # 跨仓注册，锚 COMPANION 真源仓；与该仓 core/run_tests.py 的同名三组同
    # 命令同超时（runner 一组一命令，-k gui 一并命中）。文件缺失/没有 node
    # 走上方 S18-b/S18-c 拦截=红不是跳过；D-only fresh clone 没有 companion
    # 检出时同样红——门里挂着覆盖不到的注册面是假覆盖，这正是本批要堵的洞。
    ("gui-logs", [PY, str(COMPANION / "tests" / "test_gui_logs_anchor.py")],
     COMPANION, 300),
    ("gui-views", ["node", str(COMPANION / "integrations" / "gui-v3" /
                               "tests" / "test_views_contract.mjs")],
     COMPANION / "integrations" / "gui-v3", 600),
    ("gui-perf", ["node", str(COMPANION / "integrations" / "gui-v3" /
                              "tests" / "test_perf_budget.mjs")],
     COMPANION / "integrations" / "gui-v3", 900),
    # M3/M4 时代五组孤儿契约测试注册（M8-G4-1 第 5 轮裁决 C 案，2026-12-02）：
    # 五文件均已入库（tests/ 下 TRACKED、pytest collect 一直计入）而 GROUPS
    # 零注册——「collect 与执行面两本账」的盲区病：全量门执行面从来跑不到
    # 这 71 测（S18-a「契约测试必须入组」家族的存量敞口，五文件判据面归属
    # 各自原组 M3-G1-3/M3-G2-1/M3-G3-1/M3-G3-3/M4-G1-2；escalate 裁决
    # 2026-12-02：C 案注册落本文件数据段=本工作项动面，红了如实上报修复，
    # 不许为绿改测试或摘除注册）。注册前单跑实测 71/71 绿（claim-once 21/
    # contradiction 28/decay 6/dedup 3/tier-accounting 13）。
    ("claim-once", [PY, str(REPO / "tests" / "test_claim_once.py")], REPO, 300),
    ("contradiction", [PY, str(REPO / "tests" / "test_contradiction.py")], REPO, 300),
    ("decay", [PY, str(REPO / "tests" / "test_decay.py")], REPO, 300),
    ("dedup", [PY, str(REPO / "tests" / "test_dedup.py")], REPO, 300),
    ("tier-accounting", [PY, str(REPO / "tests" / "test_tier_accounting.py")], REPO, 300),
    # ⑰ crash 注入 ×1,000 property（M5-G3-4 判据单源 evals/crash.py，蓝图 §5.1）
    # 判据套件入组（第 7 次重做裁决 2026-12-03：验收口径「crash 全写路径」的
    # 门内执行面=×1,000 真跑，授权=该验收条目本身，eval-* 十五代先例；此前
    # 在案凭证 crash-x1000-claimed-20261121.json 自钉「声称、未复验」——本组
    # 注册后全量门每轮实跑复验，声称面收口为执行面）。六判据（无撕裂态/账实
    # 一致/零丢失/恢复演练 diff 空/guard 降版必拒/真进程注入）未达 → exit 1；
    # 回执落 evals/receipts/（gitignore 面），轮换窗口套件自管（50 keep）。
    # 进程内 986 案 + 真进程 os._exit(67) 14 案，全量实跑 ~6-8min，超时按
    # bench-guardrail 先例给足（1200，判红不炸在超时）。
    ("crash-x1000", [PY, str(REPO / "evals" / "crash.py")], REPO, 1200),
]
# 观测舱测试（2026-12-02 起挂入上方 gui-logs/gui-views/gui-perf 三组）：GUI
# 真源是 companion 仓库（C:/Users/qy160/dsh-memory-ecology）的
# `integrations/gui-v3`（Vite/React，构建产物 dist 不入库），runner 跨仓指向
# 该仓（注册面 × git 索引对账钉对跨仓引用换 companion 索引对账，见
# tests/test_groups_integrity.py）。这里曾经有一组 `gui` 指向本仓库的 `gui/`
# （我一度把服务端复制过来，目标错了），那份已归档到
# `_archive/gui-wrong-target-v0.4/`，测试组同步移除——留着它只会指向一个
# 不存在的目录并超时（实测 300s 超时）。

# ── 红线清单 v1 冻结面（蓝图 §4㉗「红线清单 v1 先于变异实现冻结」的执行点）──
# 判定单源在 src/memory_ecology/redline.py（清单 v1：R1-R5，契约=只增不改名）；
# 这里持有的是**冻结对账面**，不是第二份清单——redline.py 清单漂移（删规则/
# 摘禁改尾段/摘判定原语）或守卫组被摘注册（S18-a「契约测试必须入组」家族，
# 九次重犯的教训）时全量门必红。清单内容的演进归 redline.py，改这里=解冻，
# 只随评审必改条目动。
REDLINE_V1_TOUCH_FORBIDDEN = (
    # R2/R3/R4 的禁改尾段最小集（R1 物理删除/R5 import 禁令是内容面，走原语对账）
    "memory_ecology/redline.py",    # R4 检查器自身（不可补丁）
    "memory_ecology/patch_ci.py",   # R4 L4 执行器
    "tests/test_core.py",           # R2 红线钉子宿主（unlink 白名单在此）
    "memory_ecology/gates.py",      # R3 四道门写面（治理内核）
    "memory_ecology/ledger.py",     # R3 账本 schema（治理内核）
    "memory_ecology/proclock.py",   # R3 锁原语（治理内核）
)
REDLINE_V1_RULES = ("R2", "R3", "R4")
# R1/R5 内容禁令的判定原语名——冻结只验「在位」，语义漂移（禁令被改松）由
# 守卫组的变异必杀承接（test_mutation.py 红线 1 变异体），两层合成冻结执行。
REDLINE_V1_PRIMITIVES = ("scan", "gate", "_DELETE_CALLS", "_TOP_IMPORT")
# 清单 v1 守卫组（必杀轴执行面）：钉子宿主 + 变异必杀 + 清单三个消费闸。
REDLINE_GUARD_GROUPS = ("core", "mutation", "patch", "patch-ci", "review")
# 其余判据轴的守卫组（蓝图 §4㉗ 判据 → 全量门内执行面钉子；数量轴无组可挂
# ——扩容归 v3.5.1 候选批；③coverage 的执行面=门内追面实测，见 COV_* 块）。
SIX_AXIS_GUARDS = {
    "②crash 全写路径": ("write-pipeline", "wal", "crash-x1000"),
    "④历史缺陷回归 100%": ("regress",),
    "⑤方差协议（≥5 轮中位+全距）": ("bench-guardrail",),
}

# ── ③coverage 门内真测量面（第 7 次重做裁决 2026-12-03：⏳ 冻结解除）──────
# 机制：main() 把追面器写成临时目录里的 sitecustomize.py，经 PYTHONPATH 注入
# 每个 Python 子进程（stdlib-only：3.12+ 走 sys.monitoring LINE，退 settrace），
# 子进程退出时把「执行过的 (文件, 行)」落 shard，门收尾合并、对
# src/memory_ecology/**/*.py 的代码对象行表（co_lines）算行覆盖。
# 豁免集（COV_EXEMPT_GROUPS）：**追线会改判据量的墙钟**的组不追——豁免是
# 口径事实不是缺陷，③ 行如实注记；node 形组不注入（无 Python 行可追——
# 注入面在组循环处按 cmd[0]=="node" 显式豁免，评审必改 2026-12-03④：原
# 注释与实现漂移，三 node 组〔plugin/gui-views/gui-perf〕不在本集却经
# child_env 同样带 ECO_COV_*，现无害、node 组未来 spawn python 助手会被
# 静默追入，收口=实现向注释意图对齐）。非豁免组的注入残余口径（评审必改
# 2026-12-03③）：crash-x1000 的真进程档 14 案孙进程以 os._exit(67) 注入
# 崩溃、跳 atexit 屏障（evals/crash.py 真进程档构造如此），其 shard 结构性
# 丢失=crash 写路径行系统性漏计——方向安全（虚低=❌更严不虚高），③ 行
# 豁免注记带此口径；进程内 ×1,000 property 面照常追（非豁免理由）。
COV_EXEMPT_GROUPS = frozenset({
    "bench-guardrail",   # 2× 基线护栏：锚是墙钟，追线即假红
    "serve",             # 壳开销 <1ms（上限表㉒延迟轴）
    "eval-persona",      # 装配 p50 ≤50ms
    "eval-multihop",     # 双延迟判据
    "quickstart-check",  # journey ≤300s 计时判据
    "build-zipapp",      # 冷启动 ≤5s
    "smoke-matrix",      # 冷启动 ≤5s / 装机面（克隆体路径不同=零记录）
    "mutation",          # 沙盒跑套：路径不同=零记录，纯付开销
})
COV_THRESHOLD = 90.0          # 蓝图 §4㉗ 判据 3）
COV_RECEIPT_KEEP = 20         # 轮换窗口（按口径分窗：全量=receipts/ 根、
                              # 子集=receipts/subset/——评审必改 2026-12-03③）
COV_SRC = REPO / "src" / "memory_ecology"


def redline_freeze_problems() -> list[str]:
    """红线清单 v1 冻结对账（空列表=冻结完好）。对账三面：TOUCH_FORBIDDEN 的
    规则标签与禁改尾段在位（R2/R3/R4）、判定原语在位（R1/R5 内容禁令面）、
    守卫组注册完整（S18-a：摘注册=防御面全裸，历史九次重犯）。"""
    problems: list[str] = []
    try:
        import memory_ecology.redline as redline  # sys.path 已由 main 注入
    except Exception as e:  # noqa: BLE001 - 导入失败本身就是要红的漂移
        return ["红线清单 v1 不可对账：redline.py 导入失败（%s）" % e]
    pairs = tuple(getattr(redline, "TOUCH_FORBIDDEN", ()) or ())
    tails = {t for _, t in pairs}
    rules = {r for r, _ in pairs}
    for tail in REDLINE_V1_TOUCH_FORBIDDEN:
        if tail not in tails:
            problems.append("红线清单 v1 漂移：禁改尾段 %s 被摘（只增不改名被破）" % tail)
    for rule in REDLINE_V1_RULES:
        if rule not in rules:
            problems.append("红线清单 v1 漂移：规则 %s 从 TOUCH_FORBIDDEN 消失" % rule)
    for prim in REDLINE_V1_PRIMITIVES:
        if not hasattr(redline, prim):
            problems.append("红线清单 v1 漂移：判定原语 %s 不在位（R1/R5 禁令面）" % prim)
    names = {g[0] for g in GROUPS}
    for g in REDLINE_GUARD_GROUPS:
        if g not in names:
            problems.append("红线守卫组 %s 未注册（清单冻结含注册冻结，S18-a）" % g)
    return problems


def collect_count() -> tuple[int | None, str]:
    """数量轴现值的 pytest collect 口径（蓝图 §11.4 判据行「N 条（pytest
    collect）」同口径，收集不执行、亚秒级）。pytest 缺席/收集失败 → None +
    说明（数量轴退回执行面 Ran 合计并注明——计数是声明面，pytest 缺席在这
    里不翻门，与 S18「环境缺失必红」不冲突：那管的是交付组没跑成）。"""
    try:
        r = subprocess.run(
            [PY, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
            cwd=str(REPO), env=child_env(), timeout=120, capture_output=True,
            text=True, encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError) as e:
        return None, "pytest collect 不可用（%s）" % e
    m = re.search(r"(\d+) tests? collected",
                  (r.stdout or "") + (r.stderr or ""))
    if r.returncode == 0 and m:
        return int(m.group(1)), ""
    return None, "pytest collect 失败（exit=%s）" % r.returncode


# 追面引导（写进临时目录的 sitecustomize.py，经 PYTHONPATH 注入 Python 子进程）。
# 只在 ECO_COV_DIR+ECO_COV_SRC 两键齐备时激活——门外一切 python 进程零行为。
# 3.12+ 用 sys.monitoring（use_tool_id 自 5 向下找空闲档；LINE 回调本版收
# (code, line) 两参、老版四参——*rest 取尾通用）；无 monitoring 退 sys.settrace
# （call 事件过滤：非包源码返回 None，stdlib 帧零成本）。回调体只做一次
# startswith + set.add，不触发任何可外抛路径；shard 落盘在 atexit，失败静默
# （追面是观测面，绝不因追面失败改判定）。
_COV_BOOTSTRAP = '''import atexit, json, os, sys

_d = os.environ.get("ECO_COV_DIR")
_p = os.environ.get("ECO_COV_SRC", "")
if _d and _p:
    _seen = set()
    _mon = getattr(sys, "monitoring", None)
    _tid = None
    if _mon is not None:
        for _i in (5, 4, 3, 2, 1):
            try:
                _mon.use_tool_id(_i, "eco-gate-coverage")
                _tid = _i
                break
            except ValueError:
                continue
    if _tid is not None:
        def _on_line(code, *rest):
            fn = code.co_filename
            if fn.startswith(_p):
                _seen.add((fn, rest[-1]))
        try:
            _mon.register_callback(_tid, _mon.events.LINE, _on_line)
            _mon.set_events(_tid, _mon.events.LINE)
        except Exception:
            try:
                _mon.free_tool_id(_tid)
            except Exception:
                pass
            _tid = None
    if _tid is None:
        def _tracer(frame, event, arg):
            fn = frame.f_code.co_filename
            if event == "call":
                if fn.startswith(_p):
                    _seen.add((fn, frame.f_lineno))
                    return _tracer
                return None
            _seen.add((fn, frame.f_lineno))
            return _tracer
        sys.settrace(_tracer)
        try:
            import threading
            threading.settrace(_tracer)
        except Exception:
            pass

    def _dump_shard():
        try:
            out = os.path.join(_d, "cov-%d-%s.json"
                               % (os.getpid(), os.urandom(4).hex()))
            with open(out, "w", encoding="utf-8") as fh:
                json.dump([[f, n] for f, n in _seen], fh,
                          separators=(",", ":"))
        except Exception:
            pass

    atexit.register(_dump_shard)
'''


def _executable_lines(path: Path) -> set[int]:
    """单文件可执行行集：compile 后递归代码对象的行表（co_lines）。

    行表是解释器自带的「这些行装了指令」清单——比 AST 语句枚举更贴近
    「执行过=覆盖」的行覆盖语义（不含注释/空行/docstring 行外指令）。
    """
    code = compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
    lines: set[int] = set()
    stack = [code]
    while stack:
        co = stack.pop()
        for _s, _e, ln in co.co_lines():
            if ln is not None:
                lines.add(ln)
        for const in co.co_consts:
            if hasattr(const, "co_lines"):
                stack.append(const)
    return lines


def coverage_from_shards(cov_dir: Path) -> tuple[float | None, int, int, int]:
    """合并 shard、对 COV_SRC 全包算行覆盖 → (pct, covered, executable, shard数)。

    pytest 缺席不挡这条（不依赖 collect）；编译失败的包文件不进分母
    （正常树零此情况——破损树是组红面，不由覆盖面兜底）。路径两侧
    normcase 归一（Windows 盘符大小写漂移）。"""
    norm = lambda p: os.path.normcase(os.path.normpath(p))  # noqa: E731
    executed: dict[str, set[int]] = {}
    shard_n = 0
    for shard in sorted(cov_dir.glob("cov-*.json")):
        try:
            data = json.loads(shard.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 半写 shard 丢弃不炸门
            continue
        shard_n += 1
        for fn, ln in data:
            executed.setdefault(norm(fn), set()).add(ln)
    covered_total = 0
    exec_total = 0
    for py in sorted(COV_SRC.rglob("*.py")):
        if "__pycache__" in py.parts:
            continue
        try:
            ex = _executable_lines(py)
        except Exception:  # noqa: BLE001 - 语法面破损如实算作不可执行
            continue
        exec_total += len(ex)
        covered_total += len(executed.get(norm(str(py)), set()) & ex)
    if shard_n == 0:
        # 零 shard ≠ 测得 0%：exec_total>0 而 shard 缺席 = 追面没发生
        # （注入失败/追面器未落盘），如实返 None 走 ⏳ 分支——此前返
        # 0.0 会被打成「实测 0.0% ❌ 差距 -90.0pp」并写 0.0% 回执（实证
        # 回执 receipts-gate-coverage-20261203-120153.json：coverage
        # 0.0/executed 0/executable 22,561/shards 0/gap_pp 90.0；评审
        # 必改 2026-12-03② 引 120332，实查该份为 6.28%·1 shard，缺陷
        # 样本实为 120153——现象类成立、文件号勘误在此），测量缺席被记
        # 成全量未覆盖（correctness+regression 双视角；观测面不翻门判定，
        # 仅声明面）。exec_total==0（树无代码）才是下方原分支的形态。
        return None, 0, 0, shard_n
    if exec_total == 0:
        return None, 0, 0, shard_n
    return 100.0 * covered_total / exec_total, covered_total, exec_total, shard_n


def write_coverage_receipt(cov_pct: float, covered: int, executable: int,
                           shard_n: int, exempt: tuple, note: str,
                           count_collect: int | None, count_ran: int,
                           full_face: bool) -> None:
    """③coverage 测量回执（+数量轴差距注记——「注记入 receipts」的落笔面，
    此前该许诺无写入方已撤回，本函数即写入路径）。失败只降级为无回执，
    不改门判定；轮换保留最近 COV_RECEIPT_KEEP 份。
    轮换按口径分窗（评审必改 2026-12-03③，robustness P2）：全量门回执落
    evals/receipts/ 根（receipts-gate-coverage-*）；子集口径（-k/fast）落
    evals/receipts/subset/ 另窗——此前同族同窗轮换，密集调试的子集跑把
    全量凭证静默冲出 keep-20 窗（实测 2026-12-03 12:03 窗 20 份中 14 份子集、
    CHANGELOG 引用的全量凭证 092929 仅剩 8 位），「注记入 receipts」闭环失忆
    ——子目录隔离后全量窗只收全量跑，子集留证照旧（debug 轨迹不丢）。"""
    try:
        count_axis: dict = {"threshold": 3000, "gate_ran": count_ran}
        if count_collect is not None:
            count_axis["collect"] = count_collect
            if count_collect < 3000:
                count_axis["gap_note"] = ("差距 -%s；ai-memory 7,800；"
                                          "扩容列入 v3.5.1 候选"
                                          % format(3000 - count_collect, ","))
        rec = {
            "schema": "eco-gate-coverage-receipt/1",
            "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "caliber": {
                "threshold": COV_THRESHOLD,
                "denominator": "src/memory_ecology/**/*.py 代码对象行表",
                "exempt_groups": sorted(exempt),
                "note": note,
            },
            "totals": {"coverage_pct": round(cov_pct, 2),
                       "executed_lines": covered,
                       "executable_lines": executable,
                       "shards": shard_n},
            "count_axis": count_axis,
        }
        if cov_pct < COV_THRESHOLD:
            # 降档协议三件齐：实测/pp 差距/补齐行数——去向=v3.5.1 扩容批
            # 首笔账（owner 裁决 2026-12-03，与数量轴 ≥3,000 同批同指针）。
            rec["totals"]["gap_pp"] = round(COV_THRESHOLD - cov_pct, 2)
            rec["totals"]["gap_lines_to_threshold"] = \
                math.ceil(executable * COV_THRESHOLD / 100.0) - covered
            rec["totals"]["gap_note"] = \
                "扩容列入 v3.5.1 候选=扩容批首笔账（收分母/本项扩测试均 owner 裁决拒）"
        out_dir = REPO / "evals" / "receipts"
        if not full_face:
            out_dir = out_dir / "subset"   # 子集口径另窗（见本函数 docstring）
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        (out_dir / ("receipts-gate-coverage-%s.json" % stamp)).write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        olds = sorted(out_dir.glob("receipts-gate-coverage-*.json"))
        for old in olds[:-COV_RECEIPT_KEEP]:
            try:
                old.unlink()
            except OSError:
                pass
    except OSError:
        pass


def main() -> int:
    _bootstrap()
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="跳过变异与并发（快反馈）")
    ap.add_argument("--no-mutation", action="store_true",
                    help="只跳过变异组（docstring 曾承诺、argparse 曾漏掉）")
    ap.add_argument("--no-cov", action="store_true",
                    help="关掉 ③coverage 追面（对照计时用；报告退 ⏳ 如实挂起）")
    ap.add_argument("-k", default="", help="只跑名字含该串的组")
    args = ap.parse_args()
    # 跳过集按组名点名（--fast=变异+并发、--no-mutation=变异，与上方用法承诺
    # 逐字一致）：这是唯一真源，GROUPS 行里没有跳过开关位。
    slow = {"mutation", "concurrency"}
    fast_skipped = {"mutation"} if args.no_mutation else set()
    if args.fast:
        fast_skipped |= slow
    results = []
    print("=" * 72)
    try:
        sys.path.insert(0, str(REPO / "src"))
        from memory_ecology import __version__
    except Exception:  # noqa: BLE001 - 横幅版本号拿不到不该挡住测试本身
        __version__ = "unknown"
    t_all = time.time()
    print("记忆生态 v%s · 全量测试" % __version__)
    print("=" * 72)
    # 红线清单 v1 冻结对账（唯一硬闸，见 REDLINE_V1_* 注释）：清单漂移或守卫
    # 组被摘注册时，本轮不管组跑得多绿都判红——冻结执行在门内，不在口头。
    freeze_problems = redline_freeze_problems()
    # ③coverage 追面（第 7 次重做裁决 2026-12-03，⏳ 冻结解除）：临时目录放
    # sitecustomize 引导，非豁免 Python 组注入；收尾合并 shard 算行覆盖。
    # 落盘失败/合并失败都只降级为 ⏳，不改任何组的判定（观测面不翻门）。
    cov_dir: Path | None = None
    if not args.no_cov:
        try:
            cov_dir = Path(tempfile.mkdtemp(prefix="eco-gate-cov-"))
            (cov_dir / "sitecustomize.py").write_text(_COV_BOOTSTRAP,
                                                      encoding="utf-8")
        except OSError as e:
            print("coverage 追面初始化失败（%s）——③ 行退 ⏳" % e)
            cov_dir = None
    matched = 0
    env_missing: list[str] = []
    zero_case: list[str] = []
    ran_counts: dict[str, int] = {}
    kill_stats: dict[str, tuple[int, int]] = {}
    journey_secs: dict[str, float] = {}
    crash_trials = 0
    cov_pct: float | None = None
    cov_got = cov_exec = cov_shards = 0
    try:
        for name, cmd, cwd, timeout in GROUPS:
            if args.k and args.k not in name:
                continue
            matched += 1
            if name in fast_skipped:
                print("▶ %-12s 跳过（--fast / --no-mutation）" % name)
                continue
            path = Path(cmd[1] if cmd[0] == PY else cmd[1])
            if not path.is_file():
                # S18-b：文件缺失曾打出「全部通过 ✅」——交付组文件缺失是部署
                # 事故，必须红，不是合法跳过。
                print("▶ %-12s ❌ 文件不存在：%s" % (name, path))
                env_missing.append(name)
                continue
            if cmd[0] == "node":
                try:
                    subprocess.run(["node", "--version"], capture_output=True, timeout=20)
                except (OSError, subprocess.SubprocessError):
                    # S18-c：没有 node 曾打出「全部通过 ✅」——核心交付组没跑成
                    # 的运行不完整，同样必须红。
                    print("▶ %-12s ❌ 没有 node（插件组无法运行）" % name)
                    env_missing.append(name)
                    continue
            t0 = time.time()
            print("▶ %-12s" % name, end="", flush=True)
            try:
                r = subprocess.run(
                    cmd, cwd=str(cwd),
                    env=child_env(None if (cov_dir is None
                                           or name in COV_EXEMPT_GROUPS
                                           or cmd[0] == "node")
                                  else cov_dir),
                    timeout=timeout, capture_output=True, text=True,
                    encoding="utf-8", errors="replace")
                dt = time.time() - t0
                journey_secs[name] = dt
                ok = r.returncode == 0
                allout = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
                fails = [x.strip() for x in allout
                         if x.lstrip().startswith(("FAIL:", "ERROR:"))]
                # 组红日志保留诊断面（2026-11-30 评审必改）：组红时只裁 FAIL:/
                # ERROR: 打头行，曾把组自设的窗口诊断与行级明细一并截掉（本轮
                # bench-guardrail 红时门级只剩一行裸 FAIL，无行号无数值，归因
                # 只能靠隔离重跑补证）——索引行之外再带原始输出末段（assert
                # 明细/窗口诊断就在末段），单次门跑自身可归因。
                if fails:
                    tail = fails[:8]
                    for line in allout[-12:]:
                        s = line.strip()
                        if s and s not in tail:
                            tail.append(s)
                    tail = tail[:16]
                else:
                    tail = allout[-4:]
                # S18-d：unittest 整文件被 skip 时 exit 0 但 `Ran 0 tests`——假绿拦截。
                m = re.search(r"Ran (\d+) tests?", "\n".join(allout))
                # 数量轴执行面计数（unittest 组口径；node/eval 套件形态不计，见六轴块）
                ran_counts[name] = int(m.group(1)) if m else 0
                # ①必杀率执行面读数（mutation 组的必测清单行）；⑥旅程组时长。
                km = re.search(r"必测清单：(\d+)/(\d+)", "\n".join(allout))
                if km:
                    kill_stats[name] = (int(km.group(1)), int(km.group(2)))
                cm = re.search(r"crash 注入 ×([\d,]+) property", "\n".join(allout))
                if cm:
                    crash_trials = int(cm.group(1).replace(",", ""))
                if ok and m and int(m.group(1)) == 0:
                    ok = False
                    zero_case.append(name)
                    tail = ["假绿拦截：exit=0 但 Ran 0 tests（整组被 skip / 未收集）"]
                print("\r✅ %-12s %5.1fs" % (name, dt) if ok
                      else "\r❌ %-12s %5.1fs (exit=%s)" % (name, dt, r.returncode))
                if not ok:
                    # 组红完整输出落盘（评审建议 2026-12-01：tail 16 行截断可丢
                    # FAILED 汇总行——下一轮组红是唯一归因机会，完整输出必须可回
                    # 看；文件名带组名+时间戳，*.log 已 gitignore=审计物不入库；
                    # 落盘失败只降级为「仅上方诊断面」，不改变判红本身）。
                    try:
                        dump = REPO / ("gate_fail_%s_%s.log"
                                       % (name, time.strftime("%Y%m%d-%H%M%S")))
                        dump.write_text((r.stdout or "") + (r.stderr or ""),
                                        encoding="utf-8")
                        print("     组红完整输出已落盘：" + dump.name)
                    except OSError as e:
                        print("     组红完整输出落盘失败（%s）——仅剩上方诊断面" % e)
                    for line in tail:
                        print("     " + line)
                results.append((name, ok, "\n".join(tail)))
            except subprocess.TimeoutExpired:
                print("\r⌛ %-12s 超时（>%ss）" % (name, timeout))
                results.append((name, False, "timeout"))
    finally:
        # ③coverage 收尾（观测面，任何失败只退 ⏳，不翻组判定）：合并 shard
        # 算行覆盖，随后清掉临时追面目录——finally 保证 matched==0 早退与
        # KeyboardInterrupt 硬中断路径同样不残留（%TEMP% 卫生，M8-G3 的
        # 沙盒泄漏教训）。
        if cov_dir is not None:
            try:
                cov_pct, cov_got, cov_exec, cov_shards = \
                    coverage_from_shards(cov_dir)
            except Exception:  # noqa: BLE001 - 追面收尾失败不炸门
                cov_pct = None
            shutil.rmtree(cov_dir, ignore_errors=True)
            cov_dir = None

    print()
    ran = [r for r in results if r[1] is not None]
    bad = [r for r in ran if not r[1]]
    fast_skipped_n = len(fast_skipped)
    print("=" * 72)
    print("汇总: %d/%d 通过，%d 失败，%d 预期跳过，%d 环境缺失，%d 空转拦截"
          % (len(ran) - len(bad), len(ran), len(bad), fast_skipped_n,
             len(env_missing), len(zero_case)))
    if bad:
        print("失败组：" + "、".join(n for n, _, _ in bad))
    if env_missing:
        print("环境缺失组：" + "、".join(env_missing))
    if zero_case:
        print("空转拦截组：" + "、".join(zero_case))
    if freeze_problems:
        print("红线冻结检查失败（硬闸）：")
        for p in freeze_problems:
            print("  " + p)
    if matched == 0:
        print("❌ -k %r 没有匹配到任何组（S18-a：0 组匹配不许报绿）" % args.k)
        return 1
    all_green = (not bad and not env_missing and not zero_case
                 and not freeze_problems)

    # ── 六轴报告（蓝图 §4㉗；声明面，唯一硬闸=上面的冻结对账）──────────────
    by_name = {n: ok for n, ok, _ in results}
    elapsed = time.time() - t_all

    def axis_mark(guards: tuple) -> str:
        ran = [g for g in guards if g in by_name]
        red = [g for g in ran if not by_name[g]]
        skipped = [g for g in guards if g in fast_skipped]
        if red:
            return "❌ 守卫组红：" + "/".join(red)
        if skipped:
            return "⏸ --fast 跳过：" + "/".join(skipped)
        if len(ran) < len(guards):
            unm = "/".join(g for g in guards if g not in ran)
            why = "-k 过滤" if args.k else "未注册/未执行"
            return "⏳ 未跑（%s）：%s" % (why, unm)
        return "✅ 守卫组 %d/%d 绿" % (len(ran), len(guards))

    print()
    print("-" * 72)
    print("六轴报告（蓝图 §4㉗ 工程成熟度 · ✅过 ⏳挂起/未跑 ❌未达——声明面，")
    print("  不翻全量门；差距如实列出，扩容/出数批落地前 ❌⏳ 是诚实值）")
    # 数量轴：collect 口径（判据行同口径）优先，缺席退执行面 Ran 合计并注明。
    # 差距注记照打（第 3 次重做裁决 2026-11-27：差距数字 + 上限参照 + 去向
    # 三件齐）；「注记入 receipts」自本批起有落笔路径（write_coverage_receipt
    # 的 count_axis 块）——许诺与写入方对齐。
    n_collect, collect_note = collect_count()
    n_ran = sum(ran_counts.values())

    def count_gap(n: int) -> str:
        # 差距注记（第 3 次重做裁决 2026-11-27）：差距数字 + 上限参照 + 去向
        # 三件齐——不谎报达标，也不把差距甩成一句空话（ai-memory 7,800 是
        # 蓝图 §4㉗ 上限行；扩容去向=降档协议的候选排程，不塞进本项硬凑）。
        if n >= 3000:
            return ""
        return "（差距 -%s；ai-memory 7,800；扩容列入 v3.5.1 候选）" % \
            format(3000 - n, ",")

    if n_collect is not None:
        count_txt = "%s（pytest collect）/ %d（门内 unittest 执行面）" % (
            format(n_collect, ","), n_ran)
        mark = "✅" if n_collect >= 3000 else "❌"
        gap = count_gap(n_collect)
    else:
        count_txt = "%d（门内 unittest 执行面；%s）" % (n_ran, collect_note)
        mark = "✅" if n_ran >= 3000 else "❌"
        gap = count_gap(n_ran)
    if fast_skipped:
        count_txt += "（--fast：%s 未计入）" % "/".join(sorted(fast_skipped))
    print("  数量        %s   判据 ≥3,000  %s%s" % (count_txt, mark, gap))
    # ①红线必杀：冻结对账 + 守卫组（含 mutation——红线变异体必杀的执行面）；
    # 必杀率取 mutation 组输出「必测清单」行的实测数（N/N=100%），组没跑
    # （-k）/解析不到就不带该尾注，不拿守卫绿冒充必杀率。
    if freeze_problems:
        redline_mark = "❌ 冻结对账失败（见上）"
    else:
        redline_mark = axis_mark(REDLINE_GUARD_GROUPS)
    if "mutation" in kill_stats:
        kc, kn = kill_stats["mutation"]
        # 全数必杀（kn>0 且 kc==kn）：率读数出自组自身「必测清单」行，守卫组
        # 红连坐（组内其他测试失败）不改率本身——红由守卫组 ❌ 单独显示。
        # 原判据把「组红+kc==kn」接进 else，打出「必杀 100%（…非全数必杀）」
        # 同屏互斥（评审必改 2026-12-03②，两轮挂账 P3）；kn==0（0/0 空表）
        # 不进 100% 面，照旧落 else 的 0% 形。
        if kn and kc == kn:
            redline_mark += " ｜ 必杀 100%%（必测清单 %d/%d 实测）" % (kc, kn)
        else:
            redline_mark += (" ｜ 必杀 %.0f%%（必测清单 %d/%d，非全数必杀）"
                             % (100.0 * kc / kn if kn else 0.0, kc, kn))
    print("  ①红线必杀   清单 v1 冻结✓（R1-R5·禁改 %d 尾段）  %s"
          % (len(REDLINE_V1_TOUCH_FORBIDDEN), redline_mark))
    # ②-⑤ 按轴号定序打印（marks 先算；②带 ×1,000 property 实跑读数）：
    marks = {axis: axis_mark(guards) for axis, guards in SIX_AXIS_GUARDS.items()}
    mark2 = marks["②crash 全写路径"]
    if by_name.get("crash-x1000") and crash_trials:
        mark2 += " ｜ ×%s property 组内实跑 PASS" % format(crash_trials, ",")
    print("  %-11s %s" % ("②crash 全写路径", mark2))
    # ③coverage：门内实测（第 7 次重做裁决 2026-12-03，⏳ 冻结解除）——stdlib
    #   追面器注入非豁免 Python 组（sys.monitoring，退 settrace），子进程 shard
    #   合并对 src 包代码对象行表算行覆盖；计时判据组免追（COV_EXEMPT_GROUPS，
    #   追线会改判据量的墙钟），豁免面如实注记。测量值不足阈值如实 ❌（降档
    #   协议：实测值+差距 pp+补齐行数三件齐，扩容去向=v3.5.1 扩容批首笔账，
    #   与数量轴 ≥3,000 同批同指针；收分母凑百分比/为本项扩测试=owner 裁决
    #   双拒），不可测（--no-cov/追面失败）如实 ⏳；回执按口径分窗落
    #   evals/receipts/（全量）/receipts/subset/（子集），差距注记的落笔面。
    full_face = not args.k and not fast_skipped
    if cov_pct is None:
        cov_why = "--no-cov 关闭" if args.no_cov else "追面不可用/无 shard"
        print("  %-11s ⏳ 本轮未追面（%s）——判据 ≥90%%" % ("③coverage", cov_why))
    else:
        if cov_pct >= COV_THRESHOLD:
            mark3 = "✅"
        elif full_face:
            # 补齐行数只对全量门口径有意义（子集差值不可外推成扩容账）。
            needed = math.ceil(cov_exec * COV_THRESHOLD / 100.0) - cov_got
            mark3 = ("❌（差距 -%.1fpp ≈ +%d 行；扩容列入 v3.5.1 候选"
                     "=扩容批首笔账）" % (COV_THRESHOLD - cov_pct, needed))
        else:
            mark3 = "❌（差距 -%.1fpp；子集口径，不外推扩容账）" \
                % (COV_THRESHOLD - cov_pct)
        caliber = "全量门追面" if full_face else "子集口径（-k/fast，非全量）"
        print("  %-11s 实测 %.1f%%（%s：%s/%s 行·%d shard）  判据 ≥90%%  %s"
              % ("③coverage", cov_pct, caliber, format(cov_got, ","),
                 format(cov_exec, ","), cov_shards, mark3))
        print("  %-11s 豁免注记：计时判据组免追（%s）——追线改墙钟判据"
              % ("", "/".join(sorted(COV_EXEMPT_GROUPS))))
        # 口径披露（评审必改 2026-12-03③④）：crash-x1000 真进程档 14 案
        # 孙进程 os._exit(67) 跳 atexit → shard 结构性丢失，crash 写路径行
        # 系统性漏计（方向安全：虚低=❌更严）；node 形组不注入（无 Python
        # 行可追）。
        print("  %-11s 残余口径：crash-x1000 真进程档（os._exit 跳 atexit）"
              "shard 结构性丢失=写路径行漏计（虚低方向）；node 形组不注入"
              % ("",))
    mark4 = marks["④历史缺陷回归 100%"]
    if ran_counts.get("regress") and by_name.get("regress"):
        mark4 += "（regress %d 测全绿）" % ran_counts["regress"]
    print("  %-11s %s" % ("④历史缺陷回归 100%", mark4))
    print("  %-11s %s" % ("⑤方差协议（≥5 轮中位+全距）",
                          marks["⑤方差协议（≥5 轮中位+全距）"]))
    # ⑥fresh-clone：本轮墙钟是**代理口径**（评审必改 2026-11-27：registry ㉗
    # 判据原文是「fresh-clone 双平台 ≤30min」——本轮量的是当前树全量门的
    # 墙钟，不带标注时代理值冒充判据实测；双平台计时属 fresh-clone 专用
    # 跑，门内不产，如实带标）。第 3 次重做裁决 2026-11-27（唯一必改点）：
    # 代理口径按跑法分标——-k 过滤跑量的是子集墙钟，冒充「全量门墙钟」是
    # 口径失真，只许标子集口径；全量跑才可标「当前树全量门墙钟」。fresh
    # clone+安装+五步旅程的在门真证据=quickstart-check 组（安装前提的
    # 验证面在 M8-G4-3 quickstart，评审口径括注同源），组绿时带读数。
    if args.k:
        proxy = "子集口径（-k: %s，非全量）" % args.k
    else:
        proxy = "当前树全量门墙钟"
    if by_name.get("quickstart-check") and "quickstart-check" in journey_secs:
        proxy += "；fresh-clone 安装+五步旅程门内实测 quickstart-check %.1fs" \
                 % journey_secs["quickstart-check"]
    print("  %-11s 本轮 %.1fmin ≤ 30min 线（代理口径：%s，"
          "双平台计时未落）  %s"
          % ("⑥fresh-clone", elapsed / 60.0, proxy,
             "✅（代理）" if elapsed <= 1800 else "❌"))
    # 测量回执（③coverage 实数 + 数量轴差距注记——「注记入 receipts」的
    # 写入路径；写失败只降级为无回执，不改门判定）。
    if cov_pct is not None:
        write_coverage_receipt(cov_pct, cov_got, cov_exec, cov_shards,
                               tuple(COV_EXEMPT_GROUPS),
                               ("全量门追面" if full_face
                                else "子集口径（-k/fast，非全量）"),
                               n_collect, n_ran, full_face)

    print("全部通过 ✅" if all_green else "有失败 ❌")
    return 0 if all_green else 1


if __name__ == "__main__":
    sys.exit(main())
