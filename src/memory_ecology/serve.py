"""serve —— `eco serve` 常驻进程：stdio/HTTP JSON-RPC 薄壳（M1-G3-1）。

**为什么要有它**：宿主每次走 `eco search …` 都要付一次解释器 spawn + import
链的固定成本（实测 41.6ms/次，蓝图 §5 M1「摊平 spawn」）。对高频注入路径
（目录/l1/检索），把它摊成一次启动、之后每查询只剩协议壳自身的开销——
验收口径：**单查询附加开销 <1ms**（上限表 ㉒ 延迟轴的工程来源之一，
tests/test_serve.py 钉住）。

**薄壳纪律（与 C6 同源）**：
  · 本模块**零领域逻辑**——所有方法直接调 `cli.cmd_*`（与 CLI 同一函数），
    默认值/必填参数从 `cli.build_parser()` 的子 parser **反射**取得，不维护
    第二张默认值表（那张表迟早漂）；serve 的 result 就是 CLI stdout 的同一
    dict，与 CLI 输出天然同形可逐键 diff。
  · 写面命令（deposit/gate/migrate/circles-write/pack）**不进白名单**：门/迁移
    有进程锁与账语义，spawn 成本对 cron 级调用无关紧要；网络面每多一个写
    方法就多一寸攻击面。读侧降级（root 未初始化/schema 不符）由 cmd_* 既有
    口径原样透出，薄壳不加翻译。
  · **inject 进白名单**（M1-G3-2 接线）：它是注入组装的唯一入口、spawn 税的
    主收款方，不进常驻面里程碑的「摊平 spawn + 注入通道」就不成立。它落的
    inject_event 账与 search/load 同款（账随 cmd_* 走），不额外开写面。
  · **per-root ACL 线面强制**（2026-11-21 四轮评审必改①，直调 dispatch 曾
    绕开 cli.main() 的 ACL 阀=第二入口）：handle_request 在参数归一前评估
    `_acl_denial`（cli._ACL_FACES 同一白名单 + root.acl_allows 同一评估语义，
    白名单全 read 面）；subject 走 params.subject 传输层身份参数，缺席=匿名
    （显式 ACL 模式默认拒绝，与 CLI --subject 不带同语义）；拒收回执 CLI
    同形（error=acl-denied）走 result 透传。白名单全 read 面+仅回环绑定是
    缓解面不是豁免面——ACL 语义到得了 serve 才算接线完整。

**传输**（JSON-RPC 2.0）：
  · stdio：stdin 每行一个请求、stdout 每行一个响应（`_emit` 同款单行 JSON），
    EOF 退出；无 id 的通知不回响应（2.0 规范）。
  · HTTP：POST + `--http --port N`。**只绑 127.0.0.1**——不提供 `--bind` 选项，
    不是做不到，是不给做错的机会；并做 **Host 精确校验**（只认
    `127.0.0.1:<port>` / `localhost:<port>` 整串匹配，其余 403）——DNS
    rebinding 防线：浏览器发起的跨站请求 Host 必然不是这两者。GET 面同阀
    （M8-G3-3 起 GET 有了会回数据的 /metrics，rebinding 防线必须跟过去）。
  · /metrics 可选端点（M8-G3-3，上限表 ㉖）：`--http --metrics` 才挂载——
    Prometheus 文本 exposition（v0.0.4），body 全部出自 metrics.exposition
    单点（账本既有表聚合，本壳零聚合逻辑）；默认**不挂**：观测数据面不白
    送，要的人显式打开。
  · 错误分层：HTTP 状态码只管传输层（403/405/413/415）；进到 JSON-RPC 层的
    一律 200，错误走 error 成员（-32700 解析/-32600 请求/-32601 方法/
    -32602 参数/-32603 内部）。方法载荷里的 `{ok:false}`（CLI 失败口径）放在
    result 里透传——调用方拿到的失败形状与 CLI stdout 完全一致。

运行：
    python -m memory_ecology.serve --stdio            # 默认传输
    python -m memory_ecology.serve --http --port 8642
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import cli, metrics, paths, root as rootmod

# 注入热面只读命令（spawn 税真正落在它们身上的那批；键 = CLI 子命令名 =
# JSON-RPC 方法名，同一名字少一张映射表）。inject（M1-G3-2 起接线）是注入
# 组装的唯一入口，spawn 税的主收款方，常驻面不收它里程碑就不成立；它与
# search/load 同属读侧 + 同款 inject_event 落账（cmd_* 自己管），不额外开写面。
_METHOD_WHITELIST = ("version", "health", "stats", "circles", "circles-stats",
                     "route", "catalog", "load", "search", "l1", "charter",
                     "inject")

# JSON-RPC 2.0 错误码（协议层；业务失败不走这里，见模块 docstring）
_PARSE_ERROR = -32700
_INVALID_REQUEST = -32600
_METHOD_NOT_FOUND = -32601
_INVALID_PARAMS = -32602

# HTTP 请求体上限：目录/检索载荷用不到 1MiB——超了不是业务是攻击/bug，413。
_MAX_BODY = 1 << 20
# 超限拒绝前排空残体的上限：声明量在此之内读完再拒（413 才到得了客户端），
# 超出按攻击流量硬关连接。
_MAX_DRAIN = 8 << 20


def _rpc_error(rid, code: int, message: str, data=None) -> dict:
    err: dict = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": rid, "error": err}


# ── 方法注册表（启动时建一次，请求路径只查 dict）──────────────────────

def build_registry() -> dict[str, tuple]:
    """method → (handler, 必填参数集, 默认值表)。

    默认值从 `cli.build_parser()` 的子 parser 反射（单源纪律，见模块
    docstring）：CLI 改默认值/加参数时 serve 自动同口径。启动时建一次，
    请求路径只剩 dict 查找——<1ms 开销预算里没有 argparse 的份。
    """
    parser = cli.build_parser()
    sub = next(a for a in parser._actions
               if isinstance(a, argparse._SubParsersAction))
    reg: dict[str, tuple] = {}
    for name in _METHOD_WHITELIST:
        sp = sub.choices[name]
        defaults = {a.dest: a.default for a in sp._actions
                    if a.dest != "help" and a.default is not argparse.SUPPRESS}
        required = {a.dest for a in sp._actions if a.required}
        reg[name] = (cli._DISPATCH[name], required, defaults)
    return reg


def _acl_denial(root, method: str, subject) -> dict | None:
    """serve 线面的 per-root ACL read 评估（2026-11-21 四轮评审必改①：serve
    直调 dispatch handler 不经 cli.main()，ACL 阀的第二入口绕阀——评审金丝雀
    实证 CLI 匿名 exit 5 acl-denied 而 serve 同查询 ok=True 命中正文，本函数
    封堵）。subject 来自 params.subject（传输层身份参数：子 parser 无此参数，
    在参数归一**之前**取出，否则会被 unknown-params 拒掉）；缺席 = 匿名，
    显式 ACL 模式默认拒绝——与 CLI 同语义（--subject 不带的形态）。阀序同
    cli.main：root.readonly（根自证阀）优先——拒启根上 ACL 文件可能是损毁
    物，拿它做授权判定会掩盖 damage 真因。None = 放行；否则返回 CLI 同形
    拒收回执（result 内透传，serve 不发明第二套失败形状）。"""
    action = cli._ACL_FACES.get(method)
    if action is None or root.readonly:
        return None
    if rootmod.acl_allows(root, subject, action):
        return None
    return {"ok": False, "error": "acl-denied", "action": action,
            "subject": subject, "exit": 5,
            "detail": "per-root ACL 拒绝 %s 面（主体 %r）：deny 优先/默认拒绝；"
                      "params 带 subject 身份或修 .eco/acl.json"
                      % (action, subject)}


def handle_request(root, registry: dict, req: dict) -> dict:
    """处理单个已解析请求（dict），返回响应 dict。协议级错误也走这里。"""
    rid = req.get("id")
    method = req.get("method")
    if req.get("jsonrpc", "2.0") != "2.0" or not isinstance(method, str):
        return _rpc_error(rid, _INVALID_REQUEST, "invalid request")
    if method == "ping":
        # 探活 + 纯壳开销测量点（不含任何领域逻辑，tests/test_serve.py 用它
        # 量「单查询附加开销 <1ms」的壳份额）。
        result: dict = {"ok": True, "pong": True, "version": cli.__version__}
    elif method in registry:
        params = req.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return _rpc_error(rid, _INVALID_PARAMS, "params must be an object")
        # per-root ACL 线面强制（_acl_denial，2026-11-21 四轮评审必改①）：
        # 与 cli.main 同一 _ACL_FACES 白名单、同一 root.acl_allows 评估语义
        # ——serve 与 CLI 两入口同阀，不再有绕阀面。
        subject = params.get("subject")
        denial = _acl_denial(root, method, subject)
        if denial is not None:
            return {"jsonrpc": "2.0", "id": rid, "result": denial}
        # subject 是传输层身份参数，不是命令参数——归一前剥掉（子 parser 无
        # 此 dest，留着必撞 unknown-params）。
        params = {k: v for k, v in params.items() if k != "subject"}
        handler, required, defaults = registry[method]
        # 键归一：CLI 的 --max-chars 在 Namespace 上是 max_chars（cmd_*
        # 读的是属性）——两种拼法都收，与 argparse 的 dest 语义一致。
        normed = {k.replace("-", "_"): v for k, v in params.items()}
        bad = [k for k in normed if k not in defaults]
        if bad:
            # 未声明的参数报错不吞（否则 "limt" 静默落默认值，调用方拿到
            # 与意图不符的结果还不知道）
            return _rpc_error(rid, _INVALID_PARAMS, "unknown params", bad)
        # **null 视同未提供**：params 里的显式 null 不许盖掉 CLI 默认值——
        # {"limit": null} 曾把 cmd_search 的 max(1, args.limit, 32) 炸出
        # TypeError（调用方类型错误被转成 500 形状的 internal），而 CLI 同语义
        # 调用本走默认值正常返回。回落 defaults 才与「CLI 不带该参数」同义；
        # required 参数给 null 照旧按缺失报 -32602（null ≠ 提供了）。
        provided = {k: v for k, v in normed.items() if v is not None}
        missing = sorted(k for k in required if k not in provided)
        if missing:
            return _rpc_error(rid, _INVALID_PARAMS, "missing params", missing)
        try:
            # 异常映射与 cli.main 同口径（io-error/invalid/internal）——
            # 薄壳不发明第二套失败形状。
            result = handler(root, argparse.Namespace(**{**defaults, **provided}))
        except OSError as exc:
            result = {"ok": False, "error": "io-error", "detail": str(exc)[:300]}
        except ValueError as exc:
            result = {"ok": False, "error": "invalid", "detail": str(exc)[:300]}
        except Exception as exc:  # noqa: BLE001 - 明确失败，不静默（同 cli.main）
            # 已知边界（评审必改 S_eff=88 登记，见 inject._account 落账边界注）：
            # inject 的 inject_event 落账失败是 sqlite3.Error（非 OSError）——
            # 落进本分支归 "internal"，而账本锁/磁盘类失败本质可重试 io；改
            # 映射（或 inject 吞错降级）是行为变更，先过裁决。
            import traceback
            result = {"ok": False, "error": "internal",
                      "detail": "%s: %s" % (type(exc).__name__, exc),
                      "trace": traceback.format_exc()[-800:]}
    else:
        return _rpc_error(rid, _METHOD_NOT_FOUND, "unknown method", method)
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def handle_line(root, registry: dict, line: str) -> dict | None:
    """一行文本 → 一个响应 dict；通知（无 id）→ None（不回，2.0 规范）。"""
    try:
        req = json.loads(line)
    except (ValueError, RecursionError):
        return _rpc_error(None, _PARSE_ERROR, "parse error")
    if not isinstance(req, dict):
        # 批量数组按不支持处理（-32600）：本壳的常驻收益在逐请求摊平，
        # 批处理是另一台机器的事，不在这里偷渡半套 2.0。
        return _rpc_error(None, _INVALID_REQUEST, "invalid request")
    if "id" not in req:
        handle_request(root, registry, req)   # 通知照常执行，只是不回
        return None
    return handle_request(root, registry, req)


# ── stdio 传输 ────────────────────────────────────────────────────────

def serve_stdio(root) -> None:
    """stdin 每行一个请求、stdout 每行一个响应；EOF 退出。"""
    registry = build_registry()
    emit = cli._emit   # 单行 JSON + flush，与 CLI 输出同一函数
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_line(root, registry, line)
        if resp is not None:
            emit(resp)


# ── HTTP 传输 ─────────────────────────────────────────────────────────

class _Handler(BaseHTTPRequestHandler):
    """JSON-RPC over HTTP。绑定地址/端口/白名单全部取自**实绑 server**——
    `--port 0`（随机端口）时 Host 校验自动跟实际端口走。"""

    protocol_version = "HTTP/1.1"        # keep-alive + 必须 Content-Length
    server_version = "eco-serve"
    sys_version = ""                     # 不回显 Python 版本（信息面最小化）
    # socket 读超时（slowloris 防线）：客户端声明大 Content-Length 后停滞发送，
    # 否则 rfile.read 永久阻塞、逐线程钉死 ThreadingHTTPServer（线程数无上界，
    # 常驻进程被这样磨死最亏）。超时由 http.server 的 handle_one_request 捕获
    # → 记 close_connection 断连，不崩进程。
    timeout = 30
    root = None                          # serve_http 注入（类属性：单 root）
    registry: dict = {}
    metrics = False                      # /metrics 可选端点（serve_http 注入）

    def log_message(self, fmt, *args):   # noqa: A002 - 签名是基类的
        pass                             # 静默：访问账走 ledger，不往 stderr 刷

    def _host_check(self) -> str | None:
        """Host 精确校验（POST/GET 共用同一阀——rebinding 防线不分动词）。
        None=放行；否则返回拒因串（原样进 error message）。"""
        host = (self.headers.get("Host") or "").lower()
        port = self.server.server_address[1]
        if host not in ("127.0.0.1:%d" % port, "localhost:%d" % port):
            return "host-not-allowed:%s" % host[:80]
        return None

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _reject(self, code: int, payload: dict) -> None:
        # 拒绝路径大多没读 body——HTTP/1.1 keep-alive 下残体必须断连，
        # 否则下一请求会把 body 当请求行解析（连接级脏状态）。
        self.close_connection = True
        self._send(code, payload)

    def do_POST(self):
        # ---- Host 精确校验（第一道，先于读 body）----
        reason = self._host_check()
        if reason is not None:
            # 403 前排空已声明的残体（有界）：残体不读就断连，Windows 下客户端
            # 会吃 RST、连 403 都读不到（实测 WinError 10053 偶发）。只丢弃不
            # 解析——不信任来源的字节不进任何处理路径。
            try:
                self._drain(int(self.headers.get("Content-Length") or 0))
            except ValueError:
                pass
            self._reject(403, _rpc_error(None, _INVALID_REQUEST, reason))
            return
        try:
            length = int(self.headers.get("Content-Length") or -1)
        except ValueError:
            length = -1
        if length < 0:
            self._reject(400, _rpc_error(None, _INVALID_REQUEST, "bad length"))
            return
        if length > _MAX_BODY:
            # 超限拒绝前把已声明的残体排空（有界）：不排空就关连接，还在写
            # 的客户端会吃 RST、连 413 都读不到（Windows 实测 WinError 10053
            # 偶发打红超限测试）。排不空的按攻击流量处理，回复后硬关。
            drained = self._drain(length)
            self._send(413, _rpc_error(None, _INVALID_REQUEST, "body too large"))
            self.close_connection = drained < length
            return
        # ≤1MiB 的体先读走再验 Content-Type：415 拒绝路径不留残体（同上 RST
        # 竞态——415 曾偶发把还在写小体的客户端打成 ConnectionAborted）。
        try:
            body = self.rfile.read(length)
        except (TimeoutError, OSError):     # 含 socket.timeout：读体超时/断连
            # 读超时即 slowloris（timeout 属性已兜底断连）——安静收线，不刷栈
            self.close_connection = True
            return
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip()
        if ctype.lower() != "application/json":
            self._send(415, _rpc_error(None, _INVALID_REQUEST,
                                       "content-type must be application/json"))
            return
        try:
            line = body.decode("utf-8")
        except UnicodeDecodeError:
            self._send(200, _rpc_error(None, _PARSE_ERROR, "parse error"))
            return
        resp = handle_line(self.root, self.registry, line)
        self._send(200, resp if resp is not None else
                   _rpc_error(None, _INVALID_REQUEST, "notification"))

    def _drain(self, length: int) -> int:
        """读走并丢弃请求体（≤_MAX_DRAIN），返回实读字节数。
        超时/断连不抛——调用方按实读数决定是否硬关连接。"""
        remaining = min(length, _MAX_DRAIN)
        got = 0
        try:
            while got < remaining:
                chunk = self.rfile.read(min(65536, remaining - got))
                if not chunk:
                    break
                got += len(chunk)
        except (TimeoutError, OSError):     # 含 socket.timeout
            pass
        return got

    def do_GET(self):
        # Host 阀与 POST 同一函数：/metrics 一上线 GET 就是回数据的动词，
        # rebinding 防线必须跟着动词走（POST-only 时代不需要，现在需要）。
        reason = self._host_check()
        if reason is not None:
            self._reject(403, _rpc_error(None, _INVALID_REQUEST, reason))
            return
        path = self.path.split("?", 1)[0]
        if path == "/metrics" and self.metrics:
            # 可选 Prometheus 端点（M8-G3-3，上限表 ㉖）：body 由
            # metrics.exposition 单点产出（账本既有表聚合 + 格式渲染都在
            # 那边，本壳零指标逻辑）；该函数在 sqlite3.Error 面绝不抛（账本
            # 不可读降级成 eco_ledger_up=0 的有效输出），兜底 500 只防契约外
            # bug。500 文案固定不回显异常原文（str(exc) 可能带库路径/SQL
            # 片段——阀面只保本机可读，也不白送）；细节落 stderr 日志。
            try:
                body = metrics.exposition(self.root).encode("utf-8")
            except Exception as exc:  # noqa: BLE001 - 契约外的 bug 不裸崩线程
                sys.stderr.write("serve /metrics 500: %r\n" % (exc,))
                sys.stderr.flush()
                self._send(500, _rpc_error(None, _INVALID_REQUEST,
                                           "internal: metrics exposition failed"))
                return
            self.send_response(200)
            self.send_header("Content-Type", metrics.CONTENT_TYPE)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        # 其余 GET 路径：JSON-RPC 没有可 GET 的资源——显式 405，比默认 501 诚实
        self._send(405, _rpc_error(None, _INVALID_REQUEST, "POST only"))


def build_http_server(root, port: int = 0, metrics_enabled: bool = False) -> ThreadingHTTPServer:
    """建好但**不进入循环**的 HTTP 常驻（serve_http 与测试共用：测试起
    port=0 随机端口后要能拿到实绑地址再发请求）。metrics_enabled 才挂
    /metrics（可选端点，M8-G3-3：观测数据面不白送）。"""
    _Handler.root = root
    _Handler.registry = build_registry()
    _Handler.metrics = metrics_enabled
    httpd = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    httpd.daemon_threads = True
    return httpd


def serve_http(root, port: int = 0, metrics_enabled: bool = False) -> None:
    """HTTP 常驻。绑定硬编码 127.0.0.1（模块 docstring：不给 --bind）。"""
    httpd = build_http_server(root, port, metrics_enabled)
    _ready_note("http", port=httpd.server_address[1])
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


# ── 入口 ──────────────────────────────────────────────────────────────

def _ready_note(transport: str, **extra) -> None:
    """就绪通知走 **stderr**：stdio 模式的 stdout 是协议流，混不得。"""
    note = json.dumps({"ok": True, "ready": True, "transport": transport,
                       "version": cli.__version__, **extra},
                      ensure_ascii=False, separators=(",", ":"))
    sys.stderr.write(note + "\n")
    sys.stderr.flush()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="eco serve",
        description="eco serve 常驻进程（stdio/HTTP JSON-RPC 薄壳，M1-G3-1）")
    ap.add_argument("--root", default=None,
                    help="数据根（默认：MEMORY_ECOLOGY_ROOT > ~/.dsh/memory-eco-root"
                         " > 布局派生，与 CLI 同一 resolve_root）")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--stdio", action="store_true",
                      help="stdio 传输（默认）：stdin 每行一个 JSON-RPC 请求")
    mode.add_argument("--http", action="store_true",
                      help="HTTP 传输：POST，只绑 127.0.0.1，Host 精确校验")
    ap.add_argument("--port", type=int, default=0,
                    help="HTTP 端口（默认 0=随机；仅 --http 有效）")
    ap.add_argument("--metrics", action="store_true",
                    help="HTTP 挂载 /metrics（Prometheus 文本 exposition，"
                         "可选端点 M8-G3-3；仅 --http 有效，默认不挂）")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - pythonw 下流为 None
        pass
    # 与 cli._open 同一句：serve 不是第二条 root 语义
    root = rootmod.Root(paths.resolve_root(args.root)).open(create=False)
    if args.http:
        serve_http(root, args.port, metrics_enabled=args.metrics)
    else:
        _ready_note("stdio")
        serve_stdio(root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
