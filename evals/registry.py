#!/usr/bin/env python3
"""evals.registry —— 44 维证明口径注册表（v3.5.0-pre 剥离后 · M0 评测地基）。

单源数据是同目录 ``registry.json``：与蓝图 ``docs/超越SOTA蓝图-v3.5.0-设计.md``
的 §0 等级总账 / §9 证明口径总表逐行对齐（r3，2026-11-12），每维挂
**命令 + 判据 + 等级** 三件。本模块只做三件事：

  1. 加载 + 自校验（恰 44 维、字段齐全、等级合法、命令可 shlex 解析）；
  2. 只读查询：``dims()`` / ``by_glyph()`` / ``grade_base()`` / ``grade_ledger()``；
  3. ``python evals/registry.py`` 打印人工核对表（等级账汇总 + 逐维命令）。

registry ↔ 蓝图文本的**逐维一致性断言**不放在这里——蓝图是自然语言文档，
比对靠 ``tests/test_eval_registry.py`` 硬编码蓝图值来守，注册表自身改坏会被它拦下。

注意：部分 ``command`` 引用的 eval 套件 / 测试文件属 M0 后续批次，落地前该行
是「口径已挂、命令未通」——挂账不虚报达成（与蓝图 §0 诚实声明同一姿态）。
"""
from __future__ import annotations

import json
import shlex
import sys
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().with_name("registry.json")

# 蓝图 §9 出现过的全部等级写法（原样入账，不归一）。
GRADES = ("A", "A*", "B", "B→A", "C")
# 蓝图 §0 的维数账：A=6 / B=26 / C=15（B→A 记 B、A* 记 A，见 grade_base）。
# v3.5.0-pre 剥离后：B=26−3（⑧⑨㊱ 转未交付）=23；A=6 / C=15 不变。
LEDGER_COUNTS = {"A": 6, "B": 23, "C": 15}
# 注册表里允许的命令头（评测命令一律以解释器显式起手，不允许裸相对路径）。
COMMAND_PROGRAMS = ("python",)
# argparse 无值的开关（store_true）——校验「每个旗标都带值」时豁免。
VALUELESS_FLAGS = {"--json", "--fast", "--no-mutation", "--keep"}

EXPECTED_DIMS = 44


class RegistryError(ValueError):
    """注册表结构/口径不合法（加载时即拦，不带病上岗）。"""


def validate(dims: list[dict]) -> None:
    """对维度清单做结构校验；不合格抛 RegistryError。"""
    if len(dims) != EXPECTED_DIMS:
        raise RegistryError(f"注册表应恰 {EXPECTED_DIMS} 维，实得 {len(dims)} 维")
    seen: set[str] = set()
    for i, dim in enumerate(dims):
        where = f"第 {i + 1} 行（{dim.get('glyph', '?')}）"
        missing = [k for k in ("glyph", "name", "grade", "command", "criteria")
                   if not dim.get(k)]
        if missing:
            raise RegistryError(f"{where} 缺字段：{', '.join(missing)}")
        if dim["glyph"] in seen:
            raise RegistryError(f"{where} 维标（glyph）重复")
        seen.add(dim["glyph"])
        if dim["grade"] not in GRADES:
            raise RegistryError(f"{where} 等级 {dim['grade']!r} 不在 {GRADES}")
        _validate_command(dim["command"], where)
        if dim["criteria"] != dim["criteria"].strip():
            raise RegistryError(f"{where} 判据文本带首尾空白")


def _validate_command(command: str, where: str) -> None:
    """命令可解析 = shlex 拆得开、解释器起手、旗标要么无值要么带值。"""
    try:
        argv = shlex.split(command)
    except ValueError as exc:
        raise RegistryError(f"{where} 命令解析失败：{command!r}（{exc}）") from exc
    if not argv or argv[0] not in COMMAND_PROGRAMS:
        raise RegistryError(f"{where} 命令须以 {COMMAND_PROGRAMS} 起手：{command!r}")
    it = iter(argv[1:])
    for token in it:
        if token.startswith("--") and token not in VALUELESS_FLAGS:
            value = next(it, None)
            if value is None or value.startswith("--"):
                raise RegistryError(f"{where} 旗标 {token} 缺值：{command!r}")


def load() -> list[dict]:
    """读 registry.json 并校验，返回 47 维清单（§9 顺序，只读副本）。"""
    with open(REGISTRY_PATH, encoding="utf-8") as fh:
        data = json.load(fh)
    dims = data["dims"]
    validate(dims)
    return [dict(dim) for dim in dims]


def by_glyph(glyph: str) -> dict:
    """按维标（①…㊼）取单维；找不到抛 KeyError。"""
    for dim in load():
        if dim["glyph"] == glyph:
            return dim
    raise KeyError(f"注册表无维标 {glyph!r}")


def grade_base(grade: str) -> str:
    """等级归一：A*→A、B→A→B（蓝图 §0 记账口径），其余原样。"""
    return {"A*": "A", "B→A": "B"}.get(grade, grade)


def grade_ledger() -> dict[str, list[str]]:
    """等级账：归一等级 → 维标列表（保持 §9 行序）。"""
    ledger: dict[str, list[str]] = {}
    for dim in load():
        ledger.setdefault(grade_base(dim["grade"]), []).append(dim["glyph"])
    return ledger


def main() -> int:
    """人工核对表：等级账汇总 + 逐维（维标/等级/命令）。"""
    for s in (sys.stdout, sys.stderr):  # Windows 控制台默认 GBK，兜底同 cli.py
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    dims = load()
    print(f"44 维证明口径注册表 · 单源 {REGISTRY_PATH.name}")
    for base, glyphs in grade_ledger().items():
        print(f"  {base}（{len(glyphs)}）: {''.join(glyphs)}")
    print()
    for dim in dims:
        print(f"{dim['glyph']} [{dim['grade']}] {dim['name']}")
        print(f"    {dim['command']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
