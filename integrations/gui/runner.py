#!/usr/bin/env python3
"""检索 CLI 子进程包装（memory-ecology GUI · 观测舱）。

复用三个只读检索引擎（零逻辑复制）：eco_note_query / eco_note_error_query / eco_search。
fail-open（设计稿 §5）：任何失败返回 {'ok': False, 'error': ...}，绝不抛出阻塞页面。
超时 25s；cwd=scripts 目录（lib.config 派生依赖）。

v0.3（T1）：subprocess 注入 PYTHONUTF8/PYTHONIOENCODING——Windows 下 GUI 若从
旧版 cmd/资源管理器启动，环境无 UTF-8 声明，CLI stdout 走 GBK，GUI 按 UTF-8
解码 → 中文全坏。双保险：env 注入 + 三个 CLI 头部已加 stdout.reconfigure。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from collector import scripts_dir

_TIMEOUT = 25


def _utf8_env() -> dict:
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _run(args: list[str], timeout: int = _TIMEOUT) -> tuple[bool, str]:
    sd = scripts_dir()
    if not sd:
        return False, "未找到检索脚本目录（可设 --scripts-dir 或 ECO_SCRIPTS_DIR）"
    # pythonw（GUI 无 console）派生子进程必须禁新 console，否则每次检索弹黑窗抢焦点
    flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    try:
        r = subprocess.run([sys.executable, *args], cwd=str(sd), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=_utf8_env(), creationflags=flags)
        return True, (r.stdout or "") + (("\n" + r.stderr) if r.returncode != 0 and r.stderr else "")
    except subprocess.TimeoutExpired:
        return False, f"检索超时（>{timeout}s）"
    except OSError as e:
        return False, f"子进程启动失败：{e}"


def _parse_note(text: str) -> list[dict]:
    """eco_note_query 文本行 → 结构化：'  - id | type | status | trigger | 证:…'"""
    out = []
    for line in text.splitlines():
        m = re.match(r"\s*-\s*([\w-]+)\s*\|\s*(\w+)\s*\|\s*(\w+)\s*\|\s*(.*?)\s*(?:\|\s*证[:：](.*))?$",
                     line)
        if m:
            out.append({"id": m.group(1), "type": m.group(2), "status": m.group(3),
                        "trigger": m.group(4).strip(), "evidence": (m.group(5) or "").strip()})
    return out


def _parse_eco(text: str) -> list[dict]:
    """eco_search 文本 → 结构化：'  name ver [st/fa] 被引N desc' + '      ├ 章节: …'

    v0.3：版本列兼容"未声明"（原 '?'）与任意非 v 前缀写法，避免整行漏解析。
    """
    out: list[dict] = []
    cur = None
    for line in text.splitlines():
        m = re.match(r"\s{2}([\w.-]+)\s+(\S+)\s+\[(\w+)/(\w+)\]\s+被引(\d+)\s+(.*)$", line)
        if m:
            cur = {"name": m.group(1), "version": m.group(2), "status": m.group(3),
                   "fate": m.group(4), "indeg": int(m.group(5)), "desc": m.group(6).strip(),
                   "sections": ""}
            out.append(cur)
        elif cur is not None:
            cm = re.match(r"\s+[├└].*?章节[:：]\s*(.*)$", line)
            if cm:
                cur["sections"] += (("；" if cur["sections"] else "") + cm.group(1).strip())
    return out


def search(kind: str, q: str) -> dict:
    q = (q or "").strip()
    if not q:
        return {"ok": False, "error": "空查询"}
    # SWR 响应缓存（2026-12-04 交互延迟收口）：CLI 子进程一次 172-230ms（解释器+脚本
    # 导入的地板，进程内 import Hermes 脚本会耦合外部产品内部结构，不做）。缓存键
    # (kind, q)——前端 30s TTL + 投机预热的既有语义跨重载仍然成立：客户端重载后内存
    # 缓存清零，服务端缓存接住。只缓存 ok=True（失败下次重跑，对齐前端 cached() 的
    # 「j() 抛错不进缓存」）；过期回旧值+后台重算（collector._cached 同款口径）。
    return _search_cached(kind, q)


_SEARCH_TTL = 30.0
_search_cache: dict = {}
_search_refreshing: set = set()
_search_lock = threading.Lock()


def _search_cached(kind: str, q: str) -> dict:
    key = (kind, q)
    now = time.monotonic()
    with _search_lock:
        hit = _search_cache.get(key)
        if hit:
            age = now - hit[0]
            if age < _SEARCH_TTL:
                return hit[1]
            if age < 300.0 and key not in _search_refreshing:
                _search_refreshing.add(key)

                def _bg(k=key):
                    try:
                        data = _search_uncached(*k)
                        if data.get("ok"):
                            with _search_lock:
                                _search_cache[k] = (time.monotonic(), data)
                    except Exception:  # noqa: BLE001 - 后台重算失败：保留旧值
                        pass
                    finally:
                        with _search_lock:
                            _search_refreshing.discard(k)

                threading.Thread(target=_bg, daemon=True, name="eco-swr-search").start()
            return hit[1]
    data = _search_uncached(kind, q)
    if data.get("ok"):
        with _search_lock:
            _search_cache[key] = (now, data)
    return data


def _search_uncached(kind: str, q: str) -> dict:
    if kind == "note":
        ok, out = _cli_text("note", q, ["eco_note_query.py", q, "--top", "8"])
        hits = _parse_note(out)
        return {"ok": ok, "kind": kind, "hits": hits,
                "raw": out if not hits else None, "error": None if ok else out}
    if kind == "error":
        ok, out = _cli_text("error", q, ["eco_note_error_query.py", q, "--format", "json"])
        try:
            data = json.loads(out[out.index("{"):out.rindex("}") + 1])
            return {"ok": ok, "kind": kind, "exc": data.get("query_exc"),
                    "hits": data.get("hits", []), "error": None}
        except (ValueError, IndexError):
            ok2, out2 = _cli_text("error", q, ["eco_note_error_query.py", q])
            return {"ok": ok2, "kind": kind, "hits": [], "raw": out2, "error": None if ok2 else out2}
    if kind == "eco":
        ok, out = _cli_text("eco", q, ["eco_search.py", q])
        hits = _parse_eco(out)
        return {"ok": ok, "kind": kind, "hits": hits,
                "raw": out if not hits else None, "error": None if ok else out}
    return {"ok": False, "error": f"未知检索类型 {kind}"}


# ── 常驻检索 worker（2026-12-04 交互延迟收口）─────────────────────────────
# 冷 spawn 每查付解释器+lib 导入 140-230ms（判据 >200ms 线压不住）。worker 把导入
# 成本摊成一次：单查只剩 CLI main() 本体（实测 ~20-60ms）。输出文本与冷 spawn
# 同源（worker 重建 argv + 捕获 stdout，见 search_worker.py 头注），_parse_* 与
# 失败语义零改动。任何 worker 失败（起不来/失联/超时）→ 杀掉回退 _run 冷 spawn
#（fail-open，行为与引入前完全一致）；worker 由 eco_gui.py 启动时预热。

_worker_proc: subprocess.Popen | None = None
_worker_lock = threading.Lock()
_WORKER_TIMEOUT = 25.0


def warm_worker() -> None:
    """启动时预热：把 worker 进程和三个 CLI 的导入成本付在开机窗口（后台线程）。"""
    threading.Thread(target=lambda: _cli_text("note", "预热", ["eco_note_query.py", "预热", "--top", "1"]),
                     daemon=True, name="eco-worker-warm").start()


def _cli_text(kind: str, q: str, spawn_argv: list[str]) -> tuple[bool, str]:
    """检索文本获取：优先常驻 worker（毫秒级），任何失败回退冷 spawn（原 _run）。"""
    r = _worker_roundtrip(kind, q)
    if r is not None:
        return r
    return _run(spawn_argv)


def _worker_roundtrip(kind: str, q: str) -> tuple[bool, str] | None:
    """worker 问一次；起不来/写失败/超时/协议坏 → 杀 worker 回 None（调用方回退）。"""
    global _worker_proc
    sd = scripts_dir()
    if not sd:
        return None
    with _worker_lock:
        try:
            if _worker_proc is None or _worker_proc.poll() is not None:
                flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
                _worker_proc = subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve().parent / "search_worker.py"), str(sd)],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    text=True, encoding="utf-8", errors="replace", env=_utf8_env(), creationflags=flags)
            req = json.dumps({"kind": kind, "q": q}, ensure_ascii=False)
            _worker_proc.stdin.write(req + "\n")
            _worker_proc.stdin.flush()
        except (OSError, ValueError):
            _kill_worker()
            return None
        answer: dict = {}

        def _read():
            try:
                answer["line"] = _worker_proc.stdout.readline()
            except (OSError, ValueError):
                answer["line"] = ""

        t = threading.Thread(target=_read, daemon=True)
        t.start()
        t.join(timeout=_WORKER_TIMEOUT)
        if not answer or not answer.get("line"):
            _kill_worker()
            return None
        try:
            d = json.loads(answer["line"])
        except ValueError:
            _kill_worker()
            return None
        if not d.get("ok"):
            # worker 协议层异常（未知类型/内部错误）：不可信，回退冷 spawn
            _kill_worker()
            return None
        return True, str(d.get("out") or "")


def _kill_worker() -> None:
    global _worker_proc
    if _worker_proc is not None:
        try:
            _worker_proc.kill()
        except OSError:
            pass
        _worker_proc = None


def retrieval_report(days: int = 30) -> dict:
    """检索质量报告（S4 零结果率观测，v2.3.0）——CLI eco_retrieval_report.py --format json。

    数据源 memories/.memory_hits.jsonl（零结果也落行）；零结果率 = difflib→ngram→embedding
    默认化决策的在线证据链。fail-open：任何失败返回 {'ok': False, 'error': ...}。"""
    ok, out = _run(["eco_retrieval_report.py", "--days", str(int(days)), "--format", "json"])
    if not ok:
        return {"ok": False, "error": out}
    try:
        data = json.loads(out[out.index("{"):out.rindex("}") + 1])
        return {"ok": True, **data}
    except (ValueError, IndexError):
        return {"ok": False, "error": (out or "")[:300]}
