#!/usr/bin/env python3
"""常驻检索 worker（2026-12-04 交互延迟收口）。

为什么：检索三 CLI（eco_note_query / eco_note_error_query / eco_search）每次冷 spawn
= 解释器 + lib 包导入 + FTS 打开，实测 140-230ms 地板——是观测舱「检索回车→结果」
唯一压不住 200ms 线的路径（热数据已 SWR 化后）。本 worker 把**进程只活一次**的
导入成本摊平：单次查询只剩 main() 本体（约 20-60ms）。

零语义复制：不调各脚本的函数面（返回 dict 形状与 CLI 文本输出是两套契约），
而是重建 sys.argv + 捕获 stdout 后调 main()——输出文本与冷 spawn 逐字节同源，
runner 的 _parse_* / 失败语义 / 25s 超时口径原样适用。

协议（stdin/stdout，行单位，UTF-8）：
  请求  {"kind": "note"|"error"|"eco", "q": "...", "top": 8}
  应答  {"ok": true, "out": "<CLI stdout（rc≠0 且有 stderr 时附 stderr，同 _run）>"}
异常（含 argparse SystemExit）也回一行（fail-open），绝不断流——断了 runner 会
杀掉重起/回退冷 spawn，两边都有兜底。
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import traceback
from pathlib import Path

try:  # 与三个 CLI 同款：管道下固定 UTF-8
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 脚本目录 = argv[1]（runner 传入，即 scripts_dir()）；lib.* 从这里导入
SD = Path(sys.argv[1])
sys.path.insert(0, str(SD))

_imports: dict[str, object] = {}


def main_once(script: str, argv: list[str]) -> tuple[int, str]:
    """跑一次 CLI main()：sys.argv 换装 + stdout/stderr 捕获。返回 (rc, 文本)。"""
    mod = _imports.get(script)
    if mod is None:
        mod = __import__(script)  # __main__ 守卫在：import 不执行 main
        _imports[script] = mod
    old_argv = sys.argv[:]
    buf, err = io.StringIO(), io.StringIO()
    sys.argv = [script, *argv]
    rc = 0
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            r = mod.main()
            rc = int(r or 0)
    except SystemExit as e:  # argparse 出错等：把 exit code 当 rc
        try:
            rc = int(e.code or 0)
        except (TypeError, ValueError):
            rc = 2
    except Exception:  # noqa: BLE001 - CLI 本体崩了：等价于子进程非零退出，traceback 当 stderr
        rc = 1
        err.write(traceback.format_exc())
    finally:
        sys.argv = old_argv
    out = buf.getvalue()
    if rc != 0 and err.getvalue():
        out += "\n" + err.getvalue()
    return rc, out


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            kind, q = req["kind"], req["q"]
            if kind == "note":
                script, argv = "eco_note_query", [q, "--top", str(req.get("top", 8))]
            elif kind == "error":
                script, argv = "eco_note_error_query", [q, "--format", "json"]
            elif kind == "eco":
                script, argv = "eco_search", [q]
            else:
                raise ValueError(f"未知检索类型 {kind}")
            rc, out = main_once(script, argv)
            print(json.dumps({"ok": True, "out": out}, ensure_ascii=False), flush=True)
        except Exception as e:  # noqa: BLE001 - 协议层异常也回一行，绝不断流
            print(json.dumps({"ok": False, "out": f"worker: {type(e).__name__}: {e}"}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
