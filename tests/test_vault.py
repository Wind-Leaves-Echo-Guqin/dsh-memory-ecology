#!/usr/bin/env python3
"""vault 根测试（V7/⑯/⑮，M5-G2-1）——蓝图验收口径的单元级可执行化身
（真源 docs/超越SOTA蓝图-v3.5.0-设计.md V7 / §4⑯ / §4⑮ / 风险表 7）。

验收口径 ↔ 分组对应（上一轮反馈原文逐条落地）：
  R1 roundtrip           store 写读挂点透明：候选 deposit→flush_md 落盘
              即密文（明文不出现在盘上字节），iter_candidates/candidate_lines
              读回即明文；detail 密文经 load_detail 读回明文（fm 照常解析）
  R2 错误密钥拒读        换钥后 decrypt/load_detail/scan_damaged 拒读——
              损坏清单如实记「读不了：vault: …」（H2 损坏必须可见），
              iter_candidates 留哨兵、flush_md 缓冲重试，不静默丢/不静默明文
  R3 无 extra fail-closed cryptography 缺席（import 拦截）→ vault 能力一律
              VaultUnavailable 炸响（V5：能力流关闭不假装等价）；plain 根
              完全不受影响（逐字节旧行为）
  R4 密钥权限断言        .eco/vault.key 独立路径首建即 0600（POSIX 口径；
              Windows chmod 语义不同如实分平台）
  R5 git 受限声明        restrictions()/status()/enable() 三出口同一声明；
              Fernet 随机 IV → 同正文两次加密不同密文（行级 diff 失效的
              技术依据，声明不是策略偏好）
  R6 recover 演练        dry_run 只盘点；明文 fallback 收编进密文契约；
              换钥/坏密文损失面如实枚举；幂等（第二遍 rewritten=0）

**本批边界（如实钉住）**：root.write_item / L1 重写 / cli deposit 直写不在
store.py 白名单内，vault 根上仍是明文面（vault 模块 docstring 已登记）——
本文件不掩盖它们：TestPlainRootUnchanged 与 TestEnableAndKey 只承证 store
挂点面，不给「detail 直读得密文」留假绿。**root.item 单文件读已挂**
（store.md_read，2026-11-20 评审必改 2——cmd_load/门④ merge 等单条消费点
经它读出明文；TestRecoverDetailConsumers 钉住）。

运行：
    python tests/test_vault.py             # 全部
    python tests/test_vault.py -v
"""
from __future__ import annotations

import builtins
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
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import paths, store, vault                 # noqa: E402
from memory_ecology import root as rootmod                     # noqa: E402
from memory_ecology.cli import main as cli_main                # noqa: E402

BODY = "检索基线条目：mem-search 命中域测试正文 2026-11-18。"


@contextlib.contextmanager
def no_crypto():
    """拦截 cryptography import（模拟 extra 缺席，test_core
    test_optional_deps_fail_open 的同款手法）。_FERNET_CACHE 按 key 字节
    命中不按 import 探测——_cipher 先过 _fernet() 探测再取缓存，拦截期间
    缓存命中路径同样被拦（fail-closed 不留缓存后门）。"""
    mods = ["cryptography", "cryptography.fernet"]
    saved = {m: sys.modules.pop(m, None) for m in mods}
    real_import = builtins.__import__

    def fake_import(name, *a, **kw):
        if name.split(".")[0] == "cryptography":
            raise ImportError("simulated missing cryptography")
        return real_import(name, *a, **kw)

    builtins.__import__ = fake_import
    try:
        yield
    finally:
        builtins.__import__ = real_import
        for m, mod in saved.items():
            if mod is not None:
                sys.modules[m] = mod


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-vault-"))
        self.root_path = self.tmp / "root"
        cli_main(["--root", str(self.root_path), "init"])
        self.root = rootmod.Root(self.root_path).open()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def enable_vault(self):
        r = vault.enable(self.root_path)
        self.assertTrue(r["ok"])
        return r

    def swap_key(self) -> bytes:
        """把密钥换成一把新钥（错误密钥演练），返回旧钥字节（restore 用）。"""
        kp = vault.key_path(self.root_path)
        old = kp.read_bytes()
        from cryptography.fernet import Fernet
        kp.write_bytes(vault.KEY_HEADER.encode("utf-8")
                       + Fernet.generate_key() + b"\n")
        return old

    def restore_key(self, old: bytes):
        vault.key_path(self.root_path).write_bytes(old)


# ── R0 启停与密钥文件 ─────────────────────────────────────────────────────

class TestEnableAndKey(Base):
    def test_enable_flips_mode_and_creates_key(self):
        self.assertEqual(vault.mode_of(self.root_path), "plain")
        r = self.enable_vault()
        self.assertEqual(r["mode"], "vault")
        self.assertIn("restricted", r["git"])
        # root.json mode=vault 已落（戳缓存失效后本进程立即可见）
        self.assertEqual(vault.mode_of(self.root_path), "vault")
        self.assertTrue(vault.engaged(self.root_path))
        meta = json.loads((self.root_path / ".eco" / "root.json")
                          .read_text(encoding="utf-8"))
        self.assertEqual(meta["mode"], "vault")

    def test_enable_idempotent_key_never_overwritten(self):
        self.enable_vault()
        kp = vault.key_path(self.root_path)
        key_bytes = kp.read_bytes()
        r = vault.enable(self.root_path)
        self.assertTrue(r.get("already"))
        self.assertEqual(kp.read_bytes(), key_bytes)   # 已有密钥绝不覆写

    def test_init_key_rejects_on_missing_extra(self):
        """cryptography 缺席 → enable 整体拒绝（密钥文件都不许落半截），
        root.json mode 保持 plain——fail-closed 不翻半截。"""
        with no_crypto():
            with self.assertRaises(vault.VaultUnavailable):
                vault.enable(self.root_path)
        self.assertEqual(vault.mode_of(self.root_path), "plain")
        self.assertFalse(vault.key_path(self.root_path).exists())

    def test_init_key_racing_loser_idempotent(self):
        """并发首建败者（exists() 探测与 O_EXCL 之间的窗口被胜者抢建）→
        幂等原样返回现有密钥，不裸抛 FileExistsError（2026-11-20 评审必改
        4②）。注入：os.open 对 vault.key 一律抛 FileExistsError 模拟败者。"""
        kp2 = self.tmp / "root2"
        cli_main(["--root", str(kp2), "init"])
        self.assertFalse(vault.key_path(kp2).exists())
        real_open = os.open

        def racing_open(path, flags, mode=0o777, **kw):
            if "vault.key" in str(path):
                raise FileExistsError("simulated concurrent first-create")
            return real_open(path, flags, mode, **kw)

        with mock.patch("os.open", new=racing_open):
            r = vault.init_key(kp2)
        self.assertEqual(r, vault.key_path(kp2))
        self.assertFalse(vault.key_path(kp2).exists())   # 败者不写盘

    def test_enable_rejects_uninitialized_root(self):
        bare = self.tmp / "bare"
        bare.mkdir()
        with self.assertRaises(vault.VaultUnavailable):
            vault.enable(bare)

    def test_enable_rejects_refused_root(self):
        """拒启根（启动校验器四类损毁任一）拒绝翻转 mode（M5-G4 评审必改）：
        损毁的授权配置下给真相源翻密文声明 = 给拒启根续命——fail-closed，
        密钥文件也不许先落（拒启门排在 init_key 之前）。"""
        (self.root_path / ".eco" / "acl.json").write_text("[[[", encoding="utf-8")
        with self.assertRaises(vault.VaultUnavailable) as cm:
            vault.enable(self.root_path)
        self.assertIn("acl.json:acl-corrupt", str(cm.exception))
        self.assertFalse(vault.key_path(self.root_path).exists(), "拒启根密钥不落")
        self.assertEqual(vault.mode_of(self.root_path), "plain")

    def test_key_file_is_0600_on_first_create(self):
        self.enable_vault()
        kp = vault.key_path(self.root_path)
        self.assertTrue(kp.is_file())
        self.assertTrue(kp.read_bytes().startswith(
            vault.KEY_HEADER.encode("utf-8")[:24]))
        if os.name == "nt":
            # Windows chmod 只有只读位语义（S_IMODE 回 0o666/0o444 系），
            # 权限位断言是 POSIX 口径——这里只断言独立路径与可读形态。
            self.assertTrue(vault.key_mode(self.root_path) is not None)
        else:
            self.assertEqual(oct(vault.key_mode(self.root_path)),
                             oct(0o600))
            self.assertEqual(vault.set_key_mode(self.root_path), 0o600)

    def test_key_missing_is_explicit_loss_warning(self):
        """密钥文件缺失 → status 丢失警告显式（蓝图风险表 7），recover 如实
        报损失面，不静默。"""
        self.enable_vault()
        kp = vault.key_path(self.root_path)
        old = kp.read_bytes()
        kp.unlink()
        st = vault.status(self.root_path)
        self.assertTrue(st["engaged"])
        self.assertFalse(st["key"]["exists"])
        self.assertIn("密钥文件缺失", st["warning"])
        rec = vault.recover(self.root_path)
        self.assertFalse(rec["ok"])
        self.assertTrue(any("密钥文件不存在" in e for e in rec["errors"]))
        kp.write_bytes(old)
        self.assertEqual(vault.status(self.root_path)["key"]["exists"], True)


# ── R1 roundtrip（store 写读挂点透明）─────────────────────────────────────

class TestRoundtrip(Base):
    def test_pending_pipeline_roundtrip_ciphertext_on_disk(self):
        """deposit→flush_md 落盘即密文；iter_candidates/candidate_lines 读回
        即明文——对调用方透明（行形与解析在明文上进行）。"""
        self.enable_vault()
        pipe = store.WritePipeline(self.root_path)
        try:
            r = pipe.deposit("work", "semantic", BODY, session="s1")
            self.assertTrue(r["ok"])
        finally:
            pipe.close()   # close = flush：密文落盘
        pend = list((self.root_path / "memories" / "pending")
                    .rglob("cand-*.md"))
        self.assertEqual(len(pend), 1)
        raw = pend[0].read_bytes()
        self.assertTrue(raw.lstrip().startswith(b"gAAAA"))   # 盘上是密文
        self.assertNotIn(BODY.encode("utf-8"), raw)          # 明文不在盘上
        # 读挂点透明解密：候选行、指纹口径全在明文上进行
        items = list(store.iter_candidates(self.root.pending))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0][3], BODY)
        self.assertEqual(store.candidate_lines(pend[0]), [BODY])
        # 解密后照常过消费判定（unconsumed_in_file 冷路径：strict 读+同口径指纹）
        self.assertEqual(store.unconsumed_in_file(
            pend[0], set(), pending_root=self.root.pending), 1)

    def test_detail_roundtrip_via_load_detail(self):
        """detail 密文（vault.write_text 写入——本批 detail 写面是白名单外
        已知边界，此处直写承证读挂点）经 load_detail 读回明文，fm 照常
        解析、损坏清单为空。"""
        self.enable_vault()
        fm = {"id": "mem-a", "type": "semantic", "scope": "work",
              "created": "2026-11-18T10:00:00"}
        vault.write_text(self.root_path, self.root.detail / "mem-a.md",
                         store.dump_frontmatter(fm, BODY))
        disk = (self.root.detail / "mem-a.md").read_bytes()
        self.assertTrue(disk.lstrip().startswith(b"gAAAA"))
        self.assertNotIn(BODY.encode("utf-8"), disk)
        items = store.load_detail(self.root.detail)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["name"], "mem-a")
        self.assertEqual(items[0]["body"], BODY)
        self.assertEqual(items[0]["fm"]["id"], "mem-a")
        self.assertEqual(items[0]["scope"], "work")
        self.assertEqual(store.scan_damaged(self.root.detail), [])

    def test_fernet_token_nondeterministic(self):
        """同一正文两次加密得到不同密文（随机 IV）——vault 下行级 git diff
        逐字节不可解的技术依据（R5 声明的根据，不是策略偏好）。"""
        self.enable_vault()
        t1 = vault.encrypt(self.root_path, BODY)
        t2 = vault.encrypt(self.root_path, BODY)
        self.assertNotEqual(t1, t2)
        self.assertEqual(vault.decrypt(self.root_path, t1), BODY)
        self.assertEqual(vault.decrypt(self.root_path, t2), BODY)


# ── R2 错误密钥拒读 ───────────────────────────────────────────────────────

class TestWrongKey(Base):
    def test_decrypt_rejects_wrong_key(self):
        self.enable_vault()
        token = vault.encrypt(self.root_path, BODY)
        old = self.swap_key()
        try:
            with self.assertRaises(vault.VaultKeyError):
                vault.decrypt(self.root_path, token)
        finally:
            self.restore_key(old)
        self.assertEqual(vault.decrypt(self.root_path, token), BODY)  # 换回即愈

    def test_load_detail_reports_unreadable_not_global(self):
        """错误密钥 ≠ 空文件：vault.read_md strict 抛 OSError → load_detail
        把条目排除在可见宇宙外并如实记损坏清单（H2：损坏必须可见，绝不
        当成「无正文/全局」放宽）。"""
        self.enable_vault()
        fm = {"id": "mem-a", "type": "semantic", "scope": "work",
              "created": "2026-11-18T10:00:00"}
        vault.write_text(self.root_path, self.root.detail / "mem-a.md",
                         store.dump_frontmatter(fm, BODY))
        old = self.swap_key()
        try:
            damaged: list[dict] = []
            items = store.load_detail(self.root.detail, damaged)
            self.assertEqual(items, [])               # 不进可见宇宙
            self.assertEqual(len(damaged), 1)
            self.assertEqual(damaged[0]["id"], "mem-a")
            self.assertIn("vault", damaged[0]["why"])
            self.assertIn("解密失败", damaged[0]["why"])
            self.assertEqual(len(store.scan_damaged(self.root.detail)), 1)
        finally:
            self.restore_key(old)
        self.assertEqual(len(store.load_detail(self.root.detail)), 1)

    def test_iter_candidates_sentinel_keeps_file_pending(self):
        """错误密钥下 iter_candidates 留 None 哨兵、文件留在 pending（门①
        下轮重整），候选不静默消失。"""
        self.enable_vault()
        f = self.root.pending / "cand-x.md"
        vault.write_text(self.root_path, f, "- [semantic] %s\n" % BODY)
        old = self.swap_key()
        try:
            cache: dict = {}
            items = list(store.iter_candidates(self.root.pending,
                                               text_cache=cache))
            self.assertEqual(items, [])
            self.assertIsNone(cache[f])               # 读失败哨兵
            self.assertTrue(f.exists())               # 文件留在 pending
        finally:
            self.restore_key(old)
        self.assertEqual(len(list(store.iter_candidates(self.root.pending))), 1)

    def test_flush_md_retries_buffered_on_missing_key(self):
        """flush_md 写挂点：密钥文件缺失（无钥绝不静默明文落盘）→ OSError →
        整批留缓冲等下次 flush 重试；密钥恢复后重试收敛。

        （错误密钥不影响**加密**方向——换钥后照常写出新钥密文，读侧才拒；
        写路径的 fail-closed 触发面是密钥缺失，用删文件触发。）"""
        self.enable_vault()
        pipe = store.WritePipeline(self.root_path)
        try:
            self.assertTrue(pipe.deposit("work", "semantic", BODY,
                                         session="s1")["ok"])
            kp = vault.key_path(self.root_path)
            old = kp.read_bytes()
            kp.unlink()
            try:
                self.assertEqual(pipe.flush_md(), 0)  # 一个文件都没写成
                self.assertTrue(pipe._md)             # 整批留缓冲
                self.assertFalse(
                    (self.root.pending / "work").is_dir() and
                    any((self.root.pending / "work").glob("cand-*.md")))
            finally:
                kp.write_bytes(old)                   # 密钥恢复
            self.assertGreater(pipe.flush_md(), 0)    # 重试收敛
            self.assertFalse(pipe._md)
        finally:
            pipe.close()
        pend = list((self.root_path / "memories" / "pending")
                    .rglob("cand-*.md"))
        self.assertEqual(store.candidate_lines(pend[0]), [BODY])


# ── R3 无 extra fail-closed ───────────────────────────────────────────────

class TestNoExtraFailClosed(Base):
    def test_capability_raises_everywhere(self):
        self.enable_vault()
        token = vault.encrypt(self.root_path, BODY)
        with no_crypto():
            with self.assertRaises(vault.VaultUnavailable):
                vault.encrypt(self.root_path, BODY)
            with self.assertRaises(vault.VaultUnavailable):
                vault.decrypt(self.root_path, token)
            with self.assertRaises(vault.VaultUnavailable):
                vault.write_text(self.root_path, self.root.pending / "x.md",
                                 BODY)
            with self.assertRaises(vault.VaultUnavailable):
                vault.enable(self.root_path)
            with self.assertRaises(vault.VaultUnavailable):
                vault.recover(self.root_path)
            st = vault.status(self.root_path)
            self.assertFalse(st["cryptography_extra"])
            self.assertIn("cryptography extra 缺席", st["reason"])
            self.assertIn("warning", st)

    def test_write_path_loud_not_silent_plaintext(self):
        """无 extra + vault 根 → 写路径炸响（RuntimeError 不被 OSError 容错
        吞掉）——绝不静默明文落盘；缓冲不毒化（extra 恢复后收敛）。"""
        self.enable_vault()
        pipe = store.WritePipeline(self.root_path)
        try:
            self.assertTrue(pipe.deposit("work", "semantic", BODY,
                                         session="s1")["ok"])
            with no_crypto():
                with self.assertRaises(vault.VaultUnavailable):
                    pipe.flush_md()
            self.assertTrue(pipe._md)                 # 行仍留缓冲，未丢
        finally:
            pipe.close()                              # extra 已恢复：正常收敛
        pend = list((self.root_path / "memories" / "pending")
                    .rglob("cand-*.md"))
        self.assertEqual(store.candidate_lines(pend[0]), [BODY])

    def test_plain_root_unaffected_by_missing_extra(self):
        """plain 根零影响（V5 旗标语义）：无 extra 下投递/读回逐字节旧行为。"""
        with no_crypto():
            pipe = store.WritePipeline(self.root_path)
            try:
                self.assertTrue(pipe.deposit("global", "semantic", BODY,
                                             session="s1")["ok"])
            finally:
                pipe.close()
            pend = list((self.root_path / "memories" / "pending")
                        .rglob("cand-*.md"))
            self.assertEqual(pend[0].read_bytes(),
                             ("- [semantic] %s\n" % BODY).encode("utf-8"))
            items = list(store.iter_candidates(self.root.pending))
            self.assertEqual(items[0][3], BODY)
            self.assertEqual(vault.status(self.root_path)["mode"], "plain")


# ── R4 密钥权限（0600）与 status ─────────────────────────────────────────

class TestKeyPermissionAndStatus(Base):
    def test_status_fields_shape(self):
        self.enable_vault()
        st = vault.status(self.root_path)
        self.assertEqual(st["mode"], "vault")
        self.assertTrue(st["cryptography_extra"])
        self.assertEqual(st["reason"], "")
        self.assertTrue(st["key"]["exists"])
        self.assertIn("bytes", st["key"])
        self.assertIn("mode", st["key"])
        self.assertNotIn("warning", st)   # 健康态不带警告键
        self.assertIn("restricted", st["git"])

    def test_key_mode_posix_only_assertion(self):
        if os.name != "nt":
            self.enable_vault()
            self.assertEqual(vault.key_mode(self.root_path), 0o600)
        else:
            # Windows：chmod 语义不同，只断言 key_mode 探测面在场不抛。
            self.enable_vault()
            self.assertIsNotNone(vault.key_mode(self.root_path))


# ── R5 git 受限声明 ───────────────────────────────────────────────────────

class TestGitRestricted(Base):
    def test_declaration_shape_single_source(self):
        r = vault.restrictions()
        self.assertTrue(r["restricted"])
        self.assertIn("降级", r["reason"])
        self.assertIn("解密快照级", r["snapshot_diff"])
        # 返回副本：调用方改动不污染声明单源
        r["restricted"] = False
        self.assertTrue(vault.restrictions()["restricted"])

    def test_declared_via_all_three_exits(self):
        self.enable_vault()
        self.assertTrue(vault.status(self.root_path)["git"]["restricted"])
        self.assertTrue(vault.enable(self.root_path)["git"]["restricted"])
        self.assertEqual(vault.mode_of(self.root_path), "vault")

    def test_plain_root_has_no_git_restriction(self):
        st = vault.status(self.root_path)
        self.assertEqual(st["mode"], "plain")
        self.assertIsNone(st["git"])


# ── R6 recover 演练 ───────────────────────────────────────────────────────

class TestRecover(Base):
    def setUp(self):
        super().setUp()
        self.enable_vault()
        fm = {"id": "mem-a", "type": "semantic", "scope": "work",
              "created": "2026-11-18T10:00:00"}
        self.f_cipher = self.root.detail / "mem-a.md"
        vault.write_text(self.root_path, self.f_cipher,
                         store.dump_frontmatter(fm, BODY))
        self.f_plain = self.root.detail / "mem-b.md"   # 开 vault 前在场的明文
        self.f_plain.write_text(store.dump_frontmatter(fm, "旧明文条目"),
                                encoding="utf-8")
        self.f_corrupt = self.root.detail / "mem-c.md"  # gAAAA 形态但解不开
        self.f_corrupt.write_bytes(b"gAAAAnope-not-a-token\n")

    def test_dry_run_invents_without_writing(self):
        snap = [f.read_bytes() for f in
                (self.f_cipher, self.f_plain, self.f_corrupt)]
        rec = vault.recover(self.root_path, dry_run=True)
        self.assertEqual(rec["scanned"], 3)
        self.assertEqual(rec["decrypted_ok"], 1)
        self.assertEqual(rec["plaintext"], 1)
        self.assertEqual(len(rec["errors"]), 1)
        self.assertEqual(rec["errors"][0]["file"], "mem-c.md")
        self.assertEqual(rec["rewritten"], 0)
        self.assertFalse(rec["ok"])
        self.assertEqual([f.read_bytes() for f in
                          (self.f_cipher, self.f_plain, self.f_corrupt)],
                         snap)                            # 盘面原状

    def test_plaintext_fallback_converts_and_converges(self):
        rec = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertEqual(rec["rewritten"], 1)             # 只收编明文文件
        self.assertFalse(self.f_plain.read_bytes()
                         .lstrip().startswith(b"---"))
        self.assertTrue(self.f_plain.read_bytes()
                        .lstrip().startswith(b"gAAAA"))
        # 幂等：第二遍全量 decrypted_ok、rewritten=0（收编后走密文分支）
        rec2 = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertEqual(rec2["decrypted_ok"], 2)
        self.assertEqual(rec2["plaintext"], 0)
        self.assertEqual(rec2["rewritten"], 0)
        # 收编后的明文文件照常可读（fm 解析不受加密影响）
        items = store.load_detail(self.root.detail)
        self.assertEqual({i["name"] for i in items}, {"mem-a", "mem-b"})

    def test_wrong_key_loss_surface_enumerated(self):
        """错误密钥 → 逐文件损失面如实枚举（演练的职责），密钥恢复后全绿。"""
        old = self.swap_key()
        try:
            rec = vault.recover(self.root_path)
            self.assertEqual(rec["scanned"], 3)
            self.assertEqual(rec["decrypted_ok"], 0)
            # 损失面 = 密文不可解两份（mem-a 换钥 + mem-c 坏密文）；
            # mem-b 是明文形态，计 plaintext 不算解密损失。
            self.assertEqual(len(rec["errors"]), 2)
            self.assertEqual(rec["plaintext"], 1)
            self.assertFalse(rec["ok"])
        finally:
            self.restore_key(old)
        rec2 = vault.recover(self.root_path)
        self.assertEqual(rec2["decrypted_ok"], 1)
        self.assertEqual(len(rec2["errors"]), 1)          # 坏密文仍在（如实）

    def test_recover_rejects_non_vault_root(self):
        plain_root = self.tmp / "plain2"
        cli_main(["--root", str(plain_root), "init"])
        rec = vault.recover(plain_root)
        self.assertEqual(rec["errors"], ["not-vault-root"])


# ── R6b recover 排除面（keyring 载体 / 非 UTF-8，2026-11-19 评审必改 2）─────

class TestRecoverCarrierExclusion(Base):
    """recover 的 plaintext fallback 不得收编 keyring per-item 密文载体
    （fm+gAAAA body）：收编 = 整个载体被根密钥再加密成裸 token，fm 结构丢失，
    keyring.open_item 从此永久 decrypt-failed（评审实测复现）。"""

    def setUp(self):
        super().setUp()
        self.enable_vault()
        from memory_ecology import keyring
        self.keyring = keyring

    def test_per_item_carrier_not_scanned_counted_or_consumed(self):
        r = self.keyring.seal(self.root_path, "vault-item-1", BODY)
        self.assertTrue(r["ok"], r)
        carrier = self.root_path / "memories" / "vault" / "vault-item-1.md"
        raw = carrier.read_bytes()
        plain = self.root.detail / "mem-plain.md"   # 真明文（收编面唯一对象）
        plain.write_text("开 vault 前的旧明文条目", encoding="utf-8")
        rec = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertEqual(rec["scanned"], 1)         # 载体不扫描不计数
        self.assertEqual(rec["plaintext"], 1)
        self.assertEqual(rec["rewritten"], 1)
        self.assertTrue(rec["ok"])
        self.assertEqual(carrier.read_bytes(), raw)  # 载体逐字节未动
        o = self.keyring.open_item(self.root_path, "vault-item-1")
        self.assertTrue(o["ok"], o)                  # open_item 照常可解
        self.assertEqual(o["body"], BODY)

    def test_fm_wrapped_token_body_outside_subtree_not_consumed(self):
        """防御纵深：子树外的同形态文件（fm 包裹 + gAAAA body）也不收编，
        如实报 errors 行（不静默）。"""
        decoy = self.root.detail / "decoy.md"
        decoy.write_text(store.dump_frontmatter(
            {"id": "decoy", "type": "vault", "cipher": "fernet", "fp": "x"},
            vault.encrypt(self.root_path, BODY)), encoding="utf-8")
        rec = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertFalse(rec["ok"])
        self.assertTrue(any("keyring" in e["why"] for e in rec["errors"]))
        self.assertTrue(decoy.read_text(encoding="utf-8")
                        .lstrip().startswith("---"))  # 未被收编成裸 token

    def test_non_utf8_plaintext_rejected_not_mangled(self):
        """收编前严格 UTF-8 校验：decode("replace") 会把非 UTF-8 字节永久替换
        成 U+FFFD 再加密（毁字节不可逆）——拒绝收编、盘面字节原样。"""
        raw = b"- [semantic] \xff\xfe binary \xac\n"
        f = self.root.detail / "mem-bin.md"
        f.write_bytes(raw)
        rec = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertFalse(rec["ok"])
        self.assertTrue(any("非 UTF-8" in e["why"] for e in rec["errors"]))
        self.assertEqual(f.read_bytes(), raw)        # 毁字节未发生


# ── R6c recover 排除面·未挂 vault 挂点的明文面（2026-11-19 评审必改 2②）─────

class TestRecoverUnhookedFaces(Base):
    """plaintext_fallback 不得收编「未挂 vault 挂点的明文面」（MEMORY.md/
    USER.md/user_candidates/pending/quarantine）：这些面的读写仍直连 paths 层
    明文（不经 store 解密挂点）——收编成密文 = 当场破坏该面。评审实测复现：
    init → 手写 memories/MEMORY.md → enable → recover(fallback=True) 得
    rewritten=1，随后 l1_resident 把 Fernet token 注入 L1 常驻段、门③ 候选
    索引读到密文。修复后 fallback 对未挂面报 errors 行拒绝收编（报错档，
    不静默漏收）；detail/ 明文照常收编（store 读路径已挂，收编主体）。"""

    def setUp(self):
        super().setUp()
        self.enable_vault()
        # 未挂面：逐面手写一份明文（评审探针同款起点）
        self.mem = self.root_path / "memories"
        (self.mem / "MEMORY.md").write_text("# L1\n\n§ 气候段正文\n",
                                            encoding="utf-8")
        (self.mem / "USER.md").write_text("# 用户画像\n\n§ 画像正文\n",
                                          encoding="utf-8")
        uc = self.mem / "user_candidates"
        uc.mkdir(parents=True, exist_ok=True)
        (uc / "trait-1.md").write_text(
            store.dump_frontmatter({"status": "observing"}, "观察中的画像 trait"),
            encoding="utf-8")
        pd = self.mem / "pending"
        pd.mkdir(parents=True, exist_ok=True)
        (pd / "cand-x.md").write_text("- [semantic] pending 明文候选行\n",
                                      encoding="utf-8")
        # 收编主体：detail 明文（store 读路径已挂）
        self.f_plain = self.root.detail / "mem-b.md"
        self.f_plain.write_text("开 vault 前的旧明文条目", encoding="utf-8")

    def test_fallback_refuses_unhooked_faces_and_collects_detail(self):
        rec = vault.recover(self.root_path, plaintext_fallback=True)
        # 收编只落 detail 明文；逐面 errors 行（报错档，不静默）
        self.assertEqual(rec["rewritten"], 1)
        self.assertTrue(self.f_plain.read_bytes().lstrip().startswith(b"gAAAA"))
        bad = {e["file"] for e in rec["errors"]
               if "未挂 vault 挂点的明文面" in e["why"]}
        self.assertEqual(bad, {"MEMORY.md", "USER.md", "trait-1.md",
                               "cand-x.md"})
        self.assertFalse(rec["ok"])
        # 盘面：未挂面文件逐字节原样（明文形态保留）
        self.assertTrue((self.mem / "MEMORY.md").read_text(encoding="utf-8")
                        .startswith("# L1"))
        self.assertTrue((self.mem / "user_candidates" / "trait-1.md")
                        .read_text(encoding="utf-8").startswith("---"))
        # 破坏面不复现：l1_resident 出明文段（不是 Fernet token），门③ 候选
        # 索引 parse_frontmatter 照常解析
        from memory_ecology import retrieve
        l1 = retrieve.l1_resident(self.root, mask=False)
        self.assertTrue(any("气候段正文" in s["text"]
                            for s in l1["memory"]["sections"]))
        fm, body = store.parse_frontmatter(
            (self.mem / "user_candidates" / "trait-1.md")
            .read_text(encoding="utf-8"))
        self.assertEqual(body, "观察中的画像 trait")
        self.assertEqual(fm.get("status"), "observing")

    def test_default_drill_counts_plaintext_without_unhooked_errors(self):
        """默认演练（不带 fallback）口径不变：明文面只计 plaintext 盘点，
        不因未挂面翻红（拒绝收编只属于收编请求）。"""
        rec = vault.recover(self.root_path)
        self.assertEqual(rec["rewritten"], 0)
        self.assertEqual(rec["plaintext"], 5)   # MEMORY/USER/trait/cand-x/detail
        self.assertEqual([e for e in rec["errors"]
                          if "未挂" in e.get("why", "")], [])
        self.assertTrue((self.mem / "MEMORY.md").read_bytes()
                        .startswith(b"# L1"))

    def test_fallback_rescan_closes_read_write_window(self):
        """写前复扫（2026-11-20 评审必改 4①）：逐文件读原在锁外——读后写窗口
        内并发 _md_append 刚追加的行会被收编整文件重写覆盖丢失。复扫与重写
        同持一把根级锁；复扫发现已变密文形态（并发改写）→ errors 行不收编，
        陈旧明文读**不得**覆盖回盘。注入：md_write_lock 进锁瞬间把文件改写成
        密文（模拟并发 _md_append 交错），断言拦截。先把 setUp 的存量明文收
        编掉——唯一在圈明文=本测 race 目标，排除相邻文件被注入写污染外层
        读的假阳性路径。"""
        rec0 = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertEqual(rec0["rewritten"], 1)          # 存量 mem-b 收编掉
        f = self.root.detail / "mem-race.md"
        f.write_text("窗口期前的旧明文", encoding="utf-8")
        orig_lock = vault.md_write_lock

        def racing(root):
            lock = orig_lock(root)

            class _Racing:
                def __enter__(self):
                    lock.__enter__()
                    # 并发 _md_append 在持锁窗口内把文件改成密文态
                    vault.write_text(root, f, "并发追加后的密文态")
                    return None

                def __exit__(self, *exc):
                    return lock.__exit__(*exc)

            return _Racing()

        vault.md_write_lock = racing
        try:
            rec = vault.recover(self.root_path, plaintext_fallback=True)
        finally:
            vault.md_write_lock = orig_lock
        self.assertTrue(any("写前复扫" in e.get("why", "")
                            for e in rec["errors"]), rec["errors"])
        self.assertFalse(rec["ok"])
        self.assertEqual(rec["rewritten"], 0)
        # 盘面保持并发改写后的密文态（陈旧明文读没有覆盖回来——窗口闭合）
        self.assertTrue(f.read_bytes().lstrip().startswith(b"gAAAA"))
        o = vault.decrypt(self.root_path,
                          f.read_bytes().decode("utf-8", "replace"))
        self.assertEqual(o, "并发追加后的密文态")


# ── R6d recover 收编后的单条消费面（2026-11-20 评审必改 2）─────────────────

class TestRecoverDetailConsumers(Base):
    """root.item 直连 paths.read_text 是「detail/ 已挂」口径的残留洞：
    recover fallback 收编 detail/ 明文后，cmd_load/门④ merge/contradiction
    /dedup/distill_md 全部经 root.item 取单条——直读会把 fm+gAAAA token 当
    正文。修复：root.item 经 store.md_read 透明读（挂 store 读路径，评审
    给的两条修复路径取挂点档），收编照常成立。"""

    def setUp(self):
        super().setUp()
        self.enable_vault()
        fm = {"id": "mem-b", "type": "semantic", "scope": "work",
              "created": "2026-11-18T10:00:00"}
        self.f_plain = self.root.detail / "mem-b.md"   # 开 vault 前的明文
        self.f_plain.write_text(store.dump_frontmatter(fm, "旧明文条目正文"),
                                encoding="utf-8")
        rec = vault.recover(self.root_path, plaintext_fallback=True)
        self.assertEqual(rec["rewritten"], 1, rec)
        self.assertTrue(self.f_plain.read_bytes().lstrip().startswith(b"gAAAA"))

    def test_root_item_reads_plaintext_after_collection(self):
        """收编后 root.item 读出明文（fm/body 照常解析），不是 token。"""
        r = rootmod.Root(self.root_path).open()
        it = r.item("mem-b")
        self.assertIsNotNone(it)
        self.assertEqual(it["body"], "旧明文条目正文")
        self.assertEqual(it["fm"].get("id"), "mem-b")

    def test_cmd_load_returns_plaintext_not_token(self):
        """cmd_load（注入 wire 面）收编后出明文正文——token 直吐即旁路。"""
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.root_path), "load", "mem-b"])
        self.assertEqual(code, 0)
        out = json.loads(buf.getvalue().strip().splitlines()[-1])
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["body"], "旧明文条目正文")

    def test_wrong_key_reads_none_not_token(self):
        """换钥后单文件读解密失败 → None（与 damage_reason 同口径：损坏条目
        不假装可读）——绝不把 token 当正文返回。"""
        old = self.swap_key()
        try:
            r = rootmod.Root(self.root_path).open()
            self.assertIsNone(r.item("mem-b"))
        finally:
            self.restore_key(old)

    def test_write_item_refuses_ciphertext_target(self):
        """形态自证（2026-11-20 评审必改 4④）：vault 根上 write_item 重写
        既有密文 detail 文件 = 明文覆盖密文毁真相源 → VaultModeDrift 炸响。"""
        r = rootmod.Root(self.root_path).open()
        with self.assertRaises(vault.VaultModeDrift):
            r.write_item("mem-b", {"id": "mem-b", "type": "semantic",
                                   "scope": "work"}, "明文重写")
        # 新建（盘上无目标）不受影响——未挂写面的明文过渡态口径不变
        p = r.write_item("new-plain", {"id": "new-plain"}, "新明文条目")
        self.assertTrue(p.is_file())


# ── R9 mode_of fail-open 的盘面形态自证（2026-11-20 评审必改 4④）───────────

class TestAssertPlainTarget(Base):
    """assert_plain_target：写前查盘面字节（不依赖 root.json 可读）——盘上
    已是 gAAAA 密文形态而写路径按明文落盘 → VaultModeDrift。store._md_append
    /store.md_write/root.write_item 三个 plain 写面同挂。**密钥存在门控**：
    只有根内存在 .eco/vault.key（密文只可能出自有过密钥的根）才做盘面头读
    ——无钥 plain 根零成本跳过（Defender 首读扫描税：无门控时 durable 写
    管线 5000 行实测 28497ms vs 基线 3248，8.8×）。"""

    def test_no_key_root_skips_guard(self):
        """无钥 plain 根（99% 根的常态）：守卫直接跳过——哪怕盘上被手植
        gAAAA 形态文件也不炸（门控的如实边界：外来密文不可能出自本根密钥，
        其暴露归 decrypt 读面；写面不为它付 Defender 首读税）。明文/不存在
        目标照常放行。"""
        p = self.root_path / "memories" / "x.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(vault.KEY_HEADER + "gAAAAfake-token-on-keyless-root\n",
                     encoding="utf-8")
        self.assertFalse(vault.key_path(self.root_path).exists())
        vault.assert_plain_target(self.root_path, p)            # 不炸（门控跳过）
        vault.assert_plain_target(self.root_path,
                                  self.root.detail / "no-such.md")

    def test_keyed_root_refuses_cipher_form_direct(self):
        """有钥根：盘上 gAAAA → VaultModeDrift（守卫本体）。"""
        vault.init_key(self.root_path)
        f = self.root_path / "memories" / "x.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(vault.encrypt(self.root_path, "已是密文的内容") + "\n",
                     encoding="utf-8")
        with self.assertRaises(vault.VaultModeDrift):
            vault.assert_plain_target(self.root_path, f)
        plain = self.root_path / "memories" / "y.md"
        plain.write_text("明文", encoding="utf-8")
        vault.assert_plain_target(self.root_path, plain)        # 不炸

    def test_store_md_append_refuses_cipher_form(self):
        """_md_append plain 分支：盘上 gAAAA → VaultModeDrift（不静默明文
        拼上密文）。mode 判定保持 plain——纯盘面形态触发（fail-open 兜底）。"""
        vault.init_key(self.root_path)   # plain 根上直接备钥（不翻 mode）
        f = self.root_path / "memories" / "pending" / "c.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(vault.encrypt(self.root_path, "已是密文的内容") + "\n",
                     encoding="utf-8")
        self.assertEqual(vault.mode_of(self.root_path), "plain")
        with self.assertRaises(vault.VaultModeDrift):
            store._md_append(self.root_path, f, "- [semantic] 明文行\n")

    def test_store_md_write_refuses_cipher_form(self):
        vault.init_key(self.root_path)
        f = self.root_path / "memories" / "quarantine" / "q.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(vault.encrypt(self.root_path, "已是密文的内容") + "\n",
                     encoding="utf-8")
        self.assertEqual(vault.mode_of(self.root_path), "plain")
        with self.assertRaises(vault.VaultModeDrift):
            store.md_write(self.root_path, f, "明文覆盖")

    def test_cmd_deposit_plain_write_refuses_cipher_form(self):
        """cmd_deposit 直写面的形态自证（2026-11-20 评审必改 2，本批收口）：
        vault 根 + mode fail-open（root.json 缺 mode 键——损坏向量已被 root
        层 readonly 拒，缺键向量直达此处）下，盘上候选文件已是密文形态而
        CLI 直写按明文 append → VaultModeDrift 炸响，经 main 归口 internal
        回执（fail-closed 不静默明文拼上密文）；盘面字节原样。"""
        self.enable_vault()
        from memory_ecology.cli import main as cli_main
        day = paths.today().replace("-", "")
        pend = self.root.pending / ("cand-%s-s1.md" % day)
        pend.parent.mkdir(parents=True, exist_ok=True)
        pend.write_text(vault.encrypt(self.root_path, "管线写入的密文候选") + "\n",
                        encoding="utf-8")
        # root.json 缺 mode 键（合法 JSON——mode_of fail-open → plain）
        mp = self.root_path / ".eco" / "root.json"
        meta = json.loads(mp.read_text(encoding="utf-8"))
        meta.pop("mode", None)
        mp.write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                      encoding="utf-8")
        self.assertEqual(vault.mode_of(self.root_path), "plain")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli_main(["--root", str(self.root_path), "deposit",
                             "--session", "s1", "--text", "明文候选行"])
        self.assertEqual(code, 4)     # main 对非 ok/readonly/exit 形回 4
        out = json.loads(buf.getvalue().strip().splitlines()[-1])
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "internal")
        self.assertIn("VaultModeDrift", out["detail"])
        # 盘面字节原样（明文行没有拼上密文）
        self.assertTrue(pend.read_bytes().lstrip().startswith(b"gAAAA"))
        self.assertNotIn("明文候选行".encode("utf-8"), pend.read_bytes())


# ── R8 vault 根并发不丢行（2026-11-19 评审必改 1）──────────────────────────

class TestVaultConcurrency(Base):
    """plain 根被 test_core.test_concurrent_deposit_no_loss 钉住的并发不丢行
    契约在 vault 根同样成立：候选 md 追加在 vault 档是「读-改-整文件密文
    重写」（Fernet 整块密码无流追加，O_APPEND 字节追加语义不存在），读-改-
    写窗口由 vault.md_write_lock 根级锁串行化——无锁时评审实测 4 进程×20 条
    剩 40/80（plain 对照 80/80）。4 进程 × 10 条同 session（同一 pending 文件
    ）并发投递，flush_limit=3 强制每进程多轮重写放大窗口。"""

    def test_concurrent_deposit_no_loss(self):
        self.enable_vault()
        procs = []
        for w in range(4):
            code = (
                "import sys\n"
                "sys.path.insert(0, %r)\n"
                "from memory_ecology import store\n"
                "p = store.WritePipeline(%r, flush_limit=3)\n"
                "try:\n"
                "    for i in range(10):\n"
                "        r = p.deposit('work', 'semantic', "
                "'vault 并发投递 worker %d 条目 %%d' %% i, session='s1')\n"
                "        assert r['ok'], r\n"
                "finally:\n"
                "    p.close()\n"
                % (str(REPO / "src"), str(self.root_path), w))
            procs.append(subprocess.Popen(
                [sys.executable, "-c", code], stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE))
        for p in procs:
            _out, err = p.communicate(timeout=180)
            self.assertEqual(p.returncode, 0,
                             "worker 失败：%s" % (err or b"")[:400])
        items = list(store.iter_candidates(self.root.pending))
        self.assertEqual(len(items), 40, "vault 根并发丢行：%d/40" % len(items))
        # 并发下盘面无明文破口（逐文件密文形态）
        for f in (self.root_path / "memories" / "pending").rglob("*.md"):
            self.assertTrue(f.read_bytes().lstrip().startswith(b"gAAAA"))
        # 重放收敛：全部 flush 已排空暂存表 → replay no-op，且不放大重复行
        conn = self.root.connect()
        try:
            out = store.replay_pending(conn, self.root_path)
        finally:
            conn.close()
        self.assertEqual(out["staged"], 0)
        self.assertEqual(out["replayed"], 0)
        items2 = list(store.iter_candidates(self.root.pending))
        self.assertEqual(len(items2), 40, "replay 放大重复行")


# ── Fernet 缓存跨根并发（M5-G4 评审必改：双槽 clear/extend 曾跨根用钥）──────

class TestFernetCacheCrossRoot(Base):
    """_FERNET_CACHE 多根并发安全（评审实测复现的洞：10s 双根双线程探针
    111 次 IndexError + 1974 次跨根用钥——他线程 clear 后本线程读槽位拿到
    别根实例，encrypt 把本租户明文用他租户的钥封密文落盘）。dict 按 key 字
    节缓存后本探针钉死：任意线程交错下实例恒属本根密钥。"""

    def test_dual_root_threads_never_mispair(self):
        import threading
        import time
        root_a = self.root_path
        root_b = self.tmp / "root-b"
        cli_main(["--root", str(root_b), "init"])
        vault.enable(root_a)
        vault.enable(root_b)
        self.assertNotEqual(vault._load_key(root_a), vault._load_key(root_b),
                            "前置：两根密钥必须不同（独立路径首建）")
        failures: list[str] = []
        stop = threading.Event()

        def hammer(rp, other, mark):
            # 线程内不直接 assert（unittest 断言炸在线程里不进测试结果）——
            # 失败一律收账 failures，主线程统一断言。
            i = 0
            try:
                while not stop.is_set() and i < 4000:
                    text = "明文 %s 第 %d 笔" % (mark, i)
                    token = vault.encrypt(rp, text)
                    if vault.decrypt(rp, token) != text:
                        failures.append("%s round-trip 漂移 @%d" % (mark, i))
                    try:
                        vault.decrypt(other, token)
                        failures.append("%s 跨根用钥（他根钥解开了本根密文）@%d"
                                        % (mark, i))
                    except vault.VaultKeyError:
                        pass
                    i += 1
            except Exception as exc:    # noqa: BLE001 - 探针异常如实收账
                failures.append("%s 异常：%s: %s"
                                % (mark, type(exc).__name__, str(exc)[:120]))

        n0 = len(vault._FERNET_CACHE)
        old = sys.getswitchinterval()
        sys.setswitchinterval(1e-6)     # 放大线程交错（评审探针同口径）
        threads = [threading.Thread(target=hammer, args=(root_a, root_b, "A")),
                   threading.Thread(target=hammer, args=(root_b, root_a, "B")),
                   threading.Thread(target=hammer, args=(root_a, root_b, "A2")),
                   threading.Thread(target=hammer, args=(root_b, root_a, "B2"))]
        try:
            for t in threads:
                t.start()
            time.sleep(2.0)             # 评审 10s 探针的缩短档：交错已足够密
        finally:
            stop.set()
            sys.setswitchinterval(old)
            for t in threads:
                t.join(timeout=30)
        self.assertEqual(failures, [], "跨根并发探针失败：%s" % failures[:4])
        self.assertEqual(len(vault._FERNET_CACHE), n0 + 2,
                         "每根密钥恰一实例（不跨键错配、不重复堆积）")


class TestCacheBound(unittest.TestCase):
    """双模块级缓存的规模上界（2026-11-21 评审必改：只进不出是慢泄漏——
    常驻进程（eco serve）多租户联邦下随租户数/换钥次数线性增长；上界以
    _CACHE_MAX_ENTRIES 常量钉住，FIFO 淘汰只付一次重建税、无正确性代价）。"""

    def test_cache_put_fifo_bounded(self):
        cache: dict = {}
        for i in range(vault._CACHE_MAX_ENTRIES):
            vault._cache_put(cache, "k%d" % i, i)
        self.assertEqual(len(cache), vault._CACHE_MAX_ENTRIES)
        # 超界插入：FIFO 弹最旧插入键，新键进、总量钉在上界
        vault._cache_put(cache, "k-new", -1)
        self.assertEqual(len(cache), vault._CACHE_MAX_ENTRIES)
        self.assertNotIn("k0", cache, "FIFO 必须淘汰最旧插入键")
        self.assertEqual(cache["k-new"], -1)
        # 重复写既有键不触发淘汰（刷新不换序语义由调用方持有，这里只钉量）
        vault._cache_put(cache, "k1", 100)
        self.assertEqual(len(cache), vault._CACHE_MAX_ENTRIES)
        self.assertIn("k1", cache)

    def test_mode_cache_bounded_over_many_roots(self):
        """_MODE_CACHE 实路径：N 个临时根轮流询问 mode_of → 缓存量钉在
        上界（多租户联邦的规模形态），且淘汰后重问结果仍正确（戳重建）。"""
        base = Path(tempfile.mkdtemp(prefix="eco-vaultcache-"))
        try:
            rps = []
            for i in range(vault._CACHE_MAX_ENTRIES + 20):
                rp = base / ("r%03d" % i)
                (rp / ".eco").mkdir(parents=True)
                (rp / ".eco" / "root.json").write_text(
                    json.dumps({"root_id": "rid%03d" % i, "mode": "vault"}),
                    encoding="utf-8")
                rps.append(rp)
            for j, rp in enumerate(rps):
                self.assertEqual(vault.mode_of(rp), "vault",
                                 "第 %d 根 mode 误判" % j)
            self.assertLessEqual(len(vault._MODE_CACHE),
                                 vault._CACHE_MAX_ENTRIES,
                                 "_MODE_CACHE 超上界（慢泄漏口未钉住）")
            # FIFO 淘汰后最早的根已不在缓存：重问必须重建并给出同值
            self.assertEqual(vault.mode_of(rps[0]), "vault")
        finally:
            shutil.rmtree(base, ignore_errors=True)


# ── R9 vault 根隔离副本密文落盘（2026-11-19 评审必改 3）────────────────────

class TestQuarantineVaulted(Base):
    def test_quarantine_copy_is_ciphertext_on_disk(self):
        """vault 根上写入面拒收的凭据隔离副本同样密文落盘——明文凭据不落盘
        （评审实测：裸 paths.write_atomic 时磁盘字节含凭据原文，是「直读得
        密文」在最高敏感内容类别上的破口）。"""
        self.enable_vault()
        secret = "AKIAIOSFODNN7EXAMPLE"
        pipe = store.WritePipeline(self.root_path)
        try:
            r = pipe.deposit("work", "semantic",
                             "钥匙 %s 顺手存一下" % secret, session="s1")
        finally:
            pipe.close()
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "pii-credential-reject")
        q = list((self.root_path / "memories" / "quarantine").glob("*.md"))
        self.assertEqual(len(q), 1)
        raw = q[0].read_bytes()
        self.assertTrue(raw.lstrip().startswith(b"gAAAA"))   # 盘上是密文
        self.assertNotIn(secret.encode("utf-8"), raw)        # 明文不在盘上


# ── R7 plain 根零行为变化 ─────────────────────────────────────────────────

class TestPlainRootUnchanged(Base):
    def test_plain_root_is_byte_for_byte_legacy(self):
        """mode=plain（默认）：写盘是明文行形、读回原样——挂点对 99% 的
        plain 根零行为变化（test_core/test_write_pipeline 全量回护）。"""
        self.assertEqual(vault.mode_of(self.root_path), "plain")
        self.assertFalse(vault.engaged(self.root_path))
        pipe = store.WritePipeline(self.root_path)
        try:
            self.assertTrue(pipe.deposit("global", "semantic", BODY,
                                         session="s1")["ok"])
        finally:
            pipe.close()
        pend = list((self.root_path / "memories" / "pending")
                    .rglob("cand-*.md"))
        self.assertEqual(pend[0].read_bytes(),
                         ("- [semantic] %s\n" % BODY).encode("utf-8"))
        self.assertEqual(store.candidate_lines(pend[0]), [BODY])


if __name__ == "__main__":
    unittest.main(verbosity=2)
