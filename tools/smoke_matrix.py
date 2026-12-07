#!/usr/bin/env python3
"""smoke_matrix —— 9 宿主形态冒烟矩阵 + zipapp/可达性判据（蓝图 §4㉕，M8-G4-2）。

立场（这个工具为什么长这样）：
  ㉕ 是自证轴：「数量轴正面承诺 9 宿主形态 CI 全绿，每形态 ≤20 行接入示例
  入库（承诺与证明同一物）」。本工具把两半钉死在**同一处**：
    · 每形态的 `EXAMPLE` 就是那条 ≤20 行接入示例（宿主视角的真实代码，
      不是伪码）——它**被真实执行**，跑不通即该形态红：示例与验证同一物，
      不存在「文档里的示例」和「CI 里跑的检查」两张皮。
    · 行数承诺由工具自查（`_code_lines`：非空非纯注释 ≤20）——谁往示例里
      悄悄加行，工具自己先红（exit 2）。自证轴的承诺不许靠自觉维持。

9 形态（蓝图 §4㉕ 目标行）与各自的机制落点：
  cli            子进程 `python -m memory_ecology`，JSON 进 JSON 出（唯一对外接口）
  python-api     进程内 import 本包：init_root + WritePipeline + gates + retrieve
  mcp-stdio      serve.py --stdio（JSON-RPC 2.0 行协议薄壳）
  mcp-http       serve.py --http（JSON-RPC 2.0 POST，只绑 127.0.0.1）
  http-webhook   外部系统 HTTP POST 单发 JSON 事件拿单行回执（serve HTTP 同端点，
                 接入形态不同：事件式单发，非常驻协议客户端）
  openai-schema  TOOL_SURFACE 15 工具 → OpenAI function-calling tools 数组，
                 模拟宿主拿回 tool_call 回打 CLI
  anthropic-schema  同上 → Anthropic tool-use 块（input_schema 形状），回打 CLI
  gui            观测舱只读面：health/stats/circles 全走 CLI（C6：GUI 不自实现
                 领域逻辑；/metrics 端点在 mcp-http 形态同壳可达）
  plugin         dsh 插件（plugin/index.js）：先跑本工具内嵌的接口示例（一次
                 子进程调用），再跑插件自带的 30 条断言集 plugin/test_plugin.mjs
                 ——插件形态的重证明已在仓，不复制第二份（双源必漂）。

形态外判据行（同挂 ㉕ 证明口径）：
  zipapp         build_zipapp.py：构建时 import 校验零违例 + eco.pyz 构建 +
                 冷启动实测（init/首查询各 ≤5s）
  pip-editable   包可达性：临时 venv `pip install -e .` 后 `python -m
                 memory_ecology version` 绿——「pip 安装即可 import」的判据。
                 venv `--system-site-packages` + 安装 `--no-build-isolation`
                 ——build backend 用宿主 setuptools（≥68 前置在场，缺/低于
                 则 pip 报错照红，不静默降档），零索引拉取：网络瞬态不翻门
                 （2026-11-29 组闸门：PyPI 瞬态不可达 → 构建隔离拉
                 setuptools "from versions: none" 组红——门不该挂在网络态上；
                 本项目 stdlib only 零依赖声明，pyproject 无 dependencies，
                 隔离 venv 对本判据不承载额外语义）。`--skip pip-editable`
                 可摘。

用法：
    python tools/smoke_matrix.py             # 全矩阵（≈1-2 分钟）
    python tools/smoke_matrix.py --json      # 机读汇总
    python tools/smoke_matrix.py --skip pip-editable,plugin   # 开发期快速档

退出码：0=全绿；1=任一形态/判据红；2=结构错（示例超 20 行/缺必备文件
——fail-closed：自查先红，不带病冒烟）。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

# 子进程一律摘宿主根指针（红线 1，同 compliance_audit._STRIPPED_ENV：防账本串门）。
# 六键同摘（v3.5.0 纪律「五 runner 同批预摘净」，评审必改 2026-11-27：本工具
# 原四键——TOKENIZER/MODELS 是冷启动计时面的宿主 env 敞口，与 bench 同批补齐）
_STRIPPED_ENV = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                 "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND",
                 "MEMORY_ECOLOGY_TOKENIZER", "MEMORY_ECOLOGY_MODELS")

EXAMPLE_MAX_LINES = 20      # ㉕ 判据「每形态 ≤20 行接入示例」
COLD_START_BUDGET_S = 5.0   # ㉕ 判据「eco.pyz 单文件冷启动 ≤5s」
FORM_TIMEOUT_S = 300        # 单形态超时（plugin 断言集 ≈20s，余量给慢机）
PIP_TIMEOUT_S = 600         # venv + pip install -e .（--no-build-isolation 零索引拉取，预算留慢机）


# ── 9 形态接入示例（承诺与证明同一物：这些字符串会被真实执行）────────────
# 约定：示例以 `python 示例.py <REPO> <ROOT>` / `node 示例.mjs <REPO> <ROOT>`
# 运行，断言失败抛异常非零退出——宿主接入代码本来的样子，不另造执行框架。

EXAMPLES: dict[str, str] = {
    "cli": '''\
import json, subprocess, sys, os
repo, root = sys.argv[1], sys.argv[2]
env = dict(os.environ, PYTHONPATH=repo + "/src")
def eco(*argv):                                  # 唯一接口：子进程 JSON 进 JSON 出
    r = subprocess.run([sys.executable, "-m", "memory_ecology", "--root", root, *argv],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    assert r.returncode == 0, (r.returncode, r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])   # 单行 JSON 契约
eco("init")                                      # 建根（幂等）
dep = eco("deposit", "--session", "smoke", "--text", "M8 冒烟：CLI 形态直投")
rec = eco("reconcile")                           # 门①：候选 → detail
hits = eco("search", "CLI 形态")
assert dep["ok"] and rec["ok"] and hits["ok"] and hits["count"], (dep, rec, hits)
print("cli ok: search 命中 %d 条" % hits["count"])
''',
    "python-api": '''\
import sys, os
repo, root = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo + "/src")                # pip install -e . 后此行可删
os.environ.pop("MEMORY_ECOLOGY_ROOT", None)
from memory_ecology import gates, retrieve, store
from memory_ecology import root as rootmod
root = rootmod.init_root(root)                   # 建根（幂等）
pipe = store.WritePipeline(root.path)            # 写入管线原语（缓冲化）
r = pipe.deposit("global", "semantic", "M8 冒烟：Python API 直投", session="smoke")
pipe.flush(); pipe.close()                       # 批末即 flush（锁窗契约）
gates.integrate(root)                            # 门①：候选 → detail
hits = retrieve.search(root.items(), "Python API", limit=5)
assert r["ok"] and hits and "Python API" in hits[0]["line"]
print("python-api ok: 检索命中", hits[0]["id"])
''',
    "mcp-stdio": '''\
import json, subprocess, sys, os
repo, root = sys.argv[1], sys.argv[2]
env = dict(os.environ, PYTHONPATH=repo + "/src")
p = subprocess.Popen([sys.executable, "-m", "memory_ecology.serve", "--stdio",
                      "--root", root], stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                     text=True, encoding="utf-8", env=env)
try:                                             # 挂死/断言败也不漏 serve 子进程
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "version"})
    out, _ = p.communicate(req + "\\n", timeout=60)   # 一行请求一行响应，EOF 退出
    resp = json.loads(out.strip().splitlines()[-1])
    assert resp["result"]["ok"], resp            # result 即 CLI stdout 同一 dict
    print("mcp-stdio ok:", resp["result"]["version"])
finally:
    p.terminate(); p.wait(timeout=10)            # 已退出则 terminate 零操作
''',
    "mcp-http": '''\
import json, subprocess, sys, os, http.client
repo, root = sys.argv[1], sys.argv[2]
env = dict(os.environ, PYTHONPATH=repo + "/src")
p = subprocess.Popen([sys.executable, "-m", "memory_ecology.serve", "--http",
                      "--port", "0", "--root", root], stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env)
try:                                             # 断言败也不漏 serve 子进程
    note = json.loads(p.stderr.readline())       # 就绪通知走 stderr（含实绑端口）
    conn = http.client.HTTPConnection("127.0.0.1", note["port"], timeout=10)
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "health"})
    conn.request("POST", "/", body, {"Content-Type": "application/json"})
    resp = json.loads(conn.getresponse().read())
    conn.close()
    assert resp["result"]["ok"], resp
    print("mcp-http ok: health schema=%s" % resp["result"]["schema"])
finally:
    p.terminate(); p.wait(timeout=10)
''',
    "http-webhook": '''\
import json, subprocess, sys, os, urllib.request
repo, root = sys.argv[1], sys.argv[2]
env = dict(os.environ, PYTHONPATH=repo + "/src")
p = subprocess.Popen([sys.executable, "-m", "memory_ecology.serve", "--http",
                      "--root", root], stderr=subprocess.PIPE, text=True,
                     encoding="utf-8", env=env)
try:                                             # 断言败也不漏 serve 子进程
    note = json.loads(p.stderr.readline())       # 就绪通知（stderr）
    url = "http://127.0.0.1:%d/" % note["port"]  # webhook：外部系统单发 JSON 事件
    req = urllib.request.Request(url, method="POST", data=json.dumps(
        {"jsonrpc": "2.0", "id": "evt-1", "method": "route",
         "params": {"cwd": root}}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:    # 单发单收，拿回执
        receipt = json.loads(resp.read())
    assert receipt["result"]["ok"] and receipt["result"]["scope"], receipt
    print("http-webhook ok: cwd→scope", receipt["result"]["scope"])
finally:
    p.terminate(); p.wait(timeout=10)
''',
    "openai-schema": '''\
import argparse, json, subprocess, sys, os
repo, root = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo + "/src")
from memory_ecology import cli
sub = next(a for a in cli.build_parser()._actions
           if isinstance(a, argparse._SubParsersAction))
helps = {a.dest: a.help for a in sub._choices_actions}     # 工具说明单源 = parser
tools = [{"type": "function", "function": {"name": n, "description": helps[n],
          "parameters": {"type": "object", "properties": {}, "required": []}}}
         for n in cli.TOOL_SURFACE]
assert len(tools) == 15, len(tools)              # 工具面 ≤15（上限表㉟）
call = {"name": "version", "arguments": "{}"}    # 模拟宿主拿回 tool_call
argv = [call["name"]] + ["--%s=%s" % kv for kv in json.loads(call["arguments"]).items()]
env = dict(os.environ, PYTHONPATH=repo + "/src")
r = subprocess.run([sys.executable, "-m", "memory_ecology", "--root", root, *argv],
                   capture_output=True, text=True, encoding="utf-8", env=env)
out = json.loads(r.stdout.strip().splitlines()[-1])
assert r.returncode == 0 and out["ok"], out
print("openai-schema ok: %d tools, version %s" % (len(tools), out["version"]))
''',
    "anthropic-schema": '''\
import argparse, json, subprocess, sys, os
repo, root = sys.argv[1], sys.argv[2]
sys.path.insert(0, repo + "/src")
from memory_ecology import cli
sub = next(a for a in cli.build_parser()._actions
           if isinstance(a, argparse._SubParsersAction))
helps = {a.dest: a.help for a in sub._choices_actions}     # 工具说明单源 = parser
tools = [{"name": n, "description": helps[n],
          "input_schema": {"type": "object", "properties": {}, "required": []}}
         for n in cli.TOOL_SURFACE]
assert len(tools) == 15, len(tools)              # 工具面 ≤15（上限表㉟）
block = {"name": "route", "input": {"cwd": root}}  # 模拟宿主拿回 tool_use 块
argv = [block["name"]] + ["--%s=%s" % kv for kv in block["input"].items()]
env = dict(os.environ, PYTHONPATH=repo + "/src")
r = subprocess.run([sys.executable, "-m", "memory_ecology", "--root", root, *argv],
                   capture_output=True, text=True, encoding="utf-8", env=env)
out = json.loads(r.stdout.strip().splitlines()[-1])
assert r.returncode == 0 and out["ok"] and out["scope"], out
print("anthropic-schema ok: %d tools, scope=%s" % (len(tools), out["scope"]))
''',
    "gui": '''\
import json, subprocess, sys, os
repo, root = sys.argv[1], sys.argv[2]
env = dict(os.environ, PYTHONPATH=repo + "/src")
def eco(*argv):                                  # 观测舱只读：全部走 CLI（C6）
    r = subprocess.run([sys.executable, "-m", "memory_ecology", "--root", root, *argv],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    return json.loads(r.stdout.strip().splitlines()[-1])
health, stats = eco("health"), eco("stats")
assert health["ok"] and stats["ok"] and not stats["readonly"], (health, stats)
rows = [("schema", health["schema"]), ("detail", stats["detail"]),
        ("circles", len(eco("circles").get("circles", [])))]
print("gui ok:", " | ".join("%s=%s" % kv for kv in rows))   # 渲染不碰领域逻辑
''',
    # 插件形态：示例 = 接口纪律本身（一次子进程调用，JSON 进 JSON 出）；
    # 重证明 = plugin/test_plugin.mjs 的 30 条断言（真实调 Python 核心），
    # 由该形态的 check 额外实跑——重证明不复制第二份进本文件（双源必漂）。
    "plugin": '''\
import { execFileSync } from 'node:child_process';
// dsh 插件与核心只有一个接口：一次子进程调用，JSON 进 JSON 出（设计约束 2）
const [repo, root] = process.argv.slice(2);
const env = { ...process.env, PYTHONPATH: repo + '/src', ECO_HOME: root };
const py = process.env.ECO_PYTHON || 'python';          // 插件同款解释器解析
const out = execFileSync(py, ['-m', 'memory_ecology', '--root', root,
  'version'], { encoding: 'utf8', env, cwd: repo,
  stdio: ['ignore', 'pipe', 'pipe'] });
const last = out.trim().split('\\n').pop();
const receipt = JSON.parse(last);
if (!receipt.ok) throw new Error('core 回执失败：' + last);
console.log('plugin ok: 核心可达，version', receipt.version);
''',
}

FORM_TITLES = {
    "cli": "CLI（唯一对外接口）",
    "python-api": "Python API（进程内 import）",
    "mcp-stdio": "MCP stdio（serve --stdio JSON-RPC）",
    "mcp-http": "MCP HTTP（serve --http JSON-RPC）",
    "http-webhook": "HTTP webhook（事件单发）",
    "openai-schema": "OpenAI tool-schema 适配",
    "anthropic-schema": "Anthropic tool-use 适配",
    "gui": "GUI（观测舱只读面）",
    "plugin": "dsh 插件（plugin/index.js）",
}

# 全矩阵形态序（9 形态在前，形态外判据行在后；㉕ 证明口径同表披露）
FORM_ORDER = ("cli", "python-api", "mcp-stdio", "mcp-http", "http-webhook",
              "openai-schema", "anthropic-schema", "gui", "plugin")
EXTRA_ORDER = ("zipapp", "pip-editable")
EXTRA_TITLES = {"zipapp": "zipapp 单文件构建+冷启动（构建时校验零 import 违例）",
                "pip-editable": "包可达性（pip install -e . → python -m … version）"}


# ── 执行框架（薄：示例自带断言，框架只管临时区/环境/计时/汇报）────────────

def _code_lines(example: str) -> int:
    """示例代码行数（非空、非纯注释——㉕ 的「≤20 行」按可读代码行口径）。"""
    n = 0
    for line in example.splitlines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("//"):
            n += 1
    return n


def _run_env(extra: dict | None = None) -> dict:
    env = dict(os.environ)
    for k in _STRIPPED_ENV:
        env.pop(k, None)
    if extra:
        env.update(extra)
    return env


def _run_example(name: str, root: Path, workdir: Path) -> str:
    """把示例落盘真实执行（py→当前解释器，js→node）。返回示例的输出尾行。"""
    example = EXAMPLES[name]
    lang = "js" if name == "plugin" else "py"
    ex_path = workdir / ("example_%s.%s" % (name, lang))
    ex_path.write_text(example, encoding="utf-8")
    if lang == "py":
        cmd = [sys.executable, str(ex_path), str(REPO), str(root)]
        env = _run_env()
    else:
        # node 侧示例按插件同款解析解释器：ECO_PYTHON 优先（plugin/index.js
        # 的 python/ECO_PYTHON 配置口径），缺省回退当前解释器
        cmd = ["node", str(ex_path), str(REPO), str(root)]
        env = _run_env({"ECO_HOME": str(root), "ECO_PYTHON": sys.executable})
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace",
                         env=env, cwd=str(workdir),
                         **({} if os.name == "nt"
                            else {"start_new_session": True}))
    try:
        out, err = p.communicate(timeout=FORM_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        # 进程树击杀（评审必改 2026-11-27）：run 的 timeout 只杀直接子进程，
        # 示例里 serve 孙进程（监听端口+管道）泄漏存活，rmtree 杀不了进程
        # ——比照 curriculum「资源滞留」前科收口。Windows 走 taskkill /T；
        # POSIX 杀进程组（start_new_session 立组，见上）。
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)],
                           capture_output=True)
        else:
            import signal   # 惰性：POSIX 分支专用
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        p.kill()
        p.communicate()
        raise
    if p.returncode != 0:
        raise RuntimeError("exit=%d stderr=%s" % (p.returncode,
                                                  err.strip()[-400:]))
    lines = [ln for ln in out.strip().splitlines() if ln.strip()]
    return lines[-1] if lines else "(无输出)"


def _check_plugin_assertions(root: Path, workdir: Path) -> str:
    """插件形态重证明：plugin/test_plugin.mjs（30 条断言，真实调核心）。"""
    r = subprocess.run(["node", "test_plugin.mjs"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       timeout=FORM_TIMEOUT_S, env=_run_env(),
                       cwd=str(REPO / "plugin"))
    if r.returncode != 0:
        raise RuntimeError("test_plugin.mjs exit=%d %s"
                           % (r.returncode, r.stdout.strip()[-400:]))
    tail = [ln for ln in r.stdout.strip().splitlines() if ln.strip()][-2:]
    return " ".join(tail)


def _check_zipapp(workdir: Path) -> str:
    """zipapp 判据行：build_zipapp.py（校验+构建+冷启动 bench）实跑。"""
    r = subprocess.run([sys.executable, str(HERE / "build_zipapp.py"), "--json"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=FORM_TIMEOUT_S, env=_run_env())
    out = r.stdout.strip().splitlines()
    if not out:
        raise RuntimeError("build_zipapp 无输出 exit=%d %s"
                           % (r.returncode, r.stderr.strip()[-200:]))
    report = json.loads(out[0])
    if r.returncode != 0 or not report.get("ok"):
        raise RuntimeError("build_zipapp 红：%s" % json.dumps(report, ensure_ascii=False))
    cs = report.get("cold_start", {})
    worst = cs.get("worst_s", 0)
    if worst > COLD_START_BUDGET_S:
        raise RuntimeError("冷启动 %.2fs > %.1fs" % (worst, COLD_START_BUDGET_S))
    return "构建 %d 模块 %.0f KB；冷启动 init+首查询最慢 %.2fs ≤ %.0fs" % (
        report.get("modules", 0), report.get("size_bytes", 0) / 1024,
        worst, COLD_START_BUDGET_S)


def _check_pip_editable(workdir: Path) -> str:
    """可达性判据：临时 venv → pip install -e . → python -m … version 绿。

    venv 带 --system-site-packages、安装 --no-build-isolation（2026-11-29
    组闸门）：构建隔离会向索引拉 pyproject [build-system] 的 setuptools>=68
    ——PyPI 瞬态不可达即组红（实测 'from versions: none'，exit=1）。宿主
    setuptools 在场（本机 82.0.1）时零网络依赖、判据语义不减：pip 仍要真
    消费 pyproject 元数据完成 editable 安装、入口仍要在装出的环境 import；
    本项目 stdlib only 且 pyproject 无 dependencies，隔离 venv 对本判据
    不承载额外语义。宿主 setuptools 缺席/损坏 → pip 报错照红（fail-loud，
    不静默降档）。"""
    venv_dir = workdir / "venv"
    r = subprocess.run([sys.executable, "-m", "venv", "--system-site-packages",
                        str(venv_dir)],
                       capture_output=True, text=True, timeout=PIP_TIMEOUT_S,
                       env=_run_env())
    if r.returncode != 0:
        raise RuntimeError("venv exit=%d %s" % (r.returncode, r.stderr[-200:]))
    vpy = venv_dir / ("Scripts" if os.name == "nt" else "bin") / (
        "python.exe" if os.name == "nt" else "python")
    r = subprocess.run([str(vpy), "-m", "pip", "install", "-e", str(REPO),
                        "--no-input", "--no-build-isolation"],
                       capture_output=True, text=True,
                       timeout=PIP_TIMEOUT_S, env=_run_env())
    if r.returncode != 0:
        raise RuntimeError("pip install -e . exit=%d %s"
                           % (r.returncode, r.stderr.strip()[-400:]))
    r = subprocess.run([str(vpy), "-m", "memory_ecology", "version"],
                       capture_output=True, text=True, encoding="utf-8",
                       timeout=60, env=_run_env())
    out = r.stdout.strip().splitlines()
    receipt = json.loads(out[-1]) if out else {}
    if r.returncode != 0 or not receipt.get("ok"):
        raise RuntimeError("version exit=%d %s" % (r.returncode, r.stdout[-200:]))
    return "venv 内 `python -m memory_ecology version` 绿（v%s，八处对齐 %s）" % (
        receipt["version"],
        "无 mismatch" if not receipt.get("mismatched") else receipt["mismatched"])


CHECKS = {"plugin": lambda root, wd: _run_example("plugin", root, wd) + "；"
                                                    + _check_plugin_assertions(root, wd),
          "zipapp": lambda root, wd: _check_zipapp(wd),
          "pip-editable": lambda root, wd: _check_pip_editable(wd)}


def _check(name: str, root: Path, workdir: Path) -> str:
    """单形态/判据检查：有专检走专检，否则 = 真实执行该形态示例。"""
    if name in CHECKS:
        return CHECKS[name](root, workdir)
    return _run_example(name, root, workdir)


# ── 主流程 ────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(
        description="记忆生态 · 9 宿主形态冒烟矩阵（蓝图 §4㉕）")
    ap.add_argument("--json", action="store_true", help="机读汇总")
    ap.add_argument("--skip", default="",
                    help="逗号分隔跳过项（形态短名/zipapp/pip-editable）")
    ap.add_argument("--only", default="",
                    help="逗号分隔只跑项（开发期单形态排查用）")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下流为 None
            pass

    names = FORM_ORDER + EXTRA_ORDER
    if args.only:
        names = tuple(n for n in names if n in args.only.split(","))
    if args.skip:
        names = tuple(n for n in names if n not in args.skip.split(","))
    if not names:
        print("选择为空：--only/--skip 过滤后无形态可跑")
        return 2

    # 结构自查先行（fail-closed：示例超长/缺文件不带病冒烟）
    for name in names:
        if name in EXAMPLES and _code_lines(EXAMPLES[name]) > EXAMPLE_MAX_LINES:
            print("结构错：%s 示例 %d 行 > %d（承诺与证明同一物，先自红）"
                  % (name, _code_lines(EXAMPLES[name]), EXAMPLE_MAX_LINES))
            return 2

    workdir = Path(tempfile.mkdtemp(prefix="eco-smoke-"))
    root = workdir / "root"
    rows: list[dict] = []
    failed = False
    try:
        # 共享根建一次（幂等；各形态示例在其上真实读写）
        init = subprocess.run([sys.executable, "-m", "memory_ecology", "--root",
                               str(root), "init"], capture_output=True,
                              timeout=60,
                              env=_run_env({"PYTHONPATH": str(REPO / "src")}))
        if init.returncode != 0:
            print("结构错：共享根 init 失败 exit=%d %s"
                  % (init.returncode, init.stderr.decode("utf-8",
                                                         errors="replace")[-200:]))
            return 2
        for name in names:
            title = FORM_TITLES.get(name) or EXTRA_TITLES.get(name, name)
            row = {"name": name, "title": title, "ok": False}
            t0 = time.perf_counter()
            try:
                detail = _check(name, root, workdir)
                row["ok"], row["detail"] = True, detail
            except Exception as exc:  # noqa: BLE001 - 冒烟逐形态明确失败
                row["detail"] = "%s: %s" % (type(exc).__name__, exc)
                failed = True
            row["s"] = round(time.perf_counter() - t0, 2)
            rows.append(row)
            mark = "PASS" if row["ok"] else "FAIL"
            print("[%s] %-16s %5.1fs  %s" % (mark, name, row["s"], row["detail"]))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    green = sum(1 for r in rows if r["ok"])
    summary = {"suite": "smoke_matrix", "criterion": "上限表㉕",
               "green": green, "total": len(rows), "ok": not failed,
               "rows": rows}
    print("── 全绿 %d/%d（%s）" % (green, len(rows),
          "上限表㉕" if not failed else "有红，不许出证"))
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
