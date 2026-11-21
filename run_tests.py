#!/usr/bin/env python3
"""run_tests.py —— 一条命令跑完全部测试（任一失败 → 退出码非 0）。

分组（与交付物一一对应）：
  1. core         tests/test_core.py          核心：四门/圈/包/数据安全
  2. plugin       plugin/test_plugin.mjs      插件：目录稳定/fail-open/多圈/渲染一致
     （已知 flake 形态，2026-11-17 评审登记：T11 `gate 1` 曾在全量门内一次
      失败、隔离复跑两遍均绿（-k plugin 与 node test_plugin.mjs 30/30），
      判环境性抖动非回归——复现时先隔离复跑本组，绿即按 flake 处理，
      别当回归追。）
  3. compat       tests/test_compat.py        与旧 Hermes 线数据面的兼容/只读挂载
  4. sa-contract  tests/test_sa_contract.py   sa 兼容契约：no-role 基线逐字节重放（必绿，M0-G3-3）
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
  26. handoff      tests/test_handoff.py       跨会话交接协议：四步 e2e/claim-once/只读投影（M4-G1）
  27. coord        tests/test_coord.py         协调四原语四场景套：互斥恰一/送达/接管/崩溃回收（M4-G2-1）
  28. tool-surface tests/test_tool_surface.py  工具面 ≤15 口径：三张面表互钉+--help golden（M4-G2-3）
  29. freeze-check evals/freeze.py --check    真实树冻结对账：manifest ↔ 磁盘语料逐字节（M4-G3 评审收口）
  30. eval-ab-agent tests/test_ab_agent.py    ⑱ A/B 框架面契约：判据边界 + pin 门 fail-closed（M4-G3 评审收口）

用法：
    python run_tests.py                    # 全量
    python run_tests.py --fast             # 跳过变异与并发（改一行代码时的快反馈）
    python run_tests.py --no-mutation      # 只跳过变异组
    python run_tests.py -k core            # 只跑名字含 core 的组

**假绿治理（S18，2026-11-05）**：「通过」与「没跑成」严格分开——
  - `-k` 匹配 0 组 → 红；
  - 交付组文件缺失 / 没有 node → 红（环境缺失不是合法跳过，打出 ✅ 就是撒谎）；
  - unittest 输出 `Ran 0 tests` → 红（整文件被 skip 的假绿拦截）；
  - 汇总横幅的版本号从 src/memory_ecology/__init__.py 读取，不再硬编码。
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
PY = sys.executable


def _bootstrap() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw/管道下可能没有 reconfigure
            pass


def child_env() -> dict:
    """子进程环境：UTF-8 + **摘掉宿主 MEMORY_ECOLOGY_* 指针**。

    测试全部自带沙盒；宿主的全局根反而可能把子进程指到真实生态根（那是最坏的一种
    "测试通过但写坏了生产数据"）。2026-10-26 起强制摘除。
    v3.5.0 起同摘检索后端旗标（同 tools/bench.py:135 的 _ENV_ROOT_KEYS 名单）：
    宿主 export SIM/SEARCH_BACKEND 会流入全部子进程——read_latency 系靶静默测成
    降级档、sa golden 逐字节重放按宿主档位出字，契约假红/漂移（评审必改：三个
    runner 已钉、两个闸门运行器漏钉，同一红线必须同步）。TOKENIZER/MODELS 读取
    面已存在而消费方未接线，接线当天会复刻同款失败类——随 SEARCH_BACKEND 一并
    预摘净（五 runner 同批，见 bench/eval/ablation 的 _ENV_ROOT_KEYS）。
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
    # 能拦——未注册进 GROUPS 时全量 33/33 绿不含该文件，机制钉子只在有人记得
    # 手跑时才执行（S18-a 实证：python -I run_tests.py -k pii 报 0 组匹配）。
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
    # bench 护栏 2×（M0-G3-2）：基线/护栏判据漂移只有这套能拦——ms<0 失败行、
    # 超 2× 基线+slack、实测行在基线无对应行（新 target 未同步扩基线）都必红；
    # 不注册进来，python run_tests.py 拦不住基线与护栏漂移（护栏只能靠手工跑）。
    # timeout 300→900（2026-11-20 评审必改 3）：默认实跑档扩入 circles/gate1
    # 三破线行（原 3 微基准档放行了行级红与全绿并存；全量 live 档 442.8s 本
    # 就超 300 组超时被杀——两道防线同时失守的机制缺口）。
    ("bench-guardrail", [PY, str(REPO / "tests" / "test_bench_guardrail.py")], REPO, 900),
]
# 观测舱测试**不在本仓库**：GUI 真源是 companion 仓库（C:/Users/qy160/dsh-memory-ecology）
# 的 `integrations/gui-v3`（Vite/React，构建产物 dist 不入库），其断言随那个仓库
# 自己的测试跑。这里曾经有一组 `gui` 指向本仓库的 `gui/`（我一度把服务端复制过来，
# 目标错了），那份已归档到 `_archive/gui-wrong-target-v0.4/`，测试组同步移除——
# 留着它只会指向一个不存在的目录并超时（实测 300s 超时）。


def main() -> int:
    _bootstrap()
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="跳过变异与并发（快反馈）")
    ap.add_argument("--no-mutation", action="store_true",
                    help="只跳过变异组（docstring 曾承诺、argparse 曾漏掉）")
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
    print("记忆生态 v%s · 全量测试" % __version__)
    print("=" * 72)
    matched = 0
    env_missing: list[str] = []
    zero_case: list[str] = []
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
            r = subprocess.run(cmd, cwd=str(cwd), env=child_env(), timeout=timeout,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            dt = time.time() - t0
            ok = r.returncode == 0
            allout = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
            fails = [x.strip() for x in allout
                     if x.lstrip().startswith(("FAIL:", "ERROR:"))]
            tail = fails[:8] if fails else allout[-4:]
            # S18-d：unittest 整文件被 skip 时 exit 0 但 `Ran 0 tests`——假绿拦截。
            m = re.search(r"Ran (\d+) tests?", "\n".join(allout))
            if ok and m and int(m.group(1)) == 0:
                ok = False
                zero_case.append(name)
                tail = ["假绿拦截：exit=0 但 Ran 0 tests（整组被 skip / 未收集）"]
            print("\r✅ %-12s %5.1fs" % (name, dt) if ok
                  else "\r❌ %-12s %5.1fs (exit=%s)" % (name, dt, r.returncode))
            if not ok:
                for line in tail:
                    print("     " + line)
            results.append((name, ok, "\n".join(tail)))
        except subprocess.TimeoutExpired:
            print("\r⌛ %-12s 超时（>%ss）" % (name, timeout))
            results.append((name, False, "timeout"))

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
    if matched == 0:
        print("❌ -k %r 没有匹配到任何组（S18-a：0 组匹配不许报绿）" % args.k)
        return 1
    all_green = not bad and not env_missing and not zero_case
    print("全部通过 ✅" if all_green else "有失败 ❌")
    return 0 if all_green else 1


if __name__ == "__main__":
    sys.exit(main())
