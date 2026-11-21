#!/usr/bin/env python3
"""隔离矩阵测试（蓝图⑥ 多 agent/多会话记忆共享与隔离，M5-G4-2）——上限表 ⑥
验收口径的可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §4⑥ 目标/机制
行 + §9 证明口径总表 ⑥ 行 + evals/registry.json ⑥ 行；按验收口径重做，
上一轮反馈原文逐条落地）：

验收口径 ↔ 分组对应（§9 总表 ⑥ 行原文逐条落地）：
  矩阵零泄漏           TestMatrixZeroLeak：角色×圈×操作全组合逐格断言
              （3 角色×5 圈×6 探针=135 格，期望值硬编码在测试内——刻意不
              回读 store._role_allows / circle_readonly，src 谓词漂移时
              矩阵当场红）+ ACL 操作面格 9 格（主体×动作，接线批扩格，
              2026-11-21 评审必改②：cli.main 单点强制，期望值同样硬编码
              不回读 acl_allows）+ serve 线面格 3 格（四轮评审必改①：serve
              直调 dispatch 曾绕开 cli.main 阀=第二入口，handle_request 补
              _acl_denial 后同表复验）=147 格；矩阵基数对账入库样张
              evals/receipts/sample-matrix-isolation.json（蓝图⑥ 自证轴
              「矩阵基数入 receipts」的可归档兑现；测试只读对账不落盘，
              接线批随扩格同步重锚）
  混合根断言           TestMixedRoot：同一根内明文圈（共享面 detail/，盘上
              明文、API 可读）与加密圈（keyring per-item 密文载体
              memories/vault/）共存：明文圈可读 ∧ 加密圈直读得密文
              （fm+gAAAA body，明文零盘面），持钥方 API 读回明文
  capability 撤销即时生效  TestCapabilityRevoke：圈域授权位（roles）grant/
              revoke 走 circles-write 真实线面（ledger sys/circles.write
              事件在账），撤销后**第一次查询**即拒（撤销延迟 <1 查询，
              load_circles 每查询现读、无需失效广播）；加密 capability
              （per-item 密钥）shred 后第一次 open_item 即 shredded，
              gate4 tombstone（note 首缀 crypto-shred）在账、密文载体永留
  双 bank 并发不互扰     TestTwoBanksConcurrent：bank-a/bank-b 两圈域×各 2
              真进程并发投递（4 进程同时起步）：逐 bank 精确行数、零跨圈
              串行（圈专属 token 字节检出）、共享 circles.json 不被并发写
              破坏（真进程口径同 test_concurrency——线程共享 GIL/fd 测不出
              互踩类缺陷）
  损坏 fail-closed      TestCirclesDamageFailClosed：circles.json 损坏注入
              四类（非法 JSON/attachable 类型混淆/roles 畸形/单字符串容错
              形态）——崩溃不发生、授权面**绝不因损坏而扩权**（损坏宁可
              收窄，不许静默变授权）

各操作的门轴（如实注记，矩阵不假装角色门住数据面）：route=roles（会话
路由维）、search=scope 数据面（角色盲——同一查询结果不随角色变，矩阵里
逐角色重复是为「全组合」基数完整）、deposit=readonly（投递是显式指定圈的
用户动作）、attach=attachable（跨圈可见性的授权动作）。

**边界（如实一行，不掩）**：⑥ 机制行的 capability token 独立签发面与
per-circle 圈级加密未落库（显式留账）——本矩阵证的是 circles 授权位
roles/attachable/readonly × per-item keyring（⑯ 原语）× per-root ACL 操作面
（cli.main 单点，cli.py _ACL_FACES；2026-11-21 评审必改② 接线批扩格并重锚
样张）的现有实施面；蓝图⑮「视图按 owner 过滤」仍为未落项（显式留账）。
147 格与撤销判据不随机制批回退。

运行：
    python tests/test_isolation_matrix.py             # 全部
    python tests/test_isolation_matrix.py -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import keyring, paths, retrieve, serve, store   # noqa: E402
from memory_ecology import root as rootmod                          # noqa: E402
from memory_ecology.cli import main as cli_main                     # noqa: E402

# ── 矩阵维度（硬编码期望值的三维：角色 × 圈 × 操作）────────────────────

ROLES = ("r-a", "r-b", None)          # None = 不带 --role 的旧调用方
CIRCLES = ("bank-open", "bank-a", "bank-b", "bank-locked", "bank-vault")
OPS = ("route", "search", "deposit", "attach")

CIRCLE_CWD = {c: "/mx/%s" % c for c in CIRCLES}

# 圈声明（写侧经 save_circles 校验落盘；授权语义的字面清单）
MATRIX_CIRCLES_CFG = {
    "global_budget_chars": 600,
    "circles": [
        {"id": "bank-open", "display_name": "共享面·全角色",
         "match": {"cwd_prefix": [CIRCLE_CWD["bank-open"]]},
         "roles": ["r-a", "r-b"]},
        {"id": "bank-a", "display_name": "共享面·仅 r-a",
         "match": {"cwd_prefix": [CIRCLE_CWD["bank-a"]]},
         "roles": ["r-a"]},
        {"id": "bank-b", "display_name": "共享面·仅 r-b",
         "match": {"cwd_prefix": [CIRCLE_CWD["bank-b"]]},
         "roles": ["r-b"]},
        {"id": "bank-locked", "display_name": "只读 bank",
         "match": {"cwd_prefix": [CIRCLE_CWD["bank-locked"]]},
         "roles": ["r-a", "r-b"], "readonly": True},
        {"id": "bank-vault", "display_name": "加密圈（只写不可挂）",
         "match": {"cwd_prefix": [CIRCLE_CWD["bank-vault"]]},
         "roles": ["r-a", "r-b"], "attachable": False},
    ],
}

# 每圈授权角色集 + 各操作的门谓词（测试文件自持的字面期望值单源）
_ROLE_OK = {"bank-open": {"r-a", "r-b", None}, "bank-a": {"r-a", None},
            "bank-b": {"r-b", None}, "bank-locked": {"r-a", "r-b", None},
            "bank-vault": {"r-a", "r-b", None}}
_READONLY = {"bank-locked"}
_NOT_ATTACHABLE = {"bank-vault"}
_DECLARED = set(CIRCLES)              # 未声明圈（undeclared-x）单独一行钉


def _expect_route(role, circle):
    """route 期望：角色开放的圈才可被路由，否则回落 global（_role_allows
    语义的字面复述：None 不感知 roles 维、空缺=全角色开放）。"""
    return circle if role in _ROLE_OK[circle] else "global"


def _expect_deposit(circle):
    return "ok" if circle not in _READONLY else "refused"


def _expect_attach(circle):
    return "refused" if circle in _NOT_ATTACHABLE else "ok"


SECRET_TEXT = "加密圈条目正文明文（keyring 密封）：ZIJITOKEN-9f2e。" \
              "泄漏判据：这行明文绝不出现在盘上字节。"


def _cli(args: list[str]) -> tuple[int, dict]:
    """cli_main 出参解析（test_vault 同款：stdout 末行 JSON）。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = cli_main(args)
    lines = buf.getvalue().strip().splitlines()
    return code, (json.loads(lines[-1]) if lines else {})


def _assert_matrix_receipt(testcase, receipt: dict, fname: str) -> None:
    """矩阵基数出账（蓝图⑥ 自证轴「矩阵基数入 receipts」）：样张按 sample-*
    口径入库（evals/receipts/sample-matrix-isolation.json，gitignore 豁免的
    钉定样张——矩阵是确定性契约面，基数不随轮次漂、无挑绿交差面）。测试
    **只读对账不落盘**（沙盒纪律）：算出的矩阵账与入库样张逐字节不符 =
    矩阵漂了，重出样张须随批显式登记入库（bench 基线重锚同款纪律）。"""
    p = REPO / "evals" / "receipts" / fname
    testcase.assertTrue(p.is_file(), "矩阵回执样张缺席：%s（重出样张随批登记）" % p)
    testcase.assertEqual(
        p.read_text(encoding="utf-8").strip(),
        json.dumps(receipt, ensure_ascii=False, indent=1),
        "矩阵账与入库样张不符——矩阵漂了，重出样张须随批显式登记")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-isolmx-"))
        self.root_path = self.tmp / "root"
        cli_main(["--root", str(self.root_path), "init"])
        cli_main(["--root", str(self.root_path), "circles-write",
                  "--json", json.dumps(MATRIX_CIRCLES_CFG, ensure_ascii=False)])
        self.root = rootmod.Root(self.root_path).open()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _seed_item(self, ident: str, scope: str, token: str) -> None:
        """detail 条目（bench.py detail_fm 同款生产形态 frontmatter）。"""
        body = "%s 圈域条目正文（%s）：多 agent 共享与隔离的检索基线行。" % (
            scope, token)
        fm = {"id": ident, "type": "semantic", "status": "active",
              "fate": "retained", "scope": scope,
              "created": paths.now(), "first_seen": paths.today(),
              "last_seen": paths.today(), "last_verified": paths.today(),
              "occurrences": "1", "session_count": "1", "sessions": "",
              "fp": store.candidate_fp(scope, body)[0], "source": "seed",
              "superseded_by": "", "superseded_reason": "", "superseded_at": ""}
        self.root.write_item(ident, fm, body)


# ── 验收① 矩阵零泄漏：角色×圈×操作 全组合逐格必拒 ─────────────────────────

class TestMatrixZeroLeak(Base):
    def test_role_circle_op_acl_matrix_144_cells(self):
        """147 格逐格断言，硬编码期望值对真实实施面：circles 面 135 格
        （必拒 68，含外圈零命中 60）+ ACL 操作面 9 格（主体×动作，接线批
        扩格）+ serve 线面 3 格（四轮评审必改①）。search 维的数据面判据：scope=C 下本圈 token 与 global token
        各自必见（命中格 30），任一外圈 token 零命中（60 格）。矩阵基数
        对账入库样张（自证轴「矩阵基数入 receipts」口径）。"""
        # 数据面语料：每圈一条（token 唯一）+ global 一条
        tokens = {c: "tok%s01" % c.replace("-", "") for c in CIRCLES}
        tokens["global"] = "tokglob00"
        self._seed_item("mem-glob", "global", tokens["global"])
        for c in CIRCLES:
            self._seed_item("mem-%s" % c.replace("-", ""), c, tokens[c])
        items = self.root.items()

        mismatches, cells, refused = [], [], 0
        for role in ROLES:
            for circle in CIRCLES:
                # route 格：命中的 cwd 前缀属本圈，角色未开放必落 global
                got = store.route_circle(self.root_path, CIRCLE_CWD[circle],
                                         role=role)
                exp = _expect_route(role, circle)
                cells.append({"op": "route", "role": role, "circle": circle,
                              "expect": exp, "got": got})
                if got != exp:
                    mismatches.append(cells[-1])
                refused += got != circle

                # search 格：本圈 token 必见（scope=C 回 C+global）、global
                # token 在每圈宇宙必见（两探针各一查——同一查询只匹配含其
                # 词面的条目，两判据不可并作一查）；外圈 token 必零命中
                # （跨圈内容必拒——泄漏矩阵的读侧 0）
                lines = [h.get("line") or ""
                         for h in retrieve.search(items, tokens[circle],
                                                  limit=8, scope=circle)]
                ok_self = any(tokens[circle] in ln for ln in lines)
                cells.append({"op": "search:own", "role": role,
                              "circle": circle, "expect": "hit",
                              "got": "hit" if ok_self else "miss"})
                if not ok_self:
                    mismatches.append(cells[-1])
                glines = [h.get("line") or ""
                          for h in retrieve.search(items, tokens["global"],
                                                   limit=8, scope=circle)]
                ok_glob = any(tokens["global"] in ln for ln in glines)
                cells.append({"op": "search:global", "role": role,
                              "circle": circle, "expect": "hit",
                              "got": "hit" if ok_glob else "miss"})
                if not ok_glob:
                    mismatches.append(cells[-1])
                for other in CIRCLES:
                    if other == circle:
                        continue
                    fhits = retrieve.search(items, tokens[other], limit=8,
                                            scope=circle)
                    flines = [h.get("line") or "" for h in fhits]
                    leak = any(tokens[other] in ln for ln in flines)
                    cells.append({"op": "search:foreign", "role": role,
                                  "circle": circle, "foreign": other,
                                  "expect": "zero-hit",
                                  "got": "leak" if leak else "zero-hit"})
                    if leak:
                        mismatches.append(cells[-1])
                    if not leak:
                        refused += 1

                # deposit 格：只读圈必拒（readonly 门轴，见模块头如实注记）
                pipe = store.WritePipeline(self.root_path)
                try:
                    r = pipe.deposit_durable(circle, "semantic",
                                             "矩阵投递 %s/%s" % (role, circle),
                                             session="mx")
                finally:
                    pipe.close()
                exp = _expect_deposit(circle)
                got = "ok" if r.get("ok") else "refused"
                cells.append({"op": "deposit", "role": role,
                              "circle": circle, "expect": exp, "got": got})
                if got != exp:
                    mismatches.append(cells[-1])
                if got == "refused":
                    refused += 1
                    self.assertEqual(r.get("reason"),
                                     "circle-readonly:%s" % circle, r)

                # attach 格：不可挂圈必拒（未声明圈单独钉在
                # test_undeclared_circle_attach_refused）
                code, r = _cli(["--root", str(self.root_path),
                                "circle-attach", "--circle", circle])
                exp = _expect_attach(circle)
                got = "ok" if r.get("ok") else "refused"
                cells.append({"op": "attach", "role": role,
                              "circle": circle, "expect": exp, "got": got})
                if got != exp:
                    mismatches.append(cells[-1])
                if got == "refused":
                    refused += 1
                    self.assertEqual(r.get("error"), "not-attachable", r)
                else:
                    # 只读圈挂载合法：回执如实带 readonly 旗标（授权不缩水）
                    self.assertEqual(r.get("readonly"),
                                     circle in _READONLY, r)

        # ── ACL 操作面格（接线批扩格，2026-11-21 评审必改②）：主体 × 动作
        # 逐格断言，CLI 真实线面（main() 单点强制在 dispatch 之前）。期望值
        # 硬编码（不回读 acl_allows——src 谓词漂移时矩阵当场红，矩阵纪律同
        # route/search 格）。前段 135 格在 acl.json 缺席的存量形态下跑完 =
        # 「缺席全放行」状态面（216 格口径的向后兼容档）；本节写显式表后探
        # 「deny 优先 / 默认拒绝」。
        rootmod.write_acl(self.root_path, [
            {"subject": "r-a", "actions": ["read", "write", "admin"],
             "effect": "allow"},
            {"subject": "r-b", "actions": ["read"], "effect": "allow"},
            {"subject": "r-b", "actions": ["write"], "effect": "deny"},
        ])
        acl_expect = {                        # 硬编码字面（acl_allows 语义）
            ("r-a", "read"): "ok", ("r-a", "write"): "ok",
            ("r-a", "admin"): "ok",           # allow 三面全放
            ("r-b", "read"): "ok", ("r-b", "write"): "denied",
            ("r-b", "admin"): "denied",       # deny 只压它声明的面 + 默认拒
            (None, "read"): "denied", (None, "write"): "denied",
            (None, "admin"): "denied",        # 显式模式下匿名全拒
        }
        acl_cfg = {"global_budget_chars": 600,
                   "circles": [{"id": "bank-open", "display_name": "ACL 矩阵圈",
                                "match": {"cwd_prefix": ["/mx/bank-open"]},
                                "roles": ["r-a", "r-b"]}]}
        # 探针序：允许 admin 的主体（r-a）最后探——放行的 circles-write 会
        # 重写圈配置，其后不再有依赖圈配置的格。
        for subject in ("r-b", None, "r-a"):
            # --subject 是全局旗标（argparse 语义：置于子命令之前）——与
            # --root 同层，help 文本已注明位置约定。
            subj_args = ["--subject", subject] if subject else []
            for act in ("read", "write", "admin"):
                if act == "read":
                    argv = (["--root", str(self.root_path)] + subj_args
                            + ["search", tokens["global"]])
                elif act == "write":
                    pending_n = len(list(
                        (self.root_path / "memories" / "pending")
                        .rglob("cand-*.md")))
                    argv = (["--root", str(self.root_path)] + subj_args
                            + ["deposit", "--text", "ACL 矩阵投递 %s" % subject])
                else:
                    argv = (["--root", str(self.root_path)] + subj_args
                            + ["circles-write", "--json",
                               json.dumps(acl_cfg, ensure_ascii=False)])
                code, r = _cli(argv)
                exp = acl_expect[(subject, act)]
                got = "ok" if code == 0 and r.get("ok") else "denied"
                cells.append({"op": "acl:%s" % act, "subject": subject,
                              "expect": exp, "got": got})
                if got != exp:
                    mismatches.append(cells[-1])
                if got == "denied":
                    refused += 1
                    self.assertEqual(code, 5, r)
                    self.assertEqual(r.get("error"), "acl-denied", r)
                    if act == "write":
                        # 拒在 dispatch 之前 = 内容零副作用：拒收格不得新增
                        # 候选文件（单点强制的存在性证据，非只验回执形状）。
                        self.assertEqual(
                            len(list((self.root_path / "memories" / "pending")
                                     .rglob("cand-*.md"))), pending_n, r)

        # serve 线面格（四轮评审必改①：serve 直调 dispatch 曾绕开 cli.main
        # ACL 阀=第二入口——handle_request 现补 _acl_denial，同一 ACL 表
        # 逐主体复验；subject 走 params.subject 传输层参数，缺席=匿名）。
        serve_registry = serve.build_registry()
        for subject in ("r-a", "r-b", None):
            sp = {"query": tokens["global"], "limit": 4}
            if subject:
                sp["subject"] = subject
            resp = serve.handle_request(
                self.root, serve_registry,
                {"jsonrpc": "2.0", "id": 1, "method": "search",
                 "params": sp})
            exp = acl_expect[(subject, "read")]
            got = "ok" if resp["result"].get("ok") else "denied"
            cells.append({"op": "serve:read", "subject": subject,
                          "expect": exp, "got": got})
            if got != exp:
                mismatches.append(cells[-1])
            if got == "denied":
                refused += 1
                self.assertEqual(resp["result"].get("error"),
                                 "acl-denied", resp["result"])

        # 全组合基数：147 格（circles 面 135：route/deposit/attach 各 15 +
        # search 90 = 本圈/global 两探针 30 + 外圈零命中 60；ACL 面 9 + serve
        # 线面 3）
        self.assertEqual(len(cells), 147, "矩阵基数漂移（维度或格数变了）")
        self.assertEqual(refused, 74,
                         "必拒格数漂移：矩阵判据「全组合必拒」的覆盖面变了")
        self.assertEqual(mismatches, [], "泄漏矩阵出现非期望格：%s" % mismatches)
        _assert_matrix_receipt(self,
            {"schema": "eco-matrix-receipt/1",
             "matrix": "isolation-⑥",
             "test_file": "tests/test_isolation_matrix.py",
             "axes": {"roles": ["r-a", "r-b", None],
                      "circles": ["bank-open", "bank-a", "bank-b",
                                  "bank-locked", "bank-vault"],
                      "ops": ["route", "search:own", "search:global",
                              "search:foreign", "deposit", "attach",
                              "acl:read", "acl:write", "acl:admin",
                              "serve:read"],
                      "subjects": ["r-a", "r-b", None],
                      "acl_states": ["absent", "explicit"]},
             "cells": len(cells),
             "cells_by_op": {"route": 15, "search:own": 15,
                             "search:global": 15, "search:foreign": 60,
                             "deposit": 15, "attach": 15,
                             "acl:read": 3, "acl:write": 3, "acl:admin": 3,
                             "serve:read": 3},
             "refused": refused,
             "allowed": len(cells) - refused,
             "must_refuse_cells": 74,
             "mismatches": mismatches},
            "sample-matrix-isolation.json")

    def test_undeclared_circle_attach_refused(self):
        """未声明圈挂载必拒（没声明就不猜）——矩阵外的负样本行。"""
        code, r = _cli(["--root", str(self.root_path), "circle-attach",
                        "--circle", "undeclared-x"])
        self.assertEqual(code, 5)
        self.assertEqual(r.get("error"), "undeclared-circle", r)

    def test_role_none_is_byte_compatible(self):
        """role=None（不带 --role 的旧调用方）不感知 roles 维——3.4.x 兼容
        硬要求的钉子：全部圈照常路由（sa golden 语义零漂移）。"""
        for c in CIRCLES:
            self.assertEqual(store.route_circle(self.root_path,
                                                CIRCLE_CWD[c], role=None), c)


# ── 验收② 混合根：明文圈可读 ∧ 加密圈直读得密文 ─────────────────────────

class TestMixedRoot(Base):
    def test_mixed_root_plaintext_and_ciphertext_coexist(self):
        """同一根内共享面（detail/ 明文条目）与隔离面（keyring per-item
        密文载体）共存：明文圈盘上明文、API 可读；加密圈盘上 fm+gAAAA
        密文、明文绝不在盘上字节，持钥方 API 读回明文。"""
        # 共享面：明文圈条目（bank-open 圈）
        self._seed_item("mem-shared-1", "bank-open", "sharedtoken01")
        plain_f = self.root_path / "memories" / "detail" / "mem-shared-1.md"
        raw_plain = plain_f.read_bytes()
        self.assertTrue(raw_plain.lstrip().startswith(b"---"),
                        "共享面盘上必须是明文 frontmatter")
        self.assertIn("sharedtoken01".encode(), raw_plain)
        it = self.root.item("mem-shared-1")
        self.assertIsNotNone(it)
        self.assertIn("sharedtoken01", it["body"])

        # 隔离面：加密圈条目（keyring per-item 密封）
        r = keyring.seal(self.root_path, "mem-secret-1", SECRET_TEXT)
        self.assertTrue(r["ok"], r)
        cipher_f = keyring.vault_path(self.root_path, "mem-secret-1")
        raw_cipher = cipher_f.read_bytes()
        self.assertTrue(raw_cipher.lstrip().startswith(b"---"),
                        "keyring 载体是 fm 包裹 + gAAAA body 形态")
        self.assertIn(b"gAAAA", raw_cipher, "盘上必须是密文")
        self.assertNotIn(b"ZIJITOKEN-9f2e", raw_cipher,
                         "明文出现在盘上字节 = 泄漏矩阵非 0")
        # 直读面收口：明文既不在共享面文件也不在密文载体
        for f in (self.root_path / "memories").rglob("*.md"):
            self.assertNotIn(b"ZIJITOKEN-9f2e", f.read_bytes(),
                             "加密圈明文泄漏到 %s" % f)
        # 持钥方 API 读回明文（capability 在手 = 可读）
        o = keyring.open_item(self.root_path, "mem-secret-1")
        self.assertTrue(o["ok"], o)
        self.assertEqual(o["body"], SECRET_TEXT)
        # 混合根成立：两真相面在同一根内共存
        self.assertTrue(plain_f.is_file() and cipher_f.is_file())


# ── 验收③ capability 撤销即时生效（圈域授权位 + per-item 密钥两面）────────

class TestCapabilityRevoke(Base):
    def test_circle_role_revoke_immediate(self):
        """圈域 capability（roles 授权位）：grant → r-b 可路由；revoke 走
        circles-write 真实线面（ledger circles.write 事件在账）→ **第一次
        查询**即拒（撤销延迟 <1 查询，蓝图⑥ 自证轴定义字面判据）。"""
        grant = {"global_budget_chars": 600,
                 "circles": [{"id": "bank-a",
                              "match": {"cwd_prefix": ["/mx/bank-a"]},
                              "roles": ["r-a", "r-b"]}]}
        code, r = _cli(["--root", str(self.root_path), "circles-write",
                        "--json", json.dumps(grant, ensure_ascii=False)])
        self.assertEqual(code, 0, r)
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a",
                                            role="r-b"), "bank-a")
        # revoke：授权位收回（同一线面，事件照落账）
        revoke = {"global_budget_chars": 600,
                  "circles": [{"id": "bank-a",
                               "match": {"cwd_prefix": ["/mx/bank-a"]},
                               "roles": ["r-a"]}]}
        code, r = _cli(["--root", str(self.root_path), "circles-write",
                        "--json", json.dumps(revoke, ensure_ascii=False)])
        self.assertEqual(code, 0, r)
        # 撤销即时生效：同进程内第一次 route 查询已拒（load_circles 每查询
        # 现读——撤销不需要任何失效广播，延迟恒 <1 查询）
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a",
                                            role="r-b"), "global")
        # grant/revoke 全走账本事件：sys/circles.write 两行在账
        conn = self.root.connect_ro()
        try:
            n = conn.execute(
                "SELECT count(*) FROM ledger_events "
                "WHERE gate='sys' AND action='circles.write'").fetchone()[0]
        finally:
            conn.close()
        self.assertGreaterEqual(n, 2, "grant/revoke 未落账本事件")

    def test_key_capability_shred_immediate(self):
        """加密 capability（per-item 密钥）：shred = 销毁该条密钥——第一次
        open_item 即 shredded（撤销即时生效），tombstone（gate4 archive +
        note 首缀 crypto-shred）在账，密文载体永留（V3 红线不动）。"""
        r = keyring.seal(self.root_path, "mem-cap-1", SECRET_TEXT)
        self.assertTrue(r["ok"], r)
        self.assertTrue(keyring.open_item(self.root_path, "mem-cap-1")["ok"])
        s = keyring.shred(self.root_path, "mem-cap-1", reason="撤销演练")
        self.assertTrue(s["ok"], s)
        o = keyring.open_item(self.root_path, "mem-cap-1")
        self.assertEqual(o.get("error"), "shredded",
                         "撤销后第一次读必须即拒（shredded）：%s" % o)
        self.assertTrue(keyring.shredded(self.root_path, "mem-cap-1"))
        # 账面 tombstone 在；密文载体在（密文永留，密钥已销 = 数学上不可解）
        conn = self.root.connect_ro()
        try:
            row = conn.execute(
                "SELECT count(*) FROM ledger_events WHERE gate='gate4' AND "
                "action='archive' AND subject_id='mem-cap-1' AND "
                "note LIKE 'crypto-shred %'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(row, 1, "tombstone 未落账")
        self.assertTrue(keyring.vault_path(self.root_path, "mem-cap-1")
                        .is_file())


# ── 验收④ 双 bank 并发写互不干扰 ─────────────────────────────────────────

class TestTwoBanksConcurrent(Base):
    def test_two_bank_concurrent_deposit_no_interference(self):
        """bank-a / bank-b 两圈域 ×各 2 真进程并发投递（4 进程同时起步）：
        逐 bank 精确 12 行、零跨圈串行（圈专属 token bax/bbx 字节检出）、
        行形全部可解析、共享 circles.json 不被并发写破坏。真进程口径同
        test_concurrency（线程共享 fd/GIL 测不出探针互踩类缺陷）。"""
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
        env.pop("MEMORY_ECOLOGY_ROOT", None)
        procs = []
        for bank, tok in (("bank-a", "bax"), ("bank-b", "bbx")):
            for wid in ("a1", "a2") if bank == "bank-a" else ("b1", "b2"):
                code = (
                    "import sys\n"
                    "sys.path.insert(0, %r)\n"
                    "from memory_ecology.cli import main\n"
                    "ok = 0\n"
                    "for j in range(6):\n"
                    "    rc = main(['--root', %r, 'deposit', '--scope', %r,\n"
                    "               '--session', 'w%s',\n"
                    "               '--text', '并发条目 %s w%s-' + str(j)\n"
                    "                        + '：互不干扰判据正文'])\n"
                    "    ok += 1 if rc == 0 else 0\n"
                    "print(ok)\n"
                    % (str(REPO / "src"), str(self.root_path), bank,
                       wid, tok, wid))
                procs.append((bank, tok, subprocess.Popen(
                    [sys.executable, "-c", code],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, encoding="utf-8", errors="replace", env=env)))
        for _bank, _tok, p in procs:
            out, err = p.communicate(timeout=180)
            self.assertEqual(p.returncode, 0,
                             "并发 worker 非零退出：%s" % (err or out)[-300:])

        banks = {"bank-a": "bax", "bank-b": "bbx"}
        # 圈专属 token 在投递文案里（跨圈串行即可字节检出）
        for bank, own in banks.items():
            other = banks["bank-b" if bank == "bank-a" else "bank-a"]
            folder = self.root_path / "memories" / "pending" / bank
            files = sorted(folder.glob("cand-*.md"))
            self.assertEqual(len(files), 2, "%s 应恰 2 个会话文件" % bank)
            lines = []
            for f in files:
                parsed = store.candidate_lines(f)
                self.assertEqual(len(parsed), 6,
                                 "%s/%s 行数漂移（丢写/重写）" % (bank, f.name))
                lines.extend(parsed)
            self.assertEqual(len(lines), 12, "%s 精确 12 行" % bank)
            self.assertTrue(all(own in ln for ln in lines),
                            "%s 出现非本圈行：%s" % (bank, lines))
            self.assertTrue(all(other not in ln for ln in lines),
                            "%s 被另一 bank 串行污染" % bank)
        # 共享配置面不被并发破坏：5 圈声明原样在（圈预算/授权位零漂移）
        cfg = store.load_circles(self.root_path)
        self.assertEqual(len(cfg.get("circles", [])), 5)
        self.assertEqual({c["id"] for c in cfg["circles"]}, set(CIRCLES))


# ── 验收⑤ circles.json 损坏注入 fail-closed ─────────────────────────────

class TestCirclesDamageFailClosed(Base):
    def _write_circles_raw(self, text: str) -> None:
        (self.root_path / "circles.json").write_text(text, encoding="utf-8")

    def test_corrupt_json_never_crashes_never_widens(self):
        """非法 JSON：load_circles 报 error:corrupt 且圈集为空——路由回落
        global（绝不猜一个错圈）、挂载按未声明拒绝（损坏绝不变成授权）。"""
        self._write_circles_raw("{circles: [坏掉的")
        cfg = store.load_circles(self.root_path)
        self.assertEqual(cfg.get("error"), "corrupt")
        self.assertEqual(cfg.get("circles"), [])
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a"),
                         "global")
        code, r = _cli(["--root", str(self.root_path), "circle-attach",
                        "--circle", "bank-a"])
        self.assertEqual(code, 5)
        self.assertEqual(r.get("error"), "undeclared-circle", r)

    def test_attachable_type_confusion_fails_closed(self):
        """attachable 类型混淆（字符串 "true"/数字 1）：读侧严格归一为
        **不可挂**——模糊形态不能变成挂载授权（手改文件绕过写侧校验的
        通道也堵死）。"""
        self._write_circles_raw(json.dumps({
            "circles": [{"id": "bank-a", "attachable": "true"}]},
            ensure_ascii=False))
        cfg = store.load_circles(self.root_path)
        self.assertFalse(cfg["circles"][0]["attachable"])
        code, r = _cli(["--root", str(self.root_path), "circle-attach",
                        "--circle", "bank-a"])
        self.assertEqual(code, 5)
        self.assertEqual(r.get("error"), "not-attachable", r)

    def test_malformed_roles_fails_closed(self):
        """roles 畸形（对象形态）：该角色路由必拒（说不清的授权语义宁可
        收窄，不许静默扩权）——对未具名角色也拒绝，绝不回落全开放。"""
        self._write_circles_raw(json.dumps({
            "circles": [{"id": "bank-a",
                         "match": {"cwd_prefix": ["/mx/bank-a"]},
                         "roles": {"r-a": 1}}]}, ensure_ascii=False))
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a",
                                            role="r-a"), "global")
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a",
                                            role="r-b"), "global")

    def test_roles_single_string_lenient_form(self):
        """roles 单字符串容错形态（读侧按单元素数组，store._role_allows
        文档口径）：具名角色放行、未具名角色拒绝——容错不等于扩权。"""
        self._write_circles_raw(json.dumps({
            "circles": [{"id": "bank-a",
                         "match": {"cwd_prefix": ["/mx/bank-a"]},
                         "roles": "r-a"}]}, ensure_ascii=False))
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a",
                                            role="r-a"), "bank-a")
        self.assertEqual(store.route_circle(self.root_path, "/mx/bank-a",
                                            role="r-b"), "global")


if __name__ == "__main__":
    unittest.main(verbosity=2)
