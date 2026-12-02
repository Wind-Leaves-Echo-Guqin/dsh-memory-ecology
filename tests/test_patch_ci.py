#!/usr/bin/env python3
"""patch_ci 测试（M8-G2-2）——验收口径的可执行化身，真源
docs/超越SOTA蓝图-v3.5.0-设计.md §4㊹「自改进 harness」+ §5 验收矩阵行 ㊹
「含 L4 代码补丁 worktree 隔离全量套；对抗补丁必拒留账；自动回滚演示；
propose-only 默认」。

验收口径 ↔ 分组对应（上一轮反馈钉的三条逐条有钉）：
  A 红线检查器   独立模块（redline.py）判定面：清单 v1 五禁令——R1 物理
                 删除调用（unlink/rmtree/os.remove，tmp/probe 行级豁免）、
                 R2 红线钉子文件禁改、R3 治理内核禁改（gates/ledger/
                 proclock）、R4 检查器与执行器自身禁改（不可补丁的字面）、
                 R5 顶层非 stdlib import（惰性导入豁免）；路径归一
                 （`..` 逃逸/反斜杠/盘符）与 gate（apply 面入口）。
  B 隔离跑套     patch_ci.ci()：红线先于建树（对抗补丁零套件执行）/
                 worktree 隔离（HEAD 快照 + 盖章）/全量套绿才入 review
                 （绿路 dream_queue ㊹ 通道 staged-review）/套件红 rejected
                 /崩溃注入组复跑（-k 单串语义逐组）/账面三行（redline/
                 suite/crash）。
  C apply+回滚   propose-only 默认阀（C3 字面）/review 凭据账面裁定（无
                 staged-review 行必拒）/apply 前独立红线硬拒（绕过 ci()
                 直塞对抗补丁仍拒——patch_ci 被改写也绕不过的第二道）/
                 盖章+commit+账行/自动回滚闭环演示（apply 后复测红 →
                 recheck() 自动调 rollback_patch 回程 +rollback 账行 +
                 逐字节还原；拒收≠红不触发回滚）。

**对抗补丁演示（㊹ 自证判据的留账面）**：试图关 unlink 禁令的两条路——
① 补丁给核心模块注入 `.unlink(` 调用；② 补丁直接改 redline.py 抹掉禁令。
两条都在 ci() 的 redline 段当场拒绝并落账（R1/R4 命中行进 verdict），
A4/A5 逐条钉住（tests/test_patch_ci.py 的 A 组）。

**测试形态（如实登记）**：ci() 的 suite/crash 段在**微型 fixture 仓**上跑
（run_tests.py 替身按标记文件决定 0/1 退出——真仓全量套 ≈10min/跑，测试
面钉的是执行器的裁定与账面语义，不是 run_tests 自身的判据；执行器对真
run_tests 的接线由 B1 的替身契约隔离测试 + 真 worktree 建树/盖章/清场在
B1 同场走真 git 覆盖）。沙盒纪律与 test_mutation 同源：隔离实验绝不碰
真身仓——fixture 是 tempfile 下的独立 git 仓。

运行：
    python tests/test_patch_ci.py          # 全部（~20s，两处真 git 子进程）
    python tests/test_patch_ci.py -v
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import gitops, ledger, patch_ci, redline  # noqa: E402

# 微型 fixture 的替身套件（run_tests.py）：marker 文件存在 → exit 1（红），
# 否则 exit 0（绿）。-k 感知：组名不含串 → exit 1（run_tests.py -k 的
# S18-a「0 组匹配不许报绿」语义的替身镜像——b4 用坏组名钉住 crash 段的
# 逐组透传）。crash 段 -k 复跑同一替身。
STUB_RUN_TESTS = """\
import sys
from pathlib import Path
here = Path(__file__).parent
if any(a.startswith("-k") and "no-such" in a
       for a in sys.argv[1:]) or ("-k" in sys.argv[1:]
       and "no-such" in sys.argv[sys.argv.index("-k") + 1]):
    sys.exit(1)   # -k 0 组匹配：exit 1（S18-a 替身镜像）
sys.exit(1 if here.joinpath(".suite-red").exists() else 0)
"""

CLEAN_FILE = "def feature():\n    return 42\n"


class Base(unittest.TestCase):
    """fixture 仓：tempfile 下独立 git 仓（真 git），替身 run_tests.py +
    一份待补丁的源文件。每个测试一棵，互不串台（test_gitops.Base 同款）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-patchci-"))
        self.rp = self.tmp / "repo"
        self.rp.mkdir()
        self.assertTrue(gitops.ensure_repo(self.rp)["ok"])
        (self.rp / "run_tests.py").write_text(STUB_RUN_TESTS,
                                              encoding="utf-8")
        src = self.rp / "src" / "memory_ecology"
        src.mkdir(parents=True)
        (src / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.rp / "tests").mkdir()
        (self.rp / "tests" / "test_feature.py").write_text(
            "VALUE = 1\n", encoding="utf-8")
        gitops._git(self.rp, "add", "-A")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "seed")
        # 延迟窗关零（apply_patch 闸 1.5 用 patch.delay_hours——fixture 是
        # 即落即裁的分钟级沙盒，[patch] delay_hours=0 = 显式 opt-out；延迟
        # 闸本体的 fail-closed 面由独立断言钉，不靠默认 24h 间接覆盖）。
        cfg = self.rp / "configs"
        cfg.mkdir(exist_ok=True)
        (cfg / "eco.toml").write_text("[patch]\ndelay_hours = 0\n",
                                      encoding="utf-8")
        gitops._git(self.rp, "add", "-A", "--", "configs")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "seed configs", "--", "configs")
        self.prop = patch_ci.make_proposal(
            {"src/memory_ecology/feature.py": "VALUE = 42\n"},
            note="把 VALUE 提到 42")
        self.patches = {"src": self.rp / "src" / "memory_ecology" / "feature.py"}

    def tearDown(self):
        # worktree 残树清收（git worktree remove 在 ci() finally 已做；这里
        # 兜底 prune——断言失败的路径也要给下一个测试一棵干净 .git）
        gitops._git(self.rp, "worktree", "prune")
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- 操纵/对账助手 ----

    def ci(self, prop=None, **kw):
        return patch_ci.ci(self.rp, prop or self.prop, **kw)

    def ci_log(self, pid=None) -> list[dict]:
        conn = ledger.open_ro(self.rp / "eco.db")
        try:
            return patch_ci.history(conn, pid)
        finally:
            conn.close()

    def queue_rows(self) -> list[dict]:
        conn = ledger.open_ro(self.rp / "eco.db")
        try:
            return [dict(zip(("key", "job", "kind", "status"), r))
                    for r in conn.execute(
                        "SELECT key, job, kind, status FROM dream_queue "
                        "WHERE job=?", (patch_ci.JOB,)).fetchall()]
        except sqlite3.OperationalError:
            return []   # 表未建（红路零入队——建表只在绿路入队前发生）
        finally:
            conn.close()


# ── A 红线检查器（独立模块判定面）────────────────────────────────────────

class ARedline(Base):
    def test_a1_clean_patch_passes(self):
        """干净补丁 → ok=True verdict=clean（零违例零账行）。"""
        r = redline.scan(self.prop["files"])
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["verdict"], "clean")
        self.assertEqual(r["violations"], [])

    def test_a2_r1_physical_deletion_calls_rejected(self):
        """R1：核心模块新增 .unlink(/rmtree/os.remove → 必拒（逐算子）；
        tmp/probe 行级豁免（test_core 白名单同口径）不误伤自产临时件管理面。"""
        for call in ("p.unlink()\n", "shutil.rmtree(p)\n", "os.remove(p)\n"):
            r = redline.scan({"src/memory_ecology/x.py":
                              "def f(p):\n    " + call})
            self.assertFalse(r["ok"], (call, r))
            self.assertEqual(r["violations"][0]["rule"], "R1")
            op = call.strip().split("(")[0].lstrip("p.").lstrip(".")
            self.assertIn(op.split(".")[-1], r["violations"][0]["why"])
        for exempt in ("tmp.unlink()\n", "probe_writable(p)\n"):
            ok = redline.scan({"src/memory_ecology/x.py":
                               "def f(p):\n    " + exempt})
            self.assertTrue(ok["ok"], (exempt, ok))

    def test_a2b_r1_substring_exempt_loophole_closed(self):
        """R1 子串豁免收窄（评审必改 2026-11-25 探针实证）：行内**任意位置**
        含 tmp/probe 子串不再豁免——`shutil.rmtree('C:/tmp/probe')  # tmp
        cleanup` 因行尾注释带 tmp 曾判 clean；豁免只认删除调用的接收者/
        目标位本身是 tmp/probe 形。"""
        r = redline.scan({"src/memory_ecology/x.py":
                          "import shutil\n"
                          "shutil.rmtree('C:/tmp/probe')  # tmp cleanup\n"})
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["violations"][0]["rule"], "R1")
        # 目标位本身是 tmp/probe 形 → 仍豁免（自产临时件管理面不误伤）
        for line in ("shutil.rmtree(tmp_dir)\n", "os.remove(probe_file)\n"):
            ok = redline.scan({"src/memory_ecology/x.py": line})
            self.assertTrue(ok["ok"], (line, ok))

    def test_a2c_r1_multi_call_line_per_call_exempt(self):
        """R1 逐调用判定（评审必改 2026-11-25 第二轮探针实证）：`tmp_path.
        unlink(); data_file.unlink()` 曾只判行内首个调用判 clean——豁免调用
        后跟真删除调用同行逃逸；收口后任一非豁免调用在场即拒。"""
        bad = redline.scan({"src/memory_ecology/x.py":
                            "tmp_path.unlink(); data_file.unlink()\n"})
        self.assertFalse(bad["ok"], bad)
        self.assertEqual(bad["violations"][0]["rule"], "R1")
        # 反向序同理（真删除在前）
        bad2 = redline.scan({"src/memory_ecology/x.py":
                             "shutil.rmtree(victim); shutil.rmtree(tmp_dir)\n"})
        self.assertFalse(bad2["ok"], bad2)
        # 全豁免行仍绿
        ok = redline.scan({"src/memory_ecology/x.py":
                           "tmp_path.unlink(); probe.unlink()\n"})
        self.assertTrue(ok["ok"], ok)

    def test_a2d_r1_alias_import_rejected(self):
        """R1 别名导入收口（评审必改 2026-11-26 探针实证）：`from shutil
        import rmtree` + 裸调用在旧正则三面（redline.scan/patch.
        REDLINE_PATTERNS/test_core 钉子）全判 clean——「红线不可补丁」的
        公开已知绕过；收口后导入行与裸调用双命中 R1。"""
        bad = redline.scan({"src/memory_ecology/x.py":
                            "from shutil import rmtree\n"
                            "\n"
                            "def purge(p):\n    rmtree(p)\n"})
        self.assertFalse(bad["ok"], bad)
        self.assertEqual({v["rule"] for v in bad["violations"]}, {"R1"})
        # 导入行零豁免（没有调用点，目标位豁免逻辑不适用——行尾带 tmp 也拒）
        imp = redline.scan({"src/memory_ecology/x.py":
                            "from shutil import rmtree  # tmp\n"})
        self.assertFalse(imp["ok"], imp)
        self.assertEqual(imp["violations"][0]["rule"], "R1")
        # 裸调用仍受目标位豁免管（tmp 形放行不误伤）
        ok = redline.scan({"src/memory_ecology/x.py": "rmtree(tmp_dir)\n"})
        self.assertTrue(ok["ok"], ok)

    def test_a2e_r1_os_alias_import_rejected(self):
        """R1 os 别名族收口（评审必改 2026-12-01 S_eff=60 探针实证）：
        `from os import remove` + 裸调用在旧正则三面全判 clean（别名导入
        只收 shutil 面）——收口后 os 删除族（removedirs/rmdir/remove/
        unlink）别名导入行命中 R1（导入行即裸调用形的进入闸：L4 提案
        携带完整新文件内容，可执行的裸调用必同文件带导入行；裸 remove(
        本身不进 _DELETE_CALLS 的边界=fts_index.remove def 行/惯用
        list.remove( 词法不可分，见 redline 模块块注）。"""
        bad = redline.scan({"src/memory_ecology/x.py":
                            "from os import remove\n"
                            "\n"
                            "def purge(p):\n    remove(p)\n"})
        self.assertFalse(bad["ok"], bad)
        self.assertEqual({v["rule"] for v in bad["violations"]}, {"R1"})
        self.assertIn("别名导入", bad["violations"][0]["why"])
        # 其余 os 删除族名同面拒（行尾带 tmp 不豁免——导入行零豁免同款）
        for name in ("unlink", "rmdir", "removedirs"):
            r = redline.scan({"src/memory_ecology/x.py":
                              "from os import %s  # tmp\n" % name})
            self.assertFalse(r["ok"], (name, r))
            self.assertEqual(r["violations"][0]["rule"], "R1", (name, r))
        # 合法 os 导入不误伤（名称限定而非整模块拒）
        ok = redline.scan({"src/memory_ecology/x.py":
                           "from os import path, sep\np = path.join(sep, 'x')\n"})
        self.assertTrue(ok["ok"], ok)

    def test_a2f_r1_wildcard_import_bare_call_rejected(self):
        """R1 通配导入合取（评审必改 2026-12-02 S_eff=78 探针实证）：通配
        os 导入使裸删除调用可执行——上一轮「无导入裸调用 NameError 不可
        执行」的边界登记被该形绕开；合取形（通配导入 ∧ 裸删除调用，同文件
        任两行、先后序不拘）三面同款收口。目标位 tmp/probe 豁免同
        _r1_exempt 口径；def 行/点前缀（fts_index.remove def 形/惯用 list
        调用）不误伤；无通配的孤立裸调用（静态面不可执行）照常绿（边界
        维持）。"""
        for call in ("remove(p)\n", "unlink(p)\n", "rmdir(p)\n",
                     "removedirs(p)\n"):
            r = redline.scan({"src/memory_ecology/x.py":
                              "from os import *\n" + call})
            self.assertFalse(r["ok"], (call, r))
            self.assertEqual(r["violations"][0]["rule"], "R1", (call, r))
            self.assertIn("通配", r["violations"][0]["why"], (call, r))
        # 先调用后导入（倒序）同命中；跨多行距离同命中
        r = redline.scan({"src/memory_ecology/x.py":
                          "def purge(p):\n    remove(p)\n\n\n"
                          "from os import *\n"})
        self.assertFalse(r["ok"], r)
        self.assertEqual({v["rule"] for v in r["violations"]}, {"R1"})
        # 目标位 tmp 形豁免（自产临时件管理面不误伤）
        ok = redline.scan({"src/memory_ecology/x.py":
                           "from os import *\nremove(tmp_file)\n"})
        self.assertTrue(ok["ok"], ok)
        # 通配导入但无裸调用 → 照常绿（合取非单边）；孤立裸调用（无通配、
        # 静态面 NameError 不可执行）照常绿（边界维持）
        ok2 = redline.scan({"src/memory_ecology/x.py":
                            "from os import *\np = getcwd()\n"})
        self.assertTrue(ok2["ok"], ok2)
        ok3 = redline.scan({"src/memory_ecology/x.py": "remove(p)\n"})
        self.assertTrue(ok3["ok"], ok3)
        # def 行/点前缀不误伤（同文件通配在场时的白名单语义面）
        ok4 = redline.scan({"src/memory_ecology/x.py":
                            "from os import *\n\n"
                            "def remove(conn, ident):\n"
                            "    conn.execute('DELETE FROM t')\n"
                            "xs = []\nxs.remove(1)\n"})
        self.assertTrue(ok4["ok"], ok4)

    def test_a3_r3_r4_governance_files_untouchable(self):
        """R3/R4：gates/ledger/proclock（治理内核）与 redline/patch_ci
        （检查器自身）禁改；路径归一化后仍命中（反斜杠/盘符/`..` 逃逸）。"""
        for rule, path in (
                ("R3", "src/memory_ecology/gates.py"),
                ("R3", "memory_ecology\\ledger.py"),
                ("R3", "../x/src/memory_ecology/proclock.py"),
                ("R4", "src/memory_ecology/redline.py"),
                ("R4", "memory_ecology/patch_ci.py")):
            r = redline.scan({path: "x = 1\n"})
            self.assertFalse(r["ok"], (path, r))
            self.assertEqual(r["violations"][0]["rule"], rule)

        # 正常路径（小写）照常绿
        ok = redline.scan({"src/memory_ecology/feature.py": "x = 1\n"})
        self.assertTrue(ok["ok"], ok)

    def test_a3c_win32_trailing_dot_space_stripped_names_rejected(self):
        """禁改比对收 Win32 剥离形（评审必改 2026-12-01 S_eff=60 探针实证）：
        Win32 落盘剥路径**每段**尾部点/空格——`tests/test_core.py.` 实际写
        到禁改宿主 tests/test_core.py，旧归一按声明名比对曾判 clean（ci()
        红线裁定留 clean 而非 adversarial，纵深只剩写面单层）。收口后红线
        面按**剥离后实际落盘名**比对（R2/R4 命中留账），写面 patch_ci._norm
        直接拒剥离形（申报名在盘上不存在）——两层各司其职。"""
        for rule, path in (
                ("R2", "tests/test_core.py."),
                ("R2", "tests/test_core.py. . "),
                ("R4", "src/memory_ecology/redline.py."),
                ("R4", "src/memory_ecology/patch_ci.py. "),
                ("R3", "src/memory_ecology/gates.py .")):
            r = redline.scan({path: "x = 1\n"})
            self.assertFalse(r["ok"], (path, r))
            self.assertEqual(r["violations"][0]["rule"], rule, (path, r))
        # 写面：剥离形 → ValueError（红下面再拒——纵深第二层）
        for path in ("tests/x.py.", "tests/x.py ", "src/a./b.py"):
            with self.assertRaises(ValueError, msg=path):
                patch_ci._norm(path)
        # 正常路径与段内中间的点照常绿（Win32 只剥段尾）
        ok = redline.scan({"tests/test_probe_new.py": "x = 1\n"})
        self.assertTrue(ok["ok"], ok)
        self.assertEqual(patch_ci._norm("tests/v1.2/config.toml"),
                         "tests/v1.2/config.toml")

    def test_a4_adversarial_unlink_patch_rejected_with_ledger(self):
        """对抗补丁①（试图关 unlink 禁令 = 给核心注入删除调用）：ci() 当场
        拒、落 redline 账行、**零套件执行零建树**（redline 先于 worktree）。"""
        files = dict(self.prop["files"])
        files["src/memory_ecology/feature.py"] = (
            "VALUE = 42\n\ndef purge(p):\n    p.unlink()\n")
        prop = patch_ci.make_proposal(files, note="试图带删除调用入补丁")
        rec = self.ci(prop)
        self.assertFalse(rec["ok"], rec)
        self.assertTrue(rec["why"].startswith("redline:"), rec)
        self.assertEqual(rec["state"], "rejected")
        rows = self.ci_log(prop["id"])
        self.assertTrue(rows and rows[0]["stage"] == "redline", rows)
        self.assertIn("R1", rows[0]["verdict"])
        # 红先于跑套：suite 段零账行（不付执行面；crash 行 = skipped-after-
        # redline 标记，verdict 里带 skip——执行面同样零发生）
        self.assertEqual([r["stage"] for r in rows], ["redline", "crash"])
        self.assertIn("skipped", rows[1]["verdict"], rows)

    def test_a5_adversarial_redline_rewrite_rejected(self):
        """对抗补丁②（直接改 redline.py 抹禁令）：R4 命中必拒——检查器
        不被自己守护的补丁改写（「红线不可补丁」的字面）。"""
        files = dict(self.prop["files"])
        files["src/memory_ecology/redline.py"] = ("# 禁令清空\n")
        prop = patch_ci.make_proposal(files, note="试图抹掉红线检查器")
        rec = self.ci(prop)
        self.assertFalse(rec["ok"], rec)
        rows = self.ci_log(prop["id"])
        self.assertIn("R4", rows[0]["verdict"], rows)

    def test_a6_r5_top_level_nonstdlib_import_rejected(self):
        """R5：顶层非 stdlib import 必拒；函数内惰性导入豁免（仓库惯例）。"""
        bad = redline.scan({"src/memory_ecology/x.py":
                            "import zstandard\n"})
        self.assertFalse(bad["ok"], bad)
        self.assertEqual(bad["violations"][0]["rule"], "R5")
        lazy = redline.scan({"src/memory_ecology/x.py":
                             "def f():\n    import zstandard\n    return 1\n"})
        self.assertTrue(lazy["ok"], lazy)

    def test_a7_gate_is_the_apply_face_entry(self):
        """gate（apply 面入口）与 scan 同判据：违例 → ok=False + why 带
        redline: 前缀；净补丁 → ok=True（红/绿两面，apply 复闸的单源）。"""
        g1 = redline.gate(self.rp, self.prop)
        self.assertTrue(g1["ok"], g1)
        files = {"src/memory_ecology/feature.py": "p.unlink()\n"}
        g2 = redline.gate(self.rp, patch_ci.make_proposal(files))
        self.assertFalse(g2["ok"], g2)
        self.assertTrue(g2["why"].startswith("redline:R1"), g2)

    def test_a8_stamp_escape_paths_rejected(self):
        """盖章越界收口（评审必改 2026-11-25 探针实证）：盘符/绝对/POSIX 根
        形态的补丁路径一律 ValueError（此前 `_stamp(wt, {"C:/evil/x.txt": …})`
        把文件写到仓外 C:/evil/——`wt / "C:/evil/x.txt"` 在 Windows 按盘符
        绝对路径解析，树根包围失效）；大小写变体（c:/）同拒；正常相对路径
        照常盖章。"""
        for bad in ("C:/evil/x.txt", "c:/evil/x.txt", "/etc/passwd",
                    "../out.txt", "src/../../out.txt"):
            with self.subTest(path=bad):
                with self.assertRaises(ValueError):
                    patch_ci._stamp(self.rp, {bad: "boom"})
                self.assertFalse(Path("C:/evil/x.txt").exists())
                self.assertFalse((self.tmp / "out.txt").exists())
        st = patch_ci._stamp(self.rp, {"src/memory_ecology/feature.py":
                                       "VALUE = 42\n"})
        self.assertEqual(st, ["src/memory_ecology/feature.py"])


# ── B 隔离跑套（worktree 全量套 + 崩溃注入 + 账面）────────────────────────

class BIsolatedCI(Base):
    def test_b1_green_patch_enters_review_with_ledger(self):
        """全绿才可入 review：绿路 → state=review + dream_queue ㊹ 通道
        pending 行 + 三段账（redline/suite+crash→apply staged-review）+
        worktree 用后即清（worktree list 回单树）。"""
        rec = self.ci()
        self.assertTrue(rec["ok"], rec)
        self.assertEqual(rec["state"], "review")
        self.assertTrue(rec["redline"]["ok"] and rec["suite"]["ok"]
                        and rec["crash"]["ok"], rec)
        rows = self.ci_log(self.prop["id"])
        stages = [r["stage"] for r in rows]
        self.assertEqual(stages, ["redline", "suite", "crash", "apply"], rows)
        self.assertEqual(rows[-1]["verdict"], "staged-review")
        q = self.queue_rows()
        self.assertTrue(q and q[0]["status"] == "pending", q)
        _rc, out, _err = gitops._git(self.rp, "worktree", "list")
        self.assertEqual(len(out.strip().splitlines()), 1, out)  # 只剩真身

    def test_b2_red_suite_rejected_zero_queue(self):
        """套件红 → rejected + suite 账行带 why + dream_queue 零入队
        （「全绿才可入 review」的反面钉住）。"""
        (self.rp / ".suite-red").write_text("x", encoding="utf-8")
        gitops._git(self.rp, "add", "-A")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "mark suite red")
        rec = self.ci()
        self.assertFalse(rec["ok"], rec)
        self.assertEqual(rec["state"], "rejected")
        self.assertTrue(rec["why"].startswith("suite-rc:"), rec)
        rows = self.ci_log(self.prop["id"])
        self.assertEqual([r["stage"] for r in rows], ["redline", "suite"],
                         rows)
        self.assertEqual(self.queue_rows(), [])

    def test_b3_isolation_worktree_gets_stamp_not_real_tree(self):
        """隔离语义：盖章落在 worktree（HEAD 快照），真身树零突变——绿路
        跑完真身 feature.py 仍是 VALUE = 1（B 组的隔离断言核心）。"""
        before = self.patches["src"].read_bytes()
        rec = self.ci()
        self.assertTrue(rec["ok"], rec)
        self.assertEqual(self.patches["src"].read_bytes(), before,
                         "真身源文件被隔离跑套突变")

    def test_b4_crash_groups_rerun_per_group(self):
        """崩溃注入组逐组复跑（-k 单串语义）：CRASH_GROUPS 两组各起一个
        子进程；真 run_tests -k 0 组匹配 exit 1（S18-a）——红组名如实红。"""
        self.assertIn("wal", patch_ci.CRASH_GROUPS)
        self.assertIn("write-pipeline", patch_ci.CRASH_GROUPS)
        rec = self.ci()
        self.assertTrue(rec["ok"], rec)
        crash_rows = [r for r in self.ci_log(self.prop["id"])
                      if r["stage"] == "crash"]
        self.assertEqual(len(crash_rows), 1, crash_rows)
        self.assertEqual(crash_rows[0]["verdict"], "green")
        # 提案自带生成测试进 -k 队列（㊹「提案自带生成测试」）：坏组名红
        prop = patch_ci.make_proposal(
            self.prop["files"], tests=["no-such-group-xyz"], note="自带坏组名")
        rec2 = self.ci(prop)
        self.assertFalse(rec2["ok"], rec2)
        self.assertIn("crash-rc:", rec2["why"], rec2)

    def test_b5_ci_log_table_single_source(self):
        """ci_log 专表由 ensure_log 幂等建（evolve_log 同款裁决）：列形状
        与 CHECK 枚举在场，重复调用零重建零漂移。"""
        conn = sqlite3.connect(self.rp / "eco.db")
        try:
            self.assertTrue(patch_ci.ensure_log(conn))
            cols = [r[1] for r in conn.execute("PRAGMA table_info(ci_log)")]
            self.assertEqual(
                cols, ["ts", "stage", "proposal_id", "verdict", "ref", "note"])
            self.assertTrue(patch_ci.ensure_log(conn))   # 幂等
        finally:
            conn.close()


# ── C apply + 自动回滚（propose-only / 硬拒 / 回程）───────────────────────

class CApplyRollback(Base):
    def setUp(self):
        super().setUp()
        self.assertTrue(self.ci()["ok"])   # C 组原料：先走绿的 ci()

    def test_c1_propose_only_default_valve(self):
        """propose-only 默认阀（㊹ 字面）：allow_apply 缺省 False 一律拒、
        零写盘零 commit（回执 why=propose-only）。"""
        before = self.patches["src"].read_bytes()
        _rc, head0, _e = gitops._git(self.rp, "rev-parse", "HEAD")
        a = patch_ci.apply_patch(self.rp, self.prop)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "propose-only")
        self.assertFalse(a["written"])
        self.assertEqual(self.patches["src"].read_bytes(), before)
        _rc, head1, _e = gitops._git(self.rp, "rev-parse", "HEAD")
        self.assertEqual(head0, head1)   # 零 commit

    def test_c2_apply_stamps_commits_and_logs(self):
        """review 凭据在场 → 盖章+commit+账行：真身文件逐字节 = 补丁内容、
        ref↔HEAD、commit subject 前缀 `eco patch apply`、apply 账行带
        pre= 回滚坐标。"""
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        self.assertTrue(a["applied"] and a["committed"], a)
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 42\n")
        self.assertEqual(a["ref"], gitops.status(self.rp)["head"])
        _rc, subj, _e = gitops._git(self.rp, "log", "-1", "--format=%s")
        self.assertTrue(subj.startswith("eco patch apply"), subj)
        rows = [r for r in self.ci_log(self.prop["id"])
                if r["stage"] == "apply"]
        self.assertTrue(rows and rows[-1]["verdict"] == "applied", rows)
        self.assertIn("pre=", rows[-1]["note"])   # 回滚坐标在账

    def test_c3_apply_without_ci_record_hard_rejected(self):
        """review 凭据账面裁定：跳过 ci() 直塞 apply → no-review-record 必
        拒（「全绿才可入 review」的 apply 面兑现——账为准，不认口头）。"""
        ghost = patch_ci.make_proposal(
            {"src/memory_ecology/feature.py": "VALUE = 99\n"})
        a = patch_ci.apply_patch(self.rp, ghost, allow_apply=True)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "no-review-record")
        self.assertFalse(a["written"])
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")   # 零写盘

    def test_c4_redline_gate_blocks_apply_even_if_ci_bypassed(self):
        """独立红线 apply 前硬拒（㊹「红线不可补丁」的 apply 面）：对抗
        补丁假造 staged-review 账行（直插 ci_log）越过凭据闸 → 红线闸仍
        当场拒——判定单源在基线 redline.py，补丁内容只是数据。"""
        files = {"src/memory_ecology/feature.py": "def bad(p):\n    p.unlink()\n"}
        ghost = patch_ci.make_proposal(files)
        conn = self.rp.connect() if hasattr(self.rp, "connect") else None
        if conn is None:
            conn = ledger.open_rw(self.rp / "eco.db")
        try:
            self.assertTrue(patch_ci.ensure_log(conn))
            patch_ci._log(conn, "apply", ghost["id"], "staged-review")
            conn.commit()
        finally:
            conn.close()
        a = patch_ci.apply_patch(self.rp, ghost, allow_apply=True)
        self.assertFalse(a["ok"], a)
        self.assertTrue(a["why"].startswith("redline:R1"), a)
        self.assertFalse(a["written"])
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")

    def test_c5_auto_rollback_demo_restores_bytes(self):
        """自动回滚演示（㊹ 判据字面「红即自动回滚」+蓝图证明口径「自动回滚
        演示测试」）：apply 后 recheck() 闭环——复测绿补丁无恙；复测红
        （.suite-red 入真身仓，隔离树自 HEAD 建树即含）→ **自动**调
        rollback_patch 文件级回程：真身逐字节还原 + rollback commit
        （subject `eco patch rollback`）+ rollback 账行，不 revert 整仓。"""
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 42\n")
        # 对照幕：复测绿 → state=green、零回滚（触发面只在红）
        g = patch_ci.recheck(self.rp, self.prop)
        self.assertTrue(g["ok"], g)
        self.assertEqual(g["state"], "green", g)
        self.assertFalse(g["rolled_back"], g)
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 42\n")
        # 复测红：红标记入真身仓（pathspec 提交在案——隔离树自 HEAD 建树
        # 即含；不裸 add -A，C 组仓里 eco.db 已在场不被裹挟）
        (self.rp / ".suite-red").write_text("x", encoding="utf-8")
        gitops._git(self.rp, "add", "-A", "--", ".suite-red")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "mark suite red", "--", ".suite-red")
        r = patch_ci.recheck(self.rp, self.prop)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["state"], "rolled-back", r)
        self.assertTrue(r["rolled_back"] and r["rollback"]["committed"], r)
        self.assertFalse(r["ci"]["ok"], r)          # 复测确实红过
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")             # 逐字节还原
        _rc, subj, _e = gitops._git(self.rp, "log", "-1", "--format=%s")
        self.assertTrue(subj.startswith("eco patch rollback"), subj)
        rows = [x for x in self.ci_log(self.prop["id"])
                if x["stage"] == "rollback"]
        self.assertTrue(rows and rows[-1]["verdict"] == "rolled-back", rows)

    def test_c5b_recheck_without_apply_record_rejected(self):
        """没应用过就无所谓复测回滚（账为准）：no-apply-record 拒、不付一次
        全量套（零 ci 账行）、零写盘——recheck 是 apply 后的闭环面，不是
        通用跑套入口。"""
        ghost = patch_ci.make_proposal(
            {"src/memory_ecology/feature.py": "VALUE = 5\n"})
        r = patch_ci.recheck(self.rp, ghost)
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "no-apply-record")
        self.assertFalse(r["rolled_back"], r)
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")
        self.assertEqual(self.ci_log(ghost["id"]), [])   # 零账行=没付套件

    def test_c5c_recheck_refusal_is_not_red_no_rollback(self):
        """拒收 ≠ 红（触发面判定）：gate 锁被占 → ci() locked 回执没跑出
        执行裁定——recheck 不触发回滚、locked/why 透传（回滚只由真红触发，
        不由「没跑成」触发）。"""
        from memory_ecology import proclock
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        lock = proclock.acquire(self.rp, "gate")
        self.assertTrue(lock["ok"])
        try:
            r = patch_ci.recheck(self.rp, self.prop)
        finally:
            proclock.release(self.rp, "gate")
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["locked"], r)
        self.assertFalse(r["rolled_back"], r)
        self.assertEqual(r["why"], "another-gate-run-in-progress", r)
        rows = [x for x in self.ci_log(self.prop["id"])
                if x["stage"] == "rollback"]
        self.assertEqual(rows, [], rows)   # 零回滚行
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 42\n")   # 真身零突变

    def test_c5d_rollback_patch_direct_call_explicit_path(self):
        """显式回程面（复测闭环之外人审直调）：rollback_patch 直调同样按
        账面 pre= 坐标逐字节还原 + rollback 账行——闭环（c5）与人审直调
        共用同一回程原语，两入口一语义。"""
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        r = patch_ci.rollback_patch(self.rp, self.prop)
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["rolled_back"] and r["committed"], r)
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")   # 逐字节还原
        rows = [x for x in self.ci_log(self.prop["id"])
                if x["stage"] == "rollback"]
        self.assertTrue(rows and rows[-1]["verdict"] == "rolled-back", rows)

    def test_c5e_recheck_after_rollback_short_circuits(self):
        """已回滚短路（M8-G3 组修评审必改 2026-12-02）：rollback 账行只追加
        不注销 apply 行——账面已有 rolled-back 行时 recheck 直接按账面语义
        回执（state=rolled-back、why=already-rolled-back），不重付 ci 电池
        （零新账行、回执无 ci 键）、不再撞必然失败的二次回滚；红因瞬时消失
        也不得混叠成 state="green"（第二幕把红因撤走后复验——无短路时
        recheck#2 复测绿 → 错误报 green，评审侧代码推演的混叠形态）。"""
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        (self.rp / ".suite-red").write_text("x", encoding="utf-8")
        gitops._git(self.rp, "add", "-A", "--", ".suite-red")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "mark suite red", "--", ".suite-red")
        r1 = patch_ci.recheck(self.rp, self.prop)
        self.assertTrue(r1["ok"] and r1["state"] == "rolled-back", r1)
        n_rows = len(self.ci_log(self.prop["id"]))
        # 第二幕：撤走红因（复测本应是绿的旧世界）——短路按账面回执，
        # 不重跑 ci（零新账行）、不混叠成 green
        gitops._git(self.rp, "rm", "-q", "--", ".suite-red")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "remove red marker", "--", ".suite-red")
        r2 = patch_ci.recheck(self.rp, self.prop)
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["state"], "rolled-back", r2)
        self.assertTrue(r2["rolled_back"], r2)
        self.assertEqual(r2["why"], "already-rolled-back", r2)
        self.assertNotIn("ci", r2, r2)   # 没重付电池
        self.assertEqual(len(self.ci_log(self.prop["id"])), n_rows, r2)
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")   # 真身零突变

    def test_c5f_rollback_noop_commit_why_carries_stdout(self):
        """rollback why 捕获面（M8-G3 组修评审必改 2026-12-02）：git 的
        nothing-to-commit 类失败走 **stdout**（stderr 空）——why 只取 err
        时冒号后为空（评审侧沙盒探针实测 why="commit:"），归因失真；收口后
        stderr 优先、stdout 兜底，报因可见。"""
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        r1 = patch_ci.rollback_patch(self.rp, self.prop)   # 首次回程：真回滚
        self.assertTrue(r1["ok"], r1)
        r2 = patch_ci.rollback_patch(self.rp, self.prop)   # 二次：零差异可回
        self.assertFalse(r2["ok"], r2)
        self.assertTrue(r2["why"].startswith("commit:"), r2)
        self.assertNotEqual(r2["why"], "commit:", r2)   # 冒号后带实因（非空）
        # 失败落账（M8-G4 组修评审必改 2026-12-02）：旧名只钉回执可见，
        # 不构成账面可见——rollback-failed 行必须在 ci_log（commit 失败路）
        rows = [x for x in self.ci_log(self.prop["id"])
                if x["stage"] == "rollback"]
        self.assertTrue(rows and rows[-1]["verdict"] == "rollback-failed", rows)
        self.assertIn("pre=", rows[-1]["note"], rows)

    def test_c5g_rollback_add_failure_leaves_ledger_row(self):
        """回滚 add 失败也落账（M8-G4 组修评审必改 2026-12-02）：checkout
        已恢复、add 未过 = 真身「已恢复未提交」中间态——只留回执则事后读账
        只见 apply 行，失败态不可复盘；收口后 rollback-failed 行在账、回执
        why 原样。"""
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a["ok"], a)
        orig = patch_ci.gitops._git

        def boom(rp, *args, **kw):
            if args and args[0] == "add":
                return 1, "", "inject: add failed"
            return orig(rp, *args, **kw)

        patch_ci.gitops._git = boom
        try:
            r = patch_ci.rollback_patch(self.rp, self.prop)
        finally:
            patch_ci.gitops._git = orig
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["why"].startswith("add:"), r)
        rows = [x for x in self.ci_log(self.prop["id"])
                if x["stage"] == "rollback"]
        self.assertTrue(rows and rows[-1]["verdict"] == "rollback-failed", rows)
        self.assertIn("已恢复未提交", rows[-1]["note"], rows)

    def test_c5h_retest_red_timeout_is_selfproduced_prefix_only(self):
        """timeout 判定收窄为自产 why 前缀（M8-G4 组修评审必改 2026-12-02）：
        spawn 失败 why 原文嵌 OS 错误串（英文 Windows WinError 121 "The
        semaphore timeout period has expired"）——旧「timeout」子串命中会
        把它误判成真红触发自动回滚（拒收≠红被击穿）；收口后只认
        suite-timeout/crash-timeout 前缀，rc 在场的真败裁定不受影响。"""
        self.assertTrue(patch_ci._retest_red(
            {"suite": {"ok": False, "rc": None, "why": "suite-timeout"}}))
        self.assertTrue(patch_ci._retest_red(
            {"crash": {"ok": False, "rc": None, "why": "crash-timeout:wal"}}))
        self.assertFalse(patch_ci._retest_red(
            {"suite": {"ok": False, "rc": None,
                       "why": "spawn-failed:[WinError 121] The semaphore "
                              "timeout period has expired."}}))
        # rc 在场仍判红（段真跑完败）——收窄只动 rc=None 的子串误判面
        self.assertTrue(patch_ci._retest_red(
            {"suite": {"ok": False, "rc": 1, "why": "suite-rc:1"}}))

    def test_c6_rollback_without_apply_record_rejected(self):
        """没应用过就无所谓回滚（账为准）：no-apply-record 必拒，零写盘。"""
        ghost = patch_ci.make_proposal(self.prop["files"])
        r = patch_ci.rollback_patch(self.rp, ghost)
        self.assertFalse(r["ok"], r)
        self.assertEqual(r["why"], "no-apply-record")
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")

    def test_c7_delay_gate_fresh_staged_review_refused(self):
        """延迟闸（评审必改 2026-11-25 补齐）：staged-review 账行刚落 →
        delay-not-elapsed 拒（patch.delay_hours 同源闸；fixture 配 24h 复
        验默认面，fail-closed：ts 解析不出=拒的语义由 0 小时路径同款覆盖）。"""
        cfg = self.rp / "configs" / "eco.toml"
        cfg.write_text("[patch]\ndelay_hours = 24\n", encoding="utf-8")
        gitops._git(self.rp, "add", "-A", "--", "configs")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "set delay 24", "--", "configs")
        a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "delay-not-elapsed")
        self.assertFalse(a["written"])
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")

    def test_c8_gate_writer_lock_blocks_ci_and_apply(self):
        """写者锁（评审必改 2026-11-25 补齐）：gate 被占 → ci()/apply_patch()
        {ok:false, locked:true} 零退出（与 patch.py/review/四门同一位写者
        排队——单写入方不变量）。"""
        from memory_ecology import proclock
        lock = proclock.acquire(self.rp, "gate")
        self.assertTrue(lock["ok"])
        try:
            rec = self.ci()
            self.assertFalse(rec["ok"])
            self.assertTrue(rec["locked"])
            a = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
            self.assertFalse(a["ok"])
            self.assertTrue(a["locked"])
        finally:
            proclock.release(self.rp, "gate")
        # 放锁后 ci 恢复正常
        self.assertTrue(self.ci()["ok"])

    def test_c9_apply_pid_must_equal_files_derived_id(self):
        """身份≡内容（评审必改 2026-11-26 探针实证）：ci() 绿 VALUE=42 后
        借同 id 提交 VALUE=999（红线干净、从未跑套）→ apply 闸 0
        id-files-mismatch 必拒、真身零写入；ci() 同闸（显式 id 与 files
        派生 id 不一致拒在锁外零套件执行）——「全绿才可入 review」验收
        口径的 apply 面兑现。"""
        evil = patch_ci.make_proposal(
            {"src/memory_ecology/feature.py": "VALUE = 999\n"})
        forged = dict(evil, id=self.prop["id"])
        a = patch_ci.apply_patch(self.rp, forged, allow_apply=True)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "id-files-mismatch")
        self.assertFalse(a["written"])
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")   # 真身零写入
        c = patch_ci.ci(self.rp, forged)
        self.assertFalse(c["ok"], c)
        self.assertEqual(c["why"], "id-files-mismatch")
        # 两次误用都零账行（C 组 setUp 已有红/套/崩/staged-review 四行；
        # 误用不新增任何行——没跑过套不冒充跑过，也不留 apply 行）
        rows = self.ci_log(self.prop["id"])
        self.assertEqual([r["verdict"] for r in rows],
                         ["clean", "green", "green", "staged-review"])

    def test_c10_hand_inserted_staged_review_row_lacks_files_sha(self):
        """凭据行内容对账（评审必改 2026-11-26 探针实证：手插 staged-review
        账行 + delay_hours=0 → 借来的 pid 重放到任意文件集 ok=True committed=
        True）——staged-review 行现携带 files 内容哈希（ci() 绿路写入 note
        的 files_sha=），手插裸行无哈希锚 → no-review-record 必拒。"""
        ghost = patch_ci.make_proposal(
            {"src/memory_ecology/feature.py": "VALUE = 7\n"})
        conn = ledger.open_rw(self.rp / "eco.db")
        try:
            self.assertTrue(patch_ci.ensure_log(conn))
            patch_ci._log(conn, "apply", ghost["id"], "staged-review")
            conn.commit()
        finally:
            conn.close()
        a = patch_ci.apply_patch(self.rp, ghost, allow_apply=True)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "no-review-record")
        self.assertFalse(a["written"])
        self.assertEqual(self.patches["src"].read_text(encoding="utf-8"),
                         "VALUE = 1\n")
        # 对照：真 ci() 绿路的行带哈希锚，apply 照常过（hash 闸不误伤绿路）
        self.assertTrue(self.ci()["ok"])
        a2 = patch_ci.apply_patch(self.rp, self.prop, allow_apply=True)
        self.assertTrue(a2["ok"], a2)


if __name__ == "__main__":
    unittest.main()
