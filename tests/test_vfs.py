#!/usr/bin/env python3
"""vfs 虚拟视图测试（M6-G1-2）——验收口径的可执行化身。

真源：docs/超越SOTA蓝图-v3.5.0-设计.md §4㉙ 机制行「虚拟视图映射 memories/
树」+ 上限表 ㉙ 行（判据 rebuild+time-travel：逐位一致；昨日口径断言；vault
受限测试）。验收口径原文（用户裁决重做 2026-11-21，按此从头再来）：
「golden+rebuild 逐位一致——挂上限表 ㉙ 判据」。

验收口径 ↔ 分组对应（不冒充冻结题集评测）：
  G1 golden           固定小树的 ls/tree/read/grep 四面各自与手写 golden
              **整载荷**相等（不只比渲染串——计数、errors、truncated 都是
              golden 的组成物，漂一处即红）；渲染串/命中行/行号手写钉死，
              计账数字从种子常量单源推得（常量即被钉内容）
  G2 rebuild 逐位一致 上限表 ㉙「逐位一致」的文件系统级证明：① 同根整树
              删除重写 ② 第二根**按内容重放**（透明读→透明写，写入序倒置，
              种子函数与原写入序都不参与）——四面 canonical JSON 逐位相等，
              且**与 golden 逐位相等**（golden↔rebuild 闭环：重放产物回到
              golden 钉子上，不是 self-vs-self 的空转证明）；载荷不含绝对
              根路径是同一判据的副产物（换根换名仍相等），顺带钉住
  G3 路径安全         `..` / 绝对路径 / 盘锚 `C:` / NUL / 外来首段一律
              bad-path（fail-closed，root._SAFE_ID 同款纪律）；反斜杠与
              尾斜杠按归一化口径放行；junction/reparse point/symlink 树内
              → 树外整体绕过词法包围实测拒收（评审二轮必改：realpath 包
              围 + 扫描面拒下探拒读，mklink /J 免管理员直进契约测试）；
              hardlink（mklink /H）realpath/reparse 双盲区实测两级守卫
              （评审三轮必改：受保护面 inode 比对拒读，树内互链可见化）
  G4 vault 受限       ㉙「vault 受限测试」的视图半边：vault 根密文落盘
              （盘上字节正面验证）→ 视图四面与 plain 根同内容**逐位一致**；
              错钥 → unreadable 如实报错（H2），token 不入任何视图输出；
              密钥复原后逐位回归
  G5 边界             空根/缺路径/目录读拒/损坏 fm damage 字段（单源
              store.damage_reason）/readonly 根视图照常/空 pattern 拒/
              limit 截断/单文件 scope/嵌套错误行报全虚拟路径/非 md 文件/
              目录枚举失败降级 errors 行（H2 不炸出，ls 面浅探测同报）

**本项边界（如实钉住）**：㉙ 判据表的「昨日口径断言」（git time-travel）
半边由同批 M6-G1-1 承证（src/memory_ecology/gitops.py + tests/test_gitops.py
——gitops.checkout docstring 登记派生面口径边界）；CLI 接线（`eco
ls/tree/read/grep` 子命令）留后继批，本文件只承视图原语的
golden+rebuild 半边与 vault 受限的视图半边。

运行：
    python tests/test_vfs.py              # 全部（core 档实跑，无 extra 依赖；
                                          # G4 需要 cryptography extra，缺席时
                                          # 该组 skipTest——plain 侧全组照常）
    python tests/test_vfs.py -v
"""
from __future__ import annotations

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

from memory_ecology import store, vfs            # noqa: E402
from memory_ecology import root as rootmod       # noqa: E402

# ── 种子语料（golden 的构成物；改一个字 = golden 重钉）────────────────

L1_MEMORY = "第一条：记住红烧肉先焯水。\n§\n第二条：git 时间旅行在门跑收尾自动 commit。\n"
L1_USER = "偏好：不吃香菜。\n"
ALPHA_FM = {"id": "alpha", "type": "semantic", "scope": "work",
            "created": "2026-11-20T10:00:00"}
ALPHA_BODY = "alpha 正文：先焯水再收汁，老抽补色。\n提及 git 时间旅行的门跑收尾。"
ALPHA_MD = store.dump_frontmatter(ALPHA_FM, ALPHA_BODY)
BETA_FM = {"id": "beta", "type": "lesson", "scope": "global",
           "created": "2026-11-20T11:00:00"}
BETA_BODY = "beta 教训：焯水过久肉质变柴。"
BETA_MD = store.dump_frontmatter(BETA_FM, BETA_BODY)
CAND_MD = "- [ ] 候选：焯水改冷水下锅。\n"
QUAR_MD = "隔离副本：凭据原文不出包。\n"

# 手写 golden（G1/G2 共用）：tree 渲染串逐字钉死；四面整载荷在
# golden_faces() 组装（计账数字从上面的种子常量单源推得）。
GOLDEN_TREE = """memories/
├── MEMORY.md
├── USER.md
├── detail/
│   ├── alpha.md
│   └── beta.md
├── pending/
│   ├── archive/
│   └── work/
│       └── cand-20261121-demo.md
└── quarantine/
    └── q-1.md
"""

GOLDEN_LS_ROOT = {
    "ok": True, "schema": vfs.SCHEMA, "path": "memories",
    "entries": [
        {"name": "MEMORY.md", "kind": "md",
         "bytes": len(L1_MEMORY.encode("utf-8")), "lines": 3},
        {"name": "USER.md", "kind": "md",
         "bytes": len(L1_USER.encode("utf-8")), "lines": 1},
        {"name": "detail", "kind": "dir"},
        {"name": "pending", "kind": "dir"},
        {"name": "quarantine", "kind": "dir"},
    ],
    "files": 2, "dirs": 3, "errors": [],
}

GOLDEN_READ_ALPHA = {
    "ok": True, "schema": vfs.SCHEMA, "path": "memories/detail/alpha.md",
    "text": ALPHA_MD, "bytes": len(ALPHA_MD.encode("utf-8")), "lines": 8,
}

GOLDEN_GREP = {
    "ok": True, "schema": vfs.SCHEMA, "pattern": "焯水", "path": "memories",
    "hits": [
        {"path": "memories/MEMORY.md", "lineno": 1,
         "line": "第一条：记住红烧肉先焯水。"},
        {"path": "memories/detail/alpha.md", "lineno": 7,
         "line": "alpha 正文：先焯水再收汁，老抽补色。"},
        {"path": "memories/detail/beta.md", "lineno": 7,
         "line": "beta 教训：焯水过久肉质变柴。"},
        {"path": "memories/pending/work/cand-20261121-demo.md", "lineno": 1,
         "line": "- [ ] 候选：焯水改冷水下锅。"},
    ],
    "files": 6, "matched": 4, "total": 4, "truncated": False, "errors": [],
}


def golden_tree_payload() -> dict:
    """tree 面 golden：渲染串手写钉死，计数从种子常量单源推得。"""
    return {"ok": True, "schema": vfs.SCHEMA, "path": "memories",
            "render": GOLDEN_TREE, "files": 6, "dirs": 5,
            "bytes": sum(len(s.encode("utf-8"))
                         for s in (L1_MEMORY, L1_USER, ALPHA_MD, BETA_MD,
                                   CAND_MD, QUAR_MD)),
            "errors": []}


def canonical(payload: dict) -> bytes:
    """payload → canonical JSON 字节（逐位比较的统一口径；sort_keys 消除
    dict 构造序，separators 消除空白漂移）。"""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def golden_faces() -> dict[str, bytes]:
    """四面 golden → canonical JSON 字节（G2 闭环的钉子：rebuild 产物必须
    回到这些字节上，不是 self-vs-self）。"""
    return {"ls": canonical(GOLDEN_LS_ROOT),
            "tree": canonical(golden_tree_payload()),
            "read-alpha": canonical(GOLDEN_READ_ALPHA),
            "grep": canonical(GOLDEN_GREP)}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-vfs-"))
        self.root = rootmod.Root(self.tmp / "root").open(create=True)
        self.seed()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seed(self, root=None):
        """写满固定小树（store.md_write 全走透明挂点：plain 根明文、vault 根
        密文——同一份种子喂两种根模式，G4 的同内容同输出由此成立）。"""
        r = root or self.root
        m = r.memories
        (m / "pending" / "work").mkdir(parents=True, exist_ok=True)
        (m / "pending" / "archive").mkdir(parents=True, exist_ok=True)
        (m / "detail").mkdir(parents=True, exist_ok=True)
        (m / "quarantine").mkdir(parents=True, exist_ok=True)
        store.md_write(r, m / "MEMORY.md", L1_MEMORY)
        store.md_write(r, m / "USER.md", L1_USER)
        store.md_write(r, m / "detail" / "alpha.md", ALPHA_MD)
        store.md_write(r, m / "detail" / "beta.md", BETA_MD)
        store.md_write(r, m / "pending" / "work" / "cand-20261121-demo.md",
                       CAND_MD)
        store.md_write(r, m / "quarantine" / "q-1.md", QUAR_MD)

    def snapshot(self, root=None) -> dict[str, bytes]:
        """四面输出 → canonical JSON 字节（逐位比较的统一物料）。"""
        r = root or self.root
        faces = (("ls", vfs.ls(r)),
                 ("tree", vfs.tree(r)),
                 ("read-alpha", vfs.read(r, "memories/detail/alpha.md")),
                 ("grep", vfs.grep(r, "焯水")))
        return {name: canonical(payload) for name, payload in faces}

    def replay_content(self, src, dst):
        """把 src memories 树的**内容**重放到 dst（store.md_read 透明读 →
        store.md_write 透明写）：种子函数不参与、原写入序不参与——文件按
        名字倒序写、目录正序建（空目录单独搬：目录是盘面事实，不随文件
        重放复生）。重放 = 「同内容可从任意根再生产」的最小演示，G2 的
        rebuild 语义由此不是同函数再跑一遍。"""
        m_src, m_dst = src.memories, dst.memories
        for d in sorted(p for p in m_src.rglob("*") if p.is_dir()):
            (m_dst / d.relative_to(m_src)).mkdir(parents=True, exist_ok=True)
        for f in sorted((p for p in m_src.rglob("*") if p.is_file()),
                        key=lambda p: p.relative_to(m_src).as_posix(),
                        reverse=True):
            text = store.md_read(src.path, f, strict=True)
            store.md_write(dst, m_dst / f.relative_to(m_src), text)

    def assert_golden(self, faces: dict[str, bytes]) -> None:
        """四面逐位回到 golden 钉子上（golden↔rebuild 闭环的断言点）。"""
        self.assertEqual(faces, golden_faces())

    def assert_no_root_path(self, faces: dict[str, bytes]) -> None:
        """载荷不含绝对根路径（逐位一致的副产物面：换根换名输出不动）。"""
        for v in faces.values():
            self.assertNotIn(str(self.tmp).encode("utf-8"), v)


# ── G1 golden：四面整载荷逐位钉住 ────────────────────────────────────

class TestGolden(Base):
    def test_tree_golden(self):
        self.assertEqual(vfs.tree(self.root), golden_tree_payload())

    def test_ls_root_golden(self):
        self.assertEqual(vfs.ls(self.root), GOLDEN_LS_ROOT)

    def test_read_golden(self):
        self.assertEqual(vfs.read(self.root, "memories/detail/alpha.md"),
                         GOLDEN_READ_ALPHA)
        self.assertNotIn("damage", GOLDEN_READ_ALPHA)   # 钉住：健康文件无令牌

    def test_grep_golden(self):
        self.assertEqual(vfs.grep(self.root, "焯水"), GOLDEN_GREP)

    def test_ls_detail_account_matches_read(self):
        """计账与正文同源：ls 的 bytes/lines 与 read 同值恒等（账若从盘上
        密文计，vault 根上这条必翻红——G4 逐位一致的第 3 条构成物）。"""
        d = vfs.ls(self.root, "memories/detail")
        self.assertTrue(d["ok"])
        self.assertEqual([e["name"] for e in d["entries"]],
                         ["alpha.md", "beta.md"])
        self.assertEqual([e["lines"] for e in d["entries"]], [8, 7])
        self.assertEqual((d["files"], d["dirs"]), (2, 0))
        for e in d["entries"]:
            rd = vfs.read(self.root, "memories/detail/" + e["name"])
            self.assertEqual((e["bytes"], e["lines"]),
                             (rd["bytes"], rd["lines"]))

    def test_grep_case_insensitive(self):
        """大小写不敏感是口径的一部分（.lower() 稳定实现，非 locale 派生）。"""
        self.assertEqual(vfs.grep(self.root, "GIT")["hits"],
                         vfs.grep(self.root, "git")["hits"])
        self.assertEqual(len(vfs.grep(self.root, "GIT")["hits"]), 2)

    def test_sort_is_name_order_not_fs_order(self):
        """排序单源：按 m3/m1/m2 的顺序落盘，ls/tree 仍按名字序——不依赖
        文件系统返回序（逐位一致的第 1 条构成物）。"""
        for name in ("m3", "m1", "m2"):
            store.md_write(self.root, self.root.detail / (name + ".md"),
                           store.dump_frontmatter(
                               {"id": name, "type": "semantic", "scope":
                                "work", "created": "2026-11-20T10:00:00"},
                               name + " 正文。"))
        self.assertEqual([e["name"] for e in vfs.ls(self.root,
                                                    "memories/detail")
                          ["entries"]],
                         ["alpha.md", "beta.md", "m1.md", "m2.md", "m3.md"])
        lines = vfs.tree(self.root, "memories/detail")["render"].splitlines()
        self.assertEqual([ln.lstrip("│├└─ ") for ln in lines[1:]],
                         ["alpha.md", "beta.md", "m1.md", "m2.md", "m3.md"])


# ── G2 rebuild 逐位一致（上限表 ㉙「逐位一致」的视图层化身）──────────

class TestRebuild(Base):
    def test_rebuild_in_place_bit_identical(self):
        """同根整树删除 → 同种子重写 → 四面 canonical JSON 与重建前逐位
        相等，且回到 golden 钉子上（闭环）。"""
        before = self.snapshot()
        self.assert_golden(before)                    # golden↔rebuild 闭环前半
        self.assert_no_root_path(before)
        shutil.rmtree(self.root.memories)
        self.assertFalse(self.root.memories.exists())
        self.seed()
        after = self.snapshot()
        self.assertEqual(after, before)
        self.assert_golden(after)                     # 闭环后半

    def test_replay_second_root_bit_identical(self):
        """第二根按内容重放（倒序写入，种子函数不参与）→ 四面与原根逐位
        相等且回到 golden——「视图输出 = 树内容的纯函数」的跨根证明。"""
        tmp2 = Path(tempfile.mkdtemp(prefix="eco-vfs-b-"))
        try:
            root2 = rootmod.Root(tmp2 / "root").open(create=True)
            self.replay_content(self.root, root2)
            faces2 = self.snapshot(root2)
            self.assertEqual(faces2, self.snapshot())
            self.assert_golden(faces2)
            self.assert_no_root_path(faces2)
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)


# ── G3 路径安全（fail-closed）────────────────────────────────────────

class TestPathSafety(Base):
    BAD = [
        "memories/../.eco/root.json",       # 上探数据根元数据
        "memories/../../outside.md",        # 上探根外
        "memories/detail/..",               # 段级 ..
        "packs",                            # 外来首段（视图根只有 memories）
        "/etc/passwd",                      # 绝对路径
        "C:/x",                             # Windows 盘锚
        "memories/C:.eco/x",                # 段内盘锚/ADS 流名
        "memories/detail/\x00.md",          # NUL
    ]

    def test_bad_paths_rejected(self):
        outside = self.tmp / "outside.md"
        outside.write_text("根外密件", encoding="utf-8")
        for p in self.BAD:
            for fn in (vfs.ls, vfs.tree):
                self.assertEqual(fn(self.root, p)["reason"], "bad-path", p)
            self.assertEqual(vfs.read(self.root, p)["reason"],
                             "bad-path", p)
            self.assertEqual(vfs.grep(self.root, "焯水", p)["reason"],
                             "bad-path", p)
        # 盘外文件在场也读不到（fail-closed 的结果面，不是只查令牌）
        rd = vfs.read(self.root, "memories/../outside.md")
        self.assertNotEqual(rd["reason"], "ok")
        self.assertNotIn("根外密件",
                         json.dumps(rd, ensure_ascii=False))

    def test_normalization_forms_accepted(self):
        """反斜杠归一为分隔符、尾随斜杠容忍——归一化口径的正面（golden 串
        用 `/` 单源，两种输入形都得走到同一处）。"""
        self.assertEqual(vfs.read(self.root, "memories\\detail\\alpha.md")
                         ["text"], ALPHA_MD)
        self.assertEqual(vfs.ls(self.root, "memories/detail/")["files"], 2)

    def test_reparse_point_escape_rejected(self):
        """junction/reparse point/symlink 树内→树外整体绕过词法包围的收口
        （评审二轮必改，实测探针面：read 跨界泄漏 + .eco 钥面读出 + grep 全
        根扫描命中树外文件）。read 面 realpath 包围 → bad-path 内容零泄漏；
        扫描面拒下探拒读 → 链接名不进 entries/render，errors 行报全虚拟
        路径 why=reparse-point（H2 可见）。mklink /J 免管理员（cmd /c），
        POSIX 走 os.symlink 同判据。"""
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "secret.md").write_text("根外密件 OUTSIDE-SECRET",
                                           encoding="utf-8")
        (self.root.path / ".eco" / "planted").mkdir(parents=True,
                                                    exist_ok=True)
        (self.root.path / ".eco" / "planted" / "planted_key.txt").write_text(
            "PLANTED-KEY-MATERIAL", encoding="utf-8")
        link_dir = self.root.memories / "linkdir"
        eco_link = self.root.memories / "ecolink"
        if sys.platform == "win32":
            for link, target in ((link_dir, outside),
                                 (eco_link, self.root.path / ".eco")):
                r = subprocess.run(["cmd", "/c", "mklink", "/J",
                                    str(link), str(target)],
                                   capture_output=True)
                self.assertEqual(r.returncode, 0, r)
        else:
            os.symlink(outside, link_dir)
            os.symlink(self.root.path / ".eco", eco_link)
        # read 面：realpath 包围收口——越界链接 bad-path，内容零泄漏
        for vp in ("memories/linkdir/secret.md",
                   "memories/ecolink/planted_key.txt"):
            rd = vfs.read(self.root, vp)
            self.assertFalse(rd["ok"], (vp, rd))
            self.assertEqual(rd.get("reason"), "bad-path", vp)
            self.assertNotIn("OUTSIDE-SECRET", json.dumps(rd, ensure_ascii=False))
            self.assertNotIn("PLANTED-KEY", json.dumps(rd, ensure_ascii=False))
        # 扫描面：拒下探拒读——链接不列名不渲染，errors 行报全虚拟路径
        ls_root = vfs.ls(self.root)
        self.assertTrue(ls_root["ok"], ls_root)
        self.assertNotIn("linkdir", [e["name"] for e in ls_root["entries"]])
        self.assertNotIn("ecolink", [e["name"] for e in ls_root["entries"]])
        t = vfs.tree(self.root)
        self.assertNotIn("linkdir", t["render"])
        self.assertNotIn("secret.md", t["render"])
        for face in (ls_root, t):
            self.assertIn({"path": "memories/linkdir",
                           "why": "reparse-point"}, face["errors"])
            self.assertIn({"path": "memories/ecolink",
                           "why": "reparse-point"}, face["errors"])
        # grep 全根扫描零命中树外内容（修复前实测命中 planted_key.txt）
        for needle in ("OUTSIDE-SECRET", "PLANTED-KEY"):
            g = vfs.grep(self.root, needle)
            self.assertEqual(g["hits"], [], needle)
            self.assertIn({"path": "memories/linkdir",
                           "why": "reparse-point"}, g["errors"])
            self.assertIn({"path": "memories/ecolink",
                           "why": "reparse-point"}, g["errors"])
        # 树内正常内容不受链接在场影响（ golden 回归对照）
        self.assertEqual(vfs.read(self.root,
                                  "memories/detail/alpha.md")["text"],
                         ALPHA_MD)


# ── G4 vault 受限（㉙「vault 受限测试」视图半边）─────────────────────

class TestVaultView(Base):
    def setUp(self):
        try:
            import cryptography  # noqa: F401
        except ImportError:
            self.skipTest("cryptography extra 缺席（vault 档关闭）")
        super().setUp()

    def test_vault_ciphertext_read_as_plaintext_bit_identical(self):
        """vault 根：盘上密文（正面验证）→ 视图四面与 plain 根同内容逐位一致
        ——视图输出是内容的纯函数，密文落盘与视图无关；gAAAA token 不入任何
        视图输出。"""
        from memory_ecology import vault
        tmp2 = Path(tempfile.mkdtemp(prefix="eco-vfs-vault-"))
        try:
            root2 = rootmod.Root(tmp2 / "root").open(create=True)
            self.assertTrue(vault.enable(root2.path)["ok"])
            self.seed(root2)
            raw = (root2.detail / "alpha.md").read_bytes()
            self.assertTrue(raw.startswith(b"gAAAA"))       # 盘上密文（正面）
            self.assertNotIn(ALPHA_BODY[:12].encode("utf-8"), raw)  # 明文不在盘
            faces = self.snapshot(root2)
            self.assertEqual(faces, self.snapshot())        # 逐位一致
            self.assert_golden(faces)                       # 且回到 golden
            for v in faces.values():
                self.assertNotIn(b"gAAAA", v)               # token 不入视图
            self.assertEqual(
                json.loads(faces["read-alpha"])["text"], ALPHA_MD)  # 读出明文
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)

    def test_wrong_key_reports_unreadable_and_recovers(self):
        """错钥：read → unreadable、ls → errors 行（条目仍列名，账目缺席）、
        tree/grep → errors 行报**全虚拟路径**（H2「读不了必须可见」要报得
        见其位）——绝不伪装空文件；密钥复原后四面逐位回归（密文未动，纯
        钥匙问题）。"""
        from cryptography.fernet import Fernet
        from memory_ecology import vault
        tmp2 = Path(tempfile.mkdtemp(prefix="eco-vfs-vault-"))
        try:
            root2 = rootmod.Root(tmp2 / "root").open(create=True)
            vault.enable(root2.path)
            self.seed(root2)
            good = self.snapshot(root2)
            kp = vault.key_path(root2.path)
            old = kp.read_bytes()
            kp.write_bytes(vault.KEY_HEADER.encode("utf-8")
                           + Fernet.generate_key() + b"\n")
            rd = vfs.read(root2, "memories/detail/alpha.md")
            self.assertEqual((rd["ok"], rd.get("reason")), (False, "unreadable"))
            ls = vfs.ls(root2, "memories/detail")
            self.assertTrue(ls["ok"])
            alpha = next(e for e in ls["entries"] if e["name"] == "alpha.md")
            self.assertNotIn("bytes", alpha)                # 账目缺席
            self.assertIn({"path": "memories/detail/alpha.md",
                           "why": "unreadable"}, ls["errors"])
            t = vfs.tree(root2, "memories/detail")
            self.assertIn({"path": "memories/detail/alpha.md",
                           "why": "unreadable"}, t["errors"])  # 嵌套不展平
            g = vfs.grep(root2, "焯水")
            self.assertEqual(g["hits"], [])
            self.assertEqual(len(g["errors"]), 6)           # 六文件全拒读
            for v in self.snapshot(root2).values():
                self.assertNotIn(b"gAAAA", v)               # token 仍不入视图
            kp.write_bytes(old)                             # 复原 → 逐位回归
            self.assertEqual(self.snapshot(root2), good)
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)


# ── G5 边界 ──────────────────────────────────────────────────────────

class TestEdges(Base):
    def test_missing_tree_is_no_such_path(self):
        """memories 树缺席（init 后未生树的根）→ no-such-path：视图 1:1 映射
        FS 真相源，缺席即缺席（不造空树假象）。"""
        shutil.rmtree(self.root.memories)
        self.assertEqual(vfs.ls(self.root)["reason"], "no-such-path")
        self.assertEqual(vfs.tree(self.root)["reason"], "no-such-path")
        self.assertEqual(vfs.grep(self.root, "焯水")["reason"],
                         "no-such-path")
        self.assertEqual(vfs.read(self.root, "memories/ghost.md")
                         ["reason"], "no-such-path")

    def test_read_dir_and_not_a_directory(self):
        self.assertEqual(vfs.read(self.root, "memories/detail")["reason"],
                         "is-a-directory")
        self.assertEqual(vfs.read(self.root, "memories/detail/ghost.md")
                         ["reason"], "no-such-path")
        self.assertEqual(vfs.ls(self.root, "memories/MEMORY.md")["reason"],
                         "not-a-directory")
        self.assertEqual(vfs.tree(self.root, "memories/MEMORY.md")["reason"],
                         "not-a-directory")

    def test_empty_dir_listing(self):
        d = vfs.ls(self.root, "memories/pending/archive")
        self.assertEqual(d, {"ok": True, "schema": vfs.SCHEMA,
                             "path": "memories/pending/archive",
                             "entries": [], "files": 0, "dirs": 0,
                             "errors": []})
        t = vfs.tree(self.root, "memories/pending/archive")
        self.assertEqual(t["render"], "memories/pending/archive/\n")
        self.assertEqual((t["files"], t["dirs"], t["bytes"]), (0, 0, 0))

    def test_damaged_frontmatter_visible_not_hidden(self):
        """损坏 fm：read 附 damage 令牌（store.damage_reason 单源，不另立
        判定），ls/tree 照常列名——H2 损坏必须可见，FS 视图不做宇宙过滤。"""
        dmg = "---\nid: dmg\ntype: semantic\nscope: work\n--x\n残留正文\n"
        store.md_write(self.root, self.root.detail / "dmg.md", dmg)
        rd = vfs.read(self.root, "memories/detail/dmg.md")
        self.assertTrue(rd["ok"])
        self.assertEqual(rd["damage"], store.damage_reason(dmg))
        self.assertTrue(rd["damage"])
        names = [e["name"] for e in vfs.ls(self.root, "memories/detail")
                 ["entries"]]
        self.assertIn("dmg.md", names)

    def test_readonly_root_still_viewable(self):
        """只读降级是写面的阀：视图是只读面，readonly 根上照常出数（降级
        不拔视图）。"""
        self.root.readonly = True
        self.assertTrue(vfs.ls(self.root)["ok"])
        self.assertEqual(vfs.read(self.root, "memories/detail/alpha.md")
                         ["text"], ALPHA_MD)

    def test_grep_empty_pattern_rejected(self):
        self.assertEqual(vfs.grep(self.root, "")["reason"], "empty-pattern")

    def test_grep_limit_truncation(self):
        g = vfs.grep(self.root, "焯水", limit=2)
        self.assertEqual(len(g["hits"]), 2)
        self.assertEqual(g["total"], 4)
        self.assertTrue(g["truncated"])
        self.assertEqual([h["path"] for h in g["hits"]],
                         [h["path"] for h in GOLDEN_GREP["hits"][:2]])

    def test_grep_single_file_scope(self):
        g = vfs.grep(self.root, "焯水", "memories/detail/alpha.md")
        self.assertTrue(g["ok"])
        self.assertEqual(g["files"], 1)
        self.assertEqual(g["hits"], [GOLDEN_GREP["hits"][1]])

    def test_unreadable_error_reports_full_virtual_path(self):
        """嵌套读失败的 errors 行报**全虚拟路径**（memories/detail/x.md 报全
        位，不展平成 memories/x.md——H2「读不了必须可见」要报得见其位）；
        根层文件回归对照。"""
        store.md_write(self.root, self.root.detail / "deep.md", ALPHA_MD)
        with mock.patch.object(store, "md_read", side_effect=OSError("io")):
            t = vfs.tree(self.root)
            g = vfs.grep(self.root, "焯水")
        self.assertTrue(t["ok"])
        self.assertIn({"path": "memories/detail/deep.md", "why": "unreadable"},
                      t["errors"])
        self.assertIn({"path": "memories/MEMORY.md", "why": "unreadable"},
                      t["errors"])
        self.assertEqual(g["hits"], [])
        self.assertEqual(len(g["errors"]), 7)
        self.assertIn({"path": "memories/detail/deep.md", "why": "unreadable"},
                      g["errors"])

    def test_non_md_file_kind_and_grep(self):
        """无扩展名/非 md 文件照实入视图（kind=file，grep/tree/ls 一致）：
        FS 视图映射盘面，不做宇宙过滤。"""
        store.md_write(self.root, self.root.detail / "notes.txt",
                       "焯水笔记：txt 也算盘面。\n")
        d = vfs.ls(self.root, "memories/detail")
        kind = next(e["kind"] for e in d["entries"]
                    if e["name"] == "notes.txt")
        self.assertEqual(kind, "file")
        g = vfs.grep(self.root, "焯水", "memories/detail/notes.txt")
        self.assertEqual([h["line"] for h in g["hits"]],
                         ["焯水笔记：txt 也算盘面。"])
        self.assertIn("notes.txt",
                      vfs.tree(self.root, "memories/detail")["render"])

    def test_hardlink_escape_guarded(self):
        """hardlink（mklink /H / os.link）是 realpath 与 reparse 探测的双重
        盲区（realpath=自身、无 reparse 属性、S_ISLNK=0）——评审三轮必改，
        probe_r3_verify P5 实测钥面读出。两级守卫：与受保护面（.eco/ 全树、
        eco.db*——四轮扩行含 WAL/SHM 账面尾字节）共享 inode（(st_dev,
        st_ino) 比对）→ read reason=hardlink **带 path**（四轮：与
        unreadable 回执同形，CLI 退出码映射不再分形态）、grep 零命中、
        ls/tree errors 行+账目缺席；树内互链（nlink>1 但不受保护）→ 可见
        化 errors 行、正文照读（契约不破）。mklink /H 免管理员直进契约
        测试，POSIX 走 os.link 同判据。"""
        (self.root.path / ".eco" / "planted").mkdir(parents=True,
                                                    exist_ok=True)
        planted = self.root.path / ".eco" / "planted" / "planted_key.txt"
        planted.write_text("PLANTED-KEY-MATERIAL", encoding="utf-8")
        link_out = self.root.memories / "hl.txt"
        if sys.platform == "win32":
            r = subprocess.run(["cmd", "/c", "mklink", "/H", str(link_out),
                                str(planted)], capture_output=True)
            self.assertEqual(r.returncode, 0, r)
        else:
            os.link(planted, link_out)
        # eco.db* 面（评审四轮必改）：WAL/SHM 含账行尾字节，与账面本体同档
        # 拒读——修复前实测 wal 硬链走 flag 档 ok=True 可读（探针坐实）。
        # 测试根此刻无活连接、真实 -wal 不在场，植同形文件钉 inode 比对面。
        (self.root.path / "eco.db-wal").write_text("WAL-TAIL-BYTES",
                                                   encoding="utf-8")
        link_wal = self.root.memories / "hlwal.md"
        if sys.platform == "win32":
            r = subprocess.run(["cmd", "/c", "mklink", "/H", str(link_wal),
                                str(self.root.path / "eco.db-wal")],
                               capture_output=True)
            self.assertEqual(r.returncode, 0, r)
        else:
            os.link(self.root.path / "eco.db-wal", link_wal)
        # 受保护面硬链：read 拒读，钥面内容零泄漏（修复前实测 ok=True 泄漏）
        rd = vfs.read(self.root, "memories/hl.txt")
        self.assertFalse(rd["ok"], rd)
        self.assertEqual(rd.get("reason"), "hardlink", rd)
        self.assertEqual(rd.get("path"), "memories/hl.txt", rd)   # 同 unreadable 形（四轮）
        self.assertNotIn("PLANTED-KEY", json.dumps(rd, ensure_ascii=False))
        rdw = vfs.read(self.root, "memories/hlwal.md")
        self.assertFalse(rdw["ok"], rdw)
        self.assertEqual((rdw.get("reason"), rdw.get("path")),
                         ("hardlink", "memories/hlwal.md"), rdw)
        self.assertNotIn("WAL-TAIL", json.dumps(rdw, ensure_ascii=False))
        # grep 全根扫描零命中 + errors 行报全虚拟路径（修复前实测命中）；
        # files=扫过靶数（含拒读硬链靶——docstring 登记语义，四轮钉住）：
        # 6 种子文件 + hl.txt + hlwal.md
        g = vfs.grep(self.root, "PLANTED-KEY")
        self.assertEqual(g["hits"], [])
        self.assertIn({"path": "memories/hl.txt", "why": "hardlink"},
                      g["errors"])
        self.assertIn({"path": "memories/hlwal.md", "why": "hardlink"},
                      g["errors"])
        self.assertEqual((g["files"], g["matched"]), (8, 0), g)
        # ls/tree：条目仍列（名字是树内容），账目缺席，errors 行可见
        ls_root = vfs.ls(self.root)
        entry = next(e for e in ls_root["entries"] if e["name"] == "hl.txt")
        self.assertNotIn("bytes", entry)
        self.assertIn({"path": "memories/hl.txt", "why": "hardlink"},
                      ls_root["errors"])
        self.assertIn({"path": "memories/hlwal.md", "why": "hardlink"},
                      ls_root["errors"])
        t = vfs.tree(self.root)
        self.assertIn("hl.txt", t["render"])
        self.assertIn({"path": "memories/hl.txt", "why": "hardlink"},
                      t["errors"])
        # 树内互链（不受保护面）：可见化不拒读——正文照读，契约不破
        twin = self.root.detail / "alpha-twin.md"
        if sys.platform == "win32":
            r = subprocess.run(["cmd", "/c", "mklink", "/H", str(twin),
                                str(self.root.detail / "alpha.md")],
                               capture_output=True)
            self.assertEqual(r.returncode, 0, r)
        else:
            os.link(self.root.detail / "alpha.md", twin)
        rd2 = vfs.read(self.root, "memories/detail/alpha-twin.md")
        self.assertTrue(rd2["ok"], rd2)
        self.assertEqual(rd2["text"], ALPHA_MD)
        ls_detail = vfs.ls(self.root, "memories/detail")
        self.assertIn({"path": "memories/detail/alpha-twin.md",
                       "why": "hardlink"}, ls_detail["errors"])
        twin_entry = next(e for e in ls_detail["entries"]
                          if e["name"] == "alpha-twin.md")
        self.assertIn("bytes", twin_entry)   # 非受保护面：账目照常

    def test_dir_enum_failure_degrades_to_errors_row(self):
        """目录枚举失败（OSError）不炸出——ls/tree/grep 降级 errors 行（报
        该目录**全虚拟路径**）、可用部分照常出数（H2「读不了必须可见」；
        此前裸 iterdir/rglob 直接炸出，违背模块自 declare 口径，评审二轮
        必改，H2 correctness 沙盒同判据）。"""
        locked = self.root.detail / "locked"
        locked.mkdir()
        real_iterdir = Path.iterdir

        def deny(path_self):
            if path_self == locked:
                raise PermissionError("denied")
            return real_iterdir(path_self)

        with mock.patch.object(Path, "iterdir", deny):
            ls_locked = vfs.ls(self.root, "memories/detail/locked")
            ls_detail = vfs.ls(self.root, "memories/detail")
            t = vfs.tree(self.root)
            g = vfs.grep(self.root, "焯水")
        self.assertTrue(ls_locked["ok"], ls_locked)
        self.assertEqual(ls_locked["entries"], [])
        self.assertIn({"path": "memories/detail/locked", "why": "unreadable"},
                      ls_locked["errors"])
        # 可用层照常列目（枚举失败的是 locked 自己，不是它的父目录），
        # 且 ls 面经浅探测对不可读子目录同样落 errors 行（评审三轮必改：
        # 修复前 tree/grep 有行而 ls 无感，「读不了必须可见」缺半边）
        self.assertEqual([e["name"] for e in ls_detail["entries"]
                          if e["name"] == "locked"], ["locked"])
        self.assertIn({"path": "memories/detail/locked", "why": "unreadable"},
                      ls_detail["errors"])
        self.assertTrue(t["ok"])
        self.assertIn("locked/", t["render"])       # 目录行照渲染
        self.assertIn({"path": "memories/detail/locked",
                       "why": "unreadable"}, t["errors"])
        self.assertTrue(g["ok"])
        self.assertEqual(len(g["hits"]), 4)         # 可用部分照扫（golden 数）
        self.assertIn({"path": "memories/detail/locked",
                       "why": "unreadable"}, g["errors"])


if __name__ == "__main__":
    unittest.main()
