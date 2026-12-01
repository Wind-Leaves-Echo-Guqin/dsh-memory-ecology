#!/usr/bin/env python3
"""models 模型管理器（M7-G4-1，蓝图㉛）机制契约测试。

钉面（上限表㉛ embed 拉取档判据——pull 幂等/校验+license 审计记录+降级旗标
CI 档，每条对着机制层一行代码）：

  1. **pull 校验**：sha256 对账错一字节整件拒装（manifest/锁/权重文件三处
     零残留——宁可拒装不带病入库）；size_bytes 声明不符同拒。
  2. **pull 幂等**：同 id 同 digest 重拉零下载直达幂等回执——源文件删除后
     重拉仍 ok（幂等路径连源都不碰，不是「重下一次」）。
  3. **license 审计**：manifest 无 license 声明（spdx/source 缺或空）→
     fail-closed 拒拉；拉成的安装件在 license manifest（manifest.json）里
     原样记录 spdx+source。
  4. **tier 锁定**：档已锁在他件 → pull 拒（tier-locked，exit 5）；--force
     显式换装 → 锁随件更新。
  5. **缺依赖能力流关闭旗标**（降级旗标 CI 档）：deps 声明的 import 名缺失 →
     流 enabled:false + reason missing-dependency:<mod>，且落
     capabilities.json 留痕（CI 消费旗标文件，绝不静默缺席）；依赖恢复 →
     旗标回绿。
  6. **verify**：篡改在装权重 → verify 红 + 旗标翻 digest-mismatch 留痕；
     复件还原 → 绿。
  7. **status 体检**：清单/锁定/旗标三件全披露；manifest 损坏如实进
     damaged 行、pull 拒装不静默重置（零破坏）。
  8. **CLI 面**：`eco models pull` 走 cli.main 全链（file:// 清单）；
     缺 --manifest exit 2；只读根 pull exit 3 readonly。
  9. **pull 写面**（2026-11-24 评审必改 + 二轮补）：gate 写者锁被持零写入
     退出、安装段 OSError 删孤儿回执 fail-closed（重拉自然收敛）、换装失败
     旧件 .prev 原位恢复（回滚不劣化）/成功路让位副本零残留、取件字节上限
     下载中途拦截（FETCH_MAX_BYTES 绝对顶）。
  10. **载入面与流读错误路径**（2026-11-24 评审必改 ⑦⑧）：持久化 manifest
     篡改 id 不合 _ID_RE → verify id-malformed fail-closed（不拼路径不读盘、
     旗标同 token 亮灯）；流读 http.client.HTTPException（半截流）→ pull
     fetch-failed 回执 + .part 零残留 + 流句柄随 with 关闭、CLI 清单读面
     io-error——出口要回执不要 traceback。

运行：python tests/test_models.py
"""
from __future__ import annotations

import hashlib
import io
import contextlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src"
sys.path.insert(0, str(SRC))

from memory_ecology import cli, models           # noqa: E402
from memory_ecology import root as rootmod       # noqa: E402


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-models-test-"))
        self.root = rootmod.init_root(self.tmp / "root")
        # 假权重件 + 对应 manifest（本地路径源；file:// URL 源在 CLI 档用）
        self.weight = b"fake-open-weights-384dim\x00\x01\x02"
        self.src = self.tmp / "weights.bin"
        self.src.write_bytes(self.weight)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def mk_manifest(self, mid="embed-test-384-v1", tier="embed",
                    body=None, deps=(), license_=None, **extra) -> dict:
        body = self.weight if body is None else body
        mf = {"id": mid, "tier": tier, "dim": 384,
              "url": self.src.as_uri(),
              "sha256": _sha(body), "size_bytes": len(body),
              "license": license_ or {"spdx": "Apache-2.0",
                                      "source": "https://example.org/w"},
              "deps": list(deps)}
        mf.update(extra)
        return mf


class TestPullVerify(Base):
    """pull 校验/幂等（判据一）。"""

    def test_pull_installs_and_records_license(self):
        out = models.pull(self.root, self.mk_manifest())
        self.assertTrue(out["ok"], out)
        self.assertFalse(out.get("idempotent"))
        # 安装件在位、清单记录 license（license manifest 单源）
        f = models.files_dir(self.root) / "embed-test-384-v1"
        self.assertEqual(f.read_bytes(), self.weight)
        manifest, _ = models.load_manifest(self.root)
        entry = manifest["models"]["embed-test-384-v1"]
        self.assertEqual(entry["license"]["spdx"], "Apache-2.0")
        self.assertEqual(entry["license"]["source"], "https://example.org/w")
        self.assertEqual(entry["sha256"], _sha(self.weight))
        # 锁定档随件落：tier 锁到本件
        lock, _ = models.load_lock(self.root)
        self.assertEqual(lock["pins"]["embed"]["id"], "embed-test-384-v1")
        self.assertEqual(lock["pins"]["embed"]["sha256"], _sha(self.weight))
        # 能力流回绿且留痕落盘
        self.assertTrue(out["streams"]["embed"]["enabled"])
        self.assertTrue(out["persisted"])
        cap = json.loads(models.cap_path(self.root).read_text(encoding="utf-8"))
        self.assertTrue(cap["streams"]["embed"]["enabled"])

    def test_pull_idempotent_zero_download(self):
        mf = self.mk_manifest()
        self.assertTrue(models.pull(self.root, mf)["ok"])
        # 源文件删除后重拉：幂等路径不碰源，照常 ok + idempotent 旗标
        self.src.unlink()
        out = models.pull(self.root, mf)
        self.assertTrue(out["ok"], out)
        self.assertTrue(out["idempotent"])
        # 权重件、清单条目各仍只有一份
        manifest, _ = models.load_manifest(self.root)
        self.assertEqual(len(manifest["models"]), 1)

    def test_pull_digest_mismatch_refuses_install(self):
        # 源件被换内容（digest 对不上声明）→ 整件拒装、三处零残留。
        # 等长篡改（2026-11-24 评审必改加了下载中途字节上限后，超声明长度的
        # 篡改件在半路被 size-mismatch 拦下、走不到 digest 对账——digest 判
        # 定名留给等长篡改这一精确场景）。
        tampered = bytearray(self.weight)
        tampered[0] ^= 0xFF
        self.src.write_bytes(bytes(tampered))
        out = models.pull(self.root, self.mk_manifest())
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "digest-mismatch")
        self.assertFalse(models.manifest_path(self.root).is_file())
        self.assertFalse(models.lock_path(self.root).is_file())
        self.assertEqual(list(models.files_dir(self.root).glob("*")), [])
        # .part 半件也不留
        self.assertEqual(sorted(p.name for p in models.files_dir(self.root).iterdir()),
                         [])

    def test_pull_size_mismatch_refuses(self):
        # 声明 size 与实件不符 → 拒（校验不只靠 digest 一道）
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        mf = self.mk_manifest(mid="embed-test-384-v2", size_bytes=999)
        out = models.pull(self.root, mf, force=True)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "size-mismatch")

    def test_pull_source_missing(self):
        mf = self.mk_manifest()
        self.src.unlink()
        out = models.pull(self.root, mf)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "fetch-failed")


class TestLicenseGate(Base):
    """license 审计 fail-closed（判据二）。"""

    def test_pull_refuses_missing_license(self):
        for bad in (None, {"spdx": "", "source": "x"},
                    {"spdx": "Apache-2.0", "source": ""}):
            mf = self.mk_manifest()
            if bad is None:
                del mf["license"]
            else:
                mf["license"] = bad
            with self.assertRaises(ValueError):
                models.validate_manifest(mf)
            out = models.pull(self.root, mf)
            self.assertFalse(out["ok"], bad)

    def test_manifest_validation_gates(self):
        # id 路径逃逸 / tier 越枚举 / sha 非 64hex / url 越两 scheme / 未知键
        bads = [self.mk_manifest(mid="../evil"),
                self.mk_manifest(mid="C:\\evil"),
                self.mk_manifest(tier="voice"),
                self.mk_manifest(sha256="zz" * 32),
                self.mk_manifest(url="http://example.org/w.bin"),
                self.mk_manifest(sneaky_key="x"),
                self.mk_manifest(deps=["bad name"])]
        for mf in bads:
            with self.assertRaises(ValueError):
                models.validate_manifest(mf)


class TestLock(Base):
    """tier 锁定：换件必显式 --force（判据——pull/校验/锁定）。"""

    def test_locked_tier_refuses_other_model(self):
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        other_src = self.tmp / "other.bin"
        other_src.write_bytes(b"other-weights-bytes")
        other = self.mk_manifest(mid="embed-other-v9",
                                 body=b"other-weights-bytes")
        other["url"] = other_src.as_uri()
        out = models.pull(self.root, other)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "tier-locked")
        self.assertEqual(out["exit"], 5)
        # 强制换装：锁随件更新
        out = models.pull(self.root, other, force=True)
        self.assertTrue(out["ok"], out)
        lock, _ = models.load_lock(self.root)
        self.assertEqual(lock["pins"]["embed"]["id"], "embed-other-v9")

    def test_same_pin_repull_is_idempotent_not_locked_out(self):
        mf = self.mk_manifest()
        self.assertTrue(models.pull(self.root, mf)["ok"])
        out = models.pull(self.root, mf)
        self.assertTrue(out["ok"])
        self.assertTrue(out["idempotent"])


class TestCapabilityFlags(Base):
    """缺依赖=能力流关闭旗标留痕（判据三·降级旗标 CI 档）。"""

    DEP = "eco_models_test_missing_dep_xyz"

    def test_missing_dependency_flags_stream_off_with_record(self):
        out = models.pull(self.root, self.mk_manifest(deps=[self.DEP]))
        self.assertTrue(out["ok"], out)   # 安装照常成功——旗标管的是能力流
        s = out["streams"]["embed"]
        self.assertFalse(s["enabled"])
        self.assertEqual(s["reason"], "missing-dependency:%s" % self.DEP)
        # 留痕：旗标文件在场且同状态（CI 档消费面）
        cap = json.loads(models.cap_path(self.root).read_text(encoding="utf-8"))
        self.assertEqual(cap["streams"]["embed"]["reason"],
                         "missing-dependency:%s" % self.DEP)
        # 依赖恢复（探测通过）→ 旗标回绿（stub 带 __spec__——find_spec 对
        # 已导入模块读的是 __spec__，裸对象会误报缺失）
        import importlib.machinery as _mach
        import sys as _sys
        import types as _types
        stub = _types.ModuleType(self.DEP)
        stub.__spec__ = _mach.ModuleSpec(self.DEP, None)
        _sys.modules[self.DEP] = stub
        try:
            streams = models.capability_streams(self.root)
        finally:
            del _sys.modules[self.DEP]
        self.assertTrue(streams["embed"]["enabled"])

    def test_not_pulled_and_other_tiers_report_explicit_reasons(self):
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        streams = models.capability_streams(self.root)
        self.assertTrue(streams["embed"]["enabled"])
        for tier in ("rerank", "decide"):
            self.assertFalse(streams[tier]["enabled"])
            self.assertEqual(streams[tier]["reason"], "not-pulled")


class TestVerify(Base):
    """verify：篡改必红 + 旗标留痕（判据——校验；chain-verify 红档同口径）。"""

    def test_verify_ok_then_tamper(self):
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        out = models.verify(self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(out["checked"], 1)
        # 篡改在装权重 → verify 红，旗标翻 digest-mismatch 留痕
        f = models.files_dir(self.root) / "embed-test-384-v1"
        f.write_bytes(b"tampered-in-place")
        out = models.verify(self.root)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "verify-failed")
        self.assertEqual(out["models"][0]["verdict"], "digest-mismatch")
        cap = json.loads(models.cap_path(self.root).read_text(encoding="utf-8"))
        self.assertEqual(cap["streams"]["embed"]["reason"], "digest-mismatch")
        # 复件还原 → 绿、旗标回 ready
        f.write_bytes(self.weight)
        out = models.verify(self.root)
        self.assertTrue(out["ok"])

    def test_verify_tier_filter(self):
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        out = models.verify(self.root, tier="rerank")
        self.assertTrue(out["ok"])
        self.assertEqual(out["checked"], 0)
        out = models.verify(self.root, tier="voice")
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "invalid")


class TestStatusAndDamage(Base):
    """status 体检 + 状态文件损坏零破坏（拒装不静默重置）。"""

    def test_status_reports_all_three(self):
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        out = models.status(self.root)
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["models"]), 1)
        self.assertIn("pins", out["lock"])
        self.assertIn("embed", out["streams"])

    def test_damaged_manifest_blocks_pull_without_reset(self):
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        models.manifest_path(self.root).write_text("not json{", encoding="utf-8")
        out = models.pull(self.root, self.mk_manifest(mid="embed-x"), force=True)
        self.assertFalse(out["ok"])
        self.assertEqual(out["error"], "manifest-damaged")
        # 损坏件原样保留（零破坏，不静默重置）
        self.assertEqual(
            models.manifest_path(self.root).read_text(encoding="utf-8"),
            "not json{")
        st = models.status(self.root)
        self.assertTrue(st["ok"])
        self.assertIn("manifest-damaged", st["damaged"])
        self.assertEqual(st["models"], [])


class TestWriteFace(Base):
    """pull 写面契约（2026-11-24 评审必改）：写者锁/安装段清理/取件字节上限。"""

    def test_pull_refuses_when_gate_held(self):
        # 写者锁：gate 被持（四门/dream/backup 同一把）→ pull 零写入退出，
        # 回执 locked:true（单写入方不变量 2，skills.distill 同款契约）。
        from memory_ecology import proclock
        gate = proclock.acquire(self.root.path, "gate")
        self.assertTrue(gate.get("ok"))
        try:
            out = models.pull(self.root, self.mk_manifest())
        finally:
            proclock.release(self.root.path, "gate")
        self.assertFalse(out["ok"], out)
        self.assertTrue(out.get("locked"))
        self.assertEqual(out.get("reason"), "another-gate-run-in-progress")
        # 零写入：清单/锁定/权重/旗标全不在场
        self.assertFalse(models.manifest_path(self.root).is_file())
        self.assertFalse(models.lock_path(self.root).is_file())
        self.assertFalse(models.cap_path(self.root).is_file())

    def test_pull_install_oserror_rolls_back_orphan(self):
        # 安装段 OSError（盘满）→ 刚进位的孤儿权重件回滚、回执 fail-closed
        # {ok:false, install-failed}，不裸穿 traceback；重拉幂等检查走重取件
        # 自然收敛（评审必改 2026-11-24 的安装段异常清理位）。
        real = models._write_json
        def boom(path, payload):
            raise OSError("simulated disk full")
        models._write_json = boom
        try:
            out = models.pull(self.root, self.mk_manifest())
        finally:
            models._write_json = real
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "install-failed")
        self.assertEqual(list(models.files_dir(self.root).glob("*")), [])
        self.assertFalse(models.manifest_path(self.root).is_file())
        out2 = models.pull(self.root, self.mk_manifest())
        self.assertTrue(out2["ok"], out2)

    def test_pull_replacement_install_oserror_restores_old(self):
        # 换装失败回滚不劣化（评审二轮必改 ③）：同 id 换 sha、安装段炸 →
        # 旧好件从 .prev 让位副本**原位恢复**（不是 unlink 了事——回滚到
        # 安装前态，pin 指向的件在且逐字节一致，verify 回绿）。
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        f = models.files_dir(self.root) / "embed-test-384-v1"
        old_bytes = f.read_bytes()
        real = models._write_json
        def boom(path, payload):
            raise OSError("simulated disk full")
        models._write_json = boom
        new_src = self.tmp / "new.bin"
        new_src.write_bytes(b"new-weights")
        try:
            out = models.pull(self.root, self.mk_manifest(body=b"new-weights"),
                              source=str(new_src), force=True)
        finally:
            models._write_json = real
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "install-failed")
        self.assertEqual(f.read_bytes(), old_bytes)
        # 让位副本不残留、files/ 只剩旧好件
        self.assertEqual(sorted(p.name for p in
                                models.files_dir(self.root).iterdir()),
                         ["embed-test-384-v1"])
        self.assertTrue(models.verify(self.root)["ok"])

    def test_pull_replacement_success_no_prev_residue(self):
        # 换装成功路：旧件被取代，.prev 让位副本清理（零残留）。
        self.assertTrue(models.pull(self.root, self.mk_manifest())["ok"])
        new_src = self.tmp / "new2.bin"
        new_src.write_bytes(b"new-weights-v2")
        out = models.pull(self.root, self.mk_manifest(body=b"new-weights-v2"),
                          source=str(new_src), force=True)
        self.assertTrue(out["ok"], out)
        f = models.files_dir(self.root) / "embed-test-384-v1"
        self.assertEqual(f.read_bytes(), b"new-weights-v2")
        self.assertEqual(sorted(p.name for p in
                                models.files_dir(self.root).iterdir()),
                         ["embed-test-384-v1"])

    def test_pull_size_limit_caps_unbounded_source(self):
        # size_bytes 缺失 ≠ 无界下载：FETCH_MAX_BYTES 兜底在**下载中途**拦截
        # （慢滴流不等到 digest 对账才被拦），.part 半件删净。
        big = b"x" * (3 * models._STREAM_CHUNK)
        src2 = self.tmp / "big.bin"
        src2.write_bytes(big)
        mf = self.mk_manifest(body=big)
        del mf["size_bytes"]
        saved = models.FETCH_MAX_BYTES
        models.FETCH_MAX_BYTES = 2 * models._STREAM_CHUNK
        try:
            out = models.pull(self.root, mf, source=str(src2))
        finally:
            models.FETCH_MAX_BYTES = saved
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "size-limit")
        self.assertEqual(list(models.files_dir(self.root).glob("*")), [])

    def test_pull_declared_size_capped_by_fetch_max(self):
        # 绝对顶钉（评审三轮 ①）：恶意/失误清单声明超大 size_bytes 不能借
        # 声明值恢复无界下载——FETCH_MAX_BYTES 是绝对顶，声明值只在比它小
        # 时收紧（min）；超顶流在**下载中途**按声明失实判 size-mismatch，
        # 不等流完（旧实现声明值整体取代兜底，此形态会全量下完才对账）。
        big = b"y" * (5 * models._STREAM_CHUNK)
        src2 = self.tmp / "big2.bin"
        src2.write_bytes(big)
        mf = self.mk_manifest(body=big, size_bytes=100 * models._STREAM_CHUNK)
        saved = models.FETCH_MAX_BYTES
        models.FETCH_MAX_BYTES = 2 * models._STREAM_CHUNK
        try:
            out = models.pull(self.root, mf, source=str(src2))
        finally:
            models.FETCH_MAX_BYTES = saved
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "size-mismatch")
        self.assertIn("下载中途拦截", out["detail"])
        self.assertEqual(list(models.files_dir(self.root).glob("*")), [])

    def test_pull_oversize_tamper_caught_midstream(self):
        # 超声明长度的篡改件：字节上限在**下载中途**拦（不再等流完才由
        # digest 对账裁决）——超声明流按声明失实判 size-mismatch（有声明时）。
        self.src.write_bytes(self.weight + b"appended-payload-bytes")
        out = models.pull(self.root, self.mk_manifest())
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "size-mismatch")
        self.assertEqual(list(models.files_dir(self.root).glob("*")), [])

    def test_verify_malformed_persisted_id_fails_closed(self):
        # 载入面 id 形状闸（评审必改 2026-11-24 ⑦）：pull 入口闸（_ID_RE）拦
        # 不住已持久化 manifest 被篡改的行——id 直接拼 files/<id>，坏 id 不复
        # 检即路径逃逸读面。fail-closed：不合 _ID_RE 的 id 不拼路径不读盘，亮
        # id-malformed 判行；能力流旗标同 token 降级亮灯（CI 档可见）。
        bad_id = "..\\planted_secret"
        esc = models.files_dir(self.root) / bad_id
        # 逃逸向量自证：坏 id 拼出的路径确实落 files/ 之外（修前读面）
        self.assertNotIn(models.files_dir(self.root).resolve(),
                         esc.resolve().parents)
        esc.parent.mkdir(parents=True, exist_ok=True)
        esc.write_bytes(b"planted")   # 修前实现会把它当权重件读进 digest 对账
        models._write_json(models.manifest_path(self.root), {
            "schema": models.MODELS_SCHEMA, "updated_at": "2026-11-24T00:00:00",
            "models": {bad_id: {"id": bad_id, "tier": "embed",
                                "sha256": _sha(b"planted")}}})
        out = models.verify(self.root)
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "verify-failed")
        self.assertEqual(out["models"][0]["id"], bad_id)   # 原样回显不冒充
        self.assertEqual(out["models"][0]["verdict"], "id-malformed")
        self.assertEqual(out["streams"]["embed"]["reason"], "id-malformed")

    def test_pull_httpexception_midstream_returns_receipt(self):
        # 流读半截（评审必改 2026-11-24 ⑧b）：http.client.HTTPException 非
        # OSError 子类——弱网 IncompleteRead 走回执合同 fetch-failed exit 4，
        # 不裸穿 traceback；.part 半件由失败路删净、流句柄随 with 关闭（⑧a
        # mkdir 先于开流的句柄序——句柄生死都在 with 内，不开 GC 天窗）。
        import http.client

        class _HalfStream:
            def __init__(self):
                self._n = 0
                self.closed = False

            def read(self, _k):
                if not self._n:
                    self._n = 1
                    return b"partial-chunk"
                raise http.client.IncompleteRead(b"partial-chunk")

            def close(self):
                self.closed = True

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.close()
                return False

        opened = []
        saved = models.urllib.request.urlopen

        def _fake_urlopen(*a, **k):
            s = _HalfStream()
            opened.append(s)
            return s

        mf = self.mk_manifest()
        mf["url"] = "https://example.invalid/weights.bin"
        models.urllib.request.urlopen = _fake_urlopen
        try:
            out = models.pull(self.root, mf)
        finally:
            models.urllib.request.urlopen = saved
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["error"], "fetch-failed")
        self.assertEqual(out["exit"], 4)
        self.assertEqual(list(models.files_dir(self.root).glob("*")), [])
        self.assertTrue(opened[0].closed)


class TestCliFace(Base):
    """CLI 出口（`eco models`；机制单源 models.py，这里钉 CLI 面）。"""

    def setUp(self):
        super().setUp()
        self.root_path = str(self.root.path)

    def _run(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["--root", self.root_path] + argv)
        lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
        return rc, (json.loads(lines[-1]) if lines else None)

    def test_pull_verify_status_via_cli(self):
        mpath = self.tmp / "m.json"
        mpath.write_text(json.dumps(self.mk_manifest()), encoding="utf-8")
        rc, out = self._run(["models", "pull", "--manifest", str(mpath)])
        self.assertEqual((rc, out["ok"]), (0, True), out)
        rc, out = self._run(["models", "verify"])
        self.assertEqual((rc, out["ok"]), (0, True))
        rc, out = self._run(["models", "status"])
        self.assertEqual((rc, out["ok"], len(out["models"])), (0, True, 1))

    def test_pull_without_manifest_exit2(self):
        rc, out = self._run(["models", "pull"])
        self.assertEqual(rc, 2)
        self.assertEqual(out["error"], "invalid")

    def test_pull_on_uninitialized_root_exit3(self):
        empty = self.tmp / "empty-root"
        empty.mkdir()
        rc, out = self._run(["--root", str(empty), "models", "pull",
                             "--manifest", str(self.src)])
        self.assertEqual(rc, 3)
        self.assertTrue(out.get("readonly"))

    def test_pull_bad_manifest_exit2(self):
        mpath = self.tmp / "bad.json"
        mpath.write_text(json.dumps({"id": "x"}), encoding="utf-8")
        rc, out = self._run(["models", "pull", "--manifest", str(mpath)])
        self.assertEqual((rc, out["ok"], out["error"]), (2, False, "invalid"))

    def test_pull_httpexception_spec_read_returns_receipt(self):
        # https 清单半截流（评审必改 2026-11-24 ⑧b，CLI 出口档）：非 OSError
        # 子类的 HTTPException 同走回执合同 io-error exit 4，不裸穿 traceback。
        import http.client

        def _boom(*a, **k):
            raise http.client.IncompleteRead(b"")

        saved = models.read_manifest_spec
        models.read_manifest_spec = _boom
        try:
            rc, out = self._run(["models", "pull", "--manifest",
                                 "https://example.invalid/m.json"])
        finally:
            models.read_manifest_spec = saved
        self.assertEqual((rc, out["ok"], out["error"]), (4, False, "io-error"))

    def test_models_in_ops_face(self):
        """`models` 在运维/治理面（OPS_FACE），不占工具面 ≤15 计数。"""
        self.assertIn("models", cli.OPS_FACE)
        self.assertNotIn("models", cli.TOOL_SURFACE)


if __name__ == "__main__":
    unittest.main()
