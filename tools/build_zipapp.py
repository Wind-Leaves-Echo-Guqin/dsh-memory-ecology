#!/usr/bin/env python3
"""build_zipapp —— `eco.pyz` 单文件构建器（蓝图 §4㉕ 形态轴，M8-G4-2）。

立场（这个工具为什么长这样）：
  「任何有 Python ≥3.10 的机器拷一个文件即用，零 pip、零服务进程」——这句
  承诺的机制支撑是**内核 stdlib-only**（__init__.py 不变量 3）。但 stdlib-only
  是架构意图不是构建事实：extras（cryptography/jieba/onnxruntime…）全仓 6 处
  **惰性** import（函数体内 try/except，能力流缺席 fail-closed）是合法形态，
  而谁哪天在模块顶层手滑 `import jieba`，包照样跑——直到某台机器没装那个
  extra，单文件形态当场碎。所以构建时校验是**判据不是注释**：模块顶层
  import 面 = stdlib ∪ {memory_ecology}，一个违例就拒绝出包（fail-closed，
  不出半成品）——「构建时校验零 import 违规」（蓝图 ㉕ 机制行）的落点。

zipapp 形态决策：
  · 包体 = src/memory_ecology 全部 .py（跳 __pycache__）+ zip 根一个
    `__main__.py` 薄桩（`from memory_ecology.cli import main; sys.exit(main())`）
    ——桩只做入口，零领域逻辑（C6 同源纪律：领域语义全在包内）。
  · compressed=True：zlib 压缩（stdlib），711KB 级单文件（实测）。
  · 运行方式 `python eco.pyz …`（shebang 按默认 /usr/bin/env python 生成，
    POSIX 亦可 `./eco.pyz`；Windows 下 shebang 无语义，统一走 `python`）。
  · `version` 命令的八处对齐在单文件形态必然缺 pyproject/VERSION.md 等
    仓库位——这是形态事实不是缺陷，单文件形态用 init/search 自证（冷启动
    bench 即走这两条）；仓库内可达性绿由 smoke_matrix 的 pip 判据行负责。

冷启动 bench（验收口径：装机到首查询 ≤5s 含 init，实测不许拍脑袋）：
  init（建根，装机步）与首条 search（首查询）各计时一次，**任一超阈即红**。

用法：
    python tools/build_zipapp.py                # 校验 + 构建 build/eco.pyz + bench
    python tools/build_zipapp.py --out 路径.pyz  # 自定目标
    python tools/build_zipapp.py --no-bench     # 只构建不测冷启动
    python tools/build_zipapp.py --json         # 机读汇总（smoke_matrix 消费）

退出码：0=构建（+bench）全绿；1=冷启动超阈（--no-bench 时不判）；2=构建前
校验失败（import 违规/源缺失/语法错）——fail-closed，不出包。
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
import zipapp
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SRC_PKG = REPO / "src" / "memory_ecology"
TARGET_DEFAULT = REPO / "build" / "eco.pyz"

# 冷启动预算（蓝图 ㉕ 判据「eco.pyz 单文件冷启动 ≤5s」；init 与首查询各自判）
COLD_START_BUDGET_S = 5.0

# 合法顶层 import 面：标准库 + 本包自身（相对导入 level>0 不经此表，另算合法）
SELF_PACKAGE = "memory_ecology"


def _iter_sources(pkg_dir: Path) -> list[Path]:
    """包内全部 .py（__pycache__ 与发布无关，不进校验也不进包）。"""
    return sorted(p for p in pkg_dir.rglob("*.py") if "__pycache__" not in p.parts)


def scan_module_scope_imports(path: Path) -> list[tuple[int, str]]:
    """单文件顶层 import 面（模块作用域）：返回 [(行号, 顶层模块名), …]。

    只看模块作用域是架构口径不是偷懒：extras 的**惰性 import 在函数体内**
    （keyring._crypto / vault._fernet / tokenize 的 jieba / similarity 的
    onnxruntime 全是函数级 try/except fail-closed，见各模块注）——函数体
    内的 import 不在加载链上，不破「拷一个文件即用」；模块顶层的才付
    加载代价，才是违例面。函数/lambda 体内的 import 一律不计；**模块顶层
    类体例外，照计**（类体语句随加载期的 class 定义即执行，同样上加载链
    ——实现只对 FunctionDef/AsyncFunctionDef/Lambda 置 nested，ClassDef
    不在其列，有意为之；2026-12-01 评审必改②原注释「类体内一律不计」与
    实现相反，以本句为准）。
    """
    top_imports: list[tuple[int, str]] = []
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    seen: set[int] = set()

    def walk(node: ast.AST, in_scope: bool) -> None:
        for child in ast.iter_child_nodes(node):
            nested = in_scope
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                nested = True
            if isinstance(child, ast.Import) and not in_scope:
                for alias in child.names:
                    top = alias.name.split(".")[0]
                    if child.lineno not in seen:
                        seen.add(child.lineno)
                        top_imports.append((child.lineno, top))
            elif isinstance(child, ast.ImportFrom) and not in_scope:
                if child.module and child.level == 0:   # 相对导入 = 包内，合法
                    top = child.module.split(".")[0]
                    if child.lineno not in seen:
                        seen.add(child.lineno)
                        top_imports.append((child.lineno, top))
            walk(child, nested)

    walk(tree, False)
    return top_imports


def check_imports(pkg_dir: Path) -> list[dict]:
    """构建前校验：模块顶层 import 全部 stdlib-or-self。违例列表（空=绿）。

    顺手 py_compile 全量（语法错在出包前红，不在用户机器上红）。.pyc 落
    临时目录（cfile，2026-12-01 评审必改①）：默认写回源旁 __pycache__，对
    工作树是本工具不该有的写副作用，且 Windows 下改名落盘在文件锁/AV 瞬态
    下抛 PermissionError 裸穿 main()（intent 视角实测直跑 3 次 rc=0/0/1、
    -k build-zipapp 两次 1 红 1 绿的组级 flake 根因）——指到一次性临时目录
    两头消除；残余 OSError 逐文件收结构化回执（收红回执纪律，同
    cold_start_bench 超时面），不裸穿。
    """
    stdlib = sys.stdlib_module_names
    violations: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="eco-pyc-") as td, \
            warnings.catch_warnings():
        # 源内既有 SyntaxWarning（pii.py 正则注释行，ast.parse/py_compile 双处
        # 触发）不是本工具的判定面：语法错由 py_compile 的异常面承担
        # （doraise），警告只刷屏不进结论。
        warnings.simplefilter("ignore")
        pycache = Path(td) / "__pycache__"
        pycache.mkdir()
        for path in _iter_sources(pkg_dir):
            rel = path.relative_to(pkg_dir.parent).as_posix()
            try:
                py_compile.compile(str(path), cfile=str(pycache / "c.pyc"),
                                   doraise=True, quiet=2)
            except py_compile.PyCompileError as exc:
                violations.append({"file": rel, "line": 0, "module":
                                   "syntax-error: %s" % str(exc)[:120]})
            except OSError as exc:
                # 编译 IO 瞬态（文件锁/AV）：红但可报告，不裸穿 sys.exit
                violations.append({"file": rel, "line": 0, "module":
                                   "compile-error: %s" % str(exc)[:120]})
            for lineno, top in scan_module_scope_imports(path):
                if top not in stdlib and top != SELF_PACKAGE:
                    violations.append({"file": rel, "line": lineno, "module": top})
    return violations


_MAIN_STUB = '''\
"""zipapp 入口薄桩（build_zipapp 生成）：只做入口，零领域逻辑（C6）。"""
import sys
from memory_ecology.cli import main
sys.exit(main())
'''


def build(pkg_dir: Path, target: Path) -> dict:
    """装配 staging（包 + 薄桩）→ zipapp.create_archive。返回产物信息。

    产物原子换入（2026-12-01 评审必改①）：create_archive 先落 target 同目录
    临时名、testzip 自证后 os.replace 换入——曾直写 target，并发调用（同组
    多视角/CI 并发跑 -k build-zipapp）时另一进程的冷启动 zipimport 会读到
    半成品 pyz（security 视角实测：-k ×3 绿绿红、-k ×6 第 3 次红、直跑 ×8
    第 3 次红，对照组稳定 pyz ×30 全绿——flake 锁死在 build→冷启动窗口，
    flake 率 ~10-30%）。临时名与 target 同目录保证 replace 同盘卷原子性；
    换入遇 Windows 读手未松（并发 zipimport/AV 扫描）的 PermissionError 短
    退避重试；中途任何失败 finally 清临时名——target 要么旧完整要么新完整，
    零半成品窗口。
    """
    files = _iter_sources(pkg_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name("%s.tmp-%d" % (target.name, os.getpid()))
    try:
        with tempfile.TemporaryDirectory(prefix="eco-pyz-") as td:
            staging = Path(td) / "staging"
            (staging / SELF_PACKAGE).mkdir(parents=True)
            for path in files:
                rel = path.relative_to(pkg_dir)
                dest = staging / SELF_PACKAGE / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dest)
            (staging / "__main__.py").write_text(_MAIN_STUB, encoding="utf-8")
            zipapp.create_archive(staging, str(tmp), compressed=True)
        # 换入前自证：半成品/坏档不出 staging 门（testzip 走全成员 CRC；
        # BadZipFile 归一成 OSError——main 的收红面只收 OSError，别让形态
        # 差异裸穿）
        try:
            with zipfile.ZipFile(tmp) as zf:
                bad = zf.testzip()
        except zipfile.BadZipFile as exc:
            raise OSError("zipapp 产物自检失败（非 zip 形态）：%s" % exc) from exc
        if bad is not None:
            raise OSError("zipapp 产物自检失败（testzip 首个坏成员）：%s" % bad)
        for attempt in range(5):
            try:
                os.replace(tmp, target)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.1)
    finally:
        tmp.unlink(missing_ok=True)
    return {"size_bytes": target.stat().st_size,
            "modules": len(files)}


# 读侧瞬态重试的失败签名：zipimport 读半成品/被占档的报错形态（评审必改①
# 定面的 EOFError@init / EOFError@first_query 族）。判定收敛在此名单，不
# 放宽到任意 rc!=0——真回归（代码错）不因重试洗绿，重试只救读侧瞬态。
_TRANSIENT_READ_SIGNS = ("EOFError", "BadZipFile", "zipimport",
                         "PermissionError", "WinError")


def cold_start_bench(pyz: Path) -> dict:
    """冷启动实测：init（装机）+ 首条 search（首查询），各自计时。

    全临时根 + 摘宿主根指针（红线 1，同 tools/eval.py：防账本串门）+
    DSH_HOME 指进沙盒（红线 2，同 tools/quickstart_check._child_env）。
    读侧瞬态（zipimport EOF/被占档）按签名重试一次，重试面记入回执
    retries 字段——重试失败仍红，不洗绿。

    已知边界（如实记账，2026-12-01 评审条目③）：预算判据=单次采样，与本仓
    VARIANCE/LOAD_SENSITIVE 名单的「中位确认」哲学不一致——慢窗/AV 尖刺下
    单次 >5s 即红；当前实测 worst_s 0.23-0.26、余量 ~20×，不拦常态，慢窗
    敏感面显式挂账、中位确认对齐随后续批次裁决。
    """
    timings: dict[str, float] = {}
    retries: dict[str, int] = {}
    with tempfile.TemporaryDirectory(prefix="eco-cold-") as td:
        env = _stripped_env(Path(td) / "home")
        root = str(Path(td) / "root")
        for label, argv in (("init", ["--root", root, "init"]),
                            ("first_query", ["--root", root, "search", "冷启动"])):
            for attempt in range(2):
                t0 = time.perf_counter()
                try:
                    r = subprocess.run([sys.executable, str(pyz), *argv],
                                       capture_output=True, text=True,
                                       encoding="utf-8", timeout=60, env=env)
                except subprocess.TimeoutExpired:
                    # 超时转红回执不裸穿（评审必改 2026-11-27；quickstart_check.
                    # _run 同款先例）：挂起不是绿，报告面要可行动
                    return {"ok": False, "timings": timings,
                            "retries": retries,
                            "error": "%s timeout>60s" % label}
                timings[label] = time.perf_counter() - t0
                if r.returncode == 0:
                    break
                if attempt == 0 and any(s in r.stderr
                                        for s in _TRANSIENT_READ_SIGNS):
                    retries[label] = 1
                    continue
                return {"ok": False, "timings": timings, "retries": retries,
                        "error": "%s exit=%d %s" % (label, r.returncode,
                                                    r.stderr[-200:])}
    worst = max(timings.values())
    return {"ok": worst <= COLD_START_BUDGET_S,
            "budget_s": COLD_START_BUDGET_S, "timings": timings,
            "retries": retries, "worst_s": round(worst, 3)}


def _stripped_env(home: Path) -> dict:
    """子进程 env 卫生（红线 1/2，与 quickstart_check._child_env 同口径）。

    七键同摘（v3.5.0 纪律「五 runner 同批预摘净」，评审必改 2026-11-27：本
    工具原四键——本工具就是冷启动计时面，TOKENIZER/MODELS 宿主 env 流入
    会复刻「改行为、账无标注」失败类，与 bench/eval/ablation 的
    _ENV_ROOT_KEYS 同批补齐；2026-12-07 评审必改再补 ECO_HOME——resolve_root
    自 2026-12-06 认插件侧根指针且优先于配置文件）+ DSH_HOME 指进沙盒
    （评审必改 2026-12-01：宿主 DSH_HOME 原样流入会经
    paths._config_file_path/measure.session_dirs 指到用户 ~/.dsh 的根指针与
    会话源，违反同批自立的 env 纪律红线 2「绝不触碰用户 ~/.dsh」——
    quickstart_check 同款先例）。"""
    env = dict(os.environ)
    for k in ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
              "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND",
              "MEMORY_ECOLOGY_TOKENIZER", "MEMORY_ECOLOGY_MODELS"):
        env.pop(k, None)
    env["DSH_HOME"] = str(home)
    return env


def main() -> int:
    ap = argparse.ArgumentParser(
        description="记忆生态 · eco.pyz 单文件构建器（蓝图 §4㉕ 形态轴）")
    ap.add_argument("--out", default=str(TARGET_DEFAULT), help="产物路径")
    ap.add_argument("--no-bench", action="store_true", help="只构建，不测冷启动")
    ap.add_argument("--json", action="store_true", help="机读汇总（smoke_matrix 消费）")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下流为 None
            pass

    if not SRC_PKG.is_dir():
        print(json.dumps({"ok": False, "error": "source-missing",
                          "detail": str(SRC_PKG)}))
        return 2
    violations = check_imports(SRC_PKG)
    if violations:
        # fail-closed：违例不出包。机读/人读同内容。
        body = {"ok": False, "error": "import-violation", "violations": violations}
        print(json.dumps(body, ensure_ascii=False))
        if not args.json:
            for v in violations[:20]:
                print("  ✗ %s:%d 顶层 import %s（stdlib-only 违例，extras 须惰性）"
                      % (v["file"], v["line"], v["module"]))
        return 2

    target = Path(args.out)
    try:
        info = build(SRC_PKG, target)
    except OSError as exc:
        # 构建面 IO 失败（盘满/锁瞬态/产物自检失败）收结构化回执，不裸穿
        # sys.exit（收红回执纪律，评审必改①同面；rc=2 与校验失败同档）
        print(json.dumps({"ok": False, "error": "build-failed",
                          "detail": str(exc)[:200]}, ensure_ascii=False))
        return 2
    report: dict = {"ok": True, "target": str(target), **info}
    if not args.no_bench:
        bench = cold_start_bench(target)
        report["cold_start"] = bench
        if not bench["ok"]:
            report["ok"] = False
    print(json.dumps(report, ensure_ascii=False))
    if not args.json:
        print("eco.pyz：%s（%d 模块，%.0f KB，import 校验零违例）"
              % (target, info["modules"], info["size_bytes"] / 1024))
        if "cold_start" in report and report["cold_start"].get("timings"):
            t = report["cold_start"]["timings"]
            print("冷启动实测：init %.2fs + 首查询 %.2fs（预算 %.1fs/步）→ %s"
                  % (t.get("init", 0), t.get("first_query", 0),
                     COLD_START_BUDGET_S, "绿" if report["ok"] else "红"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
