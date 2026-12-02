#!/usr/bin/env python3
"""Prometheus 端点契约测试（M8-G3-3，蓝图 ㉖）。

验收口径（上一轮反馈原文：「/metrics 格式校验+指标契约测试——挂上限表 ㉖
可选端点」；蓝图㉖证明口径：「指标契约测试；…端点格式校验」，机制行「指标
全部出自账本既有表（C2）」）。

钉面：
  T-Format    端点格式校验：自写 exposition v0.0.4 语法校验器（family 的
              HELP/TYPE 先于样本、指标名/标签名/取值合法、无重复时间序列、
              转义三字符 `\\ " \n` 的往返）——渲染输出必须逐行过闸。
  T-Contract  指标契约（C2）：样本值与账表 SQL 直接聚合对表（账实同向）；
              collect 前后 sqlite_master 不变（不建新账不写库）；SOURCES
              清单 ⊆ 库内实存表；fail-open——缺表家族缺席、无库与损坏账本
              （文件在场非 SQLite 库）都只剩 eco_ledger_up=0（必红通道，
              不冒充正常抓取）。
  T-Endpoint  挂载 e2e（进程内 HTTP）：/metrics 200+Content-Type+格式过闸；
              故障注入必红 e2e（损坏账本：抓取仍 200+up=0，门红位族缺席
              不假告警）；契约外 bug 500 固定文案不回显异常原文；Host 阀对
              GET 同样生效（evil host 403）；其它路径 405；默认不挂
              （--metrics 才有，观测数据面不白送）；真子进程
              `--http --metrics` 全链路。

运行：python tests/test_metrics.py
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import ledger, metrics, paths, routes, serve  # noqa: E402
from memory_ecology import root as rootmod                        # noqa: E402


# ── exposition v0.0.4 语法校验器（测试自带裁判，不引用渲染器的解析逻辑）──

_METRIC_NAME = re.compile(r"[a-zA-Z_:][a-zA-Z0-9_:]*")
_LABEL_NAME = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*")
_TYPES = ("counter", "gauge", "histogram", "summary")


def _parse_labels(blob: str) -> dict:
    """引号感知的标签串解析：k="v" 序列，v 内只认 \\ \\\" \\n 三种转义。"""
    out, i = {}, 0
    while i < len(blob):
        m = _LABEL_NAME.match(blob, i)
        if not m:
            raise AssertionError("标签名非法：%r" % blob[i:i + 20])
        i = m.end()
        if blob[i] != "=" or blob[i + 1] != '"':
            raise AssertionError("标签缺 =\" ：%r" % blob[i:i + 20])
        i += 2
        buf = []
        while blob[i] != '"':
            if blob[i] == "\\":
                nxt = blob[i + 1]
                if nxt not in ('\\', '"', "n"):
                    raise AssertionError("非法转义 \\%s" % nxt)
                buf.append({"n": "\n"}.get(nxt, nxt))
                i += 2
            else:
                buf.append(blob[i])
                i += 1
        i += 1
        out[m.group(0)] = "".join(buf)
        if i < len(blob):
            if blob[i] != ",":
                raise AssertionError("标签间缺逗号：%r" % blob[i:i + 20])
            i += 1
    return out


def validate_exposition(text: str) -> dict:
    """逐行过闸 Prometheus 文本格式；返回 {(family, 标签串): 值}（重复序列
    同键相撞由调用方断言）。语法/结构违规直接 AssertionError。"""
    assert text.endswith("\n"), "exposition 必须以换行收尾"
    help_seen, type_seen, series = {}, {}, {}
    for raw in text.split("\n")[:-1]:
        if raw.startswith("# "):
            body = raw[2:]
            kind, _, rest = body.partition(" ")
            name, _, doc = rest.partition(" ")
            assert kind in ("HELP", "TYPE"), "注释行只能是 HELP/TYPE：%r" % raw
            assert _METRIC_NAME.match(name), "family 名非法：%r" % name
            assert name not in (help_seen if kind == "HELP" else type_seen), \
                "%s 重复：%s" % (kind, name)
            (help_seen if kind == "HELP" else type_seen)[name] = \
                doc if kind == "HELP" else None
            if kind == "TYPE":
                assert doc in _TYPES, "TYPE 非法：%r" % doc
            continue
        m = re.match(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{(.*)\})? ([^ ]+)$", raw)
        assert m, "样本行不合语法：%r" % raw
        name, labels = m.group(1), _parse_labels(m.group(3) or "")
        assert _METRIC_NAME.match(name), "指标名非法：%r" % name
        assert name in help_seen and name in type_seen, \
            "样本先于 HELP/TYPE 或家族缺席：%s" % name
        v = m.group(4)
        if v not in ("NaN", "+Inf", "-Inf"):
            float(v)      # 不可解析即 ValueError → 测试红
        key = (name, tuple(sorted(_parse_labels(m.group(3) or "").items())))
        assert key not in series, "重复时间序列：%r" % (key,)
        series[key] = v
    assert set(help_seen) == set(type_seen), "HELP/TYPE 家族集不对称"
    return series


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-metrics-"))
        self.root = rootmod.init_root(self.tmp / "root")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ro(self):
        return self.root.connect_ro()

    def exposition(self) -> str:
        conn = self.ro()
        try:
            return metrics.render(metrics.collect(conn))
        finally:
            conn.close()

    def seed(self, conn) -> None:
        """账本种子：统一账三类门 + 注入账 + 命中账 + 跨圈账（追加型事件）。"""
        ledger.gate_log(conn, "ADD", "t-1", "seed")
        ledger.gate_log(conn, "UPDATE", "t-2", "seed")
        ledger.quota_log(conn, "promote", "t-1", "preview…")
        ledger.event(conn, "init", "x", "seed")
        for src, n in (("cli", 2), ("mcp", 1)):
            for _ in range(n):
                ledger.log(conn, "inject_event", {
                    "ts": paths.now(), "session": "s1", "source": src,
                    "form": "block", "items": 3, "chars": 120, "ids": "t-1,t-2",
                    "tokens": 45})
        ledger.log(conn, "hit", {"ts": paths.now(), "id": "t-1",
                                 "kind": "search", "query": "q"})
        ledger.log(conn, "hit", {"ts": paths.now(), "id": "t-2",
                                 "kind": "load", "query": ""})
        ledger.circle_hit_log(conn, "main", "aux", ["t-2"], "search")
        conn.commit()


# ── 验收：端点格式校验 ────────────────────────────────────────────────

class TestFormat(Base):
    def test_seeded_exposition_passes_grammar(self):
        conn = self.root.connect()
        try:
            self.seed(conn)
        finally:
            conn.close()
        text = self.exposition()
        series = validate_exposition(text)
        self.assertEqual(series[("eco_ledger_up", ())], "1")
        self.assertIn("eco_ledger_events_total", text)

    def test_render_deterministic(self):
        conn = self.root.connect()
        try:
            self.seed(conn)
        finally:
            conn.close()
        self.assertEqual(self.exposition(), self.exposition())

    def test_escape_roundtrip(self):
        """标签值三转义字符（\\ " \n）在输出中转义、由校验器原样读回。"""
        conn = self.root.connect()
        try:
            routes._ensure_table(conn)
            ledger.log(conn, routes.COST_TABLE, {
                "ts": paths.now(), "task": 'a"b\\c\nd', "state": "rules",
                "chain": "rules", "budget": 0, "tokens": 1, "chars": 2,
                "note": ""})
            conn.commit()
        finally:
            conn.close()
        text = self.exposition()
        series = validate_exposition(text)
        self.assertEqual(series[("eco_route_tokens_total",
                                 (("task", 'a"b\\c\nd'),))], "1")
        self.assertIn('task="a\\"b\\\\c\\nd"', text)

    def test_help_escape(self):
        """HELP 文本的反斜杠/换行转义（渲染器契约，合成 family 钉住）。"""
        out = metrics.render([{"name": "eco_test_total", "type": "counter",
                               "help": "a\\b\nc",
                               "samples": [{"labels": {}, "value": 1}]}])
        validate_exposition(out)
        self.assertIn("# HELP eco_test_total a\\\\b\\nc", out)

    def test_carriage_return_stripped_not_escaped(self):
        """\\r 不在 exposition v0.0.4 转义面（\\r 序列非法，Go expfmt 同拒）
        ——渲染前剥掉：输出不含裸 CR（按 CRLF 分行的解析器不拆行）、
        validator 仍过闸（M8-G3 第3轮评审必改，_esc_label/_esc_help 同口径）。"""
        out = metrics.render([{"name": "eco_test_total", "type": "counter",
                               "help": "a\rb",
                               "samples": [{"labels": {"task": "x\r\ny"},
                                            "value": 1}]}])
        self.assertNotIn("\r", out)
        validate_exposition(out)
        self.assertIn('task="x\\ny"', out)


# ── 验收：指标契约（C2——出自既有账表，账实对表，不建新账）─────────────

class TestContract(Base):
    def test_ledger_up_and_no_db_degradation(self):
        conn = self.ro()                 # collect 只读：用完即收（Windows 上
        try:                             # 悬挂连接会以 ResourceWarning 形式
            self.assertEqual(            # 在 GC 时冒出来，2026-11-27 实测）
                metrics.collect(conn)[0]["samples"][0]["value"], 1)
        finally:
            conn.close()
        only = metrics.collect(None)
        self.assertEqual([f["name"] for f in only], ["eco_ledger_up"])
        self.assertEqual(only[0]["samples"][0]["value"], 0)

    def test_corrupt_ledger_reads_up_zero_only(self):
        """损坏账本（文件在场、内容非 SQLite 库）：sqlite3.connect 惰性——
        connect 本身成功、首次 execute 才抛，connect_ro 交回「活」连接；不
        探活则 up 谎报 1 且 gate_status 吞错默认四门全 dead=1（2026-12-02
        实测的假告警形态）——探活归一成不可读，只回 up=0（必红通道不谎报）。"""
        self.root.db.write_bytes(b"not a sqlite database" * 40)
        conn = self.root.connect_ro()
        self.assertIsNotNone(conn)      # 惰性：损坏库 connect 本身成功
        try:
            fams = metrics.collect(conn)
        finally:
            conn.close()
        self.assertEqual([f["name"] for f in fams], ["eco_ledger_up"])
        self.assertEqual(fams[0]["samples"][0]["value"], 0)

    def test_values_match_sql_aggregates(self):
        """账实对表：exposition 值 = 同一库上直接 SQL 聚合（单源：账本）。"""
        conn = self.root.connect()
        try:
            self.seed(conn)
            routes.run({"routes": {"distill": {"chain": ("rules",),
                                               "budget": 0}}},
                       "distill", "p", rules=lambda *a, **k: {"text": "ok",
                                                              "tokens": 7},
                       conn=conn)
            routes.run({"routes": {"distill": {"chain": ("rules",),
                                               "budget": 0}}},
                       "distill", "p", rules=lambda *a, **k: {"text": ""},
                       conn=conn)
            conn.commit()
        finally:
            conn.close()
        ro = self.ro()
        try:
            series = validate_exposition(metrics.render(metrics.collect(ro)))
            # 统一账：逐 (gate,action) 与 SQL 对表（series 键 = 标签按名排序）
            for g, a, n in ro.execute("SELECT gate, action, count(*) "
                                      "FROM ledger_events GROUP BY gate, action"):
                self.assertEqual(int(series[("eco_ledger_events_total",
                                             tuple(sorted((("gate", g),
                                                           ("action", a)))))]), n)
            # 注入账：cli 2 次 × 45 token = 90
            self.assertEqual(int(series[("eco_inject_tokens_total",
                                         (("source", "cli"),))]), 90)
            self.assertEqual(int(series[("eco_inject_events_total",
                                         (("source", "mcp"),))]), 1)
            self.assertEqual(int(series[("eco_inject_chars_total",
                                         (("source", "cli"),))]), 240)
            # 命中/跨圈
            self.assertEqual(int(series[("eco_hit_total", ())]), 2)
            self.assertEqual(int(series[("eco_circle_hits_total", ())]), 1)
            # 路由账：同 task 两 state → runs 两行、token/chars 聚合单行
            self.assertEqual(int(series[("eco_route_runs_total",
                                         tuple(sorted((("task", "distill"),
                                                       ("state", "rules")))))]), 1)
            self.assertEqual(int(series[("eco_route_runs_total",
                                         tuple(sorted((("task", "distill"),
                                                       ("state", "rejected")))))]), 1)
            self.assertEqual(int(series[("eco_route_tokens_total",
                                         (("task", "distill"),))]), 7)
            self.assertEqual(int(series[("eco_route_chars_total",
                                         (("task", "distill"),))]), 2)
            # 门红位：gate1/gate2 有真实动作 → 活；gate3/gate4 零动作 → dead
            self.assertEqual(int(series[("eco_gate_dead", (("gate", "gate2"),))]), 0)
            self.assertEqual(int(series[("eco_gate_dead", (("gate", "gate4"),))]), 1)
        finally:
            ro.close()

    def test_collect_creates_no_tables(self):
        """C2「不建新账」：collect 前后 sqlite_master 逐字节不变（只读契约）。"""
        conn = self.root.connect()
        try:
            self.seed(conn)
            conn.commit()
        finally:
            conn.close()
        ro = self.ro()
        try:
            before = ro.execute("SELECT type, name FROM sqlite_master "
                                "ORDER BY type, name").fetchall()
            metrics.collect(ro)
            after = ro.execute("SELECT type, name FROM sqlite_master "
                               "ORDER BY type, name").fetchall()
        finally:
            ro.close()
        self.assertEqual([tuple(r) for r in before], [tuple(r) for r in after])

    def test_sources_subset_of_live_schema(self):
        conn = self.root.connect()
        try:
            self.seed(conn)
            routes.run(None, "t", "p", rules=lambda *a, **k: {"text": "x"},
                       conn=conn)
            conn.commit()
        finally:
            conn.close()
        ro = self.ro()
        try:
            have = {r[0] for r in ro.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        finally:
            ro.close()
        self.assertLessEqual(set(metrics.SOURCES), have)

    def test_missing_table_family_absent(self):
        """route_cost 随写路径惰性补建：表不在场 → 家族缺席（不冒充 0）；
        统一账家族照常在场。"""
        series = validate_exposition(self.exposition())
        self.assertNotIn("eco_route_runs_total", dict(
            (k[0], v) for k, v in series.items()))
        self.assertIn(("eco_ledger_events_total",
                       tuple(sorted((("gate", "sys"), ("action", "init"))))),
                      series)


# ── 验收：端点 e2e（挂 serve，可选开关）───────────────────────────────

class TestEndpointE2E(Base):
    def setUp(self):
        super().setUp()
        self.httpd = serve.build_http_server(self.root, 0, metrics_enabled=True)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
        super().tearDown()

    def _get(self, path: str, host: str | None = "auto") -> tuple[int, str, dict]:
        headers = {}
        if host is not None:
            headers["Host"] = (host if host != "auto"
                               else "127.0.0.1:%d" % self.port)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request("GET", path, headers=headers)
            resp = conn.getresponse()
            body = resp.read().decode("utf-8")
            return resp.status, body, dict(resp.getheaders())
        finally:
            conn.close()

    def test_metrics_endpoint_format_validated(self):
        status, body, headers = self._get("/metrics")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), metrics.CONTENT_TYPE)
        validate_exposition(body)
        self.assertIn("eco_ledger_up 1", body)

    def test_metrics_unreadable_ledger_up_zero_e2e(self):
        """故障注入必红 e2e（蓝图㉖证明口径的端点半边）：损坏账本 → 抓取仍
        200、eco_ledger_up 0（告警规则对 up=0 自己翻红）、门红位族缺席——
        不谎报可读，也不假告警「四门全死」（test_corrupt_ledger_reads_up_zero_
        only 的 HTTP 层同钉，无钉则可被静默删除）。"""
        self.root.db.write_bytes(b"not a sqlite database" * 40)
        status, body, _ = self._get("/metrics")
        self.assertEqual(status, 200)
        validate_exposition(body)
        self.assertIn("eco_ledger_up 0", body)
        self.assertNotIn("eco_gate_dead", body)

    def test_metrics_contract_bug_is_500_without_echo(self):
        """契约外 bug（connect_ro 抛 sqlite3.Error 之外的异常）→ 500 固定
        文案，不回显异常原文（serve.py do_GET：str(exc) 可能带库路径/SQL
        片段——阀面只保本机可读，也不白送）。"""
        class _Boom:
            def connect_ro(self):
                raise ValueError("boom /secret/path")

        real = serve._Handler.root
        serve._Handler.root = _Boom()
        try:
            status, body, _ = self._get("/metrics")
        finally:
            serve._Handler.root = real
        self.assertEqual(status, 500)
        self.assertIn("internal: metrics exposition failed", body)
        self.assertNotIn("boom", body)          # 异常消息不回显
        self.assertNotIn("/secret/path", body)  # 路径面不回显

    def test_metrics_host_gate_applies_to_get(self):
        """Host 精确校验对 GET 同阀：rebinding 防线跟着动词走（M8-G3-3）。
        无 Host 头的形态 http.client 会自动补——裸 socket 才造得出来
        （test_serve.py 同款手法）。"""
        for host in ("evil.com", "127.0.0.1:%d" % (self.port + 1)):
            status, body, _ = self._get("/metrics", host=host)
            self.assertEqual(status, 403, host)
        import socket as _socket
        with _socket.create_connection(("127.0.0.1", self.port), timeout=10) as s:
            s.sendall(b"GET /metrics HTTP/1.0\r\n\r\n")
            # 读到 EOF 再收线：读到 403 就断会让服务端发送中途吃 abort
            # （Windows 实测 WinError 10053，test_serve.py 同款教训）。
            raw = b""
            while True:
                chunk = s.recv(65536)
                if not chunk:
                    break
                raw += chunk
        self.assertTrue(raw.startswith(b"HTTP/1.0 403") or
                        raw.startswith(b"HTTP/1.1 403"), raw[:80])

    def test_other_get_paths_still_405(self):
        status, _, _ = self._get("/")
        self.assertEqual(status, 405)
        status, _, _ = self._get("/metricsx")
        self.assertEqual(status, 405)

    def test_metrics_off_by_default(self):
        """可选端点：默认不挂——观测数据面不白送（--metrics 才有）。"""
        httpd = serve.build_http_server(self.root, 0)
        try:
            port = httpd.server_address[1]
            th = threading.Thread(target=httpd.serve_forever, daemon=True)
            th.start()
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                conn.request("GET", "/metrics",
                             headers={"Host": "127.0.0.1:%d" % port})
                resp = conn.getresponse()
                self.assertEqual(resp.status, 405)
            finally:
                conn.close()
            self.assertFalse(httpd.RequestHandlerClass.metrics)
        finally:
            httpd.shutdown()
            httpd.server_close()
            th.join(timeout=5)

    def test_subprocess_http_metrics_flag(self):
        """真子进程 `--http --metrics` 全链路：main 的旗标一路接到端点。"""
        env = os.environ.copy()
        env.pop("MEMORY_ECOLOGY_ROOT", None)
        env["PYTHONUTF8"] = "1"
        env["PYTHONPATH"] = str(SRC)
        proc = subprocess.Popen(
            [sys.executable, "-m", "memory_ecology.serve", "--http",
             "--port", "0", "--metrics", "--root", str(self.tmp / "root")],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env)
        conn = None
        try:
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
            self.assertIsNotNone(note, "就绪通知未到达")
            conn = http.client.HTTPConnection("127.0.0.1", note["port"],
                                              timeout=10)
            conn.request("GET", "/metrics",
                         headers={"Host": "127.0.0.1:%d" % note["port"]})
            resp = conn.getresponse()
            body = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.getheader("Content-Type"), metrics.CONTENT_TYPE)
            validate_exposition(body)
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


if __name__ == "__main__":
    unittest.main(verbosity=1)
