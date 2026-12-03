#!/usr/bin/env python3
"""quickstart_check —— 质量五条「操作简单」的可验化身：QUICKSTART.md 的每条
承诺都由本脚本在一次性沙盒里真实执行一遍，红了 = 文档在撒谎。

三段验收（验收口径逐条对应，全绿才算过）：
  ① fresh clone → 首查询 ≤5min（计时）：git clone 本仓 → pip install
     （--no-deps --no-build-isolation，stdlib-only 包零依赖，不碰网络不碰
     宿主 site-packages）→ init/deposit/reconcile/search 五步走通，首查询
     必须命中首条；整段墙钟 >300s 即红——「操作简单」是计时的判据，不是
     文档口号。安装可达性双验：dist-info/entry_points.txt 里的 eco 入口点 +
     安装副本 --version 与 pyproject 同版。QUICKSTART 描述的是**即将提交的
     面**：本组工作未 commit 时（clone 出的是旧 HEAD），把工作树 src/
     pyproject/README 覆写进 clone 再装，否则拿旧 cli 面验收新文档；全组
     提交后覆写与 HEAD 逐字节同源，步骤不撤（fresh clone 可达性照验）。
  ② 错误信息可行动 golden：九个失败场景的退出码 / error 码 / 关键回显字段
     逐项钉死（判据 = QUICKSTART.md §4 错误码表的标 ★ 行）——新机用户看到
     的每条报错都必须告诉他下一步做什么，文档许诺的处置必须真的就是机器
     看到的报错。
  ③ 帮助文本分层快照：顶层 `--help` 的三段披露（工具面/运维面/兼容面）
     ↔ cli 单源 `_tool_epilog()` 逐字节对账（不做第二份字节快照，全文
     golden 在 tests/test_tool_surface.py）+ COLUMNS 80/120 不回流
     （RawDescriptionHelpFormatter 承诺）+ 工具面 15 命令二级帮助逐个可达
     （分层 = 顶层披露命令名 + 一层下探详情，就这两层）+ QUICKSTART §3
     分层表命令集 ↔ cli 三张面表对账（文档教用户的清单不许与单源漂）+
     §2「其余 N 个工具命令」页内算术对账（五步演示数 + 其余数 = 面表全集）。

口径同 bench.py/eval.py 的红线（机制保证不靠自觉）：
  1. 子进程 env 摘掉 MEMORY_ECOLOGY_* 等 6 键（名单与 bench.py 同款）——
     宿主环境不得改判据行为；
  2. DSH_HOME 指进沙盒，绝不触碰用户 ~/.dsh（进程级 env；本脚本自身进程
     的 env 一律不动）；
  3. clone/安装/数据根全落临时目录，atexit 兜底清理。

用法：
    python tools/quickstart_check.py            # 三段全跑
    python tools/quickstart_check.py --keep     # 保留沙盒（排障用）
退出码：0 = 三段全绿；1 = 任何一步红（打出 ✅ 就是撒谎，S18 同纪律）。
"""
from __future__ import annotations

import argparse
import atexit
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

# ① 的墙钟硬上限（验收口径：≤5min，从 fresh clone 到首查询）
JOURNEY_BUDGET_S = 300

# 逐步子进程预算：判超时者自身无超时——JOURNEY_BUDGET_S 只在旅程结束后
# 事后判，挂起的 clone/pip 会把「≤300s」表现为永久挂起而非 300s 红，所以
# 每步单独给超时、超时转 _Fail 红（失败态可报告；build_zipapp.py /
# smoke_matrix.py 的 FORM_TIMEOUT_S 同款先例）。分两档：CLI 单命令实测
# ≤2s，clone/pip 是装机构建面（慢机慢盘）单独给大余量。
_STEP_TIMEOUT_S = 60
_NETWORK_STEP_TIMEOUT_S = 300

# 子进程 env 摘除名单：宿主的 MEMORY_ECOLOGY_* 不得改判据行为（bench.py 同款）
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")


class _Fail(AssertionError):
    """单步失败：消息自带「哪一步/期望什么/实际什么」——本脚本报错自己先
    做「错误信息可行动」的示范，与验收②同一标准。"""


def _child_env(home: Path, **extra: str) -> dict:
    """子进程 env：摘 6 个 MEMORY_ECOLOGY_* 键 + DSH_HOME 指进沙盒（红线 1/2）。"""
    env = dict(os.environ)
    for key in _ENV_ROOT_KEYS:
        env.pop(key, None)
    env["DSH_HOME"] = str(home)
    env.update(extra)
    return env


def _run(argv: list[str], *, env: dict, cwd: Path | None = None,
         timeout: int = _STEP_TIMEOUT_S) -> tuple[int, str, str]:
    """跑子进程回 (rc, stdout, stderr)：不抛不静默，红绿交给调用方判；
    超时转 _Fail 红（挂起不是绿，也不许永久挂死总预算判定）。"""
    try:
        proc = subprocess.run(argv, capture_output=True,
                              cwd=None if cwd is None else str(cwd),
                              env=env, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise _Fail("子进程超时（>%ds）：%s" % (timeout, " ".join(argv[:4])))
    return proc.returncode, proc.stdout, proc.stderr


def _one_json(rc: int, stdout: str, stderr: str, what: str) -> dict:
    """成功回执必须是单行 JSON（cli 契约「绝不 print 半截」；§4 的前提）。"""
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise _Fail("%s：stdout 不是单行 JSON（rc=%d）：%s\nstdout=%r\nstderr=%r"
                    % (what, rc, exc, stdout[-200:], stderr[-200:]))


# ── 验收①：fresh clone → 首查询（整段计时，≤300s）──────────────────────

def journey(sandbox: Path, home: Path) -> list[tuple[str, float]]:
    """clone → 装机 → init/deposit/reconcile/search，返回逐步耗时表。"""
    steps: list[tuple[str, float]] = []

    def step(name, fn):
        t = time.monotonic()
        fn()
        steps.append((name, time.monotonic() - t))

    clone, site, root = sandbox / "clone", sandbox / "site", sandbox / "root"
    env = _child_env(home)

    def _clone():
        # 本地 clone 是「fresh clone」的自验代理：干净 HEAD 树，无任何工作树
        # 残留——可达性（无缓存目录也能装起来跑通）就是这一步要验的东西。
        rc, _, err = _run(["git", "clone", "--quiet", str(REPO), str(clone)],
                          env=env, timeout=_NETWORK_STEP_TIMEOUT_S)
        if rc != 0:
            raise _Fail("git clone 失败（rc=%d）：%s" % (rc, err[-300:]))

    def _align_worktree():
        # 未提交窗口对齐：QUICKSTART 教的是即将提交的操作面，clone 出的 HEAD
        # 可能还是旧 cli 面（上轮实锤：文档 17 运维命令、HEAD 只有 15）——把
        # 打包面（src/pyproject/README）覆写进 clone 再装。rmtree 先行防残留；
        # __pycache__ 不带（clone 侧保持干净树）。全组提交后覆写逐字节同源。
        for name in ("src", "pyproject.toml", "README.md"):
            src, dst = REPO / name, clone / name
            if dst.is_dir():
                shutil.rmtree(dst)
            if src.is_dir():
                shutil.copytree(src, dst,
                                ignore=shutil.ignore_patterns("__pycache__"))
            elif src.is_file():
                shutil.copy2(src, dst)

    def _install():
        # --no-deps --no-build-isolation + --target：装进沙盒 site，装机全程
        # 不碰网络/不碰宿主 site-packages——fresh 机器装不上就是 QUICKSTART 红。
        rc, out, err = _run([sys.executable, "-m", "pip", "install", "--quiet",
                             "--no-deps", "--no-build-isolation",
                             "--target", str(site), str(clone)],
                            env=env, timeout=_NETWORK_STEP_TIMEOUT_S)
        if rc != 0:
            raise _Fail("pip install 失败（rc=%d）——安装可达性红：\n%s%s"
                        % (rc, out[-300:], err[-500:]))

    step("clone", _clone)
    step("align-worktree", _align_worktree)
    step("install", _install)
    env["PYTHONPATH"] = str(site)   # 之后全部走安装副本——装的是哪份验哪份

    def _entry_points():
        # 安装可达性②：pyproject [project.scripts] 声明的 eco 入口点必须真进
        # 了 dist-info 元数据（通配段要进 glob 的 pattern 参数——基路径里的
        # `*` 按字面目录名 scandir，永远落空）。
        eps = sorted(site.glob("dsh_memory_ecology-*.dist-info/entry_points.txt"))
        if not eps:
            raise _Fail("site 里没有 *.dist-info/entry_points.txt——打包元数据缺失")
        if "eco = memory_ecology.cli:main" not in eps[0].read_text(encoding="utf-8"):
            raise _Fail("eco 入口点没进安装元数据：\n%s" % eps[0].read_text(encoding="utf-8"))

    def _version():
        # 安装可达性③：安装副本可执行且与 clone pyproject 同版。
        rc, out, err = _run([sys.executable, "-m", "memory_ecology", "--version"],
                            env=env, cwd=clone)
        if rc != 0:
            raise _Fail("安装副本 --version 失败（rc=%d）：%s" % (rc, err[-200:]))
        want = tomllib.loads((clone / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
        if out.strip() != want:
            raise _Fail("安装副本版本 %r ≠ clone pyproject 版本 %r" % (out.strip(), want))

    step("entry-points", _entry_points)
    step("version", _version)

    def eco(*argv, expect_rc=0) -> str:
        rc, out, err = _run([sys.executable, "-m", "memory_ecology", *argv],
                            env=env, cwd=clone)
        if rc != expect_rc:
            raise _Fail("eco %s：期望 exit %d，实际 %d\nstdout=%r\nstderr=%r"
                        % (" ".join(argv[:2]), expect_rc, rc, out[-200:], err[-200:]))
        return out

    def _reconcile():
        data = _one_json(0, eco("--root", str(root), "reconcile"), "", "reconcile")
        if data.get("new") != 1:
            raise _Fail("reconcile 应产 1 条新条目，回执：%s" % json.dumps(data)[:200])

    def _search():
        # 首查询必须命中：count=0 的"成功"对 QUICKSTART 是红（S18 同纪律——
        # 「跑通」与「没产出」分开算）。
        data = _one_json(0, eco("--root", str(root), "search", "端口 8791"), "", "search")
        if not data.get("count"):
            raise _Fail("首查询零命中（count=0）——QUICKSTART 承诺首查询见数")
        if not any("8791" in (h.get("line") or "") for h in data.get("items", [])):
            raise _Fail("首查询命中里没有 deposited 正文标记：\n%s" % json.dumps(data)[:300])

    step("init", lambda: eco("--root", str(root), "init"))
    step("deposit", lambda: eco("--root", str(root), "deposit",
                                "--session", "qs", "--text", "quickstart 冒烟条目：项目端口 8791"))
    step("reconcile", _reconcile)
    step("search", _search)

    def _catalog():
        data = _one_json(0, eco("--root", str(root), "catalog", "--limit", "2"), "", "catalog")
        if data.get("count") != 1:
            raise _Fail("catalog 应见 1 条正式条目，回执：%s" % json.dumps(data)[:200])

    step("catalog", _catalog)
    return steps


# ── 验收②：错误信息可行动 golden（判据 = QUICKSTART §4 标 ★ 行）─────────

def error_goldens(sandbox: Path, home: Path, site: Path) -> None:
    """九个失败场景：退出码 / error 码 / 可行动回显字段逐项钉死。

    每个场景独立数据根（golden 不依赖执行序）；golden 的判据与 QUICKSTART.md
    §4 错误码表同一份口径——文档许诺的「下一步」必须真的是机器看到的报错。
    """
    env = _child_env(home, PYTHONPATH=str(site))

    def fresh_root(name: str) -> Path:
        root = sandbox / "roots" / name
        root.mkdir(parents=True, exist_ok=True)
        return root

    def expect(name, argv, rc_want, *, error=None, fields=None, stderr_has=None):
        rc, out, err = _run([sys.executable, "-m", "memory_ecology", *argv], env=env)
        if rc != rc_want:
            raise _Fail("%s：期望 exit %d，实际 %d\nstdout=%r\nstderr=%r"
                        % (name, rc_want, rc, out[-300:], err[-300:]))
        for frag in stderr_has or ():
            if frag not in err:
                raise _Fail("%s：stderr 缺可行动片段 %r\nstderr=%r" % (name, frag, err[-400:]))
        if error is None:
            return
        try:
            data = json.loads(out)
        except json.JSONDecodeError:
            raise _Fail("%s：stdout 不是 JSON：%r" % (name, out[-200:]))
        if data.get("error") != error:
            raise _Fail("%s：期望 error=%r，实际 %r（全量：%s）"
                        % (name, error, data.get("error"), out[:300]))
        for key, want in (fields or {}).items():
            if data.get(key) != want:
                raise _Fail("%s：期望 %s=%r，实际 %r" % (name, key, want, data.get(key)))

    # ① 未建根就写（§4 ★ 行 1）：exit 3 + readonly 载荷 reason=root-not-initialized
    #   （readonly 载荷没有 error 键，不走 expect 的 error 判据，逐字段直查）
    root = fresh_root("notinit")
    rc, out, _ = _run([sys.executable, "-m", "memory_ecology", "--root",
                       str(root), "deposit", "--text", "hi"], env=env)
    data = _one_json(rc, out, "", "未建根写面")
    if (rc, data.get("readonly"), data.get("reason")) != (3, True, "root-not-initialized"):
        raise _Fail("root-not-initialized golden 漂移：rc=%s readonly=%s reason=%r"
                    % (rc, data.get("readonly"), data.get("reason")))

    # ② 未知命令（§4 ★ 行 2 的 argparse 两态之一）：exit 2 + usage 逐名列出
    #   全部 choices——运维/兼容命令的可发现性不丢
    expect("未知命令", ["--root", str(fresh_root("u1")), "frobnicate"], 2,
           stderr_has=["invalid choice: 'frobnicate'", "wal-replay"])

    # ③ 缺必选参数（argparse 两态之二）：exit 2 + stderr 指名缺谁
    expect("缺必选参数", ["--root", str(fresh_root("u2")), "circle-attach"], 2,
           stderr_has=["the following arguments are required: --circle"])

    # ④ 门号非法（§4 ★ unknown-gate）：exit 2 + 回显你给的值（修输入的抓手）
    root = fresh_root("g1")
    _run([sys.executable, "-m", "memory_ecology", "--root", str(root), "init"], env=env)
    expect("门号非法", ["--root", str(root), "gate", "9"], 2,
           error="unknown-gate", fields={"gate": "9"})

    # ⑤ load 不存在的 id（§4 ★ not-found）：exit 4 + 回显 id（从 catalog 取）
    expect("load 缺条目", ["--root", str(root), "load", "mem-nope"], 4,
           error="not-found", fields={"id": "mem-nope"})

    # ⑥ 圈配置坏 JSON（§4 ★ bad-json）：exit 5 + detail 带解析器行列定位
    rc, out, _ = _run([sys.executable, "-m", "memory_ecology", "--root", str(root),
                       "circles-write", "--json", "{oops"], env=env)
    data = _one_json(rc, out, "", "圈配置坏 JSON")
    if rc != 5 or data.get("error") != "bad-json" \
            or "line" not in (data.get("detail") or ""):
        raise _Fail("bad-json golden 漂移（detail 须带行列定位）：%s" % out[:300])

    # ⑦ ACL 默认拒绝（§4 ★ acl-denied）：exit 5 + detail 指名两条出路
    #   （--subject 身份 / 修 .eco/acl.json）。正对照先行：同一根带身份必须
    #   通——排除「golden 红其实是 ACL 配错」的假象。
    root = fresh_root("acl")
    _run([sys.executable, "-m", "memory_ecology", "--root", str(root), "init"], env=env)
    (root / ".eco" / "acl.json").write_text(json.dumps(
        {"schema_version": 1,
         "rules": [{"subject": "ops", "actions": ["read", "write", "admin"],
                    "effect": "allow"}]}), encoding="utf-8")
    expect("ACL 正对照", ["--root", str(root), "--subject", "ops", "pack", "list"], 0)
    rc, out, _ = _run([sys.executable, "-m", "memory_ecology", "--root", str(root),
                       "pack", "list"], env=env)
    data = _one_json(rc, out, "", "ACL 匿名拒")
    if (rc, data.get("error")) != (5, "acl-denied") \
            or "--subject" not in (data.get("detail") or ""):
        raise _Fail("acl-denied golden 漂移（detail 须指路 --subject）：%s" % out[:300])

    # ⑧ 校验失败档（§4 ★ invalid）：exit 5 + detail 回显未知模态与已注册词
    #   汇表（评审必改 2026-11-27：表原写退出码 4 与实测不符——cmd_attach 的
    #   ValueError 桶走 exit 5 校验失败档，`attach --modality bogus` 实证
    #   rc=5；此行升为钉住的机器对账项，操作者排障不再被引向错误档位）
    root = fresh_root("inv")
    _run([sys.executable, "-m", "memory_ecology", "--root", str(root), "init"], env=env)
    probe = root / "probe.txt"
    probe.write_text("x", encoding="utf-8")
    expect("未知模态", ["--root", str(root), "attach", str(probe),
                        "--modality", "bogus"], 5,
           error="invalid", fields={"exit": 5})

    # ⑨ 子动作枚举外（§4 ★ 行 unknown-skill-action 等）：exit 2 + argparse 先
    #   拒、stderr 逐名列出子动作 choices（修正 2026-12-03：表原写这些码走
    #   exit 4 与实测不符——skills/review/models 的 action 被 subparser
    #   choices 在 argparse 层先拦，CLI 用户看到的是用法错档；同名 JSON 码
    #   只在 serve 直调路径出现。升为钉住的机器对账项，操作者不再被指向
    #   看不见的报错）
    expect("子动作枚举外", ["--root", str(fresh_root("sub")),
                            "skills", "frobnicate"], 2,
           stderr_has=["invalid choice: 'frobnicate'", "choose from"])


# ── 验收③：帮助文本分层快照 ─────────────────────────────────────────────

def help_layers(sandbox: Path, home: Path, site: Path, clone: Path) -> None:
    """渲染面 ↔ cli 单源逐字节 + COLUMNS 不回流 + 二级帮助全量可达 + §3 对账。

    不做第二份字节快照（全文 golden 已在 tests/test_tool_surface.py 钉死）：
    这里把子进程真机渲染的 `--help` 钉到同一 lineage（clone 副本）的 cli
    单源上——渲染路径断了或面表漂了都红。
    """
    sys.path.insert(0, str(clone / "src"))
    try:
        from memory_ecology import cli as clone_cli   # noqa: E402  clone 副本，同 lineage
    finally:
        sys.path.pop(0)
    faces = (("工具面（", clone_cli.TOOL_SURFACE),
             ("运维/治理面（", clone_cli.OPS_FACE),
             ("兼容面（", clone_cli._COMPAT_FACE))
    expected_epilog = clone_cli._tool_epilog()

    def top_help(width: int) -> str:
        rc, out, err = _run([sys.executable, "-m", "memory_ecology", "--help"],
                            env=_child_env(home, PYTHONPATH=str(site),
                                           COLUMNS=str(width)))
        if rc != 0:
            raise _Fail("--help 退出码 %d：%s" % (rc, err[-200:]))
        return out

    def disclosure(text: str) -> str:
        at = text.find("工具面（")
        if at < 0:
            raise _Fail("--help 里没有「工具面」三段披露——分层披露丢了")
        return text[at:]

    # ① epilog 渲染 ↔ 单源逐字节（尾部换行归一——argparse 补不补随版本）
    text80 = top_help(80)
    if disclosure(text80).rstrip("\n") != expected_epilog.rstrip("\n"):
        raise _Fail("epilog 渲染 ≠ cli._tool_epilog() 单源（渲染路径或面表漂了）\n"
                    "--- 实际渲染 ---\n%s\n--- 单源 ---\n%s"
                    % (disclosure(text80), expected_epilog))

    # ② COLUMNS 80/120 不回流（RawDescriptionHelpFormatter 的承诺）
    if disclosure(top_help(120)).rstrip("\n") != expected_epilog.rstrip("\n"):
        raise _Fail("COLUMNS=120 下 epilog 回流/漂移——RawDescriptionHelpFormatter 承诺破了")

    # ③ 三段披露 ↔ 三张面表互证（改表漏披露 / 披露混进面外命令，都红）
    for header, table in faces:
        if header not in text80:
            raise _Fail("--help 缺「%s…」段头——三段披露不完整" % header)
        for name in table:
            if name not in disclosure(text80):
                raise _Fail("面表命令 %r 不在 --help 披露里（表↔披露对账失败）" % name)

    # ④ 二级帮助可达：工具面每个命令 `eco <cmd> --help` 都 rc=0 有 usage
    #   （15 个全量实测，不是抽样——「详情一层下探」的实测）
    env = _child_env(home, PYTHONPATH=str(site))
    for name in clone_cli.TOOL_SURFACE:
        rc, out, err = _run([sys.executable, "-m", "memory_ecology", name, "--help"], env=env)
        if rc != 0 or "usage:" not in out:
            raise _Fail("eco %s --help 不可达（rc=%d，usage 缺席）\n%s" % (name, rc, err[-200:]))

    # ⑤ QUICKSTART.md §3 分层表命令集 ↔ cli 三张面表（集合对账）：文档教用户
    #   的命令清单与单源漂了（漏命令/混进面外命令）就红——文档不是第二份字节
    #   快照，但命令集合必须与单源相等（顺序自由，集合不自由）。
    doc = (REPO / "docs" / "QUICKSTART.md").read_text(encoding="utf-8")
    for header, table in faces:
        row = next((ln for ln in doc.splitlines()
                    if ln.startswith("| " + header)), None)
        if row is None:
            raise _Fail("QUICKSTART.md §3 缺「%s…」分层表行——操作面披露丢了" % header)
        cell = row.split("|")[2].split()      # 命令清单格（空格分隔）
        if sorted(cell) != sorted(set(table)):
            raise _Fail("QUICKSTART §3「%s…」行命令集 ≠ cli 面表：\n  文档=%s\n  单源=%s"
                        % (header, cell, sorted(table)))

    # ⑥ §2「其余 N 个工具命令」页内算术对账：五步代码块演示过的工具面命令数
    #    + 文档写的「其余 N 个」必须拼满 TOOL_SURFACE 全集——面表增删命令后
    #    计数没跟着改（本窗实证 11≠12），页内算术自己就先红。
    fences = doc.split("```")[1::2]           # 成对围栏的奇数位 = 围栏内部
    five = next((b for b in fences if "catalog --limit" in b), "")
    shown = set(re.findall(r"[a-z0-9][a-z0-9-]*", five)) & set(clone_cli.TOOL_SURFACE)
    m = re.search(r"其余\s*(\d+)\s*个工具命令", doc)
    if m is None:
        raise _Fail("QUICKSTART §2 缺「其余 N 个工具命令」计数句——页内算术没得对账")
    if int(m.group(1)) + len(shown) != len(clone_cli.TOOL_SURFACE):
        raise _Fail("QUICKSTART §2 计数漂移：五步演示 %d 个（%s）+「其余 %d 个」≠ 工具面 %d 个"
                    % (len(shown), "/".join(sorted(shown)), int(m.group(1)),
                       len(clone_cli.TOOL_SURFACE)))


# ── 主流程 ──────────────────────────────────────────────────────────────

def main(argv=None) -> int:
    try:   # GBK 控制台打 ✅/❌ 会 UnicodeEncodeError——cli.main 同款兜底
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep", action="store_true", help="保留沙盒目录（排障用，不清理）")
    args = ap.parse_args(argv)

    sandbox = Path(tempfile.mkdtemp(prefix="eco-quickstart-"))
    if not args.keep:
        def _cleanup() -> None:
            # git clone 的 .git/objects 是只读文件，Windows rmtree 直接
            # PermissionError——实证根因（本窗 D:\Temp 实测积 34 个残留：
            # 33 个历史 + 首跑新添 1 个）。先全树清只读位再删；清不动的不吞，
            # 留给下面的残留现身。
            for dirpath, _dirs, files in os.walk(sandbox):
                for name in files:
                    try:
                        os.chmod(os.path.join(dirpath, name), stat.S_IWRITE)
                    except OSError:
                        pass
            shutil.rmtree(sandbox, ignore_errors=True)
            if sandbox.exists():   # 仍删不动（句柄被占等）——残留
                # 必须现身，不留无报告的 eco-quickstart-* 沙盒（评审必改
                # 2026-11-27：原裸 lambda 连失败面一起吞）
                print("⚠ 沙盒清理失败，残留 %s（手动处理）" % sandbox,
                      file=sys.stderr)
        atexit.register(_cleanup)
    home = sandbox / "home"
    home.mkdir()
    print("=" * 72)
    print("QUICKSTART 机器自验 · 沙盒 %s" % sandbox)
    print("=" * 72)

    failed = False
    try:
        t0 = time.monotonic()
        steps = journey(sandbox, home)
        total = time.monotonic() - t0
        for name, dt in steps:
            print("  ✅ %-14s %5.2fs" % (name, dt))
        verdict = "≤%ds 预算内" % JOURNEY_BUDGET_S if total <= JOURNEY_BUDGET_S \
            else "超 %ds 预算" % JOURNEY_BUDGET_S
        print("✅ 验收① fresh clone → 首查询 %.1fs（%s）" % (total, verdict))
        failed |= total > JOURNEY_BUDGET_S
    except Exception as exc:  # noqa: BLE001 - 异常面统一收红回执（见 _fail_line）
        failed = True
        print("❌ 验收① fresh clone → 首查询：%s" % (
            exc if isinstance(exc, _Fail)
            else "%s: %s" % (type(exc).__name__, exc)))

    for no, title, fn in (("②", "错误信息可行动 golden（9 场景）",
                           lambda: error_goldens(sandbox, home, sandbox / "site")),
                          ("③", "帮助文本分层快照",
                           lambda: help_layers(sandbox, home, sandbox / "site",
                                               sandbox / "clone"))):
        try:
            t0 = time.monotonic()
            fn()
            print("✅ 验收%s %s %5.2fs" % (no, title, time.monotonic() - t0))
        except Exception as exc:  # noqa: BLE001 - 异常面统一收红回执（同验收①）
            failed = True
            print("❌ 验收%s %s：%s" % (no, title, exc if isinstance(exc, _Fail)
                                       else "%s: %s" % (type(exc).__name__, exc)))

    print("-" * 72)
    print("全部通过 ✅" if not failed else "有失败 ❌（QUICKSTART 的承诺与实测不符，先改实现或文档）")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
