#!/usr/bin/env python3
"""compliance_audit —— 合规自证包审计器（蓝图 §4⑯ 第 3 条·定义轴自证，M5-G1-3）。

立场（这个工具为什么长这样）：
  记忆系统「合规认证」全行业无 holder（上限表·⑯ caveat），按 2026-11-12 拍板
  走「定义轴 + 可跑判据 + receipts 自证」：控制矩阵的**唯一事实源**在
  docs/compliance-dossier.md §1 的 JSON 块（每控制行 = 实现模块 + 证明测试 +
  receipts 命令三绑定 + GDPR/ISO 27001 控制族映射），本脚本只**核验与出证**，
  不持第二份矩阵——两处写同一矩阵必然漂移（measure.py 薄壳立场同款）。

三绑定核验（不猜、不静默跳过）：
  · 实现模块：src/ 下文件存在且可 import——import 失败=机制面烂，不许红冒绿；
  · 证明测试：文件存在且子进程实跑通过——不是查存在就算（证明失效哪怕机制还在）；
  · receipts 命令：注册面核验——eval.py 套件名须 ∈ evals.SUITES ∪ 外部分发表
    （对 tools/eval.py 做 ast 读面，不 import 之——脚本 import 有副作用面）；
    本工具自身命令只做形状核验（递归守卫，绝不实跑自己）。
    bench 无段名注册面，形状不可机核 → fail-closed 拒收（矩阵当前不绑 bench；
    bench 注册面落地后才许绑）。--run-receipts 才实跑 eval 类。

行判定与 landed 落地声明（M5-G1-3 评审定稿）：
  每行带 "landed": true/false——矩阵作者声明该控制是否已落地承证。
  · 行判定 PASS = landed 且三绑定全绿；
  · 行判定 FAIL = 绑定红（绑定目标存在但坏：测试红/import 失败/形状违约/实跑红）
    ——**任一已声明控制破坏必红**；预登记行（landed=false）绑定红降级为
    PENDING，证据照录（观察项），不算破坏——M5 收口前共享脏区的证明测试
    红属并行工作项中途态，审计闸门不替全量门拦这份红；
  · 行判定 PENDING = 绑定未齐（文件/套件未落地）或 landed=false。
  landed 逐行翻转时点 = 机制落库且承证回绿（纪律见 dossier §5）。

用法：
    python tools/compliance_audit.py                  # 审计当前仓库（人读汇总）
    python tools/compliance_audit.py --json           # 全量签名报告（JSON）
    python tools/compliance_audit.py --out 路径        # 同上并落盘
    python tools/compliance_audit.py --strict         # 收口闸门档：非全绿即红
    python tools/compliance_audit.py --run-receipts   # 额外实跑 eval 类 receipts
    python tools/compliance_audit.py --verify 报告.json  # 验一份已签报告
    python tools/compliance_audit.py --selftest       # 变异验证（六景，全临时区）

退出码：0=无破坏（PENDING 允许，如实报数）；1=任一已声明控制破坏（或 verify
不匹配；--strict 时非全绿也是 1）；2=结构错（矩阵缺失/重复/坏 schema，
fail-closed 不猜）。全绿=自证达标（蓝图 §4⑯），收口时点由 --strict 把门。

签名口径（如实注记，不虚标）：HMAC-SHA256，钥 data/compliance-audit.key
（首跑自动生成 32B hex；/data/ 已 gitignore，钥不入库）。签名防的是「事后
篡改/替换已出报告」，不防持钥恶意者——与哈希链审计账（rebase 如实注记）
同一威胁模型。威胁模型全文见 dossier §4。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import hmac
import importlib
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DOSSIER_DEFAULT = REPO / "docs" / "compliance-dossier.md"
KEY_DEFAULT = REPO / "data" / "compliance-audit.key"
TEST_TIMEOUT_S = 300        # 与 run_tests.py 各组超时同档
RECEIPTS_TIMEOUT_S = 900    # eval 套件是重命令，默认不实跑，实跑给足余量

# 红线 1（同 tools/eval.py）：测试/回执子进程一律摘宿主根指针，防账本串门。
_STRIPPED_ENV = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                 "MEMORY_ECOLOGY_SIM_BACKEND", "MEMORY_ECOLOGY_SEARCH_BACKEND")

_OUTPUT_TAIL_CHARS = 400    # 报告只带测试输出的尾段作证据，整份 stdout 太重


# ── 矩阵加载（单源在 dossier；fail-closed：缺失/重复/坏 schema 必炸不猜）──────

_MATRIX_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)
_MATRIX_MARKER = '"compliance_matrix_version"'
_ROW_REQUIRED = ("id", "slug", "title", "gdpr", "iso27001", "modules",
                 "tests", "receipts")


def load_matrix(dossier: Path) -> dict:
    """从 dossier 提取并校验控制矩阵。结构错抛 RuntimeError（调用方转 exit 2）。

    与 evals/receipts.load_schema 同款立场：契约损坏必须炸——静默放行等于
    没有矩阵。恰好一个含标记的 json 围栏块才合法，多块=歧义也炸。
    """
    if not dossier.is_file():
        raise RuntimeError(f"dossier 不存在：{dossier}")
    text = dossier.read_text(encoding="utf-8")
    blocks = [m.group(1) for m in _MATRIX_RE.finditer(text)
              if _MATRIX_MARKER in m.group(1)]
    if not blocks:
        raise RuntimeError(f"{dossier.name} 里没有含 {_MATRIX_MARKER} 的 json 围栏块")
    if len(blocks) > 1:
        raise RuntimeError(f"{dossier.name} 里有 {len(blocks)} 个矩阵块（歧义），只许一个")
    try:
        data = json.loads(blocks[0])
    except json.JSONDecodeError as e:
        raise RuntimeError(f"矩阵块不是合法 JSON：{e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("compliance_matrix_version"), int):
        raise RuntimeError("矩阵缺 compliance_matrix_version（int）")
    controls = data.get("controls")
    if not isinstance(controls, list) or not controls:
        raise RuntimeError("矩阵 controls 缺失或为空——空矩阵的全绿是假绿，拒绝")
    errors, seen = [], set()
    for i, row in enumerate(controls):
        if not isinstance(row, dict):
            errors.append(f"controls[{i}] 不是对象")
            continue
        for key in _ROW_REQUIRED:
            v = row.get(key)
            if key in ("gdpr", "iso27001", "modules", "tests", "receipts"):
                if not isinstance(v, list) or not v or not all(isinstance(x, str) and x for x in v):
                    errors.append(f"controls[{i}]({row.get('id', '?')}) 字段 {key} 须非空字符串列表")
            elif not isinstance(v, str) or not v:
                errors.append(f"controls[{i}]({row.get('id', '?')}) 字段 {key} 须非空字符串")
        if not isinstance(row.get("landed"), bool):
            errors.append(f"controls[{i}]({row.get('id', '?')}) 字段 landed 须为 bool"
                          "（落地声明：翻转纪律见 dossier §5）")
        rid = row.get("id")
        if rid in seen:
            errors.append(f"控制 id 重复：{rid}")
        seen.add(rid)
    if errors:
        raise RuntimeError("矩阵 schema 违约（收齐再报）：\n  " + "\n  ".join(errors))
    return data


# ── 三绑定核验 ────────────────────────────────────────────────────────────────

def _git_meta() -> dict:
    """commit sha + 脏区标记（对读外审先核这两个再验签名）。非 git 仓如实记 null。"""
    try:
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, timeout=15,
                             capture_output=True, text=True).stdout.strip() or None
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=REPO,
                                    timeout=15, capture_output=True,
                                    text=True).stdout.strip())
    except Exception as e:  # noqa: BLE001 - 非 git 环境：报告里如实留 null，不编
        sha, dirty = None, None
        _git_meta.last_error = repr(e)
    return {"commit": sha, "dirty": dirty}


def _check_module(rel: str) -> dict:
    """实现模块绑定：src/ 下文件存在且可 import（import 成功才算机制面在场）。

    状态三值：PASS=在且可 import；FAIL=在但坏（import 失败=破坏）；PENDING=
    未落地（文件不存在——预登记绑定，不算破坏）。
    """
    path = REPO / rel
    if not path.is_file():
        return {"path": rel, "status": "PENDING", "detail": "文件不存在（预登记未落地）"}
    try:
        parts = Path(rel).with_suffix("").parts
        if parts[0] != "src":
            return {"path": rel, "status": "FAIL", "detail": "模块绑定只支持 src/ 包路径"}
        mod = importlib.import_module(".".join(parts[1:]))
    except Exception as e:  # noqa: BLE001 - import 失败原因如实带进报告
        return {"path": rel, "status": "FAIL", "detail": f"import 失败：{e!r}"}
    try:
        if Path(mod.__file__).resolve() != path.resolve():
            return {"path": rel, "status": "FAIL", "detail": "import 到了别的同名模块（路径不符）"}
    except AttributeError:
        pass  # 命名空间包无 __file__，import 成功即认
    return {"path": rel, "status": "PASS", "detail": f"import ok（{mod.__name__}）"}


def _child_env() -> dict:
    env = dict(os.environ)
    for k in _STRIPPED_ENV:
        env.pop(k, None)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _check_test(rel: str) -> dict:
    """证明测试绑定：子进程实跑（unittest 直跑形，同 run_tests.py 组命令）。

    状态三值：PASS=实跑过；FAIL=在但红（破坏）；PENDING=未落地。绝对路径仅
    selftest 变异注入用（load_matrix 对真实矩阵强制仓内相对路径）。
    """
    path = Path(rel)
    if not path.is_absolute():
        path = REPO / rel
    if not path.is_file():
        return {"path": rel, "status": "PENDING", "detail": "文件不存在（预登记未落地）"}
    t0 = time.monotonic()
    try:
        proc = subprocess.run([sys.executable, str(path)], cwd=REPO,
                              env=_child_env(), timeout=TEST_TIMEOUT_S,
                              capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"path": rel, "status": "FAIL",
                "detail": f"超时（>{TEST_TIMEOUT_S}s）"}
    dt = round(time.monotonic() - t0, 2)
    tail = (proc.stdout + proc.stderr)[-_OUTPUT_TAIL_CHARS:]
    if proc.returncode != 0:
        return {"path": rel, "status": "FAIL", "returncode": proc.returncode,
                "duration_s": dt, "output_tail": tail,
                "detail": f"测试红（exit {proc.returncode}）"}
    return {"path": rel, "status": "PASS", "returncode": 0, "duration_s": dt,
            "output_tail": tail, "detail": f"通过（{dt}s）"}


def _registered_suites() -> set[str]:
    """eval.py 的套件注册面 = evals.SUITES ∪ 外部分发表（ast 读面不 import 脚本）。

    tools/eval.py import 有沙盒准备等副作用面，故外部分发表用 ast 摘
    _EXTERNAL_SUITE_MODULES 字面量键；evals 包本身 import 无副作用（measure
    侧早有先例）。摘不到 = fail-closed 抛错，不回空集放行。
    """
    sys.path.insert(0, str(REPO))
    try:
        from evals import SUITES  # noqa: E402
        names = set(SUITES.keys())
    finally:
        sys.path.pop(0)
    tree = ast.parse((HERE / "eval.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "_EXTERNAL_SUITE_MODULES":
                    if isinstance(node.value, ast.Dict):
                        names |= {k.value for k in node.value.keys
                                  if isinstance(k, ast.Constant) and isinstance(k.value, str)}
                        return names
    raise RuntimeError("tools/eval.py 的 _EXTERNAL_SUITE_MODULES 摘取失败（注册面读不到=不许放行）")


def _check_receipts(cmd: str, run_receipts: bool, suites: set[str]) -> dict:
    """receipts 命令绑定：注册面/形状核验；--run-receipts 才实跑 eval 类。"""
    out = {"command": cmd, "status": "FAIL", "detail": "", "executed": False,
           "returncode": None, "output_tail": ""}
    try:
        tokens = shlex.split(cmd)
    except ValueError as e:
        out["detail"] = f"命令无法分词：{e}"
        return out
    if len(tokens) < 2 or tokens[0] != "python":
        out["detail"] = "形状须为 python tools/<脚本> …（fail-closed：其它解释器拒收）"
        return out
    script = "/".join(Path(tokens[1]).parts)
    if script == "tools/compliance_audit.py":
        # 递归守卫：自证命令是它自己的 receipts，只核形状，绝不实跑自己。
        rest = tokens[2:]
        if rest and (len(rest) != 2 or rest[0] != "--out"):
            out["detail"] = "自证命令只许 python tools/compliance_audit.py [--out 路径]"
            return out
        out["status"], out["detail"] = "PASS", "自证命令（形状核验，递归守卫不实跑）"
        return out
    if script == "tools/eval.py":
        if "--suite" not in tokens:
            out["detail"] = "eval.py 回执命令须带 --suite（all 不许绑——绑定要可点名复跑）"
            return out
        i = tokens.index("--suite")
        # 畸形绑定行级 FAIL 不 crash（2026-11-18 评审必改）：`--suite` 无值 /
        # `--suite --json` 旗标顶位曾分别 IndexError 裸崩整场审计、被当套件名
        # 误报 PENDING——矩阵是 dossier 单源 JSON 人工可改，改坏一个字该给
        # 结构化失败（fail-closed 行级判定），不是 traceback。
        if i + 1 >= len(tokens) or not tokens[i + 1].strip() \
                or tokens[i + 1].startswith("-"):
            out["detail"] = "--suite 后须跟套件名（got %s）" % (
                repr(tokens[i + 1]) if i + 1 < len(tokens) else "<end-of-cmd>")
            return out
        val = tokens[i + 1]
        names = [n for n in val.split(",") if n]
        if not names:
            out["detail"] = "--suite 值为空（got %r）" % val
            return out
        bad = [n for n in names if n not in suites]
        if bad:
            # 套件未注册=回执面未落地（预登记），不算形状破坏；落地后翻绿。
            out["status"] = "PENDING"
            out["detail"] = (f"套件未注册：{bad}（注册面=evals.SUITES ∪ 外部分发表；"
                             "套件落地后本行才翻绿）")
            return out
        out["detail"] = f"套件已注册：{names}"
        if run_receipts:
            try:
                proc = subprocess.run([sys.executable, str(HERE / "eval.py"),
                                       "--suite", val], cwd=REPO,
                                      env=_child_env(), timeout=RECEIPTS_TIMEOUT_S,
                                      capture_output=True, text=True,
                                      encoding="utf-8", errors="replace")
            except subprocess.TimeoutExpired:
                out["detail"] += "；实跑超时"
                return out
            out["executed"] = True
            out["returncode"] = proc.returncode
            out["output_tail"] = (proc.stdout + proc.stderr)[-_OUTPUT_TAIL_CHARS:]
            if proc.returncode != 0:
                out["detail"] += f"；实跑红（exit {proc.returncode}）"
                return out
            out["detail"] += "；实跑通过"
        else:
            out["detail"] += "（注册面核验，未实跑——外审复跑用 --run-receipts）"
        out["status"] = "PASS"
        return out
    if script == "tools/bench.py":
        # bench 无段名注册面，形状不可机核 → fail-closed 拒收。bench 注册面
        # 落地后此处升级为注册核验（dossier §1 规约行同步）。
        out["detail"] = "bench 无段名注册面，形状不可机核（fail-closed 拒收）"
        return out
    out["detail"] = f"receipts 脚本不在允许面：{script}（只许 eval.py / compliance_audit.py）"
    return out


def _row_verdict(row: dict, bindings: list[list[dict]]) -> tuple[str, bool]:
    """行判定：landed 声明 + 绑定状态 → PASS / PENDING / FAIL。

    返回 (verdict, stale)。绑定红时：已声明行=FAIL（破坏必红）；预登记行降级
    PENDING（不算破坏，证据照录为观察项）。三绑定全绿但声明未落地 → PENDING
    + stale=True（矩阵声明滞后，请翻 landed，不自动放行成 PASS）。
    """
    landed = row["landed"]
    red = any(b["status"] == "FAIL" for g in bindings for b in g)
    if red:
        return ("FAIL", False) if landed else ("PENDING", False)
    pending = any(b["status"] == "PENDING" for g in bindings for b in g)
    if landed:
        return ("PASS", False) if not pending else ("PENDING", False)
    return ("PENDING", not pending)  # 三绑定全绿却声明未落地 = 声明滞后


def run_audit(matrix: dict, key: bytes, run_receipts: bool = False,
              dossier: Path | None = None) -> dict:
    """跑全矩阵审计并签名。返回报告 dict（--json/--out 落盘的是它的序列化）。

    key 由调用方经 _load_key 给（CLI 主路径与 selftest 各自持有钥，不二次读盘）；
    matrix 由 load_matrix 给（selftest 变异注入时直造 dict，绕 dossier 解析）。
    """
    suites = _registered_suites()
    _src = str(REPO / "src")
    if _src not in sys.path:
        sys.path.insert(0, _src)  # 模块 import 面（在 _registered_suites 之后插，不遮 evals）

    rows = []
    for row in matrix["controls"]:
        bindings = [[_check_module(rel) for rel in row["modules"]],
                    [_check_test(rel) for rel in row["tests"]],
                    [_check_receipts(cmd, run_receipts, suites)
                     for cmd in row["receipts"]]]
        verdict, stale = _row_verdict(row, bindings)
        rows.append({
            "id": row["id"], "slug": row["slug"], "title": row["title"],
            "gdpr": row["gdpr"], "iso27001": row["iso27001"],
            "landed": row["landed"],
            "modules": bindings[0], "tests": bindings[1],
            "receipts": bindings[2],
            "verdict": verdict, "stale_declaration": stale,
        })
    passed = sum(1 for r in rows if r["verdict"] == "PASS")
    pending = sum(1 for r in rows if r["verdict"] == "PENDING")
    failed = sum(1 for r in rows if r["verdict"] == "FAIL")
    report = {
        "kind": "compliance-audit-report",
        "matrix_version": matrix["compliance_matrix_version"],
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "repo": _git_meta(),
        "python": sys.version.split()[0],
        "receipts_executed": run_receipts,
        "dossier": ({"path": dossier.name,
                     "sha256": hashlib.sha256(dossier.read_bytes()).hexdigest()}
                    if dossier else {"path": None, "sha256": None}),
        "controls": rows,
        "summary": {"total": len(rows), "pass": passed,
                    "pending": pending, "fail": failed},
        # all_pass=全绿（自证达标，蓝图 §4⑯）；any_fail=任一已声明控制破坏
        # （变异验证的必红语义）。两者独立：pending 不挡 0 退出，只挡全绿。
        "all_pass": failed == 0 and pending == 0,
        "any_fail": failed > 0,
    }
    sign_report(report, key)
    return report


def audit(dossier: Path, key: bytes, run_receipts: bool = False) -> dict:
    """dossier 入口：解析矩阵（结构错抛 RuntimeError → exit 2）再审计。"""
    return run_audit(load_matrix(dossier), key, run_receipts, dossier=dossier)


# ── 签名（HMAC-SHA256 本地钥；威胁模型如实注记在 docstring 与 dossier §4）──────

def _canonical(report: dict) -> bytes:
    # integrity 与 signature 都在哈希体外：integrity 是对体的摘要，signature
    # 是对体的 HMAC——两块本身若进 canonical，验签侧就无从重算（首跑曾因此
    # 签名可验景假红，2026-11-18 修正）。
    payload = {k: v for k, v in report.items() if k not in ("signature", "integrity")}
    return json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")


def sign_report(report: dict, key: bytes) -> None:
    body = _canonical(report)
    report["integrity"] = {"canonical_sha256": hashlib.sha256(body).hexdigest()}
    report["signature"] = {"algo": "HMAC-SHA256", "key_id":
                           hashlib.sha256(key).hexdigest()[:16],
                           "value": hmac.new(key, body, hashlib.sha256).hexdigest()}


def verify_report(report: dict, key: bytes) -> tuple[bool, str]:
    """重算 canonical 对拍签名与完整性哈希。返回 (ok, 原因)。"""
    sig = report.get("signature")
    integ = report.get("integrity")
    if not isinstance(sig, dict) or not isinstance(integ, dict):
        return False, "报告缺 signature/integrity 块"
    body = _canonical(report)
    if integ.get("canonical_sha256") != hashlib.sha256(body).hexdigest():
        return False, "canonical_sha256 不匹配（报告内容被改）"
    expect = hmac.new(key, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig.get("value", ""), expect):
        return False, "HMAC 不匹配（签名无效或钥不符）"
    if sig.get("algo") != "HMAC-SHA256":
        return False, f"算法不符：{sig.get('algo')!r}"
    return True, "签名有效"


def _load_key(key_path: Path) -> bytes:
    """钥不存在则自动生成（32B hex）。data/ 已 gitignore，钥不入库。"""
    if key_path.is_file():
        return bytes.fromhex(key_path.read_text(encoding="utf-8").strip())
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    key_path.write_text(key.hex() + "\n", encoding="utf-8")
    return key


# ── 变异验证 --selftest（六景全临时区：绿/测试破坏/形状违约/PENDING/篡改/损坏）──

_SELFTEST_CONTROL = {
    "id": "ST-1", "slug": "selftest",
    "title": "自测控制行（绑定真实存在的衰减模块——绿景三绑定都须是真面）",
    "gdpr": ["Art.32(1)(d)"], "iso27001": ["A.8.16"], "landed": True,
    "modules": ["src/memory_ecology/decay.py"],
    "tests": ["tests/test_decay.py"],
    "receipts": ["python tools/eval.py --suite smoke"],
}


def _write_dossier(path: Path, matrix: dict) -> None:
    block = json.dumps(matrix, ensure_ascii=False, indent=2)
    path.write_text("# selftest dossier\n\n```json\n" + block + "\n```\n",
                    encoding="utf-8")


_FAILING_TEST = '''\
import unittest


class TestSelftestMutation(unittest.TestCase):
    def test_broken(self):
        self.fail("selftest 变异注入：故意红（证明已声明控制破坏必红）")


if __name__ == "__main__":
    unittest.main()
'''


def selftest() -> int:
    """变异验证：已声明控制破坏必红、报告被改必炸、矩阵损坏必 exit-2、
    预登记未落地不算破坏。全临时区（失败测试文件也写在临时区）。"""
    results: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, why: str = "") -> None:
        results.append((name, ok, why))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        key = bytes.fromhex(secrets.token_hex(32))

        base = {"compliance_matrix_version": 1, "issued": "selftest",
                "blueprint_ref": "selftest", "controls": [dict(_SELFTEST_CONTROL)]}

        # 景 1 绿：landed 行三绑定全真面（decay.py / test_decay.py / smoke 注册面）
        # → PASS + any_fail False + 签名可验
        d1 = tmp / "green.md"
        _write_dossier(d1, base)
        report = audit(d1, key)
        record("绿景：landed 行全绿", report["all_pass"] is True
               and report["controls"][0]["verdict"] == "PASS",
               f"summary={report['summary']}")
        ok, why = verify_report(json.loads(json.dumps(report)), key)
        record("绿景：签名可验", ok, why)
        green_report = json.loads(json.dumps(report))

        # 景 2 测试破坏必红：landed 行承证测试换成临时区一个必红的真测试文件
        # （绝对路径直注 matrix——load_matrix 对真实矩阵强制仓内相对路径）→ FAIL
        broken = tmp / "test_selftest_broken.py"
        broken.write_text(_FAILING_TEST, encoding="utf-8")
        m2 = json.loads(json.dumps(base))
        m2["controls"][0]["tests"] = [str(broken)]
        r2 = run_audit(m2, key)
        record("测试破坏必红（landed 行 FAIL）", r2["any_fail"] is True
               and r2["controls"][0]["verdict"] == "FAIL",
               f"verdict={r2['controls'][0]['verdict']}")

        # 景 3 形状违约必红：receipts 绑 bench（无注册面，fail-closed 拒收）→ FAIL
        m3 = json.loads(json.dumps(base))
        m3["controls"][0]["receipts"] = ["python tools/bench.py --only x"]
        r3 = run_audit(m3, key)
        record("形状违约必红（fail-closed）", r3["any_fail"] is True,
               f"verdict={r3['controls'][0]['verdict']}")

        # 景 4 PENDING 不算破坏：预登记行（landed=false）绑未落地文件 → PENDING，
        # any_fail False（普通档 exit 0），但 all_pass False（--strict 必红）
        m4 = json.loads(json.dumps(base))
        m4["controls"][0]["landed"] = False
        m4["controls"][0]["modules"] = ["src/memory_ecology/vault.py"]
        m4["controls"][0]["tests"] = ["tests/test_no_such_control_test.py"]
        r4 = run_audit(m4, key)
        record("PENDING 不算破坏（预登记行）", r4["any_fail"] is False
               and r4["all_pass"] is False
               and r4["controls"][0]["verdict"] == "PENDING",
               f"summary={r4['summary']}")

        # 景 5 报告篡改：绿报告改一个字节（正文不动签名）→ verify 必炸
        green_report["controls"][0]["title"] += "（被篡改）"
        ok, why = verify_report(green_report, key)
        record("报告篡改必炸", ok is False, why)

        # 景 6 矩阵损坏：dossier 无矩阵块 → load_matrix 必炸（exit 2 的来源）
        d6 = tmp / "corrupt.md"
        d6.write_text("# 没有矩阵块\n", encoding="utf-8")
        try:
            load_matrix(d6)
            record("矩阵损坏必炸", False, "load_matrix 竟未抛错")
        except RuntimeError as e:
            record("矩阵损坏必炸", True, str(e)[:80])

    print("== compliance_audit --selftest（变异验证，全临时区）==")
    for name, ok, why in results:
        print(f"  [{'OK' if ok else 'NG'}] {name}" + (f" —— {why}" if why else ""))
    all_ok = all(ok for _, ok, _ in results)
    print(f"结论：{'六景全过' if all_ok else '存在未过景'}")
    return 0 if all_ok else 1


# ── CLI ──────────────────────────────────────────────────────────────────────

def _print_summary(report: dict) -> None:
    print("=" * 68)
    print("记忆生态 · 合规自证审计（矩阵单源：docs/compliance-dossier.md §1）")
    print("=" * 68)
    print(f"commit: {report['repo']['commit'] or '?'}   dirty: {report['repo']['dirty']}")
    dossier_sha = report["dossier"]["sha256"]
    print(f"dossier sha256: {dossier_sha[:16]}…" if dossier_sha else "dossier: selftest 注入（无文件）")
    for row in report["controls"]:
        mark = {"PASS": "✓", "PENDING": "△", "FAIL": "✗"}[row["verdict"]]
        landed = "已落地" if row["landed"] else "预登记"
        print(f"[{mark}] {row['id']} {row['slug']}（{landed}）—— {row['title']}")
        for b in row["modules"]:
            print(f"     模块  {b['status']}  {b['path']}：{b['detail']}")
        for b in row["tests"]:
            print(f"     测试  {b['status']}  {b['path']}：{b['detail']}")
        for b in row["receipts"]:
            print(f"     回执  {b['status']}  {b['command']}：{b['detail']}")
        if row["stale_declaration"]:
            print("     ⚠ 三绑定全绿但声明未落地——矩阵声明滞后，请翻 landed")
    s = report["summary"]
    verdict = ("全绿（自证达标，报告已签名）" if report["all_pass"]
               else ("存在破坏（已声明控制红）" if report["any_fail"]
                     else "无破坏，预登记未收口"))
    print(f"结论：{s['pass']} 绿 / {s['pending']} 预登记 / {s['fail']} 破坏（共 {s['total']}）"
          f" —— {verdict}")


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="记忆生态 · 合规自证包审计器")
    ap.add_argument("--dossier", default=str(DOSSIER_DEFAULT),
                    help="控制矩阵所在 dossier（默认 docs/compliance-dossier.md）")
    ap.add_argument("--key", default=str(KEY_DEFAULT),
                    help="HMAC 钥文件（默认 data/compliance-audit.key，缺则自动生成）")
    ap.add_argument("--json", action="store_true", help="输出全量签名报告 JSON")
    ap.add_argument("--out", default=None, help="签名报告落盘路径")
    ap.add_argument("--strict", action="store_true",
                    help="收口闸门档：非全绿也判红（普通档 PENDING 不算破坏）")
    ap.add_argument("--run-receipts", action="store_true", dest="run_receipts",
                    help="实跑 eval 类 receipts 命令（重；默认只核注册面）")
    ap.add_argument("--verify", metavar="报告.json", default=None,
                    help="验一份已签报告（不重跑审计）")
    ap.add_argument("--selftest", action="store_true",
                    help="变异验证六景（全临时区，不动仓库）")
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    key = _load_key(Path(a.key))

    if a.verify:
        report = json.loads(Path(a.verify).read_text(encoding="utf-8"))
        ok, why = verify_report(report, key)
        print(f"verify {a.verify}: {'OK —— ' + why if ok else 'NG —— ' + why}")
        return 0 if ok else 1

    try:
        report = audit(Path(a.dossier), key, run_receipts=a.run_receipts)
    except RuntimeError as e:
        print(f"结构错（fail-closed，不猜）：{e}", file=sys.stderr)
        return 2

    blob = json.dumps(report, ensure_ascii=False, indent=2)
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(blob + "\n", encoding="utf-8")
        print(f"签名报告已落盘：{out}")
    if a.json:
        print(blob)
    else:
        _print_summary(report)
    # 普通档：无破坏即 0（预登记 PENDING 如实报数，不挡）——最小验证口径；
    # --strict 收口闸门档：全绿才 0（蓝图「全绿=自证达标」的把门位）。
    if a.strict:
        ok = report["all_pass"]
        if not ok:
            print("--strict：非全绿（预登记未收口或有破坏）", file=sys.stderr)
        return 0 if ok else 1
    return 0 if not report["any_fail"] else 1


if __name__ == "__main__":
    sys.exit(main())
