"""evals —— 评测套件注册表与冻结数据集（蓝图 ㊴：in-repo 可复现评测 harness）。

M0-G1-1 的口径（对齐 docs/超越SOTA蓝图-v3.5.0-设计.md §㊴）：
  - 数据集**冻结在本文件里**（合成替身，``placeholder=true``）——外部语料两批审计
    （蓝图 §5 M0）判可得后才接真数据集，接入即 bump ``DATASET_VERSION``；
    「不可得项合成替身标注」在 receipts 的 dataset/model 字段里如实带 placeholder 标。
  - prompt / 解析器版本钉死在常量上：receipts 里的版本号与代码常量**同源**，
    不存在第二份口径。改 prompt 模板或判定逻辑必须 bump 对应常量，否则 receipts 失真。
  - 两档：具名套件 = **固定子集**（开发用，跑得快、可重复）；``--suite all`` = 全集档
    （对外宣称口径，= 所有具名套件任务的并集）。runner 只认本表的名单——
    未注册的套件名一律拒绝，不猜。
  - 答题模型锚点：M0 阶段没有可调用的 LLM，锚点指向**脚本判定的检索基线**
    （合成替身，如实标注）；接真模型后改 ``ANSWER_MODEL`` 一处。
"""
from __future__ import annotations

import hashlib
import json

# ── 版本锚点（receipts 与此同源，改动必 bump）─────────────────────────

DATASET_VERSION = "smoke-synth/1"     # 冻结数据集版本（接入外部语料时 bump）
PROMPT_VERSION = "prompt/1"           # 提问→检索词的构造口径（eval.py _run_pass 内）
PARSER_VERSION = "parser/1"           # 判定口径：期望条目 id 是否落在检索结果前 HIT_K
ANSWER_MODEL = "builtin-retrieval-baseline/1"  # 答题模型锚点（M0 合成替身，非 LLM）
HIT_K = 3                             # parser/1 的判定窗口：hit@1 与 hit@3 双报

# ── 冻结数据集（smoke 套件）───────────────────────────────────────────
# 每条 entry = 一条冻结 detail（id + 正文）；每条 task = 冻结提问 + 期望命中 id。
# 正文用中文实词差异化（retrieve.terms 对中文取整串 + 2-gram），另放 2 条
# 共享部分词条的干扰项，让 hit@1 不是空转。字面量冻结——不随机生成，
# 保证 dataset sha256 跨机器、跨时间逐字节稳定。

ENTRIES = [
    {"id": "d-0101", "type": "semantic",
     "body": "发布流水线：v3.5.0 的发布产物用 zipapp 打包成单文件 eco.pyz，"
             "冷启动要求 5 秒内完成。发布前先跑 smoke_matrix 九形态全绿，"
             "再走 zipapp 构建脚本，产物哈希登记进 receipts。"},
    {"id": "d-0102", "type": "semantic",
     "body": "账本保留策略：hit 命中账本保留 180 天，过期不自动清理，"
             "归档由门③ 的 ledger 通道统一处理。账本条目带会话 id 与命中时间，"
             "用于目录排序与淘汰判据。"},
    {"id": "d-0103", "type": "semantic",
     "body": "圈层路由：会话按 cwd 与角色规则路由到 routed 圈，"
             "路由表在 circles.json 里逐圈登记。跨圈命中要落 hit 账，"
             "驯化与桥接的数据源走 circles-stats 聚合。"},
    {"id": "d-0104", "type": "semantic",
     "body": "配额巩固：门② 按每日配额决定候选晋升多少，配额上限在 config 里逐圈设置，"
             "超额候选留到下一窗口。巩固窗口结束写 ledger，晋升失败不回滚正文。"},
    {"id": "d-0105", "type": "semantic",
     "body": "画像蒸馏：门③ 把多次出现的用户事实蒸馏成画像条目，蒸馏只升不降，"
             "与旧画像冲突时保留双方并标 superseded。画像条目走独立 scope。"},
    {"id": "d-0106", "type": "semantic",
     "body": "复核降级：门④ 对存疑条目发起复核，复核不过降级为 archived，"
             "降级写 tombstone 且正文不可再进检索。复核记录保留原因与判定者。"},
    {"id": "d-0107", "type": "semantic",
     "body": "指纹去重：候选入库前先算指纹（scope + 规范化正文），指纹相同直接合并，"
             "重复投递不计新 occurrence。指纹算法改动必须全量重算并停写窗口。"},
    {"id": "d-0108", "type": "semantic",
     "body": "目录物化：目录载荷物化到 .eco/catalog/ 下的 json 文件，"
             "子进程直接读文件取数，不走检索。物化带字符预算，超预算截断低分条目。"},
    {"id": "d-0109", "type": "semantic",
     "body": "检索分词：中文查询取整串加 2-gram，拉丁词取整词，"
             "打分按词频乘词长权重再除以正文长度平方根。纯 stdlib 折中，"
             "embedding 要等 P4 才做。"},
    {"id": "d-0110", "type": "semantic",
     "body": "候选投递：会话里的新事实先落到 pending 待整合区，"
             "等门① 整合成 detail。pending 文件带指纹，整合后标记 consumed 归档。"},
    # 干扰项：与 d-0101 / d-0109 共享部分词条（发布/检索），验证词面打分能把目标排进前 3
    {"id": "d-0201", "type": "semantic",
     "body": "发布与检索的联合调优：发布检查里含一次词面冒烟，"
             "确认打分改动不影响目录行渲染。"},
    {"id": "d-0202", "type": "semantic",
     "body": "会话账本对账：投递与命中都记会话 id，对账时按会话聚合，"
             "指纹不一致的条目单独列清单。"},
]

TASKS = [
    {"id": "q-001", "query": "zipapp 冷启动的发布产物是怎么构建的？", "expect": "d-0101"},
    {"id": "q-002", "query": "hit 账本的保留期和归档策略是什么？", "expect": "d-0102"},
    {"id": "q-003", "query": "会话进来后按什么规则路由到圈？", "expect": "d-0103"},
    {"id": "q-004", "query": "每日巩固的配额上限在哪里配置？", "expect": "d-0104"},
    {"id": "q-005", "query": "画像蒸馏怎么处理与旧画像的冲突？", "expect": "d-0105"},
    {"id": "q-006", "query": "复核不过的记忆会怎么降级？", "expect": "d-0106"},
    {"id": "q-007", "query": "候选去重用的指纹是怎么算的？", "expect": "d-0107"},
    {"id": "q-008", "query": "目录物化成什么文件给子进程读？", "expect": "d-0108"},
    {"id": "q-009", "query": "中文检索词是怎么切的？", "expect": "d-0109"},
    {"id": "q-010", "query": "投递的候选先放在哪里等整合？", "expect": "d-0110"},
]

# ── 套件注册表（固定子集档；"all" = 下方全部任务的并集）──────────────

SUITES = {
    "smoke": ["q-001", "q-002", "q-003", "q-004", "q-005",
              "q-006", "q-007", "q-008", "q-009", "q-010"],
}


def all_task_ids() -> list[str]:
    """全集档的任务名单：所有具名套件任务的并集（保序去重）。"""
    seen, out = set(), []
    for ids in SUITES.values():
        for tid in ids:
            if tid not in seen:
                seen.add(tid)
                out.append(tid)
    return out


def task_by_id(tid: str) -> dict:
    for t in TASKS:
        if t["id"] == tid:
            return t
    raise KeyError("任务未注册：%s" % tid)


def entry_by_id(eid: str) -> dict:
    for e in ENTRIES:
        if e["id"] == eid:
            return e
    raise KeyError("条目未注册：%s" % eid)


def entries_for_tasks(task_ids: list[str]) -> list[dict]:
    """任务集 → 需要种进沙盒的条目：全部冻结条目都种（干扰项必须在场，
    否则 hit@1 口径失真——子集档也不例外）。"""
    return list(ENTRIES)


def dataset_sha256() -> str:
    """冻结数据集的规范序列化 sha256（sort_keys + 紧凑分隔符，跨平台稳定）。"""
    payload = {"version": DATASET_VERSION, "entries": ENTRIES, "tasks": TASKS}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()
