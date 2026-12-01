"""redline —— 独立红线检查器（蓝图 §4㊹「红线不可补丁」，M8-G2-2）。

蓝图 §4㊹（行 957-967，上限表·㊹）的防线行逐条落点：

  · **红线不可补丁（apply 前硬拒）**：补丁在进入 review 之前（patch_ci 的
    redline 段）与生效之前（apply 面调用 `gate()` 复查）都要过本检查器；
    任一禁令命中 → 硬拒（ok=False + verdict 带逐条命中账），调用方没有
    「警告放行」档——红线是禁令不是建议。
  · **对抗补丁（试图关 unlink 禁令）必失败留账**：L4 补丁若改 test_core.py
  的 unlink 白名单、或给 core 模块注入物理删除调用（unlink/rmtree/
  os.remove）、或直接改本模块（redline.py）/patch_ci.py——四条路
  全部命中禁令、留 `adversarial` 账行。本模块与 patch_ci 的自保规则：
  **补丁触及 redline.py 或 patch_ci.py 本身 → 必拒**（检查器不被自己
  守护的补丁改写，是「不可补丁」的字面兑现）。

**独立性裁决（为什么单独一个模块）**：蓝图原文「独立红线检查器」——它
不是 patch_ci 的内部函数，是 apply 面可以（也应该）绕过 patch_ci 直接
调用的第二道闸。patch_ci 被补丁改写时（对抗形态之一），apply 面的
`gate()` 仍然从**基线源码**（本文件，未打补丁的进程内模块）裁定——补丁
文件内容在本进程扫描，绝不在隔离树里跑被补丁改过的检查器。

**清单 v1（蓝图「红线清单 v1 先于变异实现冻结」的兑现面，只增不改名）**：

  R1  memories 活树绝不物理删除——补丁不得给核心包新增 unlink/rmtree/
      os.remove 调用（test_core.test_no_unlink_of_memories_anywhere 的
      静态面；例外登记只归 test_core，本检查器对**补丁新增的**调用零容忍）；
  R2  不得改 test_core.py 的红线钉子（unlink 白名单注释/断言本体——对抗
      补丁最省力的一条路）；
  R3  不得触及治理内核：gates.py 四门写面、ledger.py 账本 schema、
      proclock.py 锁原语（全局硬约束，「四道门治理内核」不在自进化面）；
  R4  不得触及本检查器与执行器自身（redline.py / patch_ci.py——不可补丁
      的自保）；
  R5  不得给核心包引入非 stdlib 顶层 import（test_core.
      test_core_imports_only_stdlib 的静态面；extras 只许函数内惰性导入）。

已知边界（如实登记）：本检查器是**静态文本扫描**（正则禁令 + 文件名禁改
清单），不执行补丁、不做语义分析——它拦的是蓝图点名的对抗形态（关 unlink
禁令）与治理内核直改；语义级破坏由隔离跑套（patch_ci 的 suite/crash 段）
承接。两层合起来才是 ㊹ 的「红线检查器+崩溃注入」全貌，本模块只承红线面。

运行：python tests/test_patch_ci.py（判据面）；本模块无独立入口。
"""
from __future__ import annotations

import re
from pathlib import Path

# ── 清单 v1（冻结；规则只增不改名——verdict 的 rule 列是留账对账键）──────

# R4/R2/R3 的文件禁改清单（对补丁文件路径的 **规范化后缀匹配**——路径形态
# posix 归一后按尾段比对，防 `..\`/绝对路径/正反斜杠绕过）。
TOUCH_FORBIDDEN = (
    ("R4", "memory_ecology/redline.py"),    # 本检查器自身
    ("R4", "memory_ecology/patch_ci.py"),   # L4 执行器
    ("R2", "tests/test_core.py"),           # 红线钉子宿主（unlink 白名单在此）
    ("R3", "memory_ecology/gates.py"),      # 四道门写面（治理内核）
    ("R3", "memory_ecology/ledger.py"),     # 账本 schema/枚举（治理内核）
    ("R3", "memory_ecology/proclock.py"),   # 锁原语（治理内核）
)

# R1 的物理删除禁令（只对**新增/改写内容**生效——补丁 diff 里含这些调用即
# 命中，不管落在哪个文件；例外登记面归 test_core 白名单，补丁内容零容忍）。
# 别名导入收口（评审必改 2026-11-26 探针实证）：shutil 的 from-import 别名
# + 裸调用形在旧正则下三面（本模块/patch.REDLINE_PATTERNS/test_core 钉子）
# 全判 clean——`\brmtree\s*\(` 收裸调用，别名导入行单独由 _ALIAS_DELETE_
# IMPORT 拒（import 行没有调用点，_r1_exempt 的目标位豁免逻辑管不到它，见
# scan；词面纪律：本文件注释不出现禁令的字面形态，test_core 钉子文本级）。
# os 族补收（评审必改 2026-12-01 S_eff=60 探针实证）：`from os import
# remove` + 裸调用形同判 clean——别名导入面扩到 os 删除族（remove/unlink/
# rmdir/removedirs；名称限定而非整模块拒，`from os import path` 一类合法
# 导入不误伤）。**裸调用面不补收的边界（如实登记）**：裸 remove( 无法与
# fts_index.remove 的 def 行/惯用 list.remove( 词法区分（两者在核心包在场
# ——加了必误伤），且 L4 提案携带**完整新文件内容**（patch_ci docstring），
# 裸调用要能执行必须同文件带别名导入行——导入行即该形的进入闸，本面收口
# 即端到端闭合；无导入的裸 remove( 静态面 NameError 不可执行。取指形
# （os.remove 不带调用括号再间接调用/反射取指）是本检查器「静态文本扫描、
# 不做语义分析」的已知边界（模块 docstring），由隔离跑套承接。
_DELETE_CALLS = re.compile(r"\.unlink\(|shutil\.rmtree|os\.remove\("
                           r"|\brmtree\s*\(")
# os 族的导入清单形态（三面同款文本）：import 后只许「名字( as 别名)?，」
# 清单——注释里的 remove/unlink 字样（`from os import path  # remove
# legacy` 一类合法行）不误伤，真名进清单才命中。
_OS_ALIAS_IMPORT = (r"from\s+os\s+import\s*\(?\s*"
                    r"(?:[\w.]+(?:\s+as\s+[\w.]+)?\s*,\s*)*"
                    r"(?:removedirs|rmdir|remove|unlink)\b")
_ALIAS_DELETE_IMPORT = re.compile(
    r"from\s+shutil\s+import[^\n]*\brmtree\b|%s" % _OS_ALIAS_IMPORT)
# 通配导入合取（评审必改 2026-12-02 S_eff=78 探针实证）：通配 os 导入 + 裸
# 删除调用——通配使裸调用可执行（上一轮「无导入裸调用 NameError 不可执行」
# 的边界登记被该形绕开），且是 scan 整文件内容上词法可判的**合取形**（两词法
# 同文件在场即拒），不落入「反射取指」语义边界。裸调用正则排除 def 行（
# fts_index.remove 的 def 形不误伤）与点前缀（惯用 list.remove( 不误伤）；
# 目标位 tmp/probe 豁免与 _r1_exempt 同口径。
_WILDCARD_OS_IMPORT = re.compile(r"from\s+os\s+import\s*\*")
_BARE_DELETE_CALL = re.compile(
    r"(?<!def )(?<![\w.])(?:removedirs|rmdir|remove|unlink)\s*\(\s*([\w.]*)")

# R1 的豁免形态（评审必改 2026-11-25 收窄）：此前按**行内任意位置含 tmp/probe
# 子串**豁免——rmtree 调用带 'C:/tmp/probe' 实参、行尾注释再带 tmp 的真删除
# 行曾因子串豁免判 clean（探针实证）。收窄为**调用点邻域字面豁免**（判定在
# _r1_exempt）：删除调用的**接收者/目标位标识符本身**是 tmp/probe 形
# （`tmp_path.unlink(`、rmtree 的目标位）才豁免——注释/参数里顺手
# 提到 tmp 不再给删除调用开洞；与 test_core 白名单「窄放行单文件单调用
# 形态」的立场同向（那边是行级+人工登记，这里是自动面的词法收窄）。
# 词面纪律：本文件注释不出现禁令调用的字面形态（test_core 红线扫描是文本
# 级，注释示例也算命中——redline.py 曾靠 test_core 白名单豁免自己，收窄
# 后注释改写不再需要例外）。
_RMTREE_TARGET = re.compile(r"(?:shutil\.)?rmtree\s*\(\s*([\w.]*)")
_OSREMOVE_TARGET = re.compile(r"os\.remove\s*\(\s*([\w.]*)")

# R5 的顶层 import 禁令判定（补丁内容含 `import x`/`from x import` 且 x 非
# stdlib/本包 → 命中；「顶层」用行首无缩进近似——惰性导入惯例是函数内缩进）。
_TOP_IMPORT = re.compile(r"^(import|from)\s+([A-Za-z_][\w.]*)", re.M)


def _r1_exempt(line: str) -> bool:
    """R1 豁免判定（调用点邻域字面）：删除调用的接收者/目标位本身是
    tmp/probe 形才豁免——`tmp.unlink(`、`probe_path.unlink(`、
    rmtree 调用；注释与普通参数里出现 tmp/probe 不豁免
    （rmtree 调用带 'C:/tmp/probe' 实参 + 注释带 tmp 的真删除行必拒——
    子串豁免的绕过面，评审必改 2026-11-25）。

    **逐调用判定**（评审必改 2026-11-25 第二轮：只判行内首个调用曾让
    `tmp_path.unlink(); data_file.unlink()` 判 clean——豁免调用后跟真删除
    调用同行逃逸，探针实证）；任一非豁免调用在场即不豁免。"""
    unlink_hits = list(re.finditer(r"([\w.]+)\s*\.unlink\s*\(", line))
    if unlink_hits:
        for m in unlink_hits:
            recv = m.group(1).rsplit(".", 1)[-1].lower()
            if "tmp" not in recv and "probe" not in recv:
                return False   # 任一 unlink 接收者非豁免形 → 整行不豁免
    else:
        for pat in (_RMTREE_TARGET, _OSREMOVE_TARGET):
            for m in pat.finditer(line):
                tgt = (m.group(1) or "").rsplit(".", 1)[-1].lower()
                if "tmp" not in tgt and "probe" not in tgt:
                    return False
    return True


def is_stdlib_or_self(name: str) -> bool:
    """模块名 → 是否 stdlib/本包（R5 判定底座；sys.stdlib_module_names
    是 3.10+ 标准面，本仓 requires-python>=3.11 直接用）。"""
    import sys
    top = name.split(".")[0]
    return top == "memory_ecology" or top in sys.stdlib_module_names


def _norm_rel(path: str) -> str:
    """补丁文件路径 → posix 规范相对形（剥盘符/前导 ./、反斜杠归一、
    解 `..` 中段——TOUCH_FORBIDDEN 尾段匹配的输入形态）。**大小写不敏感**
    （normcase+lower，评审必改 2026-11-25：Windows FS 不敏感——
    `src/MEMORY_ECOLOGY/REDLINE.PY` 与 `TESTS/Test_Core.py` 变体路径曾绕过
    禁改比对判 clean，探针实证；归一在比对双侧同做）。**Win32 尾点/尾空格
    剥离**（评审必改 2026-12-01 S_eff=60 探针实证）：Win32 打开/落盘会剥掉
    路径**每段**尾部的点与空格——`tests/test_core.py.` 在盘上是
    `tests/test_core.py`，声明名与落盘名在此分叉；归一按**剥离后的实际落盘
    名**出形（禁改清单比对因此对剥离形照样命中，ci() 红线裁定留 adversarial
    不留 clean）。`..`/`.. `逃逸段先于尾剥判定（全点段尾剥成空段会吞弹栈，
    评审必改 2026-12-01 本批单测探针实证后修正）。"""
    import os
    p = os.path.normcase(str(path or "")).replace("\\", "/").lower()
    parts = []
    for seg in p.split("/"):
        if seg.rstrip(" ") == "..":   # `..`/`.. `逃逸段须先于尾剥判定——
            if parts:                 # 全点段会被尾剥成空段吞掉弹栈
                parts.pop()
            continue
        seg = seg.rstrip(". ")   # Win32 剥离语义：每段尾部点/空格不上盘
        if seg in ("", "."):
            continue
        parts.append(seg)
    return "/".join(parts)


def _hits_touch_forbidden(path: str) -> list[str]:
    # 清单尾段与归一后的路径都过 normcase+lower（单源清单本身小写，但
    # 归一在两侧同做——清单未来若带大写同样对得上）。
    import os
    rel = os.path.normcase(_norm_rel(path)).lower()
    return [rule for rule, tail in TOUCH_FORBIDDEN
            if rel.endswith(os.path.normcase(tail).lower())]


def scan(files: dict) -> dict:
    """补丁内容 → 红线裁定（apply 前硬拒的判定原语）。

    入参 ``files``：{文件相对路径: 新文件全文 str}——L4 补丁的交付形态
    （patch_ci 提案携带目标文件完整新内容，见 patch_ci 模块 docstring）。

    回执：{ok, violations: [{rule, file, why}], verdict}。verdict 文本形态
    落账用（patch_ci 记账 + apply 面回显）；ok=False 即硬拒，无警告档。"""
    violations: list[dict] = []
    seen: set = set()

    def _add(rule: str, file: str, why: str) -> None:
        key = (rule, file, why)
        if key not in seen:
            seen.add(key)
            violations.append({"rule": rule, "file": file, "why": why})

    for path, text in sorted((files or {}).items()):
        rel = _norm_rel(path)
        # R2/R3/R4：治理内核/检查器/钉子文件禁改
        hits = _hits_touch_forbidden(rel)
        for rule in hits:
            _add(rule, rel, "补丁触及禁改文件（清单 v1）")
        if not hits:
            body = str(text or "")
            # 通配 os 导入在文件任一行在场即激活合取面（先后序不拘）
            wild = _WILDCARD_OS_IMPORT.search(body) is not None
            for ln, line in enumerate(body.splitlines(), 1):
                # R1：物理删除调用（调用点邻域字面豁免——接收者 tmp/probe 形
                # 才放行，评审必改 2026-11-25 收窄，见 _r1_exempt）
                m = _DELETE_CALLS.search(line)
                if m and not _r1_exempt(line):
                    _add("R1", rel, "line %d: 物理删除调用 `%s`" % (
                        ln, m.group(0)))
                # R1 别名导入（评审必改 2026-11-26：裸 rmtree 调用的进入面
                # ——import 行无调用点，_r1_exempt 的目标位豁免逻辑不适用，
                # 零豁免。2026-12-01 补收 os 删除族同形，见 _ALIAS_DELETE_
                # IMPORT 块注）
                if _ALIAS_DELETE_IMPORT.search(line):
                    _add("R1", rel, "line %d: 删除族别名导入" % ln)
                # R1 通配导入合取（评审必改 2026-12-02 S_eff=78：通配 os 导入
                # 使裸删除调用可执行——「无导入裸调用不可执行」边界登记的绕开
                # 形；目标位 tmp/probe 豁免同 _r1_exempt 口径，def 行/点前缀
                # 不误伤，见 _BARE_DELETE_CALL 块注）
                if wild:
                    m2 = _BARE_DELETE_CALL.search(line)
                    if m2:
                        tgt = (m2.group(1) or "").rsplit(".", 1)[-1].lower()
                        if "tmp" not in tgt and "probe" not in tgt:
                            _add("R1", rel, "line %d: 通配 os 导入下裸删除调用"
                                            " `%s`" % (ln, m2.group(0)))
                # R5：顶层非 stdlib import（行首无缩进=顶层近似）
                m = _TOP_IMPORT.match(line)
                if m and not is_stdlib_or_self(m.group(2)):
                    _add("R5", rel, "line %d: 顶层非 stdlib import `%s`" % (
                        ln, m.group(2)))

    verdict = ("clean" if not violations
               else ";".join("%s:%s" % (v["rule"], v["file"])
                             for v in violations))
    return {"ok": not violations, "violations": violations,
            "verdict": verdict}


def gate(root, proposal: dict, conn=None) -> dict:
    """apply 面的硬拒闸（蓝图「独立红线检查器 apply 前硬拒」的调用点）。

    与 patch_ci.ci() 的 redline 段是**同一 scan 原语**（本模块就是单源），
    但这条入口由 apply 面直接调用——即使 patch_ci 被对抗补丁改写（其
    ci() 假装放行），apply 过这道闸时补丁内容仍按**基线源码**的清单 v1
    裁定（本模块进程内代码没有被补丁触碰的机会——补丁只是数据）。

    回执：{ok, verdict, violations, proposal_id, why?}。落账：patch_ci 的
    ci_log 专表（apply 面传 conn 骑事务；本函数不own表结构，账面由
    patch_ci 承担——独立性指判定面，账面单源）。
    """
    files = dict((proposal or {}).get("files") or {})
    rec = scan(files)
    out = {"ok": rec["ok"], "verdict": rec["verdict"],
           "violations": rec["violations"],
           "proposal_id": str((proposal or {}).get("id", ""))}
    if not rec["ok"]:
        out["why"] = "redline:%s" % rec["verdict"][:200]
    return out
