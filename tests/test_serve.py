#!/usr/bin/env python3
"""M1-G3-1 · `eco serve` 常驻进程（stdio/HTTP JSON-RPC 薄壳）的形态断言。

验收口径（M1-G3-1，上一轮反馈钉定的四条）：
  1. **常驻单查询附加开销 <1ms**：协议壳自身（json 解析/方法分派/参数装配/
     序列化）的单请求成本 <1ms——用 ping（零领域逻辑）量壳份额，这是上限表
     ㉒ 延迟轴里"eco serve 摊平 spawn"的壳侧判据；领域查询本身的耗时是
     bench ㉒ 的账，不在这里混算；
  2. **协议 e2e**：真子进程 stdio 会话（ping/检索/通知/解析错误/未知方法/
     EOF 退出码 0）+ HTTP 全链路（进程内 POST→200 result + 真子进程起服务：
     stderr 就绪通知拿实绑端口→POST 检索→200 result）；
  3. **仅绑 127.0.0.1**：实绑地址断言 + 模块不提供 --bind 选项（白名单
     不含写面命令同款：不是做不到，是不给做错的机会）；
  4. **Host 精确校验**：`127.0.0.1:<port>` / `localhost:<port>` 整串匹配，
     其余（evil.com / 带端口不匹配 / 无端口 / 无 Host）一律 403。

运行：python tests/test_serve.py
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import cli, config, paths, root as rootmod, serve, store  # noqa: E402


def _write_item(root, ident: str, body: str, scope: str = "global") -> None:
    """直接落一条 detail（过门①的形态太重，这里只要检索看得见的事实源）。"""
    fm = {"id": ident, "type": "semantic", "scope": scope, "status": "active"}
    p = root.detail / (ident + ".md")
    p.write_text(store.dump_frontmatter(fm, body), encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-serve-"))
        self.root = rootmod.init_root(self.tmp / "root")
        _write_item(self.root, "mem-001", "记忆海与知识网：eco serve 常驻进程摊平 spawn")
        _write_item(self.root, "mem-002", "alpha beta memory 常驻检索薄壳", scope="work")
        self.registry = serve.build_registry()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _call(self, method: str, params: dict | None = None) -> dict:
        """走完整壳路径（handle_line 含 json.loads）的单请求。"""
        req = {"jsonrpc": "2.0", "id": 1, "method": method}
        if params is not None:
            req["params"] = params
        return serve.handle_line(self.root, self.registry, json.dumps(req))


# ── 验收 1：壳开销 <1ms ────────────────────────────────────────────────

class TestShellOverhead(Base):
    def test_ping_shell_overhead_under_1ms(self):
        """单查询附加开销 <1ms：完整壳路径（loads→分派→dumps）的耗时分布。

        ping 是唯一零领域逻辑的方法，它的时间就是"壳附加在每次查询上的
        开销"本身；跑 400 次取 mean/p50/p95，双断言防尾部装睡。
        """
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"})
        times = []
        for _ in range(400):
            t0 = time.perf_counter_ns()
            resp = serve.handle_line(self.root, self.registry, line)
            json.dumps(resp, ensure_ascii=False, separators=(",", ":"))
            times.append((time.perf_counter_ns() - t0) / 1000.0)   # µs
        times.sort()
        mean = sum(times) / len(times)
        p50 = times[len(times) // 2]
        p95 = times[int(len(times) * 0.95)]
        # 输出实测值——不进断言的数也要可见，将来改壳时有对照
        print("\n[serve 壳开销 µs] mean=%.1f p50=%.1f p95=%.1f max=%.1f"
              % (mean, p50, p95, times[-1]))
        self.assertLess(p50, 1000.0, "壳 p50 ≥1ms：摊平 41.6ms spawn 的壳份额超标")
        self.assertLess(mean, 1000.0, "壳 mean ≥1ms：摊平 41.6ms spawn 的壳份额超标")


# ── 验收 2：协议 e2e ──────────────────────────────────────────────────

class TestProtocol(Base):
    """JSON-RPC 2.0 语义：result/error 分层、通知、错误码。"""

    def test_ping_and_result_shape(self):
        resp = self._call("ping")
        self.assertEqual(resp["jsonrpc"], "2.0")
        self.assertEqual(resp["result"]["pong"], True)
        self.assertEqual(resp["id"], 1)

    def test_search_rides_in_result(self):
        """业务失败（CLI 口径 ok:false）放 result 里透传——与 CLI stdout
        同形可逐键 diff，薄壳不发明第二套失败形状。"""
        resp = self._call("load", {"id": "no-such-id"})
        self.assertNotIn("error", resp)
        self.assertEqual(resp["result"]["ok"], False)
        self.assertEqual(resp["result"]["error"], "not-found")

    def test_unknown_method(self):
        resp = self._call("no-such-method")
        self.assertEqual(resp["error"]["code"], -32601)

    def test_parse_error(self):
        resp = serve.handle_line(self.root, self.registry, "{oops")
        self.assertEqual(resp["error"]["code"], -32700)
        self.assertIsNone(resp["id"])

    def test_batch_array_rejected(self):
        resp = serve.handle_line(self.root, self.registry, "[1,2]")
        self.assertEqual(resp["error"]["code"], -32600)

    def test_notification_silent(self):
        resp = serve.handle_line(self.root, self.registry,
                                 json.dumps({"jsonrpc": "2.0", "method": "ping"}))
        self.assertIsNone(resp)

    def test_unknown_params_rejected(self):
        # "limt" 静默落默认值是最坑的调用方 bug——壳必须报 -32602
        resp = self._call("search", {"query": "记忆", "limt": 3})
        self.assertEqual(resp["error"]["code"], -32602)
        self.assertEqual(resp["error"]["data"], ["limt"])

    def test_null_param_falls_back_to_default(self):
        """显式 null 视同未提供：回落 CLI 默认值——{"limit": null} 曾盖掉
        默认值把 cmd_search 的 max(1, args.limit, 32) 炸成 TypeError（500
        形状的 internal），而 CLI 同语义调用本走默认值。"""
        resp = self._call("search", {"query": "记忆", "limit": None})
        self.assertNotIn("error", resp)
        self.assertEqual(resp["result"]["ok"], True)
        # required 参数给 null 照旧按缺失报 -32602（null ≠ 提供了）
        resp = self._call("search", {"query": None})
        self.assertEqual(resp["error"]["code"], -32602)
        self.assertEqual(resp["error"]["data"], ["query"])

    def test_missing_required_params_rejected(self):
        resp = self._call("search", {})
        self.assertEqual(resp["error"]["code"], -32602)

    def test_handler_exception_maps_to_cli_shape(self):
        """异常映射与 cli.main 同口径（internal + trace），不裸抛出协议层。"""
        handler, required, defaults = self.registry["load"]
        self.registry["load"] = (
            mock.MagicMock(side_effect=RuntimeError("boom")), required, defaults)
        try:
            resp = self._call("load", {"id": "x"})
        finally:
            self.registry["load"] = (handler, required, defaults)
        self.assertEqual(resp["result"]["ok"], False)
        self.assertEqual(resp["result"]["error"], "internal")
        self.assertIn("RuntimeError", resp["result"]["detail"])

    def test_path_traversal_id_gets_not_found(self):
        """load 的 id 安全校验（root.item）在壳路径上原样生效。"""
        resp = self._call("load", {"id": "../../etc/passwd"})
        self.assertEqual(resp["result"]["error"], "not-found")


class TestStdioE2E(Base):
    """真子进程 stdio 会话：一进程多请求 + EOF 退出码 0（验收 2 的进程面）。"""

    def _spawn(self):
        env = os.environ.copy()
        env.pop("MEMORY_ECOLOGY_ROOT", None)
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(SRC)
        err = tempfile.TemporaryFile()
        return subprocess.Popen(
            [sys.executable, "-m", "memory_ecology.serve", "--stdio",
             "--root", str(self.tmp / "root")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
            text=True, encoding="utf-8", env=env), err

    def test_stdio_session_e2e(self):
        proc, err = self._spawn()
        try:
            def rpc(obj):
                proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
                proc.stdin.flush()
                return json.loads(proc.stdout.readline())

            pong = rpc({"jsonrpc": "2.0", "id": 1, "method": "ping"})
            self.assertEqual(pong["result"]["pong"], True)
            # 真检索：常驻进程内命中事实源
            got = rpc({"jsonrpc": "2.0", "id": 2, "method": "search",
                       "params": {"query": "常驻"}})
            self.assertEqual(got["result"]["ok"], True)
            ids = [h["id"] for h in got["result"]["items"]]
            self.assertIn("mem-001", ids)
            self.assertIn("mem-002", ids)
            # 解析错误 / 未知方法
            proc.stdin.write("{oops\n")
            proc.stdin.flush()
            self.assertEqual(json.loads(proc.stdout.readline())["error"]["code"], -32700)
            self.assertEqual(rpc({"jsonrpc": "2.0", "id": 3, "method": "x"})["error"]["code"],
                             -32601)
            # 会话继续：同进程多请求不重置
            self.assertEqual(rpc({"jsonrpc": "2.0", "id": 4, "method": "ping"})["id"], 4)
            # 通知（无 id）不回响应的语义在 TestProtocol 里进程内钉住——
            # 本沙盒的管道代理对「读而不写」的半双工会断（连纯 stdlib 最小
            # 复现都复现），真管道语义的验证不在这里硬凑。
            # EOF → 退出码 0
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=15), 0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for closer in (proc.stdin, proc.stdout):
                try:
                    closer.close()
                except (OSError, ValueError):
                    pass
            err.seek(0)
            err.read()
            err.close()


class TestHttpSubprocessE2E(Base):
    """真子进程 HTTP 会话（验收 2 的进程面，与 TestStdioE2E 对称）：serve.main
    的 --http 面（argparse→绑定→就绪通知→serve_forever）此前只有 argparse
    拒绝路径被进程面测过（test_no_bind_option），全链路只停在进程内——本测试
    补齐「模块进程起真服务→stderr 就绪通知拿实绑端口→POST 检索」一整条。
    _ready_note 把实绑端口写进 stderr 就绪通知（--port 0 随机端口时宿主
    同样靠它拿端口），本测试就是这个宿主。"""

    def test_http_session_e2e(self):
        env = os.environ.copy()
        env.pop("MEMORY_ECOLOGY_ROOT", None)
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(SRC)
        proc = subprocess.Popen(
            [sys.executable, "-m", "memory_ecology.serve", "--http", "--port", "0",
             "--root", str(self.tmp / "root")],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env)
        conn = None
        try:
            # 就绪通知是 stderr 首行；若有环境噪音（告警等）行则跳过再等，
            # EOF（启动即崩）按失败处理
            note = None
            for _ in range(10):
                raw = proc.stderr.readline()
                if not raw:
                    break
                try:
                    cand = json.loads(raw)
                except ValueError:
                    continue
                if cand.get("ready"):
                    note = cand
                    break
            self.assertIsNotNone(note, "HTTP 就绪通知未到达（stderr 无 ready JSON 行）")
            self.assertEqual(note["transport"], "http")
            port = note["port"]
            # 通知在 build_http_server（构造即绑定+监听）之后、serve_forever
            # 之前发出——收到通知即可连接，accept 由内核 backlog 兜住，无竞态
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/", body=json.dumps(
                {"jsonrpc": "2.0", "id": 1, "method": "search",
                 "params": {"query": "常驻"}}).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Host": "127.0.0.1:%d" % port})
            resp = conn.getresponse()
            payload = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(resp.status, 200)
            self.assertEqual(payload["id"], 1)
            self.assertEqual(payload["result"]["ok"], True)
            self.assertIn("mem-001", [h["id"] for h in payload["result"]["items"]])
        finally:
            if conn is not None:
                conn.close()
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=15)
            for closer in (proc.stdout, proc.stderr):
                try:
                    closer.close()
                except (OSError, ValueError):
                    pass


# ── 验收 3+4：仅绑 127.0.0.1 / Host 精确校验 ──────────────────────────

class TestHttpE2E(Base):
    def setUp(self):
        super().setUp()
        self.httpd = serve.build_http_server(self.root, 0)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        super().tearDown()

    def _post(self, body: bytes, host: str | None = "auto",
              method: str = "POST", ctype: str = "application/json"):
        headers = {"Content-Type": ctype}
        if host is not None:
            headers["Host"] = host if host != "auto" else "127.0.0.1:%d" % self.port
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, "/", body=body, headers=headers)
            resp = conn.getresponse()
            return resp.status, json.loads(resp.read().decode("utf-8"))
        finally:
            conn.close()

    def test_binds_loopback_only(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")

    def test_no_bind_option(self):
        """--bind 不存在（模块 docstring：不给做错的机会）→ 用法错误退出码 2。"""
        env = os.environ.copy()
        env.pop("MEMORY_ECOLOGY_ROOT", None)
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(SRC)
        r = subprocess.run(
            [sys.executable, "-m", "memory_ecology.serve", "--stdio",
             "--bind", "0.0.0.0", "--root", str(self.tmp / "root")],
            capture_output=True, text=True, encoding="utf-8", env=env, timeout=30)
        self.assertEqual(r.returncode, 2)

    def test_host_exact_match_allowed(self):
        for host in ("127.0.0.1:%d" % self.port, "localhost:%d" % self.port):
            status, payload = self._post(
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode(),
                host=host)
            self.assertEqual(status, 200)
            self.assertEqual(payload["result"]["pong"], True)

    def test_host_mismatches_forbidden(self):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode()
        for host in ("evil.com", "127.0.0.1:%d" % (self.port + 1),
                     "127.0.0.1", "localhost", "127.0.0.1:%d." % self.port):
            status, payload = self._post(body, host=host)
            self.assertEqual(status, 403, "Host=%r 未被拒" % host)
            self.assertEqual(payload["error"]["code"], -32600)

    def test_missing_host_forbidden(self):
        """HTTP/1.0 裸请求（无 Host 头）→ 403：http.client 会自动补 Host，
        这里用原始 socket 才能造出真正缺 Host 的请求。"""
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}).encode()
        import socket as _socket
        with _socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
            s.sendall(b"POST / HTTP/1.0\r\nContent-Type: application/json\r\n"
                      + b"Content-Length: %d\r\n\r\n" % len(body) + body)
            raw = s.recv(65536)
        self.assertTrue(raw.startswith(b"HTTP/1.0 403") or
                        raw.startswith(b"HTTP/1.1 403"), raw[:80])

    def test_search_roundtrip(self):
        status, payload = self._post(json.dumps(
            {"jsonrpc": "2.0", "id": 7, "method": "search",
             "params": {"query": "常驻", "limit": 5}}).encode())
        self.assertEqual(status, 200)
        self.assertEqual(payload["id"], 7)
        self.assertEqual(payload["result"]["ok"], True)
        self.assertIn("mem-001", [h["id"] for h in payload["result"]["items"]])

    def test_get_method_not_allowed(self):
        status, payload = self._post(None, method="GET")
        self.assertEqual(status, 405)
        self.assertEqual(payload["error"]["code"], -32600)

    def test_wrong_content_type(self):
        status, _ = self._post(b"jsonrpc", ctype="text/plain")
        self.assertEqual(status, 415)

    def test_oversized_body(self):
        status, _ = self._post(b"x" * (serve._MAX_BODY + 1))
        self.assertEqual(status, 413)


# ── 薄壳纪律：单源反射 + 写面不在白名单 ──────────────────────────────

class TestRegistry(Base):
    def test_defaults_reflect_cli_parser(self):
        """serve 的默认值 = cli 子 parser 的默认值（反射单源，不是第二张表）。"""
        parser = cli.build_parser()
        sub = next(a for a in parser._actions
                   if isinstance(a, argparse._SubParsersAction))
        for name, (_handler, required, defaults) in self.registry.items():
            sp = sub.choices[name]
            self.assertEqual(defaults,
                             {a.dest: a.default for a in sp._actions
                              if a.dest != "help"
                              and a.default is not argparse.SUPPRESS},
                             "方法 %s 的默认值表漂出 cli parser" % name)
        self.assertEqual(self.registry["search"][2]["limit"], config.SEARCH_LIMIT)

    def test_acl_line_face_enforced(self):
        """per-root ACL 线面强制（2026-11-21 四轮评审必改①）：serve 直调
        dispatch handler 曾绕开 cli.main 的 ACL 阀（金丝雀实证：CLI 匿名
        exit 5 acl-denied 而 serve 同查询 ok=True 命中正文）——handle_request
        现经 _acl_denial 同表评估，subject 走 params.subject、缺席=匿名
        （显式模式默认拒绝）；拒收回执 CLI 同形走 result 透传；根自证阀
        （readonly）优先——拒启根上不做 ACL 判定。ACL 缺席 = 全放行（存量
        根零变化）。"""
        rootmod.write_acl(self.root.path, [
            {"subject": "r-a", "actions": ["read"], "effect": "allow"}])
        # 匿名（无 subject）→ 显式模式默认拒绝（CLI 同语义同形状）
        resp = self._call("search", {"query": "常驻检索薄壳"})
        self.assertEqual(resp["result"]["error"], "acl-denied",
                         resp["result"])
        self.assertEqual(resp["result"]["action"], "read")
        self.assertIsNone(resp["result"]["subject"])
        self.assertEqual(resp["result"]["exit"], 5, resp["result"])
        # params.subject 具名放行（同一查询命中正文=功能面没被阀误伤）
        resp = self._call("search", {"query": "常驻检索薄壳",
                                     "subject": "r-a"})
        self.assertNotIn("error", resp, resp)
        self.assertTrue(resp["result"]["ok"], resp["result"])
        self.assertTrue(any("常驻检索薄壳" in (h.get("line") or "")
                            for h in resp["result"].get("items", [])),
                        "放行主体应命中正文（阀只管授权不管内容；cmd_search "
                        "命中键 = items）")
        # 显式 null 的 subject 同缺席口径（= 匿名 → 拒）
        resp = self._call("search", {"query": "x", "subject": None})
        self.assertEqual(resp["result"]["error"], "acl-denied")
        # ping 不在 _ACL_FACES：静态探活不受 ACL 管
        resp = self._call("ping")
        self.assertTrue(resp["result"]["pong"])

    def test_write_face_commands_not_exposed(self):
        """门/迁移/写面命令不进网络面：spawn 税与它们无关，攻击面不白送。"""
        for banned in ("init", "deposit", "reconcile", "gate", "migrate-ledger",
                       "circles-write", "pack", "prune", "bring-back",
                       "circle-attach", "circle-detach", "materialize"):
            self.assertNotIn(banned, serve._METHOD_WHITELIST)

    def test_inject_channel_wired(self):
        """注入通道进常驻面（M1-G3『serve 摊平 spawn + 注入通道』）：inject
        在白名单，组装走壳路径真出载荷（与 `eco inject` 同一 cmd_inject）。"""
        self.assertIn("inject", serve._METHOD_WHITELIST)
        self.assertIn("inject", self.registry)
        resp = self._call("inject", {})
        self.assertNotIn("error", resp)
        result = resp["result"]
        self.assertEqual(result["ok"], True)
        for key in ("prefix", "tail", "tiers", "accounting"):
            self.assertIn(key, result)
        # 默认值反射单源：budget_tokens 缺省 = CLI 的 None（→ inject 默认预算）
        self.assertIsNone(self.registry["inject"][2]["budget_tokens"])

    def test_inject_prefix_manifest_roundtrip(self):
        """seal→prefix_manifest 回路 serve 可达（评审 R2）：封存账经 params
        原生回传，前缀封存核对在壳路径可用。"""
        r1 = self._call("inject", {"no_log": True})["result"]
        manifest = {s["key"]: s["hash"] for s in r1["prefix"]["segments"]}
        self.assertTrue(manifest, "封存账为空，构造失效")
        r2 = self._call("inject", {"no_log": True,
                                   "prefix_manifest": manifest})["result"]
        self.assertEqual(r2["prefix"]["hash"], r1["prefix"]["hash"])
        self.assertEqual(r2["prefix"]["unstable"], [])

    def test_inject_manifest_bad_type_maps_invalid(self):
        """params 的 prefix_manifest 传合法 JSON 非对象（数组）→ 与 CLI 同归
        invalid（cmd_inject 统一校验两通道；此前漏进 assemble 炸
        AttributeError → internal+trace，错型分层不一致）。"""
        resp = self._call("inject", {"no_log": True, "prefix_manifest": [1, 2]})
        self.assertNotIn("error", resp)          # 业务失败在 result 里透传
        self.assertEqual(resp["result"]["error"], "invalid")

    def test_http_socket_timeout_pinned(self):
        """读超时在位（slowloris 防线，评审 R2 两视角点名）：声明大
        Content-Length 后停滞的客户端不能把常驻线程永久钉死。"""
        self.assertEqual(serve._Handler.timeout, 30)


if __name__ == "__main__":
    unittest.main(verbosity=1)
