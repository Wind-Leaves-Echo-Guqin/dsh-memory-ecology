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
  · merge_rounds 按 target 名对齐各行，target 名单与 note 都逐字断言（bench 的
    装配是确定性的；每轮 ms 是唯一的随机量），漂移即抛错——宁停不凑。
"""
from __future__ import annotations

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


def merge_rounds(rounds: list[list[dict]]) -> list[dict]:
    """把 N 轮的行表按 target 对齐聚合成一行：ms=中位，附 median/range。

    每轮的行必须同名同序、note 逐字一致（bench 的装配是确定性的，note 内嵌
    对账计数如 read_text=N——轮间漂移即口径漂移，违背即抛错，宁停不凑）；
    target/note 取第 1 轮（note 已断言逐字一致，取 1 不丢任何轮的口径）；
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
        notes = [row["note"] for row in r]
        want_notes = [row["note"] for row in first]
        if notes != want_notes:
            raise ValueError("第 %d 轮 note 与第 1 轮逐字不一致（note 内嵌对账计数，"
                             "合并行不许只报第 1 轮口径）：%r != %r"
                             % (i, notes, want_notes))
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
