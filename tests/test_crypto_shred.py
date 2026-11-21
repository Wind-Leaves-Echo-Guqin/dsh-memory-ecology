#!/usr/bin/env python3
"""crypto-shredding property 测试（V7/⑯ 目标 2，M5-G2-2 重做版）——本项交付物。

验收口径（反馈原文逐条拆成可跑判据，真源 docs/超越SOTA蓝图-v3.5.0-设计.md
§4⑯ 目标 2 / §11⑯ / V3 红线）：

  · **销钥后密文不可解**       P2 三出口同钉：回执层 open_item fail-closed
                              （error=shredded）∧ 密码层错钥 InvalidToken
                              （拒绝在 Fernet HMAC，不在回执壳）∧ 全根字节
                              扫描钥材料零命中（唯一钥材料确已不在场）。
  · **账本 tombstone/hash 在** P2 账面判据：gate4 archive 恰一行、note 首缀
                              crypto-shred、note 内 fp == fingerprint("vault",
                              明文) == 密文 fm 的 fp——hash 在 fm 与 tombstone
                              双处永留且互证（账凭与盘上密文绑定同一明文）。
  · **「永不物理删除」红线**   P2 红线判据：密文载体字节逐一恒等 ∧ memories/
                              树快照（文件集+逐字节）销毁前后恒等 ∧ 全根文件
                              集差恰 = 被销键文件一枚（unlink 只发生在
                              .eco/keyring/，V3 树内零 unlink）。
  · **「被遗忘权」两全**       P1+P2 合取：被遗忘权的成立判据 = 键材料消失
                              （P2 真擦除）而密文+账凭永留（红线）——两半在同
                              一销毁回执内同真，缺一即假；明文条目整库不可读
                              （P1 at-rest）+ 他人条目照常可解（P2 per-item）。
  · **清单内无 holder 占据**   蓝图 §4⑯ 目标 2 定位语（C 级自证轴）——本文件
                              即该组合的可跑判据/receipts 来源，不冒充对表。

property 驱动：固定种子 rng 生成 4 个独立场景（条数/语料/删除请求子集与顺序
均随机）——删除请求按真实语义乱序到达且只覆盖子集（控制条留下验证 per-item
粒度），每个销毁回执内逐条断言上述合取。语料每条内嵌 128 位唯一标记（needle
不撞 b64 密文/账行）。**不冒充评测也不冒充穷举证明**：stdink-only 无
hypothesis，「数学上不可解」的真证明是 Fernet（AES-128-CBC+HMAC-SHA256，
cryptography extra）构造 + 钥材料不在场（全根扫描）；测试钉的是机制行为。

运行：
    python tests/test_crypto_shred.py       # 全部（extra 缺席时 P1/P2 跳过）
    python tests/test_crypto_shred.py -v
"""
from __future__ import annotations

import gc
import json
import os
import random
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

from memory_ecology import keyring, ledger, paths, store     # noqa: E402
from memory_ecology.cli import main as cli_main              # noqa: E402

_EXTRA = keyring.extra_available()

# property 场景种子（确定性）：场景数/条数/语料/删除序全部由此派生。
_CASE_SEEDS = (0x51ED1, 0x51ED2, 0x51ED3, 0x51ED4)
_TOPICS = ("部署", "诊疗记录", "合同", "会话纪要", "住址")
_BODIES = ("当事人标识 %s 的完整档案", "密钥轮换记录 %s 全文",
           "收件与付款明细 %s 原样", "私人通讯摘录 %s 未删节")
_TAILS = ("——涉个人数据，删除请求覆盖。", "——保留密文与账面凭据。",
          "——Art.17 覆盖范围。")
_REASONS = ("用户行使被遗忘权", "GDPR Art.17 删除请求", "数据主体撤回同意", "")


def _corpus(rng: random.Random) -> str:
    """变长变内容语料：每条内嵌 128 位唯一标记，2-5 节拼接后截到 1200 字。"""
    chunks = []
    for _ in range(rng.randrange(2, 6)):
        marker = "%032x" % rng.getrandbits(128)
        chunks.append("%s#%s：%s（%s）" % (
            rng.choice(_TOPICS), marker, rng.choice(_BODIES) % marker,
            rng.choice(_TAILS)))
    return "\n".join(chunks)[:1200]


def _byte_scan(root_path: Path, needle: bytes) -> int:
    """全根字节扫描：含 needle 的文件数（真擦除/at-rest 的取数算子）。
    -wal/-shm 侧车文件可能在本函数 rglob 与 read 之间消失（WAL 连接
    关闭即清理）——消失即跳过（其内容是账本页，不持钥不持明文）。"""
    n = 0
    for f in root_path.rglob("*"):
        if not f.is_file():
            continue
        try:
            if needle in f.read_bytes():
                n += 1
        except OSError:
            continue   # 侧车文件竞态消失（见上），不计入
    return n


def _tree_snapshot(base: Path) -> dict:
    """子树快照：relpath → 字节（红线判据：文件集与字节双重恒等）。
    sqlite 侧车（-wal/-shm）是连接生命周期的暂态物，不是记忆内容——
    从快照排除，否则连接关闭时序会让红线判据假翻。"""
    return {p.relative_to(base).as_posix(): p.read_bytes()
            for p in base.rglob("*") if p.is_file()
            and not p.name.endswith(("-wal", "-shm"))}


def _gate4_rows(root_path: Path, item_id: str) -> list:
    conn = ledger.open_ro(root_path / "eco.db")
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM ledger_events WHERE gate='gate4' AND "
            "action='archive' AND subject_id=?", (item_id,))]
    finally:
        conn.close()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-shred-"))
        self.root_path = self.tmp / "root"
        cli_main(["--root", str(self.root_path), "init"])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


@unittest.skipUnless(_EXTRA, "cryptography extra 缺席（V5：能力流关闭——"
                            "property 需要真加密）")
class TestShreddingProperty(Base):
    """P1/P2 主 property：4 场景 × 随机删除序，每回执内断言完整合取。"""

    def test_shredding_property_unsolvable_tombstone_redline(self):
        for case_no, case_seed in enumerate(_CASE_SEEDS):
            rng = random.Random(case_seed)
            n = rng.randrange(4, 9)
            ids = ["shred-item-%d-%02d" % (case_no, i) for i in range(n)]
            texts, vault_fp, key_path_bytes = {}, {}, {}
            with self.subTest(case=case_no, seed=case_seed):
                # ── 密封 + P1 at-rest/roundtrip（删除前基线）──
                for item_id in ids:
                    text = _corpus(rng)
                    r = keyring.seal(self.root_path, item_id, text)
                    self.assertTrue(r["ok"], r)
                    texts[item_id] = text
                    vault_fp[item_id] = r["fp"]
                    # at-rest：明文整库零命中（加密圈收口，明文不出根）
                    self.assertEqual(
                        _byte_scan(self.root_path, text.encode("utf-8")), 0,
                        "明文泄漏于根内: %s" % item_id)
                    # roundtrip 恒等 + fm 交叉核对
                    o = keyring.open_item(self.root_path, item_id)
                    self.assertTrue(o["ok"], o)
                    self.assertEqual(o["body"], text)
                    self.assertTrue(o.get("fp_match"))
                    self.assertEqual(o.get("fp"), vault_fp[item_id])
                    # 唯一钥材料恰 1 份（键文件本体）
                    kb = keyring.key_path(self.root_path, item_id).read_bytes()
                    self.assertEqual(_byte_scan(self.root_path, kb), 1)
                    key_path_bytes[item_id] = kb
                # 基线快照：memories/ 树（文件集+字节）、全根文件集
                mem_before = _tree_snapshot(self.root_path / "memories")
                root_files_before = _tree_snapshot(self.root_path)
                # fm fp == seal 回执 fp（hash 双处永留的盘面那处，先验）
                fm, _ = store.parse_frontmatter(paths.read_text(
                    keyring.vault_path(self.root_path, ids[0]), strict=True))
                self.assertEqual(str(fm.get("fp", "")), vault_fp[ids[0]])
                # ── 删除请求：乱序、只覆盖子集（控制条 = 未请求条目）──
                victims = rng.sample(ids[1:], rng.randrange(1, n - 1))
                rng.shuffle(victims)
                for k, item_id in enumerate(victims):
                    fp = vault_fp[item_id]
                    r = keyring.shred(self.root_path, item_id,
                                      reason=rng.choice(_REASONS))
                    self.assertTrue(r["ok"], r)
                    self.assertEqual(r.get("fp"), fp)
                    # 真擦除：键文件不在场 + 钥材料全根零命中
                    self.assertFalse(
                        keyring.key_path(self.root_path, item_id).is_file())
                    self.assertEqual(_byte_scan(
                        self.root_path,
                        key_path_bytes[item_id]), 0)
                    # 不可解（回执层）
                    o = keyring.open_item(self.root_path, item_id)
                    self.assertFalse(o["ok"])
                    self.assertEqual(o["error"], "shredded")
                    # tombstone/hash 在：恰一行、首缀、fp 三方互证
                    rows = _gate4_rows(self.root_path, item_id)
                    self.assertEqual(len(rows), 1)
                    self.assertTrue(rows[0]["note"].startswith("crypto-shred"))
                    self.assertIn(fp, rows[0]["note"])
                    self.assertTrue(keyring.shredded(self.root_path, item_id))
                    # 红线：memories/ 树文件集+逐字节恒等；全根文件集差恰=
                    # 至此已被销键文件的集合（unlink 只发生在 .eco/keyring/）
                    self.assertEqual(
                        _tree_snapshot(self.root_path / "memories"), mem_before)
                    diff = ({p for p in root_files_before}
                            - {p for p in _tree_snapshot(self.root_path)})
                    self.assertEqual(diff, {
                        ".eco/keyring/%s.key" % v for v in victims[:k + 1]})
                    # per-item 粒度：其余在场条目（含控制条）照常可解
                    for other in ids:
                        if other in victims[:k + 1]:
                            continue
                        o2 = keyring.open_item(self.root_path, other)
                        self.assertTrue(o2["ok"], o2)
                        self.assertEqual(o2["body"], texts[other])
                    # 幂等收敛：重发同请求 → duplicate ack、不落第二行、
                    # 密文仍恒等（删除请求重试要 ack，不要第二份账）
                    r2 = keyring.shred(self.root_path, item_id)
                    self.assertTrue(r2["ok"])
                    self.assertTrue(r2.get("duplicate"))
                    self.assertEqual(len(_gate4_rows(self.root_path, item_id)),
                                     1)
                    self.assertEqual(
                        keyring.vault_path(self.root_path,
                                           item_id).read_bytes(),
                        mem_before["vault/%s.md" % item_id])
                # ── 收尾：控制条零 tombstone 且全程可解 ──
                for survivor in ids:
                    if survivor in victims:
                        continue
                    self.assertEqual(
                        len(_gate4_rows(self.root_path, survivor)), 0)
                    o = keyring.open_item(self.root_path, survivor)
                    self.assertTrue(o["ok"], o)
                    self.assertEqual(o["body"], texts[survivor])

    def test_unsolvable_at_crypto_layer_not_receipt_shell(self):
        """密码层探针：错钥直解 token → InvalidToken（拒绝在 Fernet HMAC）；
        把 token 换进他条载体后 open 也 fail-closed——「不可解」不依赖
        open_item 的回执分类。不冒充穷举证明（见模块 docstring）。"""
        from cryptography.fernet import Fernet, InvalidToken
        a, b = "probe-a", "probe-b"
        self.assertTrue(keyring.seal(self.root_path, a, "甲的隐私内容")["ok"])
        self.assertTrue(keyring.seal(self.root_path, b, "乙的隐私内容")["ok"])
        token_b = store.parse_frontmatter(paths.read_text(
            keyring.vault_path(self.root_path, b)))[1].strip()
        key_a = keyring.key_path(self.root_path, a).read_bytes().strip()
        with self.assertRaises(InvalidToken):
            Fernet(key_a).decrypt(token_b.encode("ascii"))
        fm_a, _ = store.parse_frontmatter(paths.read_text(
            keyring.vault_path(self.root_path, a)))
        paths.write_atomic(keyring.vault_path(self.root_path, a),
                           store.dump_frontmatter(fm_a, token_b))
        o = keyring.open_item(self.root_path, a)
        self.assertFalse(o["ok"])
        self.assertEqual(o["error"], "decrypt-failed")


class TestErasureWithoutExtra(Base):
    """降级档被遗忘权（P5）：销毁不依赖 cryptography extra——extra 缺席时
    seal/open fail-closed，删除请求仍可履行（落账+销键）。"""

    def _missing(self):
        return mock.patch.object(keyring, "_crypto",
                                 side_effect=keyring.ExtraMissing("simulated"))

    def test_seal_open_fail_closed_without_extra(self):
        with self._missing():
            r = keyring.seal(self.root_path, "noextra", "隐私内容")
            self.assertFalse(r["ok"])
            self.assertEqual(r["error"], "crypto-extra-missing")
            self.assertFalse(keyring.vault_path(self.root_path, "noextra").exists())
            self.assertFalse(keyring.key_path(self.root_path, "noextra").exists())
            self.assertEqual(
                keyring.open_item(self.root_path, "noextra")["error"],
                "no-such-item")

    @unittest.skipUnless(_EXTRA, "需要先真密封才能测「密封后 extra 缺席」")
    def test_sealed_then_extra_missing_open_refused_shred_fulfills(self):
        """密封后 extra 缺席：open 拒（不可读也不可解）；销毁照常成立——
        回执 ok、tombstone 在、键消失；extra 回来后 tombstone 在 → 仍拒读
        （error=shredded）。被遗忘权在降级档不因 extra 缺席失效。"""
        item = "noextra-shred"
        self.assertTrue(keyring.seal(self.root_path, item, "降级档销毁条目")["ok"])
        with self._missing():
            o = keyring.open_item(self.root_path, item)
            self.assertFalse(o["ok"])
            self.assertEqual(o["error"], "crypto-extra-missing")
            r = keyring.shred(self.root_path, item)
            self.assertTrue(r["ok"], r)
        self.assertFalse(keyring.key_path(self.root_path, item).is_file())
        self.assertTrue(keyring.shredded(self.root_path, item))
        self.assertEqual(len(_gate4_rows(self.root_path, item)), 1)
        o = keyring.open_item(self.root_path, item)
        self.assertFalse(o["ok"])
        self.assertEqual(o["error"], "shredded")

    def test_shred_fulfills_eraser_request_with_broken_crypto_entry(self):
        """_crypto 入口本身坏掉（连真 extra 在场都被 mock 拦）：手造 vault
        骨架模拟「密文在场、钥材料从未存在」的退化态，删除请求仍收敛——
        tombstone 落账、fm fp 进 note、无键可销也 ok。"""
        item = "broken-crypto"
        fp = paths.fingerprint("vault", "退化态条目")
        paths.write_atomic(keyring.vault_path(self.root_path, item),
                           store.dump_frontmatter(
                               {"id": item, "type": "vault", "fp": fp},
                               "not-a-real-token"))
        with self._missing():
            r = keyring.shred(self.root_path, item)
            self.assertTrue(r["ok"], r)
        rows = _gate4_rows(self.root_path, item)
        self.assertEqual(len(rows), 1)
        self.assertIn("crypto-shred", rows[0]["note"])
        self.assertIn(fp, rows[0]["note"])
        self.assertTrue(keyring.shredded(self.root_path, item))


class TestReceiptContract(Base):
    """fail-closed 回执形状与自愈序（销毁路径不依赖 extra，全档跑）。"""

    @unittest.skipUnless(_EXTRA, "cryptography extra 缺席")
    def test_key_file_created_0600_no_wide_window(self):
        """键文件直写 0600（2026-11-20 评审必改 4③，vault.init_key 同款正确
        形）：os.open 一步带 0o600——先 0600 后写内容，消「write_atomic 宽
        权限 tmp 落盘再事后 chmod」的 POSIX 宽权限窗（Windows chmod 只有
        只读位语义，权限位断言分平台）。"""
        import stat as _stat
        item = "mode-item"
        r = keyring.seal(self.root_path, item, "权限位条目")
        self.assertTrue(r["ok"], r)
        kp = keyring.key_path(self.root_path, item)
        self.assertTrue(kp.is_file())
        st_mode = _stat.S_IMODE(kp.stat().st_mode)
        if os.name == "nt":
            self.assertTrue(st_mode is not None)   # Windows：只读位语义
        else:
            self.assertEqual(oct(st_mode), oct(0o600))

    def test_bad_id_echoes_raw_input_truncated(self):
        """输入闸拒绝 + 回执回显原始输入截断（审计可见坏 id 是什么，
        不是空串——2026-11-19 重做审计修：item_id 先被 _check_id 重赋值
        导致原 echo 恒空）。"""
        for bad in ("../evil", "a/b", ".hidden", "x" * 200):
            r = keyring.seal(self.root_path, bad, "x")
            self.assertFalse(r["ok"])
            self.assertEqual(r["error"], "bad-id")
            self.assertTrue(r["id"], "坏 id 回执不应为空: %r" % bad)
            self.assertTrue(len(r["id"]) <= 40)
        for fn in (keyring.open_item, keyring.shred):
            r = fn(self.root_path, "a/b")
            self.assertEqual(r["error"], "bad-id")
            self.assertEqual(r["id"], "a/b")
        # 合法空串边界：echo 仍如实（空 id 的「回显」就是空）
        r = keyring.seal(self.root_path, "", "x")
        self.assertEqual(r["error"], "bad-id")

    @unittest.skipUnless(_EXTRA, "cryptography extra 缺席")
    def test_empty_text_and_reseal_refused(self):
        self.assertEqual(keyring.seal(self.root_path, "ok-id", "")["error"],
                         "empty-text")
        self.assertTrue(keyring.seal(self.root_path, "item", "原文一")["ok"])
        r = keyring.seal(self.root_path, "item", "原文二")
        self.assertFalse(r["ok"])
        self.assertEqual(r["error"], "already-sealed")   # 重封=无账擦除，拒
        o = keyring.open_item(self.root_path, "item")
        self.assertTrue(o["ok"])
        self.assertEqual(o["body"], "原文一")

    def test_key_missing_vs_shredded_disambiguation_then_self_heal(self):
        """键缺而账无 → key-missing（数据缺口如实，不虚报已遗忘）；重跑
        shred 补账收敛（账先于销的崩溃窗口路径，2026-11-19 重做版收口）。"""
        item = "heal-item"
        if _EXTRA:
            self.assertTrue(keyring.seal(self.root_path, item, "待自愈条目")["ok"])
            keyring.key_path(self.root_path, item).unlink()
        else:
            # 无 extra 档：手造骨架（vault 有键无——销毁/补账路径不依赖 extra）
            paths.write_atomic(keyring.vault_path(self.root_path, item),
                               store.dump_frontmatter({"id": item}, "token"))
        o = keyring.open_item(self.root_path, item)
        self.assertFalse(o["ok"])
        self.assertEqual(o["error"], "key-missing")
        self.assertFalse(keyring.shredded(self.root_path, item))
        r = keyring.shred(self.root_path, item)
        self.assertTrue(r["ok"], r)
        self.assertNotIn("duplicate", r)              # 首次补账非短路
        rows = _gate4_rows(self.root_path, item)
        self.assertEqual(len(rows), 1)
        self.assertIn("crypto-shred", rows[0]["note"])
        o = keyring.open_item(self.root_path, item)
        self.assertEqual(o["error"], "shredded")

    def test_shred_triple_absence_is_no_such_item(self):
        """三无（无密文无键无账）→ no-such-item；已销/收敛中态回 duplicate
        ack 而非错误（TestShreddingProperty 幂等判据的单条版）。"""
        self.assertEqual(keyring.shred(self.root_path, "absent-item")["error"],
                         "no-such-item")
        self.assertFalse(keyring.shredded(self.root_path, "absent-item"))

    def test_shred_orphan_key_with_reason_converges(self):
        """孤儿键（键在密文缺 = seal 崩溃窗口自述可收敛态）带 reason 调
        shred 幂等收敛：tombstone 落账（fp 缺位如实落 "fp=-"）、键销、
        重发 duplicate ack。"""
        item = "orphan-key"
        paths.write_atomic(keyring.key_path(self.root_path, item),
                           "not-a-real-key")     # 键在、密文缺
        r = keyring.shred(self.root_path, item, reason="收敛重试")
        self.assertTrue(r["ok"], r)
        self.assertFalse(keyring.key_path(self.root_path, item).is_file())
        rows = _gate4_rows(self.root_path, item)
        self.assertEqual(len(rows), 1)
        self.assertIn("crypto-shred", rows[0]["note"])
        self.assertIn("reason=", rows[0]["note"])
        self.assertIn("fp=-", rows[0]["note"])
        r2 = keyring.shred(self.root_path, item, reason="收敛重试")
        self.assertTrue(r2["ok"])
        self.assertTrue(r2.get("duplicate"))

    @unittest.skipUnless(_EXTRA, "需要真密钥与真 token")
    def test_non_utf8_body_is_receipt_not_crash(self):
        """回执合同：密钥合法但明文体非 UTF-8（外部改写 vault 载体的退化
        态）→ {ok:False, error:body-not-utf8}，不裸抛 UnicodeDecodeError。"""
        from cryptography.fernet import Fernet
        item = "utf8-item"
        self.assertTrue(keyring.seal(self.root_path, item, "正常条目")["ok"])
        kp = keyring.key_path(self.root_path, item)
        token = Fernet(kp.read_bytes().strip()).encrypt(
            b"\xff\xfe\x00not-utf8-bytes")
        vp = keyring.vault_path(self.root_path, item)
        fm, _ = store.parse_frontmatter(paths.read_text(vp))
        paths.write_atomic(vp, store.dump_frontmatter(fm, token.decode("ascii")))
        o = keyring.open_item(self.root_path, item)
        self.assertFalse(o["ok"])
        self.assertEqual(o["error"], "body-not-utf8")

    @unittest.skipUnless(_EXTRA, "cryptography extra 缺席")
    def test_ledger_gap_refuses_key_destruction(self):
        """账落不下 → 拒绝销钥（2026-11-19 评审必改 5/6 机制档，替换旧口径
        「账面失败不回滚销毁」——旧口径与模块头「账/凭据先于不可逆动作」
        自相矛盾：销了没账 = 不可逆动作无凭据，且 open_item 对已销条目只能
        报 key-missing 而非 shredded，审计二分失真）。eco.db 损坏 → ok:False
        + error=shred-ledger-unavailable，键与密文**原样保留**（open_item 照
        常可解——条目未被销毁就是未被销毁，审计口径不再失真）；换好库重跑
        补账后销钥收敛。拒收面（pii.write_reject）的「账面失败不回滚」不
        适用于本处：拒收可逆、销钥不可逆。"""
        item = "gap-item"
        self.assertTrue(keyring.seal(self.root_path, item, "账面缺口条目")["ok"])
        (self.root_path / "eco.db").write_bytes(b"not a database")
        r = keyring.shred(self.root_path, item)
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["error"], "shred-ledger-unavailable")
        self.assertEqual(r.get("ledger"), "unavailable")
        self.assertTrue(keyring.key_path(self.root_path, item).is_file())
        o = keyring.open_item(self.root_path, item)
        self.assertTrue(o["ok"], o)            # 键未销：条目照常可解
        self.assertEqual(o["body"], "账面缺口条目")
        # 换好库重跑补账后销钥收敛（测试侧换库，不是模块行为的一部分）。损坏
        # 库上 open_rw 失败的连接要等 GC 释放句柄（paths.connect 既有失败路径），
        # Windows 才放行 unlink。
        gc.collect()
        (self.root_path / "eco.db").unlink()
        conn = ledger.open_rw(self.root_path / "eco.db")
        conn.close()
        r2 = keyring.shred(self.root_path, item)
        self.assertTrue(r2["ok"], r2)
        self.assertFalse(keyring.key_path(self.root_path, item).is_file())
        rows = _gate4_rows(self.root_path, item)
        self.assertEqual(len(rows), 1)
        self.assertIn("crypto-shred", rows[0]["note"])

    def test_v3_redline_single_item_bytes_identical(self):
        """V3 红线单条版（全档跑）：shred 前后 memories/ 文件集与密文字节
        恒等——「永不物理删除」在加密态的语义 = 密文与凭据永留。"""
        item = "v3-item"
        vp = keyring.vault_path(self.root_path, item)
        if _EXTRA:
            self.assertTrue(keyring.seal(self.root_path, item, "红线条目")["ok"])
        else:
            paths.write_atomic(vp, store.dump_frontmatter({"id": item}, "token"))
        before = _tree_snapshot(self.root_path / "memories")
        self.assertTrue(keyring.shred(self.root_path, item)["ok"])
        self.assertEqual(_tree_snapshot(self.root_path / "memories"), before)


# ── 并发密封不丢账（2026-11-19 评审必改 3）────────────────────────────────

_SEAL_WORKER_CODE = r"""
import sys, json
sys.path.insert(0, sys.argv[1])
from memory_ecology import keyring
r = keyring.seal(sys.argv[2], "conc-seal-item",
                 "并发密封 worker %s 的正文" % sys.argv[3])
r["wid"] = sys.argv[3]
print(json.dumps(r, ensure_ascii=False))
"""


class TestSealConcurrency(Base):
    """already-sealed 闸的无锁 check-then-write 是 TOCTOU（评审实测复现）：
    8 进程并发 seal 同 id 全部 ok:True，键与密文互相覆盖，终态 open_item
    decrypt-failed 且无 tombstone——恰是 docstring 自设要 fail-closed 阻止的
    「重封=旧密文永久消失且无账」。per-id 建议锁把「查-键-密文」全窗口串行
    （_SealLock）：恰一者 ok:True，败者 already-sealed 回执，终态可解。

    **为什么必须是真进程**（test_concurrency.py 同款注）：线程共享 fd，测不
    出跨进程的 check-then-write 竞态。"""

    def test_concurrent_seal_single_winner_decryptable(self):
        procs = []
        for w in range(8):
            procs.append(subprocess.Popen(
                [sys.executable, "-c", _SEAL_WORKER_CODE, str(REPO / "src"),
                 str(self.root_path), str(w)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONUTF8": "1"}))
        receipts = []
        for p in procs:
            out, err = p.communicate(timeout=180)
            self.assertEqual(p.returncode, 0,
                             "worker 崩溃：%s" % (err or "")[-300:])
            receipts.append(json.loads(out.strip().splitlines()[-1]))
        winners = [r for r in receipts if r.get("ok")]
        losers = [r for r in receipts if not r.get("ok")]
        self.assertEqual(len(winners), 1,
                         "并发密封恰一者胜出，实测 %d 者 ok：%s"
                         % (len(winners), receipts))
        # 败者全部 already-sealed（fail-closed 回执，无裸抛/无静默覆盖）
        self.assertTrue(losers)
        for r in losers:
            self.assertEqual(r["error"], "already-sealed", r)
        # 终态自洽：open_item 可解且正文恰是胜者锁内成对写入的那份（键与
        # 密文不再跨进程错配）
        o = keyring.open_item(self.root_path, "conc-seal-item")
        self.assertTrue(o["ok"], o)
        self.assertEqual(o["body"],
                         "并发密封 worker %s 的正文" % winners[0]["wid"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
