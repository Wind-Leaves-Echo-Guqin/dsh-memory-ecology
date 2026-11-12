"""`python -m memory_ecology <cmd>` → cli.main()。

**version 快路径**（v3.4.2 热点 cli_startup_import_chain）：`--version` 与
`version` 不需要 argparse（建 parser ~16ms/次）、不需要 root.open 探针写删
（report 只读 root 路径字符串）、也不需要 json/re/pathlib（合计 ~26ms import
链）——白名单形态在本文件直接处理，**任何**不符形态一律退回 cli.main()：
usage 错误、--help、缩写（--ro）、`--root ''`、UNC/含 `..` 的根路径等全部
保真，退出码分档与 cli.main 逐行同款。

版本八处对齐自检（原 version.py 的 collect/report）**也住在本文件**：每次
spawn 都是「runpy 启动 + 每模块一次 import 税（实测 ~1ms/文件）」，把实现
并入入口模块省掉 version.py 这一轮 find_spec/stat/open。`memory_ecology
.version` 保留为兼容面（tests/tools 的导入路径不变），从本模块 re-export。
"""
import os
import sys

from . import __version__


# ── version 快路径（--version / version / --root X version）──────────────

def _root_str(x: str):
    """str(Path(x).expanduser()) 的**保守**复刻（快路径输出 "root" 字段用）。

    pathlib 渲染里 `..` 原样保留、`.`/重复分隔符折叠、UNC 共享根带尾分隔符
    ——口径存疑的输入返回 None（调用方退慢路径）。对拍（tests/
    test_scanner_equivalence.py 的 battery + 随机路径）零硬性偏差。
    """
    s = os.path.expanduser(str(x))
    if os.sep == "\\":
        # UNC 两斜头在**替换前**就得拦（//srv/share 这种正斜杠写法替换后也是
        # UNC，pathlib 会渲染出带尾分隔符的共享根——实测对拍抓到的漏网形）。
        if s.startswith("\\\\") or s.startswith("//"):
            return None
        s = s.replace("/", "\\")
    if s != os.path.normpath(s):
        return None
    return s


def _jstr(s: str) -> str:
    """json.dumps(s, ensure_ascii=False) 的等价转义：反斜杠/引号/控制符。

    口径 = json.encoder.ESCAPE（<0x20 控制符 + `"` + `\\`，其余原样直出）；
    对拍 battery（控制符/引号/反斜杠/unicode/CRLF）与 json.dumps 全等。
    """
    out = []
    for ch in s.replace("\\", "\\\\").replace('"', '\\"'):
        o = ord(ch)
        if o == 8:
            out.append("\\b")
        elif o == 9:
            out.append("\\t")
        elif o == 10:
            out.append("\\n")
        elif o == 12:
            out.append("\\f")
        elif o == 13:
            out.append("\\r")
        elif o < 0x20:
            out.append("\\u%04x" % o)
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def _emit_fast(obj: dict) -> None:
    # cli._emit 的快路径等价体（ensure_ascii=False + 紧凑分隔符，单行 + \n）。
    # 不 import json——那会把 re 子树拖回快路径；只支持 version 输出的形状
    # （str/bool/None/list[str]/dict[str, str|None]，无数字字段）。
    # 改 cli._emit 口径时必须同步这里（或干脆让快路径退回慢路径）。
    parts = []
    for k, v in obj.items():
        if v is None:
            jv = "null"
        elif isinstance(v, str):
            jv = _jstr(v)
        elif isinstance(v, bool):
            jv = "true" if v else "false"
        elif isinstance(v, list):
            jv = "[" + ",".join(_jstr(x) for x in v) + "]"
        elif isinstance(v, dict):
            jv = "{" + ",".join(
                _jstr(k2) + ":" + ("null" if v2 is None else _jstr(v2))
                for k2, v2 in v.items()) + "}"
        else:
            raise TypeError("fast emit: unsupported type %r for %r" % (type(v), k))
        parts.append(_jstr(k) + ":" + jv)
    sys.stdout.write("{" + ",".join(parts) + "}\n")


def _try_fast(argv: list):
    """白名单形态 → 退出码；不匹配 → None（调用方走 cli.main 慢路径）。"""
    root = None
    rest = argv
    if rest and rest[0] == "--root":
        if len(rest) == 3 and rest[1] and not rest[1].startswith("-"):
            root, rest = rest[1], rest[2:]
        else:
            return None
    elif rest and rest[0].startswith("--root="):
        if len(rest) == 2 and rest[0][7:]:
            root, rest = rest[0][7:], rest[1:]
        else:
            return None
    if rest not in (["version"], ["--version"]):
        return None

    if rest == ["--version"]:
        # argparse action="version" 的等价输出（print → 管道下同样 \r\n）
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
        sys.stdout.write(__version__ + "\n")
        return 0

    # rest == ["version"]：root 只以**字符串**参与输出（report 不自证、不探针）
    if root is not None:
        root_str = _root_str(root)
        if root_str is None:
            return None
    else:
        from . import paths
        root_str = str(paths.resolve_root(None))

    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        out = report(root_path=root_str)
    except OSError as exc:
        out = {"ok": False, "error": "io-error", "detail": str(exc)[:300]}
    except ValueError as exc:
        out = {"ok": False, "error": "invalid", "detail": str(exc)[:300]}
    except Exception as exc:  # noqa: BLE001 - 明确失败，不静默
        import traceback
        out = {"ok": False, "error": "internal", "detail": "%s: %s" % (type(exc).__name__, exc),
               "trace": traceback.format_exc()[-800:]}
    # emit 也收进 JSON 化错误口径（与 cli.main 同款：任何出口都以一行 JSON
    # 收场，不留裸 traceback）——_emit_fast 遇到形状外的字段会 TypeError，
    # 那样也必须先吐一行错误 JSON 再退出。
    try:
        _emit_fast(out)
    except Exception as exc:  # noqa: BLE001
        sys.stdout.write('{"ok":false,"error":"internal","detail":%s}\n'
                         % _jstr("emit failed: %s: %s" % (type(exc).__name__, exc)))
        return 4
    # 退出码分档与 cli.main 逐行同款（version 无 readonly/exit 字段，实际只走 0/4）
    if out.get("ok"):
        return 0
    if out.get("readonly"):
        return 3
    if out.get("exit"):
        return int(out["exit"])
    if out.get("error") in ("unknown-gate", "unknown-pack-action"):
        return 2
    return 4


# ── 版本号单源与对齐自检（原 version.py 的实现，随快路径并入本模块）──────
#
# A2A §B5 的要求是「版本号多处对齐，机制化（一条命令校验），别再手改」：
#
#     python -m memory_ecology version
#
# 对齐面（R7 扩面后；可选位 = 文件存在才查）：
#   1. `src/memory_ecology/__init__.py: __version__`  ← **唯一权威**
#   2. `pyproject.toml: project.version`
#   3. `plugin/package.json: version`
#   4. `VERSION.md` 顶部第一个 `**vX.Y.Z**` 条目
#   5. `run_tests.py` 横幅 —— **防回潮**：允许动态读取 __version__（无硬编码），
#      但若出现硬编码 `记忆生态 vX.Y.Z ·` 且不等于当前版本即红
#   6. `integrations/gui-v3/package.json`（可选；发布树 layout 下会从 repo 父目录找）
#   7. `CHANGELOG.md` 首条 `## vX.Y.Z`（发版叙事与版本号一致）
#
# S47 修复：比对从 startswith 改为**精确相等**——`3.2.20` / `3.2.2_x` /
# `3.2.2-rc.1` 对权威值 `3.2.2` 全部判 mismatch（3.2.20 曾被判 ok）。
#
# 文本匹配不用 re/pathlib/json（各自拖着 9-18ms 的 import 子树，而本模块在
# 每次 spawn 的快路径上）：五个扫描器逐条复刻原正则的匹配语义（^ 行首锚、
# \\s 用 str.isspace、\\d 用 str.isdecimal 的 Unicode Nd 口径、[^"]+ 可跨行
# 捕获），package.json 用**保守直读 + json.loads 兜底**——strict JSON 语法
# （裸控制符/转义合法性/严格数字文法/重复键 last-wins/尾随数据全部拒绝即
# 退回权威解析），接受集 ⊆ json.loads，直读结果必然与 json 同。
# 等价性由 tests/test_scanner_equivalence.py **机制化钉住**（re/json 参考实现
# vs 本模块扫描器：固定种子对抗样本 2 万例 + 手写对抗语料逐例对拍，偏差即红
# ——防止这里的手写复刻静默回潮；改动任一扫描器必先过该 harness）。

class _NeedJson(Exception):
    """package.json 形态超出保守直读的证明范围 → 调用方退回 json.loads。"""


def _digits(text: str, i: int) -> int:
    """i 起的最长十进制数字段（\\d+，Unicode Nd 口径）→ 结束下标。"""
    n = len(text)
    while i < n and text[i].isdecimal():
        i += 1
    return i


def _ddd(text: str, i: int):
    """`\\d+\\.\\d+\\.\\d+` 在 i 处的匹配 → (X.Y.Z, 结束下标)；不匹配 → (None, i)。"""
    j = _digits(text, i)
    if j == i or j >= len(text) or text[j] != ".":
        return None, i
    k = _digits(text, j + 1)
    if k == j + 1 or k >= len(text) or text[k] != ".":
        return None, i
    m = _digits(text, k + 1)
    if m == k + 1:
        return None, i
    return text[i:m], m


def _scan_pyproject(text: str):
    """复刻 `(?m)^\\s*version\\s*=\\s*"([^"]+)"` 的 search。

    ^ 锚（文本头或某个 \\n 之后的零宽位）与 version 之间只许空白（\\s ≡
    str.isspace，可跨行——锚可以正好落在 version 前一个 \\n 上）；[^"]+ 按
    re 口径可跨行，直到下一个 `"`（空捕获 = 整体不匹配）。
    """
    n = len(text)
    i = text.find("version")
    while i != -1:
        # ^\s*version：从 i 往回走空白；走到文本头、或停在某个 \n 之后的零宽位
        # → 锚成立（\s* 允许为空——锚可以正好是 version 前一个 \n）；途中撞上
        # 非空白 → 这个 version 够不到 ^\s*。
        k = i
        anchored = False
        while True:
            if k == 0 or text[k - 1] == "\n":
                anchored = True
                break
            if not text[k - 1].isspace():
                break
            k -= 1
        if anchored:
            j = i + 7
            while j < n and text[j].isspace():
                j += 1
            if j < n and text[j] == "=":
                j += 1
                while j < n and text[j].isspace():
                    j += 1
                if j < n and text[j] == '"':
                    e = text.find('"', j + 1)
                    if e != -1 and e > j + 1:
                        return text[j + 1:e]
        i = text.find("version", i + 1)
    return None


def _scan_version_md(text: str):
    """复刻 `**v(\\d+\\.\\d+\\.\\d+[^*]*)**` 的 search。

    [^*]* 之后必须紧跟两连星：其间出现任何 `*` 都只能落在两连星的开头，
    所以取数字段后的**第一个** `*` 检查它是否构成 `**`。
    """
    i = text.find("**v")
    while i != -1:
        v, j = _ddd(text, i + 3)
        if v is not None:
            f = text.find("*", j)
            if f != -1 and text[f:f + 2] == "**":
                return v + text[j:f]
        i = text.find("**v", i + 1)
    return None


def _scan_runtests(text: str):
    """复刻 `记忆生态 v(\\d+\\.\\d+\\.\\d+) ·` 的 search（后随一个空格 + ·）。"""
    i = text.find("记忆生态 v")
    while i != -1:
        v, j = _ddd(text, i + len("记忆生态 v"))
        if v is not None and text.startswith(" ·", j):
            return v
        i = text.find("记忆生态 v", i + 1)
    return None


def _scan_changelog(text: str):
    """复刻 `(?m)^## v(\\d+\\.\\d+\\.\\d+)` 的 search（行首锚，后随内容不限）。"""
    i = text.find("## v")
    while i != -1:
        if i == 0 or text[i - 1] == "\n":
            v, _ = _ddd(text, i + 4)
            if v is not None:
                return v
        i = text.find("## v", i + 1)
    return None


def _scan_title(text: str):
    """复刻 `<title>[^<]*?v(\\d+\\.\\d+\\.\\d+)</title>` 的 search。

    [^<]*? 惰性扩张：<title> 与候选 `v` 之间不许出现 `<`（含 </title> 的尖括号），
    数字段后必须**立即**是 </title>。
    """
    t = text.find("<title>")
    while t != -1:
        j = t + 7
        while True:
            lt = text.find("<", j)
            p = text.find("v", j)
            if p == -1 or (lt != -1 and lt < p):
                break
            v, e = _ddd(text, p + 1)
            if v is not None and text.startswith("</title>", e):
                return v
            j = p + 1
        t = text.find("<title>", t + 1)
    return None


def _scan_json_string(text: str, i: int):
    """i 指向开引号 → (字符串**字面**内容, 结束引号后的下标)。

    语法按 **strict JSON** 走：字符串内不许裸控制符（<0x20），转义只认
    `"\\\\/bfnrt` 与 `\\uXXXX`——严格到与 json.loads 的接受集一致，保证
    「直读接受 ⇒ json 同结果」；**不做**转义解码（内容是否可信由调用方判断）。
    """
    n = len(text)
    i += 1
    start = i
    while i < n:
        c = text[i]
        if c == "\\":
            if i + 1 >= n:
                raise _NeedJson("dangling escape")
            e = text[i + 1]
            if e in '"\\/bfnrt':
                i += 2
                continue
            if e == "u":
                hex4 = text[i + 2:i + 6]
                if len(hex4) == 4 and all(h in "0123456789abcdefABCDEF" for h in hex4):
                    i += 6
                    continue
            raise _NeedJson("invalid escape")
        if c == '"':
            return text[start:i], i + 1
        if ord(c) < 0x20:
            raise _NeedJson("raw control char in string")
        i += 1
    raise _NeedJson("unterminated string")


def _skip_json_number(text: str, i: int) -> int:
    """严格 JSON 数字文法：`-?(0|[1-9]\\d*)(\\.\\d+)?([eE][+-]?\\d+)?`（ASCII 数字）。"""
    n = len(text)

    def dec(j):
        return j < n and "0" <= text[j] <= "9"

    if i < n and text[i] == "-":
        i += 1
    if not dec(i):
        raise _NeedJson("bad number")
    if text[i] == "0":
        i += 1
    else:
        while dec(i):
            i += 1
    if i < n and text[i] == ".":
        i += 1
        if not dec(i):
            raise _NeedJson("bad frac")
        while dec(i):
            i += 1
    if i < n and text[i] in "eE":
        i += 1
        if i < n and text[i] in "+-":
            i += 1
        if not dec(i):
            raise _NeedJson("bad exp")
        while dec(i):
            i += 1
    return i


def _skip_json_value(text: str, i: int) -> int:
    """跳过一个 JSON 值（字符串/对象/数组/严格数字/true/false/null）→ 结束下标。

    语法按 strict JSON 精确走（含转义引号与嵌套深度）——Python json 额外接受
    的 NaN/Infinity 不在直读接受集，落 _NeedJson 交回权威解析（json.loads
    的超集接受面只可能让 fallback 变慢，不可能让结果变歪）。
    """
    n = len(text)
    c = text[i]
    if c == '"':
        _, i = _scan_json_string(text, i)
        return i
    if c in "{[":
        depth = 0
        while i < n:
            c = text[i]
            if c == '"':
                _, i = _scan_json_string(text, i)
                continue
            if c in "{[":
                depth += 1
            elif c in "}]":
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        raise _NeedJson("unterminated container")
    if c == "-" or "0" <= c <= "9":
        return _skip_json_number(text, i)
    for lit in ("true", "false", "null"):
        if text.startswith(lit, i):
            return i + len(lit)
    raise _NeedJson("scalar")


def _json_top_version(text: str):
    """package.json 顶层 "version" 的保守直读。

    → ("string", 内容) / ("missing", None)；**只接受能证明与
    `json.loads(text).get("version")` 同结果**的形态：顶层对象、纯字面键名、
    无转义的字符串值、唯一 version 键（json 是 last-wins，遇重复键即退回）、
    结尾无多余数据。其余一律 raise _NeedJson。
    """
    n = len(text)
    i = 0
    while i < n and text[i] in " \t\n\r":
        i += 1
    if i >= n or text[i] != "{":
        raise _NeedJson("not an object")
    i += 1
    got = None
    after_comma = False               # 逗号后必须跟键——`{...,}` 的尾逗号 json 会拒
    while True:
        while i < n and text[i] in " \t\n\r":
            i += 1
        if i >= n:
            raise _NeedJson("truncated")
        c = text[i]
        if c == "}":
            if after_comma:
                raise _NeedJson("trailing comma")
            i += 1                    # 消费闭括号——别让它被当下成 trailing data
            break
        if c != '"':
            raise _NeedJson("trailing comma or junk")
        key, i = _scan_json_string(text, i)
        if "\\" in key:
            raise _NeedJson("escaped key")
        while i < n and text[i] in " \t\n\r":
            i += 1
        if i >= n or text[i] != ":":
            raise _NeedJson("missing colon")
        i += 1
        while i < n and text[i] in " \t\n\r":
            i += 1
        if i >= n:
            raise _NeedJson("truncated")
        if key == "version":
            if got is not None:
                raise _NeedJson("duplicate version (json last-wins)")
            if text[i] == '"':
                s, i = _scan_json_string(text, i)
                if "\\" in s:
                    raise _NeedJson("escaped version value")
                got = ("string", s)
            elif text.startswith("null", i):
                got = ("missing", None)
                i += 4
            else:
                raise _NeedJson("non-string version")
        else:
            i = _skip_json_value(text, i)
        while i < n and text[i] in " \t\n\r":
            i += 1
        if i >= n:
            raise _NeedJson("truncated")
        if text[i] == "}":
            i += 1
            break
        if text[i] != ",":
            raise _NeedJson("missing comma")
        i += 1
        after_comma = True
    while i < n and text[i] in " \t\n\r":
        i += 1
    if i != n:
        raise _NeedJson("trailing data")
    return got if got is not None else ("missing", None)


def _read(path: str, errors: str = "strict") -> str:
    """读全文（= 原 `read_text(encoding="utf-8"...)`；OSError 照旧向上抛）。"""
    with open(path, "r", encoding="utf-8", errors=errors) as f:
        return f.read()


def _find_repo_root() -> str:
    """从本文件往上找同时含 `pyproject.toml` 与 `src/memory_ecology` 的目录。"""
    here = os.path.realpath(__file__)
    pkg_dir = os.path.dirname(here)
    # 期望布局直查：<repo>/src/memory_ecology/version.py → repo = 上三级，
    # 两次 stat 定案（原逐级 walk 对标准布局要 6 次）；非标准布局再按原口径
    # 逐级上溯——结果与原实现完全一致，只是标准布局少付 4 次 stat。
    repo = os.path.dirname(os.path.dirname(pkg_dir))
    if (os.path.isfile(os.path.join(repo, "pyproject.toml"))
            and os.path.isdir(os.path.join(repo, "src", "memory_ecology"))):
        return repo
    d = pkg_dir
    while True:
        if (os.path.isfile(os.path.join(d, "pyproject.toml"))
                and os.path.isdir(os.path.join(d, "src", "memory_ecology"))):
            return d
        up = os.path.dirname(d)
        if up == d:
            return os.path.dirname(os.path.dirname(os.path.dirname(here)))
        d = up


def _candidates(repo: str, rel: str) -> list:
    """可选位查找顺序：repo/ 优先，其次 repo 父目录（发布树 core/ layout）。"""
    return [os.path.join(repo, rel), os.path.join(os.path.dirname(repo), rel)]


def collect(repo=None) -> dict:
    repo = repo if repo else _find_repo_root()
    out: dict = {"code": __version__}

    py = os.path.join(repo, "pyproject.toml")
    out["pyproject"] = None
    if os.path.isfile(py):
        out["pyproject"] = _scan_pyproject(_read(py, errors="replace"))

    pkg = os.path.join(repo, "plugin", "package.json")
    out["plugin"] = None
    if os.path.isfile(pkg):
        try:
            # _read 在 try 内：非 UTF-8 的 package.json 抛 UnicodeDecodeError
            # （ValueError 子类，走下面 ValueError 分支归 None），不能让整个
            # version 自检 abort 成 ok:false。
            raw = _read(pkg)
            kind, val = _json_top_version(raw)
            if kind == "string":
                out["plugin"] = str(val or "") or None
        except _NeedJson:
            # 形状超出直读证明范围 → json.loads 权威路径（同一 try 语义原样保留）
            import json
            data = json.loads(raw)
            out["plugin"] = str(data.get("version") or "") or None
        except (ValueError, TypeError):
            out["plugin"] = None

    ver = os.path.join(repo, "VERSION.md")
    out["VERSION.md"] = None
    if os.path.isfile(ver):
        m = _scan_version_md(_read(ver, errors="replace"))
        if m:
            out["VERSION.md"] = m.split("（")[0].strip()

    # R7 扩面 ①：run_tests 横幅防回潮（找不到硬编码 = 动态化，记 "dynamic"）
    out["run_tests.py"] = "dynamic"
    for cand in _candidates(repo, "run_tests.py"):
        if os.path.isfile(cand):
            m = _scan_runtests(_read(cand, errors="replace"))
            out["run_tests.py"] = m if m else "dynamic"
            break

    # R7 扩面 ②：gui-v3（可选，发布树才有；发布树才有这文件——json 惰性 import）
    out["integrations/gui-v3/package.json"] = None
    gui_pkg_found = False
    for cand in _candidates(repo, os.path.join("integrations", "gui-v3", "package.json")):
        if os.path.isfile(cand):
            gui_pkg_found = True
            import json
            try:
                data = json.loads(_read(cand))
                out["integrations/gui-v3/package.json"] = str(data.get("version") or "") or None
            except (ValueError, TypeError):
                out["integrations/gui-v3/package.json"] = None
            break

    # R7 扩面 ③：CHANGELOG 首条（可选）
    out["CHANGELOG.md"] = None
    for cand in _candidates(repo, "CHANGELOG.md"):
        if os.path.isfile(cand):
            out["CHANGELOG.md"] = _scan_changelog(_read(cand, errors="replace"))
            break

    # R7 扩面 ④（2026-11-05 补）：gui-v3 的**用户可见**版本位。
    # 漏这处是实测教训：package.json 已是 3.4.0，但 index.html 的 `<title>` 与
    # 设置页「关于本机」还写着 v3.2.0，而自检报 ok:true —— 版本漂移就挂在最显眼
    # 的地方（浏览器标签页）。只查 `<title>`（稳定、无 i18n 干扰）。
    out["integrations/gui-v3/index.html"] = None
    gui_html_found = False
    for cand in _candidates(repo, os.path.join("integrations", "gui-v3", "index.html")):
        if os.path.isfile(cand):
            gui_html_found = True
            out["integrations/gui-v3/index.html"] = _scan_title(_read(cand, errors="replace"))
            break

    # 缺席的可选位**显式上报**（audit：两个仓对同一命令的回答面不同——D 仓没有
    # gui-v3，八处口径静默降成六处而输出毫无痕迹）。缺席仍不算 mismatch（可选位
    # 语义不变），但 `absent_optional` 让降级可见：八处口径、实查几处、缺席哪两处。
    out["absent_optional"] = [k for k, found in
                              (("integrations/gui-v3/package.json", gui_pkg_found),
                               ("integrations/gui-v3/index.html", gui_html_found))
                              if not found]

    out["repo"] = str(repo)
    return out


def report(root=None, *, root_path: str | None = None) -> dict:
    """→ {ok, version, places{...}, mismatched[]}。`ok=False` 时调用方应阻断发布。

    `root_path`：调用方已有 root 路径**字符串**时直供（cli 快路径免建 Root）；
    传了 `root` 时以 root.path 为准——两者只读其一，口径与原实现相同。
    """
    data = collect()
    want = str(data["code"])
    places = {
        "src/memory_ecology/__init__.py": data["code"],
        "pyproject.toml": data["pyproject"],
        "plugin/package.json": data["plugin"],
        "VERSION.md": None,
        "run_tests.py": data["run_tests.py"],
        "CHANGELOG.md": data["CHANGELOG.md"],
    }
    if data["integrations/gui-v3/package.json"] is not None:
        places["integrations/gui-v3/package.json"] = data["integrations/gui-v3/package.json"]
    if data["integrations/gui-v3/index.html"] is not None:
        places["integrations/gui-v3/index.html"] = data["integrations/gui-v3/index.html"]
    # VERSION.md 允许形如 "3.4.0" 后跟日期（collect 已截取），单独赋值
    if data["VERSION.md"]:
        places["VERSION.md"] = data["VERSION.md"]
    # S47：精确相等。run_tests.py 的 "dynamic"（无硬编码横幅）视为一致。
    mismatched = [k for k, v in places.items()
                  if v is not None and v != want and not (k == "run_tests.py" and v == "dynamic")]
    missing = [k for k, v in places.items() if v is None]
    return {
        "ok": not mismatched and not missing,
        "version": want,
        "places": places,
        "mismatched": mismatched,
        "missing": missing,
        "absent_optional": data.get("absent_optional", []),
        "repo": data["repo"],
        "root": str(root.path) if root is not None else (root_path or ""),
    }


if __name__ == "__main__":
    code = _try_fast(sys.argv[1:])
    if code is None:
        from .cli import main
        code = main()
    sys.exit(code)
