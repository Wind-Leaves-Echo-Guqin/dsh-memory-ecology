#!/usr/bin/env python3
"""evals.skill_refresh —— ⑬续/M9-G2-2 技能翻新闭环 · 两期漂移语料量化门。

机制单源 = src/memory_ecology/skill_refresh.py（M9-G2-1 三叉：redistill 再蒸馏/
revise 修订/retire 退役 + revive 复活）× skill_health（M9-G1-1 效用对账）×
skills（M7-G1-1 蒸馏/版本化/召回）。本套件是它们的**量化门**：两期漂移语料上
跑「基线 → 漂移 → stale → 翻新 → 退役 → 幂等 → 崩溃续跑」全链，判据全部由
机制在冻结语料上实测产出（召回质量、skill md 实际字节、verify 后验、健康账
投影、残稿续写收敛逐文件对账），无一处硬编码结果。

**验收口径（工作项 M9-G2-2）**：

    漂移后 stale 技能重放 token 劣化 ≥20%；翻新后回落至漂移前基线 ±10% 且
    成功率不降；退役零误杀；幂等 diff 空；崩溃注入可续跑。

**语料 v1（冻结）**：``evals/corpus/skill_refresh_v1.jsonl``（单文件 jsonl，
记录制：meta / family / session / occ / task 五种记录；sha256 钉在本模块
CORPUS_SHA256，消费前复算，漂移即 RuntimeError 拒出数——skills._verify_frozen
同款纪律）。**构造语料**（非真实日志切片）：漂移语料需要「同一任务族在两个
环境期的工具序列差」，单期日志快照切不出来——按 recipe_spec R1/R3 用固定种子
构造，逐字节可复现：

  · **种子** SEED=20261128（random.Random 唯一随机源，只作用于事件 I/O 的
    伪正文词序；所有**长度**与结构零随机自由度）；
  · **任务族 ×4**：T1 资料检索、T2 技能引导检索（这两族漂移）；T3 任务收尾
    （**稳定对照**——两期工序不变、漂移期继续被使用）；T4 数据归档（P1 有、
    P2 停用——**零采纳退役面**：全程零重放零遥测）。每族 P1 期 4 个
    occurrence 跨 2 会话（support=4 ≥ MIN_SUPPORT=3、MIN_SPAN_SESSIONS=2）；
  · **漂移形**（P2）：``web_search`` 接口退役 → ``site_map`` 直连索引替代。
    T1 [web_search,web_fetch]→[site_map,web_fetch]；T2 [skill,web_search,
    web_fetch]→[skill,site_map,web_fetch]。替换漂移不走步骤扩形续版（
    skills._steps_family 不命中），版本化走**触发签名 Jaccard 路**（同族任务
    文本两期复用 → 多数派词集全同 → Jaccard=1.0）——这条路径是构造里刻意
    选的（M7 版本化两路都要有语料压过）；
  · **漂移期失败尝试**：P2 occurrence 内含旧序首步真实失败（tool/result
    isError）——旧技能在此环境里第一次执行就报错，然后「重整探针 + 重读技能
    （T2）/直连索引」恢复。失败尝试让蒸馏面出现 verify=0 的失败簇（如
    [skill,web_search]），由 VERIFY_MIN_RATIO 阀挡在草案外——「旧序成技能」
    的否定面是机制自证的；
  · **重整探针**：失败尝试与恢复工序之间插一个 per-occurrence 轮换名的探针
    步——打断「尝试+恢复」连续长窗（原型实测：无它则 5 步失败窗在极大化认领
    阶段占走恢复工序出现位，把干净的短窗饿死，v2 草案蒸不出来）；探针名按
    家族分段独占（48 名池 ×4 族 ×12 段），[probe,probe] 窗压不出跨族 support；
  · **字符预算**（漂移前后工序成本对齐——翻新回落判据要求 flow(P2)≈flow(P1)）：
    probe (64,1024)×3、web_search (96,1150)、web_fetch (72,1720)/P2 (72,1690)、
    site_map (80,1180)、skill (40,260)、job_output (60,900)、job_kill (44,380)、
    db_dump (100,1100)、db_vacuum (60,700)（(input_chars, result_chars)）；
  · **任务词面**：族内 4 变体共享多数派词（T1 量化/回测…、T2 插件/手册…、
    T3 作业/收尾…、T4 归档/快照…），族间多数派词零共享——版本化/召回的
    家族边界靠它收窄；重放查询共享任务干、措辞为新任务。

**重放账（内部口径 harness，合成替身——零 LLM，非真模型会话重放；蓝图⑬
同款「公开层接入前超越主张挂起」）**：token = **字符代理**（tool I/O 字符 +
skill md 文件字节）。每族每期按 truth occ 行位取窗账（_window_io 与
skills._occurrence_account 同口径）：

  · baseline(P,f) = 任务陈述行 → 规范工序末步回执收口的**全事件 I/O 均值**
    （探索噪声 + 漂移期失败尝试 + 工序——技能要省的就是这部分）；
  · fresh 引导（技能步骤 == 该期规范工序，机制产物与 truth 双向核对）=
    md 字节 + flow 窗 I/O 均值；success = verify_ratio ≥ VERIFY_MIN_RATIO
    后验（skills.eval 同款）；
  · **stale 引导**（漂移期用 v1 旧技能）= md(v1) 字节 + **baseline(P2) 全账**
    ——旧工序第一步就报错，节省为零、失败尝试照付（P2 切片里的失败事件是
    真实账）；success = 尝试跨后验（含 isError → 0.0）；
  · **翻新后**（v2 approved）= md(v2) + flow(P2)——v2 步骤与 P2 规范工序
    全等，失败尝试与探索噪声都省掉。

**健康账与退役判定（机制单源，不另立第二口径）**：重放遥测按
skill_health.ingest 落账（hit/adopt/replay/invalidate；adopt=引导重放按技能
工序成功执行、stale 重放失败无 adopt 而有 invalidate——效用差归因如实），
skill_health.recompute 用**语料历法**（meta.calendar 四窗，锚 2026-11-30，
与 dream 缺省 7d×4 窗半径一致）显式出窗；stale 面 = skill_refresh.stale_
skills（health().stale_now 消费面）。翻新 = skill_refresh.redistill（stale ×
P2 重聚类 → v2 草案 pending/supersedes/version+1 + 旧版就地 retired
（fate=superseded，零删除）+ gate1 SUPERSEDE 行）→ 人审 approve（skills.review
唯一生效点）；退役 = skill_refresh.retire（连续 RETIRE_WINDOWS=3 窗零采纳 +
不在 poignancy 保护名单 → evicted 档 + gate4 archive 行）。

**判据到机制断言的映射**：

  1. 漂移劣化：T1/T2 各自 (stale−fresh)/fresh ≥ 0.20；对照 T3 漂移期重放
     dev ≈0（劣化归因技能而非 harness 全局漂移）；且 recompute 后
     stale_now == {v1-T1, v1-T2} 恰集（机制认领与账面一致）。
  2. 翻新回落：v2 重放 (cost−fresh)/fresh |·| ≤ 0.10 且 success(v2) ≥
     success(fresh)；redistill 回执 targets/written/archived 与 truth 双向核对
     （version=2、supersedes=v1、steps==truth P2 工序、旧版 retired-in-place）。
  3. 退役零误杀：retire 的 **retired == {v1-T4}** 恰集（T4 全程零采纳）；T3
     与 v2 全部 skipped:adopted-in-window（守卫逐技能留账）；v1-T4 进 evicted
     档（零物理删除：内容随档保留）+ gate4 archive 行；T3 仍 approved 且
     召回 top1 不动；retired 的 v1 退出召回面。
  4. 幂等 diff 空：同窗 recompute 重跑 changed==[]；skills.distill(P2) 重跑
     written==[]；redistill 重跑 targets==[]；retire 重跑 retired==[]；同批
     遥测重放 ingest emitted==0（eid 幂等）。
  5. 崩溃注入可续跑：真子进程 os._exit(9) 打进 redistill「草案落盘 → 账行」
     缝（机制文档记载的残稿收敛态；redistill 无 dream 式 progress 缝，kill 经
     _supersede_row 补丁缝注入——tests/test_skill_health_registry.py 真子进程
     kill 同款口径），断言中断态（草案 pending 在场、旧版仍 approved、
     SUPERSEDE 行=0）→ 续班残稿续写（不重写草案、补账行+归档）→ live 面
     skill md（fm 剥易变时间戳）与 gate1 SUPERSEDE 账行 == 无 kill 参照根
     逐项相等。**已知边界（M9-G2 组修批后如实改写）**：own-conn 逐目标
     commit（账行先于翻标持久）后，kill 落在**后续**目标的账行缝上不再产生
     「已归档无账行」——先前目标账行已随逐目标 commit 持久、续班只补剩余
     目标；本判据取首个目标缝（排序首位），中断态=草案落盘账行未写的机制
     文档化收敛态。

红线（同 evals/skills / tools/eval.py）：既有 .eco 根拒绝；commit fail-fast；
receipts 契约单源 evals/schema.json，不过校验不落地；回执轮换 RECEIPTS_KEEP；
宿主旗标启动即摘。**limit 不消费**：语料=冻结小集，无切片语义——非 None
显式 ValueError。**已注册入闸**（M9-G2 组修批评审必改——原「套件未注册、
注册随接线批」口径被超越）：run_tests GROUPS ``eval-skill-refresh`` 组 +
tools/eval.py._EXTERNAL_SUITE_MODULES「skill-refresh」分发面同批注册；开发
自验直跑 ``python evals/skill_refresh.py`` 口径不变。
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from memory_ecology import (  # noqa: E402
    paths, root as rootmod, similarity, skill_health, skill_refresh, skills,
    store)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/skills.py 同款：dev 直跑时宿主旗标把相似度/检索
# 带位拖出实测标定档 → recall 带位漂 → 判据口径漂）。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")

CORPUS_PATH = HERE / "corpus" / "skill_refresh_v1.jsonl"

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "skill-refresh-drift-gate/1"
CORPUS_VERSION = "skill-refresh-frozen/1"
SEED = 20261128                           # 语料构造唯一随机源（R1，recipe 公开）
TH_DRIFT_DEGRADATION = 0.20               # 漂移后 stale 重放 token 劣化下限
TH_FALLBACK_DEV = 0.10                    # 翻新后回落带（|dev| 上限）
REVIEWER = "评审席"                        # 人审替身（review inbox 语义断言面）
NOTE_BASE = "M9-G2-2 eval 基线班"
NOTE_REFRESH = "M9-G2-2 eval 翻新批准（redistill 草案人审）"
NOTE_RETIRE = "skill-refresh: 退役判据面（retire fork）"
STALE_SUCCESS_ZERO_NOTE = "stale 引导重放后验=尝试跨含 isError → 0.0（真实失败账）"

# 冻结产物 sha256（--rebuild-corpus 重出后必须逐字节一致；漂移即拒出数）。
CORPUS_SHA256 = "5dcf28b57f8840ef9c2e2bfa5e6416509d965f88e80f6afe8efd6500e629006e"


# ══ 语料构造（可执行 recipe：R1 确定性 / R3 重建命令 --rebuild-corpus）══

_PROBES = (
    # 探针名池 48 = 4 族 × 12 段独占：[probe,probe] 窗压不出跨族 support
    # （≥3 即垃圾草案），段内轮换使含探针的跨段长窗逐 occurrence 异形。
    "pwsh", "fs_search", "glob_files", "grep_text", "read_file", "ls_dir",
    "git_status", "cat_file", "find_file", "head_file", "wc_file", "sys_env",
    "ps_proc", "net_stat", "dir_tree", "file_stat", "path_resolve",
    "env_print", "which_bin", "ver_check", "tmp_clean", "log_tail",
    "cfg_read", "dep_list", "cache_ls", "diff_files", "stat_sum",
    "dup_check", "perm_ls", "link_chk", "disk_free", "proc_ls", "port_chk",
    "svc_ls", "job_ls", "hash_sum",
    "idx_ls", "row_count", "tbl_stat", "quota_chk", "bak_ls", "wal_chk",
    "vac_info", "schema_ls", "col_info", "view_ls", "trg_ls", "fk_chk",
)

# 任务文本：族内 4 变体共享多数派词（≥3/4 含——_majority_terms 阈），族间
# 多数派词零共享（版本化 Jaccard / 召回 top1 的家族边界面）。
_TASKS = {
    "T1": [
        "你是调研员。任务：调研自动量化交易策略的数据源与回测口径，产出结构化中文笔记，量化结论须给出处。",
        "你是调研员。任务：梳理量化交易的行情数据接口与回测框架选型，调研结论写成中文笔记，策略参数逐条标注来源。",
        "你是调研员。任务：调研量化回测的滑点与手续费口径，把策略回测结论整理成中文笔记并附数据出处。",
        "你是调研员。任务：调研自动量化策略的风控阈值设定，回测口径逐项核对，产出结构化中文调研笔记。",
    ],
    "T2": [
        "按技能库指引处理插件手册调研：先加载技能，再排查插件手册的安装步骤与兼容性说明，整理成清单。",
        "按技能库指引处理手册核对任务：先加载技能，再排查插件手册版本差异与兼容性矩阵，整理成清单。",
        "按技能库指引处理插件排查任务：先加载技能，再排查手册里的依赖清单与兼容性说明，整理成清单。",
        "按技能库指引处理手册调研任务：先加载技能，再排查插件兼容性与手册安装步骤，整理成清单。",
    ],
    "T3": [
        "批处理作业进入收尾：把作业输出归档到指定目录，汇总执行摘要，然后结束作业进程。",
        "批处理作业进入收尾：把作业输出按日期归档，汇总执行摘要与耗时，然后结束作业进程。",
        "批处理作业进入收尾：把作业输出归档并生成执行摘要，核对退出码后结束作业进程。",
        "批处理作业进入收尾：把作业输出压缩归档，写执行摘要，最后结束作业进程并登记耗时。",
    ],
    "T4": [
        "数据归档窗口到了：把本地库的快照导出备份，做一次空间整理，登记归档位置。",
        "数据归档窗口到了：把本地库快照导出备份，跑空间整理，登记归档位置与体积。",
        "数据归档窗口到了：先导出库快照备份，再做空间整理，登记归档位置与校验和。",
        "数据归档窗口到了：导出本地库快照做备份，顺手空间整理，登记归档位置。",
    ],
}
_QUERY = {   # 重放查询：同任务族、措辞为新任务（共享任务干词面）
    "T1": "你是调研员。任务：调研量化交易的实时行情源与策略回测样本口径，写成结构化中文笔记。",
    "T2": "按技能库指引处理新插件调研：先加载技能，再排查插件手册的升级步骤与兼容性说明，整理成清单。",
    "T3": "批处理作业进入收尾：把作业输出归档到备份卷，汇总执行摘要与失败项，然后结束作业进程。",
    "T4": "数据归档窗口到了：把本地库快照导出备份并做空间整理，登记归档位置。",
}

# 工序（P1 → P2 漂移：web_search 接口退役，site_map 直连索引替代；T3 稳定
# 对照两期全同；T4 P2 停用=零会话——退役判据的零采纳面）。
_FLOW = {
    "T1": {"p1": ["web_search", "web_fetch"], "p2": ["site_map", "web_fetch"]},
    "T2": {"p1": ["skill", "web_search", "web_fetch"],
           "p2": ["skill", "site_map", "web_fetch"]},
    "T3": {"p1": ["job_output", "job_kill"], "p2": ["job_output", "job_kill"]},
    "T4": {"p1": ["db_dump", "db_vacuum"], "p2": None},
}

# 每 op 的 (input_chars, result_chars) 预算：漂移前后工序成本对齐
# （flow(P2)≈flow(P1)——翻新回落判据的结构面，见模块 docstring）。
_BUDGET = {
    "probe": (64, 1024),
    "web_search": (96, 1150), "web_search_fail": (96, 620),
    "web_fetch": (72, 1720), "web_fetch_p2": (72, 1690),
    "site_map": (80, 1180), "skill": (40, 260),
    "job_output": (60, 900), "job_kill": (44, 380),
    "db_dump": (100, 1100), "db_vacuum": (60, 700),
}

# 漂移期失败尝试（旧序首步真实 isError；T2 的重读技能步全 successful——
# 失败落在 web_search，[skill,web_search] 失败簇由 VERIFY 阀挡）。
_ATTEMPT = {
    "T1": [("web_search", "web_search_fail")],
    "T2": [("skill", "skill"), ("web_search", "web_search_fail")],
    "T3": [], "T4": [],
}


def _fill(rng: random.Random, n: int, tag: str) -> str:
    """确定性伪正文（**恰好** n 字符）：种子乱序词池循环、尾截断。长度是
    预算承重面（零随机自由度），词序随机只影响逐字节形态（冻结后固定）。
    循环条件 total-1<n：join 长度 = total−1（词间分隔符），total≥n+1 才保证
    截断后恰 n——原 total<n 条件在 total==n 时输出 n−1（实测复现：T3 末位
    occurrence 的 job_kill 参数 43≠44，P1/P2 对照成本差 1 token，整型截断后
    效用微降被严格小于比较翻转成 stale——对照族零漂移判据被 1 字符打穿）。"""
    pool = ["index", "snapshot", "payload", "records", "dataset", "metrics",
            "log", "cache", "token", "digest", "offset", "cursor", "shard",
            "region", "quota", "window", "sample", "field", "entry", "frame"]
    order = list(range(len(pool)))
    rng.shuffle(order)
    buf: list[str] = []
    total = 0
    while total - 1 < n:
        w = "%s-%s" % (tag, pool[order[len(buf) % len(order)]])
        buf.append(w)
        total += len(w) + 1
    return (" ".join(buf))[:n]


class _Sess:
    """单会话文件发射器（行号即真相——occ 行位随发射即时登记）。"""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self._seq = 0
        self._t = 1792283330332          # 固定基点（零墙钟自由度）

    def _emit(self, obj) -> int:
        self._seq += 1
        self._t += 1700
        self.lines.append(json.dumps(obj, ensure_ascii=False))
        return len(self.lines) - 1

    def task(self, text: str) -> int:
        return self._emit({"type": "user/message", "seq": self._seq,
                           "time": self._t, "surfaceOp": "append",
                           "data": {"source": {"kind": "user"},
                                    "content": [{"type": "text",
                                                 "text": text}]}})

    def call(self, name: str, args: str, cid: str) -> int:
        return self._emit({"type": "tool/call", "seq": self._seq,
                           "time": self._t,
                           "data": {"name": name, "arguments": args,
                                    "callId": cid}})

    def result(self, out: str, cid: str, error: bool) -> int:
        return self._emit({"type": "tool/result", "seq": self._seq,
                           "time": self._t,
                           "data": {"message": {"toolCallId": cid,
                                                "content": [{"type": "text",
                                                             "text": out}],
                                                "isError": error}}})


def _occurrence(s: _Sess, rng: random.Random, task: str, probes, pause: str,
                steps, budgets, attempt, occ_i: int):
    """一个 occurrence：探针噪声 ×3 +（漂移期）旧序失败尝试 + 重整探针 +
    规范工序。返回 (task_line, flow_line0, flow_line1, attempt_span)。"""
    task_line = s.task(task)
    counter = [0]

    def op(name: str, bkey: str, error: bool = False) -> int:
        counter[0] += 1
        cid = "c%d-%d" % (occ_i, counter[0])
        ic, rc = budgets[bkey]
        ln = s.call(name, _fill(rng, ic, name), cid)
        s.result(_fill(rng, rc, name + ".out"), cid, error)
        return ln

    for p in probes:
        op(p, "probe")
    attempt_span = None
    if attempt:
        a0 = a1 = None
        for name, bkey in attempt:
            ln = op(name, bkey, error=bkey.endswith("_fail"))
            a0 = ln if a0 is None else a0
            a1 = ln
        attempt_span = [a0, a1]
        # 重整探针（名随 occurrence 轮换、族内分段）：打断「失败尝试+恢复
        # 工序」连续长窗——否则含失败步的长窗（verify=0，草案期被挡）仍会在
        # 极大化认领阶段占走恢复工序出现位，把干净短窗饿死（原型实测复现）。
        op(pause, "probe")
    f0 = f1 = None
    for name in steps:
        bkey = "web_fetch_p2" if name == "web_fetch" and "web_fetch_p2" \
            in budgets else name
        ln = op(name, bkey)
        f0 = ln if f0 is None else f0
        f1 = ln
    return task_line, f0, f1, attempt_span


def build_corpus() -> list[dict]:
    """两期漂移语料构造（确定性；SEED 唯一随机源）。返回 jsonl 记录序列
    （meta → family×4 → session×14 → occ×28 → task×4）。"""
    rng = random.Random(SEED)
    recs: list[dict] = []
    occs: list[dict] = []
    sessions: list[dict] = []
    # 语料历法：4 窗 × 7 天、锚 2026-11-30——与 dream skill-health 班缺省
    # 窗径（WINDOW_DAYS×N_WINDOWS 回铺）同构，健康账显式窗与机制缺省窗可对表。
    cal = [["2026-11-02T00:00:00", "2026-11-09T00:00:00"],
           ["2026-11-09T00:00:00", "2026-11-16T00:00:00"],
           ["2026-11-16T00:00:00", "2026-11-23T00:00:00"],
           ["2026-11-23T00:00:00", "2026-11-30T00:00:00"]]
    for period in ("p1", "p2"):
        for fam in ("T1", "T2", "T3", "T4"):
            if _FLOW[fam]["p2"] is None and period == "p2":
                continue                   # T4 停用：P2 零会话（零采纳面）
            base = ("T1", "T2", "T3", "T4").index(fam) * 12
            for si, sess_name in enumerate(("a", "b")):
                s = _Sess()
                for occ_i in range(si * 2, si * 2 + 2):
                    probes = [_PROBES[base + occ_i * 3 + j] for j in range(3)]
                    budgets = dict(_BUDGET)
                    if period == "p2":
                        budgets["web_fetch"] = budgets["web_fetch_p2"]
                    tl, f0, f1, at = _occurrence(
                        s, rng, _TASKS[fam][occ_i], probes,
                        _PROBES[base + (occ_i * 3 + 3) % 12],
                        _FLOW[fam][period], budgets,
                        _ATTEMPT[fam] if period == "p2" else [], occ_i)
                    occs.append({"r": "occ", "family": fam, "period": period,
                                 "file": "session-%s-%s%s.jsonl" % (
                                     fam.lower(), period, sess_name),
                                 "task_line": tl, "flow_line0": f0,
                                 "flow_line1": f1,
                                 **({"attempt": at} if at else {})})
                sessions.append({"r": "session", "period": period,
                                 "file": "session-%s-%s%s.jsonl" % (
                                     fam.lower(), period, sess_name),
                                 "lines": s.lines})
    recs.append({"r": "meta", "corpus": "skill-refresh",
                 "corpus_version": CORPUS_VERSION, "seed": SEED,
                 "generator": "evals/skill_refresh.py#build_corpus",
                 "calendar": cal,
                 "budgets": {k: list(v) for k, v in _BUDGET.items()},
                 "flow": {f: _FLOW[f] for f in _FLOW},
                 "drift_note": "web_search 接口退役 → site_map 直连索引；"
                               "漂移期 occurrence 含旧序首步真实失败尝试"
                               "（isError）；T4 P2 停用（零采纳退役面）"})
    for fam in ("T1", "T2", "T3", "T4"):
        recs.append({"r": "family", "id": fam,
                     "stable": fam in ("T3", "T4"), "flow": _FLOW[fam],
                     "tasks": _TASKS[fam], "query": _QUERY[fam]})
    recs.extend(sessions)
    recs.extend(occs)
    for fam in ("T1", "T2", "T3", "T4"):
        recs.append({"r": "task", "id": "q-" + fam, "family": fam,
                     "query": _QUERY[fam], "expect": fam})
    return recs


def rebuild_corpus(out_path: Path) -> str:
    """语料重建（R3：--rebuild-corpus 入口）。确定性：同 seed 重跑逐字节
    一致——不一致即构造面破损（frozen sha 对账会红）。返回 sha256。"""
    blob = "\n".join(json.dumps(r, ensure_ascii=False) for r in build_corpus())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    paths.write_atomic(out_path, blob)
    return hashlib.sha256(out_path.read_bytes()).hexdigest()


def load_corpus() -> tuple[str, dict, dict, dict, list, list]:
    """冻结语料消费面：sha 复算对账（漂移即 RuntimeError 拒出数）→ 解包。
    返回 (sha, meta, families, queries, sessions, occurrences)。"""
    if not CORPUS_PATH.is_file():
        raise RuntimeError("冻结语料缺席：%s（--rebuild-corpus 重出）"
                           % CORPUS_PATH)
    blob = CORPUS_PATH.read_bytes()
    sha = hashlib.sha256(blob).hexdigest()
    if sha != CORPUS_SHA256:
        raise RuntimeError("冻结语料漂移（sha256 对账红）：%s…≠ 钉值 %s…——"
                           "变更必 bump corpus_version 并重钉"
                           % (sha[:12], CORPUS_SHA256[:12]))
    meta = fams = queries = None
    sessions: dict[str, list[str]] = {}
    occs: list[dict] = []
    for line in blob.decode("utf-8").splitlines():
        r = json.loads(line)
        kind = r["r"]
        if kind == "meta":
            meta = r
            if r.get("corpus_version") != CORPUS_VERSION:
                raise RuntimeError("corpus_version %r ≠ 判据锚 %r"
                                   % (r.get("corpus_version"), CORPUS_VERSION))
        elif kind == "family":
            fams = fams or {}
            fams[r["id"]] = r
        elif kind == "session":
            sessions[r["file"]] = r["lines"]
        elif kind == "occ":
            occs.append(r)
        elif kind == "task":
            queries = queries or {}
            queries[r["family"]] = r
    return sha, meta, fams, queries, sessions, occs


# ══ 重放账（harness：字符代理 token，零 LLM 合成替身）══════════════════

def _window_io(lines: list[str], lo: int, flow_hi: int) -> list[dict]:
    """[lo..] 行窗事件账（skills._occurrence_account 同口径）：从任务陈述行
    起直到规范工序末步回执收口（上限 flow_hi+15——回执与后续 call 交错时不
    漏收口）。事件 = (name, ic, rc, ok, line)。"""
    events: list[dict] = []
    pending: dict[str, int] = {}
    orphan: list[int] = []
    end = min(flow_hi + 15, len(lines) - 1)
    for i in range(lo, end + 1):
        if not lines[i].strip():
            continue
        try:
            obj = json.loads(lines[i])
        except ValueError:
            continue
        t, data = obj.get("type"), obj.get("data")
        if not isinstance(data, dict):
            continue
        if t == "tool/call":
            args = data.get("arguments")
            events.append({"name": str(data.get("name") or ""),
                           "ic": len(args) if isinstance(args, str) else 0,
                           "rc": 0, "ok": None, "line": i})
            cid = str(data.get("callId") or "")
            if cid:
                pending[cid] = len(events) - 1
            else:
                orphan.append(len(events) - 1)
        elif t == "tool/result":
            msg = data.get("message") or {}
            cid = str(msg.get("toolCallId") or "") \
                if isinstance(msg, dict) else ""
            text = "".join(b.get("text") or "" for b in (msg.get("content")
                                                         or [])
                           if isinstance(b, dict))
            idx = pending.pop(cid, None) if cid else None
            if idx is None and orphan:
                idx = orphan.pop(0)
            if idx is not None:
                events[idx]["rc"] = len(text)
                events[idx]["ok"] = not msg.get("isError", False)
        if i >= flow_hi and not pending and not orphan:
            break
    return events


def _phase_accounts(occurrences, sessions) -> dict:
    """(family, period) → 窗账均值（baseline/flow/尝试后验）。occ 行位是
    truth 冻结面，窗账逐 occurrence 复算取均值——与 skills._skill_baseline
    同构（探索噪声进 baseline、失败尝试进 P2 baseline、flow 只算规范工序跨）。"""
    acc: dict[tuple, list] = {}
    for o in occurrences:
        lines = sessions[o["file"]]
        evs = _window_io(lines, o["task_line"], o["flow_line1"])
        flow = [e for e in evs
                if o["flow_line0"] <= e["line"] <= o["flow_line1"]]
        att = o.get("attempt")
        att_evs = [e for e in evs if att and att[0] <= e["line"] <= att[1]]
        acc.setdefault((o["family"], o["period"]), []).append({
            "baseline": sum(e["ic"] + e["rc"] for e in evs),
            "flow": sum(e["ic"] + e["rc"] for e in flow),
            "flow_failed": any(e["ok"] is False for e in flow),
            "att_failed": (any(e["ok"] is False for e in att_evs)
                           if att else None)})
    out = {}
    for key, rows in acc.items():
        n = len(rows)
        out[key] = {
            "n": n,
            "baseline": sum(r["baseline"] for r in rows) / n,
            "flow": sum(r["flow"] for r in rows) / n,
            "stale_success": (sum(0.0 if r["att_failed"] else 1.0
                                  for r in rows) / n),
            "fresh_success": 1.0 - sum(1 for r in rows
                                       if r["flow_failed"]) / n,
        }
    return out


# ══ 主跑 ══════════════════════════════════════════════════════════════

def _steps_of(root, sid: str) -> list[str]:
    sk = skills.load_skill(root, sid)
    return [s for s in str(sk.get("steps") or "").split(",") if s]


def _match_family(root, written: list, truth: dict) -> dict:
    """机制产物 ↔ truth 双向核对面：蒸馏/redistill 草案步骤 == 冻结真值工序
    （不匹配即语料-机制契约破损，fail-fast）。返回 family → skill id。"""
    out: dict[str, str] = {}
    for w in written:
        st = _steps_of(root, w["id"])
        for f, ops in truth.items():
            if st == ops and f not in out.values():
                out[f] = w["id"]
                break
    return out


def _phase_baseline(root, p1: Path, p2: Path, families, queries, accounts,
                    calendar):
    """基线班（确定性，main/crash/ref 三根共用）：P1 蒸馏 → approve ×4 →
    基线重放双跑（w1/w2）→ 漂移期 stale 重放双跑（w3/w4，T3 对照继续重放）
    → 显式历法 recompute。返回 (v1, fresh, stale, ctrl_dev, md1)。"""
    truth_p1 = {f: families[f]["flow"]["p1"] for f in families}
    d1 = skills.distill(root, sessions=p1)
    if not d1.get("ok"):
        raise RuntimeError("P1 蒸馏失败：%s" % d1)
    v1 = _match_family(root, d1["written"], truth_p1)
    if set(v1) != set(truth_p1):
        raise RuntimeError("P1 蒸馏草案与真值工序不匹配：matched=%s written=%s"
                           % (v1, d1["written"]))
    for sid in v1.values():
        rv = skills.review(root, sid, "approve", reviewer=REVIEWER,
                           note=NOTE_BASE)
        if not rv.get("ok"):
            raise RuntimeError("基线班 approve 失败：%s" % rv)
    md1 = {f: Path(skills.load_skill(root, v1[f])["file"]).stat().st_size
           for f in v1}
    fresh = {f: md1[f] + accounts[(f, "p1")]["flow"] for f in ("T1", "T2", "T3")}
    stale = {f: md1[f] + accounts[(f, "p2")]["baseline"] for f in ("T1", "T2")}
    ctrl = md1["T3"] + accounts[("T3", "p2")]["flow"]

    ts = [w[0].replace("T00:00:00", "") + "T09:00:00" for w in calendar]
    conn = root.connect()
    try:
        def emit(wi: int, rows: dict) -> None:
            evs = []
            for f, kinds in rows.items():
                evs.append({"skill_id": v1[f], "kind": "hit", "ts": ts[wi],
                            "evidence": "replay q-%s" % f})
                for kind, tok in kinds.items():
                    evs.append({"skill_id": v1[f], "kind": kind, "ts": ts[wi],
                                "tokens": int(tok),
                                "evidence": "replay q-%s w%d" % (f, wi + 1)})
            r = skill_health.ingest(conn, evs)
            if not r.get("ok") or r.get("rejected"):
                raise RuntimeError("遥测拒账：%s" % r)
            conn.commit()

        # w1/w2 漂移前基线双跑（hit+adopt+replay；同 tokens → 效用同点，
        # 冷启动先验窗不积累 streak——判据对 prior 稳健的结构面）
        emit(0, {f: {"adopt": 0, "replay": fresh[f]}
                 for f in ("T1", "T2", "T3")})
        emit(1, {f: {"adopt": 0, "replay": fresh[f]}
                 for f in ("T1", "T2", "T3")})
        rec1 = skill_health.recompute(root, conn=conn, windows=calendar)
        conn.commit()
        if not rec1.get("ok") or skill_health.health(conn)["stale_now"]:
            raise RuntimeError("漂移前基线班出现 stale（判据前提破损）：%s"
                               % rec1.get("changed"))
        # w3/w4 漂移期：T1/T2 stale 重放（无 adopt——工序失败；invalidate=
        # 真实失败信号）；T3 对照继续重放（环境漂移不涉该族 → 效用恒定）
        post = {f: {"replay": stale[f], "invalidate": 0} for f in ("T1", "T2")}
        post["T3"] = {"adopt": 0, "replay": ctrl}
        emit(2, post)
        emit(3, post)
        rec2 = skill_health.recompute(root, conn=conn, windows=calendar)
        conn.commit()
        if not rec2.get("ok"):
            raise RuntimeError("漂移班对账失败：%s" % rec2)
    finally:
        conn.close()
    return v1, fresh, stale, (ctrl - fresh["T3"]) / fresh["T3"], md1


KILL_CODE = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from memory_ecology import root as rootmod, skill_refresh
_orig = skill_refresh._supersede_row
def killer(conn, old_id, new_id, old_v, new_v):
    if old_id == sys.argv[3]:
        os._exit(9)          # 真实 kill：草案已落盘、账行未写、旧版未翻标
    return _orig(conn, old_id, new_id, old_v, new_v)
skill_refresh._supersede_row = killer
skill_refresh.redistill(rootmod.Root(sys.argv[2]).open(create=False),
                        sessions=sys.argv[4])
print("completed")            # 活到这里 = 没被 kill 住（判据会红）
"""

_VOLATILE_FM = ("created", "updated", "superseded_at", "retired_at",
                "revived_at", "review_at")


def _live_snapshot(root) -> tuple[list, list]:
    """live 面 skill md 快照（fm 剥易变时间戳）+ gate1 SUPERSEDE 账行——
    kill 续跑终态与无 kill 参照根的对账基准（registry 测试 snapshot 同款
    纪律：时间戳列不进对账面）。"""
    files = []
    for p in sorted(skills.skill_dir(root).glob("skill-*.md")):
        fm, _body = store.parse_frontmatter(p.read_text(encoding="utf-8"))
        for k in _VOLATILE_FM:
            fm.pop(k, None)
        files.append((p.name, json.dumps(fm, ensure_ascii=False,
                                         sort_keys=True)))
    conn = root.connect()
    try:
        rows = conn.execute(
            "SELECT gate, action, subject_id, target, note FROM ledger_events "
            "WHERE gate='gate1' AND action='SUPERSEDE' ORDER BY subject_id"
        ).fetchall()
    finally:
        conn.close()
    return files, [tuple(r) for r in rows]


def _phase_crash(seed_state: dict) -> dict:
    """崩溃注入可续跑：crash/ref 两根同态（_phase_baseline 确定性重植）→
    真子进程 kill 进首个目标的「草案落盘 → 账行」缝 → 中断态断言 → 续班
    残稿续写 → 终态 == 参照根。返回判据面回执。"""
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-sr-crash-"))
    try:
        p1c, p2c = tmp / "p1", tmp / "p2"
        _materialize_sessions(p1c, p2c, seed_state["sessions"])
        crash = rootmod.init_root(tmp / "crash")
        ref = rootmod.init_root(tmp / "ref")
        v1c, *_ = _phase_baseline(crash, p1c, p2c, seed_state["families"],
                                  seed_state["queries"],
                                  seed_state["accounts"],
                                  seed_state["calendar"])
        v1r, *_ = _phase_baseline(ref, p1c, p2c, seed_state["families"],
                                  seed_state["queries"],
                                  seed_state["accounts"],
                                  seed_state["calendar"])
        if v1c != v1r:
            raise RuntimeError("crash/ref 两根基线态不同源：%s vs %s"
                               % (v1c, v1r))
        # kill 点 = redistill 目标面（id 升序）**首个**目标的账行缝——机制
        # 文档化的残稿收敛态（own-conn 逐目标 commit 后，后续目标缝的 kill
        # 只留先前目标的已持久账行+归档、续班补剩余——见模块 docstring）。
        stale_ids = sorted(v1c[f] for f in ("T1", "T2"))
        target = stale_ids[0]
        p = subprocess.run(
            [sys.executable, "-c", KILL_CODE, str(REPO / "src"),
             str(crash.path), target, str(p2c)],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=180,
            env={**os.environ, "PYTHONPATH": str(REPO / "src"),
                 "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
        killed = p.returncode == 9
        # 中断态：残稿 pending 在场（supersedes=目标）、旧版仍 approved、
        # SUPERSEDE 行=0（os._exit 丢弃未提交事务——文件写已持久）
        draft_fm = None
        for q in sorted(skills.skill_dir(crash).glob("skill-*.md")):
            fm, _ = store.parse_frontmatter(q.read_text(encoding="utf-8"))
            if fm.get("status") == "pending" and \
                    fm.get("supersedes") == target:
                draft_fm = fm
        old_fm = skills.load_skill(crash, target)
        conn = crash.connect()
        try:
            n_rows = conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate='gate1' AND "
                "action='SUPERSEDE'").fetchone()[0]
        finally:
            conn.close()
        interrupted = bool(killed and draft_fm is not None
                           and old_fm.get("status") == "approved"
                           and n_rows == 0)
        # 续班（残稿续写：不重写残稿、补账行+归档；其余目标全处理）
        rd = skill_refresh.redistill(crash, sessions=p2c)
        resumed = bool(rd.get("ok"))
        if resumed:
            resumed = target not in [w["supersedes"] for w in rd["written"]] \
                and sorted(a["id"] for a in rd["archived"]) == stale_ids
            old_fm = skills.load_skill(crash, target)
            resumed = resumed and old_fm.get("status") == "retired" \
                and old_fm.get("superseded_by") == (draft_fm or {}).get("id")
        if not skill_refresh.redistill(ref, sessions=p2c).get("ok"):
            raise RuntimeError("参照根 redistill 失败")
        same = _live_snapshot(crash) == _live_snapshot(ref)
        return {"killed": killed, "returncode": p.returncode,
                "interrupted_state": interrupted, "resumed": resumed,
                "terminal_equals_reference": same,
                "draft_id": (draft_fm or {}).get("id"),
                "target": target}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _materialize_sessions(p1: Path, p2: Path, sessions: dict) -> None:
    """冻结 jsonl → 会话文件（解包确定性与冻结字节一致——materialize 不改
    内容，只按 period 分目录供 iter_session_files 消费）。"""
    for period, d in (("p1", p1), ("p2", p2)):
        d.mkdir(parents=True, exist_ok=True)
        for fname, lines in sessions.items():
            if "-%s" % period in fname:
                (d / fname).write_text("\n".join(lines) + "\n",
                                       encoding="utf-8")


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """⑬续 M9-G2-2 两期漂移量化门的编程入口（分发契约同 evals.skills.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/distill/review/redistill/
      retire 是就地写，误传生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-skill-refresh-<stamp>.json）。
    - ``limit``：**不消费**（冻结小集无切片语义）——非 None 显式 ValueError。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/"
                           "distill/review/redistill/retire（就地写），拒绝"
                           "（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件语料=冻结小集，无 limit 切片语义；正式口径"
                         "恒跑全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    sha, meta, families, queries, _sessions, occs = load_corpus()
    calendar = [tuple(w) for w in meta["calendar"]]
    accounts = _phase_accounts(occs, _sessions)

    # ── 1) 基线班 + 漂移班（telemetry + 显式历法对账）──────────────────
    main_root = rootmod.init_root(root / "main")
    p1, p2 = root / "corpus" / "p1", root / "corpus" / "p2"
    _materialize_sessions(p1, p2, _sessions)
    seed_state = {"families": families, "queries": queries,
                  "accounts": accounts, "calendar": calendar,
                  "sessions": _sessions}
    v1, fresh, stale, ctrl_dev, _md1 = _phase_baseline(
        main_root, p1, p2, families, queries, accounts, calendar)

    # ── 2) 判据①：漂移劣化 ≥20%（逐族 + 对照族 ≈0）───────────────────
    degr = {f: (stale[f] - fresh[f]) / fresh[f] for f in ("T1", "T2")}
    conn = main_root.connect()
    try:
        stale_now = skill_health.health(conn)["stale_now"]
    finally:
        conn.close()
    stale_expected = sorted(v1[f] for f in ("T1", "T2"))
    drift_pass = (all(d >= TH_DRIFT_DEGRADATION for d in degr.values())
                  and stale_now == stale_expected and abs(ctrl_dev) <= 0.05)

    # ── 3) 判据②前半：翻新（① redistill → 人审 approve v2）───────────
    truth_p2 = {f: families[f]["flow"]["p2"] for f in ("T1", "T2")}
    rd = skill_refresh.redistill(main_root, sessions=p2)
    if not rd.get("ok") or len(rd.get("written") or []) != 2 \
            or len(rd.get("archived") or []) != 2:
        raise RuntimeError("redistill 班回执异常：%s" % rd)
    v2 = _match_family(main_root, rd["written"], truth_p2)
    versioning_rows = []
    versioning_pass = set(v2) == {"T1", "T2"}
    for f in ("T1", "T2"):
        sk = skills.load_skill(main_root, v2[f])
        old = skills.load_skill(main_root, v1[f])
        ok = (sk.get("ok") and sk["status"] == "pending"
              and str(sk["version"]) == "2" and sk["supersedes"] == v1[f]
              and old["status"] == "retired"
              and old.get("fate") == "superseded"
              and old.get("superseded_by") == v2[f]
              and Path(old["file"]).is_file())
        versioning_rows.append({"family": f, "v2": v2[f], "v1": v1[f],
                                "ok": bool(ok)})
        versioning_pass = versioning_pass and bool(ok)
    conn = main_root.connect()
    try:
        sup_rows = conn.execute(
            "SELECT count(*) FROM ledger_events WHERE gate='gate1' AND "
            "action='SUPERSEDE'").fetchone()[0]
    finally:
        conn.close()
    versioning_pass = versioning_pass and sup_rows == 2
    for f in ("T1", "T2"):
        rv = skills.review(main_root, v2[f], "approve", reviewer=REVIEWER,
                           note=NOTE_REFRESH)
        if not rv.get("ok"):
            raise RuntimeError("翻新批准失败：%s" % rv)

    # ── 4) 判据②后半：v2 重放回落 ±10% 且成功率不降 ───────────────────
    md2 = {f: Path(skills.load_skill(main_root, v2[f])["file"]).stat().st_size
           for f in v2}
    v2cost = {f: md2[f] + accounts[(f, "p2")]["flow"] for f in ("T1", "T2")}
    dev = {f: (v2cost[f] - fresh[f]) / fresh[f] for f in ("T1", "T2")}
    succ_fresh = {f: accounts[(f, "p1")]["fresh_success"]
                  for f in ("T1", "T2", "T3")}
    succ_v2 = {f: (1.0 if skills._fm_float(
        skills.load_skill(main_root, v2[f]).get("verify_ratio"), 0.0)
        >= skills.VERIFY_MIN_RATIO else accounts[(f, "p2")]["fresh_success"])
        for f in ("T1", "T2")}
    stale_succ = {f: accounts[(f, "p2")]["stale_success"] for f in ("T1", "T2")}
    fallback_pass = all(abs(d) <= TH_FALLBACK_DEV for d in dev.values()) \
        and all(succ_v2[f] >= succ_fresh[f] for f in ("T1", "T2"))

    # 召回面断言：retired v1 退出（整面不见，不只 top1）、v2 top1、T3 对照不动
    recall_rows = []
    for f in ("T1", "T2", "T3"):
        hits = skills.recall(main_root, queries[f]["query"],
                             k=skills.RECALL_TOP + 1)
        want = v2.get(f, v1[f])
        hit_ids = [h["id"] for h in hits]
        recall_rows.append({"task": "q-" + f, "top1": hits[0]["id"]
                            if hits else None, "expect": want,
                            "score": hits[0]["score"] if hits else None,
                            "ok": bool(hits) and hits[0]["id"] == want})
        if f in ("T1", "T2"):
            # retired 旧版必须整面退出（status != approved 不进召回面）
            recall_rows[-1]["v1_absent"] = v1[f] not in hit_ids
    recall_pass = all(r["ok"] for r in recall_rows) and all(
        r.get("v1_absent", True) for r in recall_rows)

    # ── 5) v2 遥测（末窗）+ 重对账：stale_now 恰集不变 ─────────────────
    ts_last = calendar[-1][0].replace("T00:00:00", "") + "T15:00:00"
    conn = main_root.connect()
    try:
        evs = []
        for f in ("T1", "T2"):
            evs += [{"skill_id": v2[f], "kind": "hit", "ts": ts_last,
                     "evidence": "replay q-%s v2" % f},
                    {"skill_id": v2[f], "kind": "adopt", "ts": ts_last,
                     "evidence": "replay q-%s v2" % f},
                    {"skill_id": v2[f], "kind": "replay", "ts": ts_last,
                     "tokens": int(v2cost[f]),
                     "evidence": "replay q-%s v2" % f}]
        r = skill_health.ingest(conn, evs)
        if not r.get("ok") or r.get("rejected"):
            raise RuntimeError("v2 遥测拒账：%s" % r)
        conn.commit()
        rec3 = skill_health.recompute(main_root, conn=conn, windows=calendar)
        conn.commit()
        if not rec3.get("ok"):
            raise RuntimeError("翻新班对账失败：%s" % rec3)
        stale_now = skill_health.health(conn)["stale_now"]
        drift_pass = drift_pass and stale_now == stale_expected

        # ── 6) 判据③：退役零误杀（③ retire fork）─────────────────────
        rt = skill_refresh.retire(main_root, conn=conn, windows=calendar)
        conn.commit()
        if not rt.get("ok"):
            raise RuntimeError("retire 班失败：%s" % rt)
        retired_ids = [m["id"] for m in rt["retired"]]
        skipped_by = {s["id"]: s["reason"] for s in rt["skipped"]}
        ev_path = Path(rt["evicted_dir"]) / ("%s.md" % v1["T4"])
        ev_fm = store.parse_frontmatter(
            ev_path.read_text(encoding="utf-8"))[0] if ev_path.is_file() else {}
        t3_fm = skills.load_skill(main_root, v1["T3"])
        t3_hits = skills.recall(main_root, queries["T3"]["query"], k=1)
        retire_rows = conn.execute(
            "SELECT subject_id, action, gate FROM ledger_events "
            "WHERE note LIKE 'skill-retire%'").fetchall()
        retire_pass = (
            retired_ids == [v1["T4"]]                       # 恰集：只杀死技能
            and skipped_by.get(v1["T3"]) == "adopted-in-window"
            and all(skipped_by.get(v2[f]) == "adopted-in-window"
                    for f in ("T1", "T2"))                   # 活技能全保
            and ev_fm.get("status") == "retired" and ev_fm.get("retired_at")
            and not (skills.skill_dir(main_root)
                     / ("%s.md" % v1["T4"])).exists()        # 零物理删除：搬档
            and (v1["T4"], "archive", "gate4") in [tuple(r) for r in retire_rows]
            and t3_fm.get("status") == "approved"            # 对照族未误杀
            and bool(t3_hits) and t3_hits[0]["id"] == v1["T3"])

        # ── 7) 判据④：幂等 diff 空（全链重放）─────────────────────────
        d3 = skills.distill(main_root, sessions=p2)
        rd3 = skill_refresh.redistill(main_root, sessions=p2)
        rt3 = skill_refresh.retire(main_root, conn=conn, windows=calendar)
        conn.commit()
        rec4 = skill_health.recompute(main_root, conn=conn, windows=calendar)
        conn.commit()
        # 同批遥测重放：同 (skill,kind,ts,tokens,evidence) → 同 eid → INSERT
        # OR IGNORE 零新行（ingest 幂等的直接计量）。
        ts_w3 = calendar[2][0].replace("T00:00:00", "") + "T09:00:00"
        r_again = skill_health.ingest(
            conn, [{"skill_id": v1["T1"], "kind": "hit", "ts": ts_w3,
                    "evidence": "replay q-T1"}])
        conn.commit()
        idem = {"distill_written": len(d3.get("written") or []),
                "redistill_targets": len(rd3.get("targets") or []),
                "retire_retired": len(rt3.get("retired") or []),
                "recompute_changed": len(rec4.get("changed") or []),
                "ingest_reemitted": r_again.get("emitted")}
        idempotent_pass = (not d3.get("written") and not rd3.get("targets")
                           and not rt3.get("retired")
                           and rec4.get("changed") == []
                           and r_again.get("emitted") == 0)
    finally:
        conn.close()

    # ── 8) 判据⑤：崩溃注入可续跑（独立双根，真子进程 kill）────────────
    crash = _phase_crash(seed_state)
    crash_pass = bool(crash["killed"] and crash["interrupted_state"]
                      and crash["resumed"]
                      and crash["terminal_equals_reference"])

    # ── 判据（挂工作项 M9-G2-2 口径；机制断言同账）────────────────────
    criteria = {
        "version": CRITERIA_VERSION,
        "drift_degradation": round(sum(degr.values()) / len(degr), 4),
        "drift_degradation_per_family": {f: round(d, 4)
                                         for f, d in degr.items()},
        "drift_degradation_threshold": TH_DRIFT_DEGRADATION,
        "drift_degradation_pass": drift_pass,
        "refresh_fallback_dev": round(sum(dev.values()) / len(dev), 4),
        "refresh_fallback_dev_per_family": {f: round(d, 4)
                                            for f, d in dev.items()},
        "refresh_fallback_threshold": TH_FALLBACK_DEV,
        "refresh_fallback_pass": fallback_pass,
        "refresh_versioning_pass": versioning_pass,
        "refresh_recall_pass": recall_pass,
        "retire_zero_collateral_pass": retire_pass,
        "idempotent_diff_pass": idempotent_pass,
        "crash_resume_pass": crash_pass,
    }
    criteria["passed"] = all(v for k, v in criteria.items()
                             if k.endswith("_pass"))

    notes = (
        "⑬续 技能翻新闭环量化门（M9-G2-2，%s；语料 %s corpus_sha=%s）：机制层"
        "src/memory_ecology/skill_refresh.py（①redistill：stale×重聚类→v2 草案"
        "pending/supersedes/version+1+旧版就地 retired 零删除+gate1 SUPERSEDE 行"
        "；③retire：连续 %d 窗零采纳且非 poignancy 保护→evicted 档+gate4 "
        "archive 行）×skill_health（效用滑动窗/stale 投影，显式语料历法 %s）×"
        "skills（蒸馏/版本化/召回/review）。语料=构造两期漂移 jsonl v1（种子 "
        "%d、sha 钉死对账、recipe 即本模块 build_corpus）：T1/T2 漂移（"
        "web_search 退役→site_map 替代，触发 Jaccard 续版路）、T3 稳定对照、"
        "T4 P2 停用零采纳退役面；漂移期含旧序真实失败尝试（isError）。判据："
        "漂移后 stale 重放 token（字符代理=tool I/O+skill md 字节）劣化 ≥%.0f%%"
        "（逐族）且 stale_now=={v1-T1,v1-T2}；翻新（redistill+人审 approve）后"
        "回落漂移前基线 ±%.0f%% 且成功率不降；退役 retired=={v1-T4} 恰集、"
        "adopted-in-window 逐技能守卫留账、evicted 零物理删除；幂等=distill/"
        "redistill/retire/recompute/ingest 全链重放零新写零 diff；崩溃=真子"
        "进程 os._exit(9) 打进 redistill 首目标「草案落盘→账行」缝→残稿续写"
        "→终态==无 kill 参照根（fm 剥易变时间戳+账行逐项相等）。重放 harness="
        "合成替身（零 LLM，非真模型会话重放；adopt=引导重放按工序成功执行、"
        "stale 重放失败无 adopt 有 invalidate——效用差归因如实），公开层接入"
        "前超越主张挂起（蓝图⑬ 同⑱条款）。limit 不消费（无切片语义）。套件"
        "已注册入闸（M9-G2 组修批：run_tests GROUPS eval-skill-refresh 组 + "
        "tools/eval.py --suite skill-refresh 分发面），直跑自验口径不变。"
        "合成替身口径：dataset_placeholder=true + "
        "answering_model_placeholder=true。"
        % (CRITERIA_VERSION, CORPUS_VERSION, sha[:12],
           skill_refresh.RETIRE_WINDOWS, "7d×4（锚 2026-11-30）", SEED,
           TH_DRIFT_DEGRADATION * 100, TH_FALLBACK_DEV * 100))

    record = harness_judge.base_record(
        suite="skill-refresh", dataset="skill-refresh-v1",
        dataset_version=CORPUS_VERSION, dataset_sha=sha,
        mode="skill-refresh:%s" % similarity.backend(), caliber_notes=notes,
        commit=commit)
    record["dataset_placeholder"] = True          # 构造语料+合成重放替身口径
    record["metrics"] = {
        "drift_degradation": criteria["drift_degradation"],
        "refresh_fallback_dev": criteria["refresh_fallback_dev"],
        "control_dev": round(ctrl_dev, 4),
        "stale_success": {f: round(s, 4) for f, s in stale_succ.items()},
        "fresh_success": {f: round(s, 4) for f, s in succ_fresh.items()},
        "v2_success": {f: round(s, 4) for f, s in succ_v2.items()},
    }
    record["criteria"] = criteria
    record["replay_table"] = [
        {"task": "q-" + f, "family": f, "phase": "fresh/p1",
         "cost_chars": round(fresh[f], 1), "success": round(succ_fresh[f], 4)}
        for f in ("T1", "T2", "T3")] + [
        {"task": "q-" + f, "family": f, "phase": "stale/p2",
         "cost_chars": round(stale[f], 1),
         "success": round(stale_succ[f], 4),
         "degradation": round(degr[f], 4)} for f in ("T1", "T2")] + [
        {"task": "q-T3", "family": "T3", "phase": "control/p2",
         "cost_chars": round(fresh["T3"] * (1 + ctrl_dev), 1),
         "success": round(succ_fresh["T3"], 4), "degradation":
             round(ctrl_dev, 4)}] + [
        {"task": "q-" + f, "family": f, "phase": "refreshed/p2",
         "cost_chars": round(v2cost[f], 1), "success": round(succ_v2[f], 4),
         "fallback_dev": round(dev[f], 4)} for f in ("T1", "T2")]
    record["stale_detection"] = {"stale_now": stale_now,
                                 "expected": stale_expected}
    record["versioning_rows"] = versioning_rows
    record["recall_rows"] = recall_rows
    record["retire"] = {"retired": retired_ids, "skipped": rt["skipped"],
                        "protected": rt["protected"],
                        "evicted_dir": rt["evicted_dir"],
                        "rows": [tuple(r) for r in retire_rows]}
    record["idempotent"] = idem
    record["crash"] = crash
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "skill-refresh")
    return {**record, "receipts_path": str(out)}


def render_markdown(record: dict) -> str:
    """replay 表 → markdown（人工可读档；None 记 '-'，不编 0——
    evals.skills.render_markdown 同款纪律）。"""
    fmt = lambda v: "-" if v is None else ("%.4f" % v if isinstance(v, float)
                                           else str(v))
    lines = ["| task | family | phase | cost 字符 | success | 劣化/回落 |",
             "|---|---|---|---|---|---|"]
    for r in record["replay_table"]:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["task"], r["family"], r["phase"], fmt(r["cost_chars"]),
            fmt(r["success"]),
            fmt(r.get("degradation", r.get("fallback_dev")))))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int) -> int:
    """回执轮换：d 下 receipts-*.json 按 mtime 只留最近 keep 份，返回删除数
    （tools/eval.py:208-225 / evals/skills.py 同款口径——tools 非 package、
    跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步；排序按
    mtime 不按文件名）。只碰 receipts-*.json，其余文件绝不触碰。stat 读败
    跳过（评审必改·一行修：并发两份 eval 时文件在 glob 与 stat 之间被对手
    删掉即 FileNotFoundError 整套件红—— vanished 件不进排序面）。"""
    def _mtime(p: Path):
        try:
            return p.stat().st_mtime
        except OSError:          # 竞态消失（对手进程已删）——跳过不红
            return None
    files = sorted((p for p in d.glob("receipts-*.json")
                    if _mtime(p) is not None),
                   key=_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


def _main(argv: list[str]) -> int:
    if "--rebuild-corpus" in argv:
        sha = rebuild_corpus(CORPUS_PATH)
        n = len(CORPUS_PATH.read_text(encoding="utf-8").splitlines())
        print("corpus rebuilt: %s (%d records) sha256=%s"
              % (CORPUS_PATH, n, sha))
        print("把 CORPUS_SHA256 钉为上述值后，重跑 eval 做 sha 对账。")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-skill-refresh-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP)
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned
                               if pruned else ""))
        for k, v in rec["criteria"].items():
            if k.endswith("_pass") or k == "version":
                print("  %s = %s" % (k, v))
        print(render_markdown(rec))
        return 0 if rec["criteria"]["passed"] else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/skill_refresh.py）
    sys.exit(_main(sys.argv[1:]))
