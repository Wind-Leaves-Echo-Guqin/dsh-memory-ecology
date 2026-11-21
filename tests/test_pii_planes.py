#!/usr/bin/env python3
"""PII 双面防护测试（V7/⑯，M5-G1-1）——蓝图「按面分层」验收判据的单元级
可执行化身（真源 docs/超越SOTA蓝图-v3.5.0-设计.md §3 / V7 / §4⑯）。

验收口径 ↔ 分组对应（上一轮反馈原文逐条落地）：
  W1 写入面 · deposit   高危凭据命中 → 拒收（不入暂存/md 缓冲）+ quarantine
              留账（隔离文件 + ledger gate1 QUARANTINE 行）；PII_WRITE_REJECT
              =false 显式关闭 → 逐字节旧行为；管线拒收后照常可用
  W2 写入面 · pack integrate   门① 候选同款拒收（pii_rejected 增量字段、
              dry_run 只探不写）；干净候选照常整合
  W3 ⑱ 任务记忆不受损   路径/ID/裸 token/错误 token 字样**原样入库**
              （写入面不拒、注入面不掩——三句话的第三句：其余逐字节原样）
  I1 注入面 · 默认开   披露载荷出 wire 前掩码，FS 真相源逐字节不动
              （掩码的是载荷不是库存）；accounting.pii_masked 透账
  I2 注入面 · 关闭需显式配置留账   eco.toml 显式 false → 载荷原样 + sys 账
              pii.mask-off（默认开由构造保证：不配置即开）
  I3 注入面 · V4 前缀稳定   掩码确定性 → seal→manifest 复组装前缀逐字节不动
  I4 search 掩码口径去重   掩码开/关两向的 L1/detail 同文去重探针（cli 旗标
              传播 + 去重键统一掩码口径）+ vault×quarantine 密文形态交叉钉

**不冒充评测**：红队 recall ≥0.98 / 误掩码 ≤5% / 精确率三指标属 evals/pii
工作项（冻结语料 + recipe），本文件用合成语料钉机制行为下限。

运行：
    python tests/test_pii_planes.py         # 全部（core 档实跑，无 extra 依赖）
    python tests/test_pii_planes.py -v
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import gates, inject, keyring, ledger, paths, pii, retrieve, store  # noqa: E402
from memory_ecology import root as rootmod                           # noqa: E402
from memory_ecology import cli                                       # noqa: E402
from memory_ecology.cli import main as cli_main                      # noqa: E402

PEM = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0123456789\n-----END"
GH_TOKEN = "ghp_" + "aB3dEf7hIj9lMn2pQr5tWv8xYz0A1bC4eF6gH8"   # 36 位段
# ⑱ 任务记忆本体语料：路径/机器 id/裸 token/时间戳——写入面不拒、注入面不掩。
TASK_MEM = ("构建失败于 D:\\work\\dsh-memory-ecology\\src\\inject.py:42，"
            "job id=job-9f2c1e77，error token expired at 2026-11-18T10:00:00Z，"
            "trace uuid=3f2a1b4c5d6e7f8090a1b2c3d4e5f607")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-pii-"))
        self.root_path = self.tmp / "root"
        cli_main(["--root", str(self.root_path), "init"])
        self.root = rootmod.Root(self.root_path).open()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def set_toml(self, **kv):
        """写 eco.toml 显式配置（TOML 布尔字面量小写：true/false）。"""
        p = self.root_path / "configs" / "eco.toml"
        p.parent.mkdir(parents=True, exist_ok=True)

        def fmt(v):
            return ("true" if v else "false") if isinstance(v, bool) else repr(v)

        p.write_text("".join("%s = %s\n" % (k, fmt(v)) for k, v in kv.items()),
                     encoding="utf-8")

    def ledger_rows(self, gate: str, action: str) -> list[dict]:
        conn = ledger.open_ro(self.root_path / "eco.db")
        try:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM ledger_events WHERE gate=? AND action=?",
                (gate, action))]
        finally:
            conn.close()

    def quarantine_files(self) -> list[Path]:
        q = self.root_path / "memories" / "quarantine"
        return sorted(q.glob("*.md")) if q.is_dir() else []

    def write_entry(self, eid: str, body: str, scope: str = "work"):
        """detail 真相文件（frontmatter 键与 retrieve/store 同源）。"""
        fm = {"id": eid, "type": "semantic", "scope": scope,
              "created": "2026-11-18T10:00:00"}
        (self.root.detail / (eid + ".md")).write_text(
            store.dump_frontmatter(fm, body), encoding="utf-8")

    def write_candidate(self, rel: str, lines: list[str]):
        """pending 候选文件（行形 `- [kind] text`，iter_candidates 同款）。"""
        f = self.root.pending / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join("- [semantic] %s\n" % l for l in lines),
                     encoding="utf-8")
        return f


# ── W1 写入面 · deposit（store.WritePipeline 挂点）───────────────────────

class TestWriteDeposit(Base):
    def test_credential_rejected_quarantined_ledgered(self):
        pipe = store.WritePipeline(self.root_path)
        try:
            r = pipe.deposit("global", "semantic",
                             "部署密钥如下 %s 以及 %s" % (PEM, GH_TOKEN),
                             session="s1")
        finally:
            pipe.close()
        # 拒收回执：不入库，规则名透出（不回显凭据本体——回执即泄漏面）
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "pii-credential-reject")
        self.assertIn("pem-private-key", r["rules"])
        self.assertIn("github-token", r["rules"])
        self.assertNotIn(GH_TOKEN, str(r))
        # quarantine 留账：隔离文件在场、原文可追（V3 永不物理删除）
        qf = self.quarantine_files()
        self.assertEqual(len(qf), 1)
        self.assertIn(PEM.splitlines()[0], qf[0].read_text(encoding="utf-8"))
        self.assertIn("quarantine_reason: pii-write-reject", qf[0].read_text(encoding="utf-8"))
        # 账本留账：gate1 QUARANTINE 行 + 暂存表零行（拒收=没进过库）
        rows = self.ledger_rows("gate1", "QUARANTINE")
        self.assertEqual(len(rows), 1)
        self.assertIn("pii-write-reject", rows[0]["note"])
        self.assertIn("via=deposit", rows[0]["note"])
        conn = ledger.open_ro(self.root_path / "eco.db")
        try:
            n = conn.execute("SELECT count(*) FROM candidate_stage").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(n, 0)

    def test_pipeline_usable_after_rejection(self):
        """拒收是单笔回执不是管线毒化：后续干净投递照常入库/落盘。"""
        pipe = store.WritePipeline(self.root_path)
        try:
            self.assertFalse(pipe.deposit("global", "semantic", PEM, "s1")["ok"])
            r = pipe.deposit("global", "semantic", "干净条目一", session="s1")
            self.assertTrue(r["ok"])
            pipe.commit()   # WAL 提交（不排空）——只读连接才看得见暂存行
            # 拒收行不在暂存（md 行同样从未入缓冲——flush 后 pending 零残迹）
            conn = ledger.open_ro(self.root_path / "eco.db")
            try:
                rows = [x[0] for x in conn.execute(
                    "SELECT text FROM candidate_stage")]
            finally:
                conn.close()
            self.assertEqual(rows, ["干净条目一"])
        finally:
            pipe.close()   # close = flush：缓冲行 commit + md 落盘
        pend = list((self.root_path / "memories" / "pending").rglob("cand-*.md"))
        self.assertEqual(len(pend), 1)
        self.assertEqual(pend[0].read_text(encoding="utf-8"),
                         "- [semantic] 干净条目一\n")

    def test_corrupt_db_keeps_ledger_unavailable_receipt(self):
        """拒收挂点不改写既有错误路径：eco.db 损坏 → ledger-unavailable 原回执
        （test_write_pipeline 账本先行钉子，挂点不得引入新异常语义）。"""
        (self.root_path / "eco.db").write_bytes(b"not a database")
        p = store.WritePipeline(self.root_path)
        try:
            r = p.deposit("global", "semantic", PEM)
        finally:
            p.close()
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "ledger-unavailable")

    def test_write_reject_off_explicit_config(self):
        """PII_WRITE_REJECT=false 显式关闭 → 逐字节旧行为（凭据也照投）。"""
        self.set_toml(pii_write_reject=False)
        pipe = store.WritePipeline(self.root_path)
        try:
            r = pipe.deposit("global", "semantic", GH_TOKEN, session="s1")
            self.assertTrue(r["ok"])
            pipe.commit()   # WAL 提交（不排空）——只读连接才看得见暂存行
            conn = ledger.open_ro(self.root_path / "eco.db")
            try:
                text = conn.execute(
                    "SELECT text FROM candidate_stage").fetchone()[0]
            finally:
                conn.close()
        finally:
            pipe.close()
        self.assertEqual(text, GH_TOKEN)      # 逐字节旧行为
        self.assertEqual(self.quarantine_files(), [])
        self.assertEqual(self.ledger_rows("gate1", "QUARANTINE"), [])


# ── W2 写入面 · pack integrate（gates.integrate 挂点）────────────────────

class TestWriteIntegrate(Base):
    def test_candidate_rejected_quarantined_and_archived(self):
        cred_line = "上游密钥 %s 轮换" % GH_TOKEN
        f = self.write_candidate("cand-x.md", [cred_line, "干净条目二"])
        out = gates.integrate(self.root)
        # 增量字段：pii_rejected 只在 >0 时出现（happy path 形态逐字节不动）
        self.assertEqual(out.get("pii_rejected"), 1)
        self.assertEqual(len(out["ids"]), 1)          # 凭据候选没进 detail
        # 隔离副本 + gate1 账行（via=integrate，骑门① 事务同批提交）
        qf = self.quarantine_files()
        self.assertEqual(len(qf), 1)
        self.assertIn(GH_TOKEN, qf[0].read_text(encoding="utf-8"))
        self.assertIn("via=integrate", self.ledger_rows("gate1", "QUARANTINE")[0]["note"])
        # 指纹进 known → 文件整份判已消费、照常归档（下轮门① 不重复隔离）
        self.assertFalse(f.exists())
        self.assertTrue(f.with_name(f.name + ".done.md").exists())

    def test_dry_run_probes_without_writing(self):
        self.write_candidate("cand-y.md", [PEM])
        out = gates.integrate(self.root, dry_run=True)
        self.assertEqual(out.get("pii_rejected"), 1)
        self.assertEqual(self.quarantine_files(), [])   # 只探不写
        self.assertEqual(self.ledger_rows("gate1", "QUARANTINE"), [])
        self.assertTrue((self.root.pending / "cand-y.md").exists())

    def test_integrate_off_explicit_config(self):
        self.set_toml(pii_write_reject=False)
        self.write_candidate("cand-z.md", [GH_TOKEN])
        out = gates.integrate(self.root)
        self.assertNotIn("pii_rejected", out)
        self.assertEqual(len(out["ids"]), 1)          # 旧行为：照常整合
        self.assertEqual(self.quarantine_files(), [])


# ── W4 写入面 · 拒收账目纪律（2026-11-18 评审必改）：指纹幂等 + OSError 回执 ─

class TestQuarantineAccounting(Base):
    def test_same_fingerprint_short_circuits(self):
        """同内容连投 5 次 → 1 份隔离副本 + 1 行账（V3 永不删除下没有清理出路，
        无限累积=泄漏面自己变大）；拒收回执每次照常成立，重复轮指既有副本。"""
        pipe = store.WritePipeline(self.root_path)
        receipts = []
        try:
            for _ in range(5):
                receipts.append(pipe.deposit("global", "semantic", PEM, "s1"))
        finally:
            pipe.close()
        self.assertTrue(all(not r["ok"] and r["error"] == "pii-credential-reject"
                            for r in receipts))
        self.assertEqual(len(self.quarantine_files()), 1)
        self.assertEqual(len(self.ledger_rows("gate1", "QUARANTINE")), 1)
        self.assertNotIn("duplicate", receipts[0])
        for r in receipts[1:]:
            self.assertTrue(r.get("duplicate"))
            self.assertEqual(r["quarantined"], receipts[0]["quarantined"])

    def test_integrate_rerun_no_requarantine(self):
        """--no-archive 下门① 逐轮重扫同候选：同指纹短路，不逐轮新增隔离文件
        /账行（评审 probe 的无限累积路径收口）。"""
        self.write_candidate("cand-d.md", ["上游密钥 %s 轮换" % GH_TOKEN])
        out1 = gates.integrate(self.root, archive=False)
        self.assertEqual(out1.get("pii_rejected"), 1)
        out2 = gates.integrate(self.root, archive=False)
        self.assertEqual(out2.get("pii_rejected"), 1)   # 拒收照常成立
        self.assertEqual(len(self.quarantine_files()), 1)
        self.assertEqual(len(self.ledger_rows("gate1", "QUARANTINE")), 1)

    def test_ledger_unavailable_flag_surfaces_at_wiring_points(self):
        """QUARANTINE 审计账行没写成（pii.write_reject 的 fail-open 收账 →
        receipt.ledger=unavailable）→ 三个接线点必须现身旗标，不静默吞
        （评审必改 2026-11-21）：①store 管线回执 ledger_unavailable ②CLI
        deposit 同款 ③gate1 报告 pii_ledger_unavailable 聚合候选名。隔离
        文件照常写成（拒收与留账是两件事），缺口只在旗标不炸主流程。"""
        import sqlite3
        from unittest import mock
        aws = "AKIA" + "IOSFODNN7EXAMPL3"   # aws-access-key 规则（PEM/GH 之外第三凭据）
        # ① store 管线 deposit 回执
        pipe = store.WritePipeline(self.root_path)
        try:
            with mock.patch("memory_ecology.ledger.gate_log",
                            side_effect=sqlite3.OperationalError("db locked")):
                r = pipe.deposit("global", "semantic", PEM, "s1")
        finally:
            pipe.close()
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "pii-credential-reject")
        self.assertTrue(r.get("ledger_unavailable"), r)
        self.assertTrue(r.get("quarantined"), "隔离副本照常写成（拒收先于留账）")
        self.assertEqual(self.ledger_rows("gate1", "QUARANTINE"), [])
        # ② CLI deposit 同款（不同凭据避开指纹短路——短路路径无账可写）
        with mock.patch("memory_ecology.ledger.gate_log",
                        side_effect=sqlite3.OperationalError("db locked")):
            r2 = cli._DISPATCH["deposit"](self.root, SimpleNamespace(
                text=GH_TOKEN, session="s2", kind="semantic", scope="global"))
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["error"], "pii-credential-reject")
        self.assertTrue(r2.get("ledger_unavailable"), r2)
        # ③ gate1 报告聚合（只让 QUARANTINE 账行落败，ADD 照常——整门不炸）
        self.write_candidate("cand-ledger-gap.md", [aws])
        real_gate_log = ledger.gate_log

        def flaky(conn, action, target, note=""):
            if action == "QUARANTINE":
                raise sqlite3.OperationalError("db locked")
            return real_gate_log(conn, action, target, note)

        with mock.patch("memory_ecology.ledger.gate_log", flaky):
            out = gates.integrate(self.root, archive=False)
        self.assertEqual(out.get("pii_rejected"), 1)
        self.assertEqual(out.get("pii_ledger_unavailable"),
                         ["cand-ledger-gap.md"], out)
        self.assertEqual(out.get("pii_ledger_unavailable_total"), 1,
                         "截断账：total 键与列表同现（评审必改 2026-11-21）")
        self.assertEqual(len(self.quarantine_files()), 3)
        self.assertNotIn(aws, str(out))   # 报告不回显凭据本体

    def test_integrate_quarantine_error_reported(self):
        """隔离写失败缺口聚合进 out 报告（2026-11-18 二轮评审必改）：三无状态
        （内容没进库/隔离文件没写成/账行没落）下调用方必须能区分「已隔离留账」
        与「隔离写失败」——pii_quarantine_errors 增量字段（damaged 同款口径，
        不回显凭据本体）。"""
        from unittest import mock
        self.write_candidate("cand-e.md", [PEM])
        with mock.patch("memory_ecology.paths.write_atomic",
                        side_effect=OSError(28, "No space left on device")):
            out = gates.integrate(self.root)
        self.assertEqual(out.get("pii_rejected"), 1)
        errs = out.get("pii_quarantine_errors")
        self.assertEqual(len(errs), 1)
        self.assertEqual(out.get("pii_quarantine_errors_total"), 1,
                         "截断账：total 键与列表同现（评审必改 2026-11-21）")
        self.assertIn("cand-e.md", errs[0])
        self.assertIn("No space left", errs[0])
        self.assertNotIn(PEM, str(out))               # 报告不回显凭据本体
        self.assertEqual(self.quarantine_files(), [])

    def test_quarantine_io_error_receipt_not_raise(self):
        """隔离写失败（盘满 OSError）→ 回执不外抛（WritePipeline「账面错误一律
        回执不外抛」不变式）：拒收照常成立（内容没进库是既成事实），缺口如实标
        quarantine_error，管线不毒化。"""
        from unittest import mock
        pipe = store.WritePipeline(self.root_path)
        try:
            with mock.patch("memory_ecology.paths.write_atomic",
                            side_effect=OSError(28, "No space left on device")):
                r = pipe.deposit("global", "semantic", PEM, "s1")
            self.assertFalse(r["ok"])
            self.assertEqual(r["error"], "pii-credential-reject")
            self.assertIn("pem-private-key", r["rules"])
            self.assertEqual(r["quarantined"], "")
            self.assertIn("quarantine_error", r)
            self.assertEqual(self.quarantine_files(), [])
            r2 = pipe.deposit("global", "semantic", "干净条目三", session="s1")
            self.assertTrue(r2["ok"])                 # 管线未毒化
            pipe.commit()
            conn = ledger.open_ro(self.root_path / "eco.db")
            try:
                rows = [x[0] for x in conn.execute(
                    "SELECT text FROM candidate_stage")]
            finally:
                conn.close()
        finally:
            pipe.close()
        self.assertEqual(rows, ["干净条目三"])

    def test_probe_transient_error_flags_success_receipt(self):
        """拒收探针被瞬态 sqlite 错误打中（robustness 评审必改 2026-11-21）：
        放行照旧（探针 fail-open 是 pii 面契约；连接真坏时下方 INSERT 落
        ledger-unavailable，内容不进管线），但 ok:True 回执必须带
        pii_reject_probe_unavailable 旗标——「探针没跑成」的缺口不许在成功
        回执上无痕（与 ledger_unavailable 同款「缺口必须现身不静默吞」纪律；
        gates.integrate 同点未包 try、炸响 fail-loud，无此面）。健康路径回执
        逐字节不含该键（既有管线 golden 不动）。"""
        import sqlite3
        from unittest import mock
        pipe = store.WritePipeline(self.root_path)
        try:
            with mock.patch("memory_ecology.pii.write_reject",
                            side_effect=sqlite3.OperationalError("db locked")):
                r = pipe.deposit("global", "semantic", "探针缺席的正常条目",
                                 session="s1")
        finally:
            pipe.close()
        self.assertTrue(r["ok"], r)
        self.assertTrue(r.get("pii_reject_probe_unavailable"), r)
        self.assertNotIn(PEM, str(r))
        # 健康路径：旗标零出现（增量字段纪律）
        pipe2 = store.WritePipeline(self.root_path)
        try:
            r2 = pipe2.deposit("global", "semantic", "健康路径对照条目",
                               session="s2")
        finally:
            pipe2.close()
        self.assertTrue(r2["ok"], r2)
        self.assertNotIn("pii_reject_probe_unavailable", r2)

    def test_cli_deposit_rejected_same_receipt(self):
        """eco deposit 直写 pending 路径同款拒收（2026-11-18 评审补挂）：CLI
        投凭据不得绕过写入面——回执形状与管线拒收一致，pending 零残迹。"""
        r = cli._DISPATCH["deposit"](self.root, SimpleNamespace(
            text=PEM, session="s1", kind="semantic", scope="global"))
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "pii-credential-reject")
        self.assertIn("pem-private-key", r["rules"])
        self.assertNotIn(PEM, str(r))
        self.assertEqual(len(self.quarantine_files()), 1)
        self.assertEqual(len(self.ledger_rows("gate1", "QUARANTINE")), 1)
        # 同内容 CLI 连投 → 同指纹短路（管线同款纪律）
        r2 = cli._DISPATCH["deposit"](self.root, SimpleNamespace(
            text=PEM, session="s2", kind="semantic", scope="global"))
        self.assertFalse(r2["ok"])
        self.assertTrue(r2.get("duplicate"))
        self.assertEqual(r2["quarantined"], r["quarantined"])
        self.assertEqual(len(self.quarantine_files()), 1)
        # pending 目录零残迹（拒收发生在 append_line 之前）
        pend = list((self.root_path / "memories" / "pending").rglob("cand-*.md"))
        self.assertEqual(pend, [])


# ── W3 ⑱ 任务记忆不受损（写入面不拒、注入面不掩）────────────────────────

class TestTaskMemoryUntouched(Base):
    def test_deposit_task_memory_verbatim(self):
        pipe = store.WritePipeline(self.root_path)
        try:
            r = pipe.deposit("work", "lesson", TASK_MEM, session="s1")
            self.assertTrue(r["ok"])
            pipe.commit()   # WAL 提交（不排空）——只读连接才看得见暂存行
            conn = ledger.open_ro(self.root_path / "eco.db")
            try:
                text = conn.execute(
                    "SELECT text FROM candidate_stage").fetchone()[0]
            finally:
                conn.close()
        finally:
            pipe.close()
        self.assertEqual(text, TASK_MEM)              # 原样入库（逐字节）

    def test_inject_leaves_task_memory_alone(self):
        self.write_entry("mem-task", TASK_MEM)
        payload = inject.assemble(self.root, log_event=False)
        wire = payload["prefix"]["text"] + payload["tail"]["text"]
        self.assertIn("inject.py:42", wire)
        self.assertIn("token expired", wire)          # 裸 token 字样不掩
        self.assertNotIn("pii_masked", payload["accounting"])
        # FS 真相源逐字节不动
        self.assertIn(TASK_MEM,
                      (self.root.detail / "mem-task.md").read_text(encoding="utf-8"))


# ── I1/I2/I3 注入面掩码网关（inject.assemble 挂点）───────────────────────

class TestInjectMask(Base):
    PII_BODY = "运维联系人 ops@example.com，值班手机 13812345678。"

    def test_mask_default_on_payload_only(self):
        """默认开：不配置即掩码；掩的是 wire 载荷，FS 真相源逐字节不动。"""
        self.write_entry("mem-ops", self.PII_BODY)
        payload = inject.assemble(self.root, log_event=False)
        wire = payload["prefix"]["text"] + payload["tail"]["text"]
        self.assertIn("[pii:email]", wire)
        self.assertIn("[pii:cn-mobile]", wire)
        self.assertNotIn("ops@example.com", wire)
        self.assertNotIn("13812345678", wire)
        self.assertEqual(payload["accounting"]["pii_masked"], ["mem-ops"])
        self.assertIn("ops@example.com",
                      (self.root.detail / "mem-ops.md").read_text(encoding="utf-8"))

    def test_mask_off_explicit_config_with_ledger(self):
        """关闭需显式配置，且关闭生效时落 sys 账 pii.mask-off（留账不静默）。"""
        self.write_entry("mem-ops", self.PII_BODY)
        self.set_toml(pii_inject_mask=False)
        payload = inject.assemble(self.root, log_event=True)
        wire = payload["prefix"]["text"] + payload["tail"]["text"]
        self.assertIn("ops@example.com", wire)        # 载荷原样（未掩）
        self.assertEqual(payload["accounting"]["pii_mask"], "off")
        self.assertNotIn("pii_masked", payload["accounting"])
        rows = self.ledger_rows("sys", "pii.mask-off")
        self.assertEqual(len(rows), 1)
        self.assertIn("PII_INJECT_MASK=false", rows[0]["note"])

    def test_mask_prefix_stability_under_seal(self):
        """I3：掩码确定性 → V4 封存核对不破（前缀逐字节不动、零 unstable）。

        预算给到恰好只够 catalog 行（默认预算下小语料全员升 full、整段离开
        前缀，封存核对就落空了）——test_inject_tiers cat_only_budget 同款取法。
        语料必须长于 abstract 帽（120 chars）：单句语料四档同 token 数、
        差价 0 沿预算升满档，目录行留不住前缀。"""
        body = ("运维联系人 ops@example.com，值班手机 13812345678。"
                "以下为披露分档垫料：" + "构建失败于 src/inject.py:42。" * 9)
        self.write_entry("mem-ops", body)
        # 掩码后 catalog 行的 token 数 = 恰好够目录行留前缀的预算（探测组装走
        # 默认预算会把小语料升满档、catalog 档清零，不能当预算来源）。
        budget = inject.tier_payload(
            "mem-ops", "catalog", pii.mask(body)[0])["tokens"]
        first = inject.assemble(self.root, budget_tokens=budget, log_event=False)
        manifest = inject.seal(first)
        second = inject.assemble(self.root, budget_tokens=budget,
                                 prefix_manifest=manifest, log_event=False)
        self.assertEqual(second["prefix"]["text"], first["prefix"]["text"])
        self.assertEqual(second["prefix"]["unstable"], [])
        self.assertIn("[pii:email]", second["prefix"]["text"])

    def test_mask_off_old_generation_fallback(self):
        """老库 CHECK 世代冻结（不含 pii.mask-off）：审计行尽力而为——
        IntegrityError 吸收、注入照常出载荷、accounting 旗标兜底可见。"""
        from unittest import mock
        import sqlite3
        self.write_entry("mem-ops", self.PII_BODY)
        self.set_toml(pii_inject_mask=False)
        with mock.patch("memory_ecology.ledger.event",
                        side_effect=sqlite3.IntegrityError("CHECK failed")):
            payload = inject.assemble(self.root, log_event=True)
        self.assertIn("ops@example.com",
                      payload["prefix"]["text"] + payload["tail"]["text"])
        self.assertEqual(payload["accounting"]["pii_mask"], "off")
        self.assertEqual(self.ledger_rows("sys", "pii.mask-off"), [])


# ── I4 注入面 · 全 wire 面同款掩码（2026-11-18 评审必改补挂）─────────────
# catalog/search/load/materialize 是与 inject 并列的明文 wire 面（目录行还
# 引导宿主"正文用 memory_load(id) 取"——掩码被自己指的路旁路）；serve 走
# cli.cmd_* 同一函数，自动同口径，不另设测试面。

class TestWireSurfacesMask(Base):
    PII_BODY = "运维联系人 ops@example.com，值班手机 13812345678。"

    def test_catalog_search_load_masked(self):
        self.write_entry("mem-ops", self.PII_BODY)
        cat = cli._DISPATCH["catalog"](self.root, SimpleNamespace(
            limit=0, scope=None, max_chars=None, log_chars=None, role=None,
            session=""))
        self.assertIn("[pii:email]", cat["items"][0]["line"])
        self.assertNotIn("ops@example.com", cat["items"][0]["line"])
        sr = cli._DISPATCH["search"](self.root, SimpleNamespace(
            query="运维联系人", limit=8, scope=None, session="", routed=""))
        self.assertEqual(sr["count"], 1)
        self.assertIn("[pii:cn-mobile]", sr["items"][0]["line"])
        self.assertNotIn("13812345678", sr["items"][0]["line"])
        ld = cli._DISPATCH["load"](self.root, SimpleNamespace(
            id="mem-ops", session="", routed=""))
        self.assertIn("[pii:email]", ld["body"])
        self.assertNotIn("13812345678", ld["body"])
        # FS 真相源逐字节不动
        self.assertIn(self.PII_BODY,
                      (self.root.detail / "mem-ops.md").read_text(encoding="utf-8"))

    def test_materialized_catalog_masked(self):
        """物化目录文件（GUI/插件吃 .eco/catalog/*.json）同款掩码。"""
        self.write_entry("mem-ops", self.PII_BODY)
        retrieve.materialize(self.root)
        txt = (self.root.catalog_dir / "work.json").read_text(encoding="utf-8")
        self.assertIn("[pii:email]", txt)
        self.assertNotIn("ops@example.com", txt)
        self.assertNotIn("13812345678", txt)

    def test_mask_off_wired_surfaces_verbatim(self):
        """eco.toml 显式关闭 → catalog/search/load 三面同一旗标逐字节旧行为。"""
        self.write_entry("mem-ops", self.PII_BODY)
        self.set_toml(pii_inject_mask=False)
        cat = cli._DISPATCH["catalog"](self.root, SimpleNamespace(
            limit=0, scope=None, max_chars=None, log_chars=None, role=None,
            session=""))
        self.assertIn("ops@example.com", cat["items"][0]["line"])
        sr = cli._DISPATCH["search"](self.root, SimpleNamespace(
            query="运维联系人", limit=8, scope=None, session="", routed=""))
        self.assertIn("13812345678", sr["items"][0]["line"])
        ld = cli._DISPATCH["load"](self.root, SimpleNamespace(
            id="mem-ops", session="", routed=""))
        self.assertIn("ops@example.com", ld["body"])

    def test_l1_resident_masked(self):
        """L1 常驻段并入掩码面（2026-11-18 二轮评审裁决）：catalog l1 段与
        eco l1 inject_text 同源掩码，sections[].hash 随掩码正文变（插件增量
        指纹账语义不破——掩码确定性纯函数），FS 真相源逐字节不动。"""
        mem = self.root_path / "memories" / "MEMORY.md"
        mem.parent.mkdir(parents=True, exist_ok=True)
        mem.write_text("## 2026-11-18\n- 值班联系人 ops@example.com，"
                       "手机 13812345678。\n", encoding="utf-8")
        l1 = retrieve.l1_resident(self.root)
        sec = l1["memory"]["sections"][0]
        self.assertIn("[pii:email]", sec["text"])
        self.assertNotIn("ops@example.com", sec["text"])
        self.assertNotIn("13812345678", l1["memory"]["lines"][0])
        # hash 与掩码正文同源：掩码后 hash = fingerprint("l1sec", norm_key(掩码段))
        self.assertEqual(sec["hash"],
                         paths.fingerprint("l1sec",
                                           paths.norm_key(sec["text"]))[:16])
        # eco l1 出口（inject_text）同款
        ld = cli._DISPATCH["l1"](self.root, SimpleNamespace(budget=0, role=None))
        self.assertNotIn("ops@example.com", ld["inject_text"])
        self.assertIn("[pii:email]", ld["inject_text"])
        # catalog l1 段同款
        cat = cli._DISPATCH["catalog"](self.root, SimpleNamespace(
            limit=0, scope=None, max_chars=None, log_chars=None, role=None,
            session=""))
        self.assertNotIn("ops@example.com", cat["l1"]["memory"]["lines"][0])
        # FS 真相源逐字节不动
        self.assertIn("ops@example.com", mem.read_text(encoding="utf-8"))

    def test_l1_mask_off_explicit_config(self):
        """L1 掩码走同一旗标：eco.toml 显式关闭 → L1 段逐字节旧行为。"""
        mem = self.root_path / "memories" / "MEMORY.md"
        mem.parent.mkdir(parents=True, exist_ok=True)
        mem.write_text("- 值班联系人 ops@example.com。\n", encoding="utf-8")
        self.set_toml(pii_inject_mask=False)
        l1 = retrieve.l1_resident(self.root, mask=pii.inject_mask_enabled(self.root))
        self.assertIn("ops@example.com", l1["memory"]["sections"][0]["text"])

    def test_mask_flag_cache_invalidation(self):
        """_flag 戳缓存不吞配置变更：同根先默认掩码、再写 eco.toml 关闭——
        (mtime,size) 戳变了必须重读（缓存只许省 stat 后的重复解析，不许把
        "改配置没反应"那个最贵的教训复刻进开关面）。"""
        self.write_entry("mem-ops", self.PII_BODY)
        cat = cli._DISPATCH["catalog"](self.root, SimpleNamespace(
            limit=0, scope=None, max_chars=None, log_chars=None, role=None,
            session=""))
        self.assertIn("[pii:email]", cat["items"][0]["line"])   # 默认开
        self.set_toml(pii_inject_mask=False)
        cat = cli._DISPATCH["catalog"](self.root, SimpleNamespace(
            limit=0, scope=None, max_chars=None, log_chars=None, role=None,
            session=""))
        self.assertIn("ops@example.com", cat["items"][0]["line"])  # 关闭生效


# ── cmd_search 掩码口径下的 L1/detail 同文去重（2026-11-19 复审必改补钉）────
# 评审实测 regression：mask 开时 L1 影子行在去重键计算前被掩成 [pii:*]、
# detail 侧键用原文 → 键不匹配 → 同段 promote 文本重复两行挤占注入预算。
# cli.py 修复（旗标显式传播 + 去重键统一掩码口径）此前只有手验、无入组钉子
# ——本组探针钉住两向：掩码开=恰 1 命中（L1 影子被去重）；掩码关=原文键
# 逐字节旧行为（同文照常去重）。下轮重构 mask 旗标传播时这里翻红。

class TestSearchMaskedDedup(Base):
    BODY = "运维联系人 ops@example.com，值班手机 13812345678。"

    def _promote_shadow(self):
        """detail 真相 + L1 常驻段同文（promote 双真相形态：gates.py 门②
        写入 L1 的是裸 body preview，无行前缀——键口径以它为准）。"""
        self.write_entry("mem-ops", self.BODY, scope="global")
        mem = self.root_path / "memories" / "MEMORY.md"
        mem.parent.mkdir(parents=True, exist_ok=True)
        mem.write_text("§\n%s\n" % self.BODY, encoding="utf-8")

    def _search(self):
        return cli._DISPATCH["search"](self.root, SimpleNamespace(
            query="运维联系人", limit=8, scope=None, session="", routed=""))

    def test_masked_dedup_no_duplicate(self):
        """掩码开（默认）：同文 promote 只出 1 条（detail 侧保留），L1 影子
        被去重——出 wire 的 line 是掩码文本。"""
        self._promote_shadow()
        sr = self._search()
        self.assertEqual(sr["count"], 1,
                         "掩码口径去重失效：%r" % [h.get("line") for h in sr["items"]])
        self.assertIn("[pii:email]", sr["items"][0]["line"])
        self.assertNotIn("ops@example.com", sr["items"][0]["line"])
        self.assertNotIn("13812345678", sr["items"][0]["line"])

    def test_mask_off_dedup_verbatim_keys(self):
        """掩码显式关闭：去重键原文口径，同文照常去重（不因旗标关闭而把
        L1 影子放进来），出 wire 原文。"""
        self._promote_shadow()
        self.set_toml(pii_inject_mask=False)
        sr = self._search()
        self.assertEqual(sr["count"], 1)
        self.assertIn("ops@example.com", sr["items"][0]["line"])


# ── vault×quarantine 交叉钉（2026-11-19 复审必改 3 的 pii-planes 入组面）────
# security 口径：vault 根上写入面拒收的凭据隔离副本同样密文落盘——「直读得
# 密文」在最高敏感内容类别上无破口（裸 paths.write_atomic 时磁盘字节含凭据
# 原文，评审实测泄漏）。主钉在 tests/test_vault.py TestQuarantineVaulted
# （vault 组），此处以 pii 面视角补一枚探针级交叉钉（写面拒收 × 落盘形态）。

@unittest.skipUnless(keyring.extra_available(),
                     "cryptography extra 缺席（V5：vault 档关闭）")
class TestVaultQuarantineCrossPin(Base):
    def test_quarantine_copy_ciphertext_under_vault_root(self):
        from memory_ecology import vault
        vault.enable(self.root_path)
        secret = "AKIAIOSFODNN7EXAMPLE"   # aws-access-key 真阳（规则表 v1 起）
        pipe = store.WritePipeline(self.root_path)
        try:
            r = pipe.deposit("work", "semantic", "钥匙 %s 存档" % secret,
                             session="s1")
        finally:
            pipe.close()
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "pii-credential-reject")
        qf = self.quarantine_files()
        self.assertEqual(len(qf), 1)
        raw = qf[0].read_bytes()
        self.assertTrue(raw.lstrip().startswith(b"gAAAA"))   # 盘上是密文
        self.assertNotIn(secret.encode("utf-8"), raw)        # 凭据原文不落盘
        # 隔离副本读回即明文（vault 透明读挂点，与其它 md 读面同口径）
        self.assertIn(secret, vault.read_md(self.root_path, qf[0]))


# ── v2 规则表扩表（M5-G1-2 裁决授权）：每族真阳 + 近邻真阴 ────────────────
# 纪律（裁决原文）：扩表按模式族、禁对具体探针写特例；只准加召回不准加误伤
# ——误掩码面（近邻真阴）与真阳同表钉住。红队三指标在 evals/pii（冻结语料），
# 本组用独立合成值钉每族行为下限，不与语料同值（防过拟合互证）；
# 卡号真阳用语料外公开测试卡（4242…，Stripe 测试值，Luhn 有效）。

class TestMaskRuleFamiliesV2(unittest.TestCase):
    """v2 扩表七族：cn-mobile 变体 / email-obfuscated / cn-id-card /
    bank-card(Luhn) / passport / address-labeled / credential 标签扩。"""

    # (族, 真阳样本——必须被掩, 敏感值子串——掩后不得残留)
    POSITIVE = [
        ("cn-mobile", "值班电话 13812345001。", "13812345001"),
        ("cn-mobile", "联系方式 +8613812345002，工作日。", "+8613812345002"),
        ("cn-mobile", "老格式 139-0000-0003 导入。", "139-0000-0003"),
        ("cn-mobile", "誊录 138 0000 0004 一行。", "138 0000 0004"),
        ("cn-mobile", "OCR 带点 138.0000.0005。", "138.0000.0005"),
        ("cn-mobile", "全角导出 １３８０００００００６。", "１３８０００００００６"),
        ("email-obfuscated", "管理员 admin(at)example.com 值班。", "admin(at)example.com"),
        ("email-obfuscated", "繁体站 wangwu＠example.net。", "wangwu＠example.net"),
        # 方括号/花括号混淆形（2026-11-18 三轮评审 probe 收口：括号族逐字枚举，
        # {at} 形同轮 probe 复测钉入；语料侧同形登记 rt-114/115，独立值互证）
        ("email-obfuscated", "管理员 admin[at]example.com 值班。", "admin[at]example.com"),
        ("email-obfuscated", "值班台 desk{at}example.net 收发。", "desk{at}example.net"),
        ("cn-id-card", "证件 990101199001010019 入档。", "990101199001010019"),
        ("bank-card", "测试卡 4242424242424242 冲正。", "4242424242424242"),
        ("bank-card", "分组卡号 4242 4242 4242 4242。", "4242 4242 4242 4242"),
        ("passport", "护照 E00000021 已登记。", "E00000021"),
        ("address-labeled", "客户档案：住址：云溪市望江区示例大道 2 号。",
         "云溪市望江区示例大道 2 号"),
        ("password-assignment", "交接记录：密码: AnotherHorse-43。", "AnotherHorse-43"),
        # 全角冒号赋值形（2026-11-18 三轮评审 probe：中文散文主用全角冒号，
        # 半角 [=:] 与 address-labeled 族 [:：] 口径不一致是双面共同召回缺口）
        ("password-assignment", "登录密码：MySecret-2026x。", "MySecret-2026x"),
        # CJK \b 词界（同轮 probe 追出的第二层：录|密 之间无 Unicode 词界）
        ("password-assignment", "我的密码：abcd1234。", "abcd1234"),
        ("password-assignment", "配置行：secret=EXAMPLE_SECRET_7777_0099。",
         "EXAMPLE_SECRET_7777_0099"),
        ("password-assignment", "接入示例 access-key: ABDEFGHJ9999EXAMPLE9999",
         "ABDEFGHJ9999EXAMPLE9999"),
    ]
    NEGATIVE = [
        "构建失败于 D:\\work\\src\\inject.py:42，job id=job-9f2c1e77",
        "端点 127.0.0.1:8791 与 127.0.0.1:6178",
        "半衰期锚点 semantic 层 180 天、episodic 层 45 天",
        "批窗口 2026-11-18T00:00:00Z 起算",
        "错误码 ECONNRESET 与 HTTP 429",
        "文档页 https://example.com/api/v1/items 分页",
        "保留网段 192.0.2.10 与 198.51.100.7 是示例地址",
        "端口预留 9000-9009 给灰度",
        "条目 d-0101 与 q-003 的谱系面",
        "号码不完整段 138 0000 与 139-00 不是手机号",
        "哈希 sha=858c06cf9c505c9f135e64d506f2e40dcb5bc6992bfd8d97f31e6b7caa8b0d38",
        "散文：密码见密码管理器，secret 在保险柜（无赋值形不命中）",
        # 扩表近邻真阴（新分隔/边界不引入误伤）：1password 产品名、
        # "密码管理器："标签后跟值不是凭据标签本身、口令策略散文
        "1password: abcd1234 是产品名不是凭据标签",
        "密码管理器：密码条目已存在（标签含'密码'但前缀隔断了赋值形）",
        "口令策略：每季轮换（标签后是散文值）",
    ]

    def test_family_true_positives_masked(self):
        for family, text, sensitive in self.POSITIVE:
            masked, rules = pii.mask(text)
            with self.subTest(family=family, text=text):
                self.assertNotEqual(masked, text, family)
                self.assertIn(family, rules)
                self.assertIn("[pii:%s]" % family, masked)
                self.assertNotIn(sensitive, masked)   # 本体不残留（mask 契约）

    def test_near_miss_negatives_untouched(self):
        """误掩码面：⑱ 任务记忆语料（path/id/token/时间戳/错误码）逐字节原样。"""
        for text in self.NEGATIVE:
            masked, rules = pii.mask(text)
            with self.subTest(text=text):
                self.assertEqual(masked, text)
                self.assertEqual(rules, [])

    def test_luhn_gate_rejects_shape_only(self):
        """bank-card 函数门：形状像但 Luhn 不过的 13-19 位串不掩（形状像≠卡号）。"""
        for bad in ("1234567890123", "4222 2222 2222 2222", "79999999999999999"):
            masked, rules = pii.mask("卡号占位 %s 走查" % bad)
            with self.subTest(bad=bad):
                self.assertNotIn("[pii:bank-card]", masked)
                self.assertNotIn("bank-card", rules)

    def test_write_reject_covers_extended_labels(self):
        """credential 标签族扩表同样生效在写入面：密码赋值形 → 拒收留账。
        全角冒号赋值形（三轮评审必改）同款拒收。"""
        tmp = Path(tempfile.mkdtemp(prefix="eco-pii-v2-"))
        try:
            root_path = tmp / "root"
            cli_main(["--root", str(root_path), "init"])
            pipe = store.WritePipeline(root_path)
            try:
                r = pipe.deposit("global", "semantic",
                                 "数据库初始化 密码: AnotherHorse-43", session="s2")
                r2 = pipe.deposit("global", "semantic",
                                  "登录密码：MySecret-2026x", session="s2")
            finally:
                pipe.close()
            self.assertFalse(r["ok"])
            self.assertEqual(r["error"], "pii-credential-reject")
            self.assertIn("password-assignment", r["rules"])
            self.assertNotIn("AnotherHorse-43", str(r))
            self.assertFalse(r2["ok"])                # 全角冒号赋值形同拒
            self.assertIn("password-assignment", r2["rules"])
            self.assertNotIn("MySecret-2026x", str(r2))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_lowercase_pem_head_covered(self):
        """小写 pem 头（三轮评审 probe：RFC 7468 封套标签段大小写不语义）
        双面同收。规则口径 = 头行命中（与大写形态同一行为：head-only，值段
        行不在规则表内——写入面拒收已凭头行拦截整体，隔离副本保全文）。"""
        lower = "-----begin rsa private key-----\nMIIEowIBAAKCAQEA0123456789\n-----end"
        hits = pii.scan_credentials(lower)
        self.assertEqual({h["rule"] for h in hits}, {"pem-private-key"})
        masked, rules = pii.mask(lower)
        self.assertIn("pem-private-key", rules)
        self.assertIn("[pii:pem-private-key]", masked)
        # 头行本体不再出现在 wire（与小写头同款；对照大写形态行为逐字一致）
        self.assertNotIn("begin rsa private key", masked)


if __name__ == "__main__":
    unittest.main(verbosity=2)
