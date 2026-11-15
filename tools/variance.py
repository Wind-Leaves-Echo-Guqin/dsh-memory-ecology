#!/usr/bin/env python3
"""variance —— bench 多轮测量的统计核（M0-G3-1）。

bench.py ``--variance N`` 的聚合层：对 N 轮（建议 ≥5，压掉调度器/杀毒
冷扫描之类的单轮毛刺）同口径测量给出**中位数 + 全距**。独立成模块是为了
让口径可单独引用——bench.py 只负责跑轮与装配，算数只在这里。

口径：
  · median：statistics.median（与 bench 单轮口径同源——单轮即 1 轮的中位）；
  · range（全距）：max-min。轮数少（个位）时不做正态假设，全距比 std 诚实：
    不虚构自由度，一眼看出最坏轮与最好轮差多远；
  · 不足 2 轮时 range 恒 0.0（与单轮口径自然衔接）；
  · merge_rounds 按 target 名对齐各行，target 名单逐字断言；note 按
    NOTE_VALUE_SLOTS 值槽归一比对（固定文本段逐字、轮间易变槽位通配）——
    与护栏的单跑对表口径**共用同一登记表**（tests/test_bench_guardrail.py
    从本模块取 NOTE_VALUE_SLOTS/normalize_note，两处不各养一份），漂移即
    抛错——宁停不凑。
"""
from __future__ import annotations

import re
import statistics


def median(xs: list[float]) -> float:
    """中位数（statistics.median 直通，语义锚在 bench 的既有口径上）。"""
    return statistics.median(xs)


def rng(xs: list[float]) -> float:
    """全距 = max-min（名为 rng，避开内建 range）。"""
    if len(xs) < 2:
        return 0.0
    return max(xs) - min(xs)


def summarize(xs: list[float]) -> dict:
    """一轮测量值的摘要：轮数 + 中位 + 全距（min/max 随附，供排查）。"""
    if not xs:
        raise ValueError("至少需要 1 轮测量值")
    return {"n": len(xs), "median": median(xs), "min": min(xs),
            "max": max(xs), "range": rng(xs)}


# 行注值槽登记表（评审必改 S_eff=73：护栏与 merge_rounds 两处口径的**唯一
# 事实源**——此前只活在 tests/test_bench_guardrail.py，merge_rounds 仍逐字
# 断言，全靶 --variance N>1 对内嵌每轮实测值的行注结构性 exit 1（health
# 第 2 轮起 scandir 签名缓存归零、cli_startup 耗时中位每轮实测，复现：
# --only health_double_read_detail --variance 2 → EXIT=1）。语义与裁决
# 2026-11-15 A 方案一致：固定文本段逐字节冻结、槽位只验「在且为带符号合法
# 数值形态」，数值真实性由行 ms 的 2× 护栏与槽位合法性双守。
# 每条目 = (槽位正则, 归一模板, 每跑必变?)：
#   每跑必变=True：单跑之间也必漂（重归档-重跑不收敛，cli_startup 两值）——
#     护栏对基线与 merge_rounds 轮间**都**归一；
#   每跑必变=False：单跑内逐字确定（health 冷路径计数 1/300，护栏对基线仍
#     逐字钉死不许通配），只有 --variance 轮间漂（缓存态）——仅 merge_rounds
#     归一。范围收紧不许扩大化：只登记确有轮间必变实测值的行注。
NOTE_VALUE_SLOTS = {
    "cli_startup_import_chain": (
        r"裸解释器 `python -c pass` 中位 -?\d+\.\d ms → CLI 自身开销 ≈ -?\d+\.\d ms",
        "裸解释器 `python -c pass` 中位 <ms_bare> ms → CLI 自身开销 ≈ <overhead> ms",
        True),
    "health_double_read_detail": (
        r"对账 load_detail=\d+ 次、detail 文件 read_text=\d+",
        "对账 load_detail=<n_load> 次、detail 文件 read_text=<n_read>",
        False),
}


def normalize_note(target: str, note: str, cross_round: bool = False) -> str:
    """行注归一：值槽段（NOTE_VALUE_SLOTS）替换为占位形，其余逐字保留。

    槽位正则必须恰好命中一次——命中不了（文本漂移/非数值形态违约）原样返回，
    与归一后的参照必然失配落红：「槽位存在且为合法数值」由此机制化（前后文
    锚定，槽位不许漂进行注里别的数字段）。cross_round=False（护栏对基线的
    单跑口径）只吃「每跑必变」槽位；True（merge_rounds 轮间口径）全量吃——
    「轮内确定、仅轮间漂」的槽位（health 计数）不进护栏口径。
    """
    spec = NOTE_VALUE_SLOTS.get(target)
    if spec is None:
        return note
    pat, tmpl, every_run = spec
    if not every_run and not cross_round:
        return note   # 轮内确定值槽不进单跑口径——护栏对基线仍逐字
    out, n = re.subn(pat, lambda _m: tmpl, note)
    return out if n == 1 else note


def merge_rounds(rounds: list[list[dict]]) -> list[dict]:
    """把 N 轮的行表按 target 对齐聚合成一行：ms=中位，附 median/range。

    每轮的行必须同名同序；note 按 normalize_note(cross_round=True) 值槽归一
    比对——固定文本段逐字一致（漂移即抛错，宁停不凑），登记槽位里的每轮
    实测值通配（health 计数第 2 轮起缓存归零、cli_startup 耗时中位，实测
    轮间必漂，逐字断言与真测量结构性互斥）；未登记槽位的行注仍逐字断言。
    target/note 取第 1 轮（归一已保证口径一致，取 1 不丢任何轮的口径）；
    "ms" 保留为中位值——下游 [[target,ms,note]] 消费方在两种口径下读同一键。
    """
    if not rounds:
        return []
    first = rounds[0]
    for i, r in enumerate(rounds[1:], start=2):
        names = [row["target"] for row in r]
        want = [row["target"] for row in first]
        if names != want:
            raise ValueError("第 %d 轮 target 名单与第 1 轮错位：%r != %r"
                             % (i, names, want))
        notes = [normalize_note(row["target"], row["note"], cross_round=True)
                 for row in r]
        want_notes = [normalize_note(row["target"], row["note"], cross_round=True)
                      for row in first]
        if notes != want_notes:
            raise ValueError("第 %d 轮 note 与第 1 轮不一致（值槽归一后仍失配："
                             "固定文本段漂移或数值形态违约，合并行不许只报 "
                             "第 1 轮口径）：%r != %r"
                             % (i, [row["note"] for row in r],
                                [row["note"] for row in first]))
    merged: list[dict] = []
    for j, base in enumerate(first):
        xs = [round_[j]["ms"] for round_ in rounds]
        s = summarize(xs)
        row = {"target": base["target"], "ms": round(s["median"], 3),
               "note": base["note"], "rounds": s["n"],
               "median": round(s["median"], 3), "min": round(s["min"], 3),
               "max": round(s["max"], 3), "range": round(s["range"], 3)}
        merged.append(row)
    return merged
