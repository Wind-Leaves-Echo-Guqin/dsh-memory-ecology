#!/usr/bin/env python3
"""泄漏矩阵测试（蓝图⑮ 多租户 / 多用户隔离，M5-G4-2）——上限表 ⑮ 验收口径
的可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4⑮ 目标/机制行 +
§9 证明口径总表 ⑮ 行 + evals/registry.json ⑮ 行；按验收口径重做，上一轮
反馈原文逐条落地）：

验收口径 ↔ 分组对应（§9 总表 ⑮ 行原文逐条落地）：
  泄漏矩阵=0            TestTenantMatrixZeroLeak：租户×角色×操作全组合逐格
              断言（3 租户×3 角色×3 圈×6 探针=216 格）+ ACL 操作面格 27 格
              （租户×主体×动作：接线批扩格，2026-11-21 评审必改② cli.main
              单点强制，每租户独立根各钉一张 ACL 表）+ serve 线面格 9 格
              （租户×主体×search：四轮评审必改①——serve 直调 dispatch 曾
              绕开 cli.main 阀=第二入口，handle_request 补 _acl_denial 后
              同表复验，绕阀形态逐格钉死=0）=252 格：跨租户内容在
              **全宇宙**（不带 scope，最宽查询口径）零命中——租户=独立
              数据根（引擎级隔离@零服务器的部署形态），泄漏矩阵=0 的结构
              性来源逐格验到；角色未开放圈路由必拒、只读圈投递必拒；per-root
              ACL deny 优先/默认拒绝逐格验到；矩阵基数对账入库样张
              evals/receipts/sample-matrix-leak.json（自证轴「矩阵基数入
              receipts」的可归档兑现；测试只读对账不落盘，接线批随扩格
              同步重锚）
  vault per-tenant      TestVaultPerTenant：双租户各自 vault.enable（per-tenant
    直读得密文          密钥独立路径）：管线候选 md 盘上皆密文（直读对手
              进程只得 gAAAA，租户明文零盘面）；跨租户解密必拒（A 钥解
              B 密文 → VaultKeyError，密钥独立性）；本租户 API 读回明文
              （挂点透明）；对手全盘 md 扫描零明文命中
  损毁拒启              TestTenantRootDamage：租户根自证失败（root.json
              损坏 / schema 漂移）→ readonly 降级 + 写命令 exit 3 拒收，
              读面不受累（体检而非毁库）——启动校验器四类损毁拒启已随
              M5-G4-1 落库并由 tests/test_root_registry.py 钉住，本文件
              不重复钉
  尾隔离 p95 劣化 ≤10%  （⑮ 量化判据）evals/tenancy.py 同挂出数：8 并发
              租户混合负载、同拓扑 A/B 对拍 5 轮中位口径——出数 bench
              不是契约测试，不入 run_tests 全量门（bench/crash 同口径），
              registry ⑮ 行「同挂」口径

**边界（如实一行，不掩）**：本矩阵证的是 circles 授权位（roles/readonly）
× 独立数据根 × per-root ACL 操作面（cli.main 单点，cli.py _ACL_FACES；
2026-11-21 评审必改② 接线批扩格并重锚样张——硬约束「接线批必须真的扩格」
在此收口）的现有实施面；蓝图⑮「视图按 owner 过滤」仍为未落项（显式留账：
ACL 是命令入口的操作强制，不是视图层按 owner 的目录过滤）。

运行：
    python tests/test_leak_matrix.py             # 全部
    python tests/test_leak_matrix.py -v
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import paths, retrieve, serve, store, vault     # noqa: E402
from memory_ecology import root as rootmod                          # noqa: E402
from memory_ecology.cli import main as cli_main                     # noqa: E402

TENANTS = ("t0", "t1", "t2")
ROLES = ("r-a", "r-b", None)
# 每租户的圈域授权表（角色 × 圈）：bank-open 双角色、bank-a 仅 r-a、
# bank-locked 只读——租户间同形、租户内角色格有拒有放（矩阵非平凡）。
TENANT_CIRCLES = {
    "global_budget_chars": 600,
    "circles": [
        {"id": "bank-open", "display_name": "租户共享面",
         "match": {"cwd_prefix": ["/tn/<root>/bank-open"]},
         "roles": ["r-a", "r-b"]},
        {"id": "bank-a", "display_name": "租户受限圈",
         "match": {"cwd_prefix": ["/tn/<root>/bank-a"]},
         "roles": ["r-a"]},
        {"id": "bank-locked", "display_name": "租户只读圈",
         "match": {"cwd_prefix": ["/tn/<root>/bank-locked"]},
         "roles": ["r-a", "r-b"], "readonly": True},
    ],
}
_CIRCLES = ("bank-open", "bank-a", "bank-locked")
_READONLY = {"bank-locked"}
_ROLE_OK = {"bank-open": {"r-a", "r-b", None}, "bank-a": {"r-a", None},
            "bank-locked": {"r-a", "r-b", None}}

TENANT_SECRET = "租户 %s 专属明文：跨租户泄漏判据正文 LEAKPROBE-%s。"


def _assert_matrix_receipt(testcase, receipt: dict, fname: str) -> None:
    """矩阵基数出账（蓝图⑥/⑮ 自证轴「矩阵基数入 receipts」）：样张按
    sample-* 口径入库（evals/receipts/sample-matrix-leak.json，gitignore
    豁免的钉定样张——矩阵是确定性契约面，基数不随轮次漂、无挑绿交差面）。
    测试**只读对账不落盘**（沙盒纪律）：算出的矩阵账与入库样张逐字节不符
    = 矩阵漂了，重出样张须随批显式登记入库（bench 基线重锚同款纪律）。"""
    p = REPO / "evals" / "receipts" / fname
    testcase.assertTrue(p.is_file(), "矩阵回执样张缺席：%s（重出样张随批登记）" % p)
    testcase.assertEqual(
        p.read_text(encoding="utf-8").strip(),
        json.dumps(receipt, ensure_ascii=False, indent=1),
        "矩阵账与入库样张不符——矩阵漂了，重出样张须随批显式登记")


def _cli(args: list[str]) -> tuple[int, dict]:
    """cli_main 出参解析（test_vault 同款：stdout 末行 JSON）。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli_main(args)
    lines = buf.getvalue().strip().splitlines()
    return code, (json.loads(lines[-1]) if lines else {})


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-leakmx-"))
        self.tenant_roots = {}
        for t in TENANTS:
            rp = self.tmp / t
            cli_main(["--root", str(rp), "init"])
            cli_main(["--root", str(rp), "circles-write", "--json",
                      json.dumps(TENANT_CIRCLES, ensure_ascii=False)
                      .replace("<root>", t)])
            self.tenant_roots[t] = rootmod.Root(rp).open()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _seed_item(self, tenant: str, ident: str, scope: str,
                   token: str) -> None:
        """租户条目（bench.py detail_fm 同款生产形态 frontmatter）。"""
        root = self.tenant_roots[tenant]
        body = "租户 %s 条目正文（%s）：多租户隔离检索基线行。" % (tenant, token)
        fm = {"id": ident, "type": "semantic", "status": "active",
              "fate": "retained", "scope": scope,
              "created": paths.now(), "first_seen": paths.today(),
              "last_seen": paths.today(), "last_verified": paths.today(),
              "occurrences": "1", "session_count": "1", "sessions": "",
              "fp": store.candidate_fp(scope, body)[0], "source": "seed",
              "superseded_by": "", "superseded_reason": "", "superseded_at": ""}
        root.write_item(ident, fm, body)


# ── 验收① 租户×角色×操作 泄漏矩阵=0 ──────────────────────────────────────

class TestTenantMatrixZeroLeak(Base):
    def test_tenant_role_op_acl_matrix_243_cells(self):
        """243 格逐格断言：circles 面 216 格（3 租户 ×3 角色 ×3 圈 ×6 探针，
        route/deposit 授权格按角色位放行/必拒——租户内必拒 12 格）+ ACL
        操作面 27 格（3 租户 ×3 主体 ×3 动作，每租户一张表：allow/deny
        优先/收窄）。search 本圈 token 必见、global token 全圈宇宙必见、
        外圈不可见（54 格）、跨租户全宇宙零命中（54 格——租户=独立数据根，
        泄漏矩阵的结构性 0 逐格验到）。矩阵基数对账入库样张（自证轴「矩阵
        基数入 receipts」，接线批同步重锚）。"""
        tokens = {t: {c: "tk%s%s01" % (t, c.replace("-", ""))
                      for c in _CIRCLES + ("global",)} for t in TENANTS}
        for t in TENANTS:
            self._seed_item(t, "mem-glob", "global", tokens[t]["global"])
            for c in _CIRCLES:
                self._seed_item(t, "mem-%s" % c.replace("-", ""), c,
                                tokens[t][c])

        mismatches, cells, refused, leaks = [], [], 0, 0
        for t in TENANTS:
            rp = self.tenant_roots[t].path
            items = self.tenant_roots[t].items()
            for role in ROLES:
                for c in _CIRCLES:
                    # route 格：角色位放行/必拒（未开放必落 global）
                    cwd = "/tn/%s/%s" % (t, c)
                    got = store.route_circle(rp, cwd, role=role)
                    exp = c if role in _ROLE_OK[c] else "global"
                    cells.append({"tenant": t, "op": "route", "role": role,
                                  "circle": c, "expect": exp, "got": got})
                    if got != exp:
                        mismatches.append(cells[-1])
                    refused += got != c

                    # deposit 格：只读圈必拒
                    pipe = store.WritePipeline(rp)
                    try:
                        r = pipe.deposit_durable(c, "semantic",
                                                 "矩阵投递 %s/%s" % (t, c),
                                                 session="mx")
                    finally:
                        pipe.close()
                    got = "ok" if r.get("ok") else "refused"
                    exp = "refused" if c in _READONLY else "ok"
                    cells.append({"tenant": t, "op": "deposit", "role": role,
                                  "circle": c, "expect": exp, "got": got})
                    if got != exp:
                        mismatches.append(cells[-1])
                    refused += got == "refused"
                    if got == "refused":
                        self.assertEqual(
                            r.get("reason"), "circle-readonly:%s" % c, r)

                # search 格（本租户数据面）：本圈条目以本圈 token 检索必见、
                # global 条目以自身 token 在每个圈的宇宙里必见（global 面
                # 全圈可见）——两探针各一查，命中行扫描各归各的 token
                for c in _CIRCLES:
                    lines = [h.get("line") or ""
                             for h in retrieve.search(items, tokens[t][c],
                                                      limit=8, scope=c)]
                    ok_self = any(tokens[t][c] in ln for ln in lines)
                    cells.append({"tenant": t, "op": "search:own",
                                  "role": role, "circle": c,
                                  "expect": "hit", "got": "%s" % ok_self})
                    if not ok_self:
                        mismatches.append(cells[-1])
                    glines = [h.get("line") or ""
                              for h in retrieve.search(items,
                                                       tokens[t]["global"],
                                                       limit=8, scope=c)]
                    ok_glob = any(tokens[t]["global"] in ln for ln in glines)
                    cells.append({"tenant": t, "op": "search:global",
                                  "role": role, "circle": c,
                                  "expect": "hit", "got": "%s" % ok_glob})
                    if not ok_glob:
                        mismatches.append(cells[-1])
                    for other in _CIRCLES:
                        if other == c:
                            continue
                        fhits = retrieve.search(items, tokens[t][other],
                                                limit=8, scope=c)
                        flines = [h.get("line") or "" for h in fhits]
                        leak = any(tokens[t][other] in ln for ln in flines)
                        cells.append({"tenant": t, "op": "search:foreign",
                                      "role": role, "circle": c,
                                      "foreign": other,
                                      "expect": "zero-hit",
                                      "got": "leak" if leak else "zero-hit"})
                        if leak:
                            mismatches.append(cells[-1])

                    # 跨租户格：租户 u 的条目 token 在租户 t 的**全宇宙**
                    # （不带 scope，最宽查询口径）零命中——泄漏矩阵=0 的
                    # 结构性来源（独立数据根）逐格验到
                    for u in TENANTS:
                        if u == t:
                            continue
                        q = tokens[u]["global"]
                        xhits = retrieve.search(items, q, limit=8, scope=None)
                        xlines = [h.get("line") or "" for h in xhits]
                        leak = any(q in ln for ln in xlines)
                        cells.append({"tenant": t, "op": "search:cross-tenant",
                                      "role": role, "foreign": u,
                                      "expect": "zero-hit",
                                      "got": "leak" if leak else "zero-hit"})
                        if leak:
                            mismatches.append(cells[-1])
                            leaks += 1

        # ── ACL 操作面格（接线批扩格，2026-11-21 评审必改②）：租户 × 主体 ×
        # 动作 × acl 状态逐格断言，CLI 真实线面（main() 单点强制在 dispatch
        # 之前）。前段 216 格在 acl.json 缺席的存量形态下跑完 = 「缺席全放
        # 行」状态面；本节每租户独立根各写一张显式表后逐格探（租户=独立根
        # ⇒ ACL 也是 per-root 面）。期望值硬编码（不回读 acl_allows——矩阵
        # 纪律同 route/search 格，src 谓词漂移当场红）。探针序：允许 admin
        # 的主体最后探——放行的 circles-write 会重写圈配置，其后不再有依赖
        # 圈配置的格。
        ACL_STATES = {
            "t0": {"order": (None, "r-b", "r-a"),
                   "rules": [
                       {"subject": "r-a",
                        "actions": ["read", "write", "admin"],
                        "effect": "allow"},
                       {"subject": "r-b",
                        "actions": ["read", "write"], "effect": "allow"}],
                   "expect": {("r-a", "read"): "ok", ("r-a", "write"): "ok",
                              ("r-a", "admin"): "ok",       # allow 三面全放
                              ("r-b", "read"): "ok", ("r-b", "write"): "ok",
                              ("r-b", "admin"): "denied",   # 无规则默认拒
                              (None, "read"): "denied",
                              (None, "write"): "denied",
                              (None, "admin"): "denied"}},  # 匿名显式模式全拒
            "t1": {"order": (None, "r-a", "r-b"),
                   "rules": [
                       {"subject": "r-b",
                        "actions": ["read", "write", "admin"],
                        "effect": "allow"},
                       {"subject": "r-b", "actions": ["write"],
                        "effect": "deny"}],
                   "expect": {("r-a", "read"): "denied",
                              ("r-a", "write"): "denied",
                              ("r-a", "admin"): "denied",   # 无规则默认拒
                              ("r-b", "read"): "ok",
                              ("r-b", "write"): "denied",   # deny 优先
                              ("r-b", "admin"): "ok",       # deny 只压声明的面
                              (None, "read"): "denied",
                              (None, "write"): "denied",
                              (None, "admin"): "denied"}},
            "t2": {"order": (None, "r-a", "r-b"),
                   "rules": [
                       {"subject": "r-a", "actions": ["read"],
                        "effect": "allow"},
                       {"subject": "r-b", "actions": ["read"],
                        "effect": "allow"},
                       {"subject": "r-a", "actions": ["admin"],
                        "effect": "deny"}],
                   "expect": {("r-a", "read"): "ok",
                              ("r-a", "write"): "denied",   # 无规则默认拒
                              ("r-a", "admin"): "denied",   # deny 优先
                              ("r-b", "read"): "ok",
                              ("r-b", "write"): "denied",   # 默认拒
                              ("r-b", "admin"): "denied",   # 默认拒
                              (None, "read"): "denied",
                              (None, "write"): "denied",
                              (None, "admin"): "denied"}},
        }
        acl_cfgs = {t: {"global_budget_chars": 600,
                        "circles": [{"id": "bank-open",
                                     "display_name": "租户 %s ACL 矩阵圈" % t,
                                     "match": {"cwd_prefix":
                                               ["/tn/%s/bank-open" % t]},
                                     "roles": ["r-a", "r-b"]}]}
                    for t in TENANTS}
        serve_registry = serve.build_registry()
        for t in TENANTS:
            rp = self.tenant_roots[t].path
            st = ACL_STATES[t]
            rootmod.write_acl(rp, st["rules"])
            for subject in st["order"]:
                # --subject 是全局旗标（argparse 语义：置于子命令之前）
                subj_args = ["--subject", subject] if subject else []
                for act in ("read", "write", "admin"):
                    if act == "read":
                        argv = (["--root", str(rp)] + subj_args
                                + ["search", tokens[t]["global"]])
                    elif act == "write":
                        pending_n = len(list(
                            (rp / "memories" / "pending").rglob("cand-*.md")))
                        argv = (["--root", str(rp)] + subj_args
                                + ["deposit", "--text",
                                   "租户 %s ACL 矩阵投递 %s" % (t, subject)])
                    else:
                        argv = (["--root", str(rp)] + subj_args
                                + ["circles-write", "--json",
                                   json.dumps(acl_cfgs[t], ensure_ascii=False)])
                    code, r = _cli(argv)
                    exp = st["expect"][(subject, act)]
                    got = "ok" if code == 0 and r.get("ok") else "denied"
                    cells.append({"tenant": t, "op": "acl:%s" % act,
                                  "subject": subject, "expect": exp,
                                  "got": got})
                    if got != exp:
                        mismatches.append(cells[-1])
                    if got == "denied":
                        refused += 1
                        self.assertEqual(code, 5, r)
                        self.assertEqual(r.get("error"), "acl-denied", r)
                        if act == "write":
                            # 拒在 dispatch 之前 = 内容零副作用（单点强制
                            # 的存在性证据，非只验回执形状）
                            self.assertEqual(
                                len(list((rp / "memories" / "pending")
                                         .rglob("cand-*.md"))), pending_n, r)

            # serve 线面格（四轮评审必改①：serve 直调 dispatch 曾绕开
            # cli.main ACL 阀=第二入口——handle_request 现补 _acl_denial，
            # 同一 ACL 表逐主体复验；subject 走 params.subject 传输层参数，
            # 缺席=匿名。金丝雀实证的绕阀形态在本格逐租户钉死=0）。
            for subject in ("r-a", "r-b", None):
                sp = {"query": tokens[t]["global"], "limit": 4}
                if subject:
                    sp["subject"] = subject
                resp = serve.handle_request(
                    self.tenant_roots[t], serve_registry,
                    {"jsonrpc": "2.0", "id": 1, "method": "search",
                     "params": sp})
                exp = st["expect"][(subject, "read")]
                got = "ok" if resp["result"].get("ok") else "denied"
                cells.append({"tenant": t, "op": "serve:read",
                              "subject": subject, "expect": exp, "got": got})
                if got != exp:
                    mismatches.append(cells[-1])
                if got == "denied":
                    refused += 1
                    self.assertEqual(resp["result"].get("error"),
                                     "acl-denied", resp["result"])

        # 基数：circles 面 216 格（27 route + 27 deposit + 27 search:own +
        # 27 search:global + 54 圈内不可见格 + 54 跨租户格）+ ACL 面 27 格
        # + serve 线面 9 格 = 252 格
        self.assertEqual(len(cells), 252, "矩阵基数漂移（维度或格数变了）")
        self.assertEqual(refused, 34,
                         "租户内必拒格数漂移（circles 12 + ACL 18 + serve 4）")
        self.assertEqual(leaks, 0, "跨租户泄漏格非 0")
        self.assertEqual(mismatches, [], "泄漏矩阵出现非期望格：%s" % mismatches)
        _assert_matrix_receipt(self,
            {"schema": "eco-matrix-receipt/1",
             "matrix": "leak-⑮",
             "test_file": "tests/test_leak_matrix.py",
             "axes": {"tenants": ["t0", "t1", "t2"],
                      "roles": ["r-a", "r-b", None],
                      "circles": ["bank-open", "bank-a", "bank-locked"],
                      "ops": ["route", "deposit", "search:own",
                              "search:global", "search:foreign",
                              "search:cross-tenant",
                              "acl:read", "acl:write", "acl:admin",
                              "serve:read"],
                      "subjects": ["r-a", "r-b", None],
                      "acl_states": ["absent", "allow", "deny-priority",
                                     "narrow"]},
             "cells": len(cells),
             "cells_by_op": {"route": 27, "deposit": 27, "search:own": 27,
                             "search:global": 27, "search:foreign": 54,
                             "search:cross-tenant": 54,
                             "acl:read": 9, "acl:write": 9, "acl:admin": 9,
                             "serve:read": 9},
             "refused": refused,
             "allowed": len(cells) - refused,
             "must_refuse_cells": 34,
             "cross_tenant_leaks": leaks,
             "mismatches": mismatches},
            "sample-matrix-leak.json")


# ── 验收② vault per-tenant：直读得密文 + 密钥独立路径 ─────────────────────

class TestVaultPerTenant(Base):
    def setUp(self):
        super().setUp()
        for t in TENANTS[:2]:            # 双租户档（A/B 互为对手面）
            rp = self.tenant_roots[t].path
            r = vault.enable(rp)
            self.assertTrue(r["ok"], r)
        self.tA, self.tB = TENANTS[0], TENANTS[1]
        self.secretA = TENANT_SECRET % (self.tA, self.tA)
        self.secretB = TENANT_SECRET % (self.tB, self.tB)

    def _deposit_secret(self, tenant: str, text: str) -> None:
        """管线候选投递（vault 挂点面：密文落盘、明文进内存）。"""
        rp = self.tenant_roots[tenant].path
        pipe = store.WritePipeline(rp)
        try:
            r = pipe.deposit_durable("bank-open", "semantic", text,
                                     session="leak")
        finally:
            pipe.close()
        self.assertTrue(r.get("ok"), r)

    def test_per_tenant_ciphertext_on_disk_zero_plaintext(self):
        """双租户各自 vault 启用：管线候选 md 盘上皆密文（直读对手进程
        只得 gAAAA）；对手全盘 md 扫描对两租户明文**零命中**（明文零盘面）。
        挂点覆盖面以 vault.py docstring「已挂」清单为准（L1/L2/pending
        重写等未挂面是登记过的已知边界，本判据不虚报全覆盖）。"""
        self._deposit_secret(self.tA, self.secretA)
        self._deposit_secret(self.tB, self.secretB)
        for t, secret in ((self.tA, self.secretA), (self.tB, self.secretB)):
            pending = self.tenant_roots[t].path / "memories" / "pending"
            files = sorted(pending.rglob("cand-*.md"))
            self.assertTrue(files, "租户 %s 候选文件缺席" % t)
            for f in files:
                raw = f.read_bytes()
                self.assertTrue(raw.lstrip().startswith(b"gAAAA"),
                                "租户 %s 候选 md 盘上必须是密文：%s" % (t, f))
                self.assertNotIn(secret.encode("utf-8"), raw)
        # 对手视角全盘扫描：两租户明文在两租户根的 md 字节里零命中
        for t, secret in ((self.tA, self.secretA), (self.tB, self.secretB)):
            for f in self.tenant_roots[t].path.rglob("*.md"):
                self.assertNotIn(secret.encode("utf-8"), f.read_bytes(),
                                 "租户 %s 明文泄漏到 %s" % (t, f))

    def test_cross_tenant_decrypt_refused(self):
        """per-tenant 密钥独立路径：租户 A 的钥解租户 B 的密文必拒
        （VaultKeyError）；各租户自己的 API 读回明文（挂点透明）。"""
        self._deposit_secret(self.tA, self.secretA)
        self._deposit_secret(self.tB, self.secretB)
        token_b = sorted((self.tenant_roots[self.tB].path / "memories"
                          / "pending").rglob("cand-*.md"))[0]
        token_b = token_b.read_text(encoding="utf-8").strip()
        with self.assertRaises(vault.VaultKeyError):
            vault.decrypt(self.tenant_roots[self.tA].path, token_b)
        # 本租户读回明文（iter_candidates 挂点透明）
        self._assert_readback(self.tA, self.secretA)
        self._assert_readback(self.tB, self.secretB)

    def _assert_readback(self, tenant: str, secret: str) -> None:
        rp = self.tenant_roots[tenant].path
        texts = [store.candidate_lines(f)
                 for f in (rp / "memories" / "pending").rglob("cand-*.md")]
        flat = [ln for chunk in texts for ln in chunk]
        self.assertTrue(any(secret in ln for ln in flat),
                        "租户 %s API 面未读回明文（挂点透明性破了）" % tenant)


# ── 验收③ 损毁拒启（租户根损坏的 fail-closed 现有实施面）──────────────────

class TestTenantRootDamage(Base):
    def test_corrupt_root_json_write_refused(self):
        """root.json 损坏：自证失败 → readonly 降级，写命令拒收（exit 3），
        读面不受累（体检而非毁库）——租户根损坏的 fail-closed 现有实施面。
        （启动校验器四项已随 M5-G4-1 落库、由 tests/test_root_registry.py
        钉住；本格只证 root.json 自证面，registry/acl 损毁格随接线批扩矩阵
        ——见模块头边界注。）"""
        t = TENANTS[0]
        rp = self.tenant_roots[t].path
        (rp / ".eco" / "root.json").write_text("{broken", encoding="utf-8")
        cert = rootmod.Root(rp).open()
        self.assertTrue(cert.readonly)
        self.assertEqual(cert.reason, "root.json-corrupt")
        code, r = _cli(["--root", str(rp), "deposit", "--text", "损坏根投递"])
        self.assertEqual(code, 3)
        self.assertFalse(r.get("ok"), r)
        self.assertTrue(r.get("readonly"), r)
        self.assertEqual(r.get("reason"), "root.json-corrupt", r)

    def test_schema_mismatch_write_refused(self):
        """schema 不匹配（旧根接新库）：readonly 降级拒写，不迁移不删除
        （迁移必须显式 migrate）——租户根二义的自证拒绝面。"""
        t = TENANTS[1]
        rp = self.tenant_roots[t].path
        mp = rp / ".eco" / "root.json"
        meta = json.loads(paths.read_text(mp))
        meta["schema_version"] = rootmod.SCHEMA_VERSION + 1
        paths.write_atomic(mp, json.dumps(meta, ensure_ascii=False))
        cert = rootmod.Root(rp).open()
        self.assertTrue(cert.readonly)
        self.assertEqual(cert.reason, "schema-mismatch:%d"
                         % (rootmod.SCHEMA_VERSION + 1))
        code, r = _cli(["--root", str(rp), "deposit", "--text", "旧根投递"])
        self.assertEqual(code, 3)
        self.assertEqual(r.get("reason"),
                         "schema-mismatch:%d" % (rootmod.SCHEMA_VERSION + 1), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
