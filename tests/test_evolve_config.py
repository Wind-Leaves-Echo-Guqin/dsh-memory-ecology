#!/usr/bin/env python3
"""evolve_config 测试（M8-G1-2）——验收口径的可执行化身，真源
docs/超越SOTA蓝图-v3.5.0-设计.md §4㊲「检索配置自进化」+ §5 验收矩阵行 ㊲
「+10% ∧ held-out 零回归；propose-only 默认；坏提案必滚」；两条验收主钉
挂上限表·㊲ 守卫条款（docs/竞品上限表时效性刷新-2026-11-21.md:416「五步
闭环+held-out 分割+propose-only 默认」）。

验收口径 ↔ 分组对应（上一轮反馈钉的两条：config 写回 diff 测试 = C2；
guard 注入必滚 = B2，其余为两条款项的机制钉子）：
  A 提案=diff    propose：信号夹界（越界夹回如实回执）/no-op 丢弃/同 diff
                 同 id（确定性指纹）/白名单外键 ValueError 炸响/propose 账行
  B guard        held-out 零回归（B1 绿/B2 注入回归必滚——apply 拒、写盘
                 零发生、无 apply 账行）+多样性（B3 步长下限/B4 防重提/
                 B5 空指标 fail-closed）/提案残缺件拒收（B6 界外/B7 无 base）
  C apply        config 写回 diff 测试（C2：行级 diff 恰好只有目标键行）+
                 git commit（ref↔账行/subject 形态）+propose-only 默认阀
                 （C3）/账面裁定（C4 无绿行必拒）/幂等重放（C5
                 already-applied）/base 漂移拒写（C6）/只读根与 git 缺席
                 fail-closed（C7——写回与 commit 同生同死，不留无账突变）
  D rollback     apply 后坏提案的显式回程：逐字节还原（D2）/propose-only
                 阀（D3）/账为准（D4 无 apply 行拒/D5 漂移拒盲恢复）/
                 五阶段全过程账本行（D2 顺带钉）
  E evolve.py    机制面三条（M8-G1 第2轮评审必改，2026-11-24）：propose/
                 measure 对 NaN 分 fail-closed / connect 抛错不滞留 gate 锁
                 / apply 的 proposal_id 与队列行内容指纹对账（同 id 换内容
                 必拒，绿路不误伤）

**本批边界（如实钉住）**：度量面归 evals/evolve（指标由测试自造传入）；
recipe 参数面、CLI 面随接线批（run_tests.py 组登记已落：run_tests.py:475
「evolve-config」组，M8-G1 第1轮评审批 2026-11-24 补注册）——本文件只承
证原语。

运行：
    python tests/test_evolve_config.py      # 全部（独立单文件自验口径）
    python tests/test_evolve_config.py -v   # 同上带用例名
"""
from __future__ import annotations

import json
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import config, evolve, evolve_config, gitops, paths, proclock  # noqa: E402
from memory_ecology.root import init_root                        # noqa: E402

# held-out 指标样例（出题人自造——B 级外部效度残差在蓝图 §4㊲ 原文声明，
# 测试只验判定语义，不验指标来源）。
M_BASE = {"recall@5": 0.50, "hit@1": 0.40}


class Base(unittest.TestCase):
    """沙盒根 + 操纵/对账助手（每个测试一棵独立根，互不串台）。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-evolve-"))
        self.root = init_root(self.tmp / "root")
        self.rp = self.root.path
        self.toml = config.toml_path(self.rp)

    def tearDown(self):
        # 沙盒零残留自查（D:/Temp 残留账同类，2026-12-02 组级反馈②）：git
        # commit 落的 .git/objects/** 在 Windows 带只读位，裸 rmtree 对它们
        # PermissionError——ignore_errors=True 静默跳过后整个沙盒成残（本窗
        # 实测：一次 33 测跑 eco-evolve-* 净增 15，残留实读只含只读 git 对象
        # 文件）。修法=失败后清只读位重试；仍残（外部句柄占用，非本进程可
        # 清）才降级 best-effort 并落一行诊断——残留在场即真实，不冒充已清。
        try:
            shutil.rmtree(self.tmp)
        except OSError:
            for p in self.tmp.rglob("*"):
                try:
                    m = p.stat().st_mode
                    if not m & stat.S_IWRITE:
                        p.chmod(m | stat.S_IWRITE)
                except OSError:
                    pass   # 逐件尽力清位；单件失败不挡其余
            shutil.rmtree(self.tmp, ignore_errors=True)
            if self.tmp.exists():
                print("沙盒拆除残留（外部句柄占用，如实留痕）：%s" % self.tmp,
                      file=sys.stderr)

    # ---- 操纵助手 ----

    def seed_toml(self, text: str = ("# evolve 白名单演示段（注释行验证："
                                     "写回只动目标键行）\n"
                                     "[evolve]\n"
                                     "hit_keep_days = 180\n"
                                     "circle_attach_suggest_after = 3\n")):
        """预置 eco.toml（含注释行与多键——C2 行级 diff 的对账原料）。
        返回**写后实际字节**（bytes——逐字节断言的基准，Windows 下 write_text
        会把 \n 翻成 \r\n，拿入参串当基准必假红）。

        写后快照 configs（M8-G1 第4轮评审必改 L2 的伴随之作：apply 的
        worktree-dirty 闸对 untracked 的 eco.toml 同样不裹挟——写回只收
        快照过的配置改动；测试沙盒的手置形态也须先入快照才可被改写）。"""
        self.toml.parent.mkdir(parents=True, exist_ok=True)
        self.toml.write_text(text, encoding="utf-8")
        gitops.ensure_repo(self.rp)
        gitops._git(self.rp, "add", "-A", "--", "configs")
        gitops._git(self.rp, "-c", "commit.gpgsign=false", "commit", "-m",
                    "seed configs", "--", "configs")
        return self.toml.read_bytes()

    def proposal(self, signal: dict, base_metrics=None, cand_metrics=None):
        """propose 一步的标准包装（返回 proposal dict）。"""
        rec = evolve_config.propose(self.root, signal)
        self.assertTrue(rec["ok"], rec)
        return rec["proposal"]

    def green_proposal(self, signal: dict):
        """propose→guard 绿行的标准链（apply/rollback 组的原料）。"""
        prop = self.proposal(signal)
        g = evolve_config.guard(self.root, prop, M_BASE,
                                {m: v + 0.1 for m, v in M_BASE.items()})
        self.assertTrue(g["ok"], g)
        return prop

    def apply(self, prop, **kw):
        kw.setdefault("allow_apply", True)
        return evolve_config.apply(self.root, prop, **kw)

    # ---- 对账助手 ----

    def evolve_rows(self) -> list[dict]:
        """evolve_log 全表（五阶段全过程账本行的对账面）。表未建（本测试
        从未走过落账路径）→ 空表——「无事件不落账」的对账形态。

        列名按 evolve_log **单源 schema**（evolve._LOG_SCHEMA，2026-11-24
        评审必改②收敛：step/proposal_id 口径，本模块写面映射后复用）；
        phase/proposal 是本模块写面的逻辑名，这里对映回逻辑名让断言面
        不换字。"""
        import sqlite3
        try:
            conn = sqlite3.connect(self.rp / "eco.db")
            conn.row_factory = sqlite3.Row
            rows = [dict(r) for r in conn.execute(
                "SELECT * FROM evolve_log ORDER BY rowid")]
        except sqlite3.OperationalError:
            return []   # 表缺席 = 零账行（不是查询失败）
        finally:
            try:
                conn.close()
            except Exception:   # noqa: BLE001 - connect 失败时 conn 未绑定
                pass
        for r in rows:
            r["phase"] = r["step"]
            r["proposal"] = r["proposal_id"]
        return rows

    def line_diff(self, before: str, after: str) -> list[str]:
        """行级 diff（C2「config 写回 diff 测试」的对账口径）：返回 after
        相对 before 变化的行的 `<前> -> <后>` 形态（去行尾符、行数一致前提）。"""
        b, a = before.splitlines(), after.splitlines()
        self.assertEqual(len(b), len(a), (before, after))
        return ["%s -> %s" % (x, y) for x, y in zip(b, a) if x != y]


class APropose(Base):
    """A 提案=diff：信号 → 夹界去噪的 config diff。"""

    def test_clamp_noop_and_deterministic_id(self):
        rec = evolve_config.propose(self.root, {
            "hit_keep_days": 30,                 # 界内真改动
            "circle_attach_suggest_after": 3,    # 与现值同 → no-op 丢弃
            "inject_keep_days": 99999,           # 越界 → 夹回 365
        })
        self.assertTrue(rec["ok"])
        self.assertFalse(rec["noop"])
        self.assertEqual(rec["clamped"], ["inject_keep_days:=365"])
        prop = rec["proposal"]
        self.assertEqual(prop["diff"], {"hit_keep_days": 30,
                                        "inject_keep_days": 365})
        self.assertEqual(prop["base"], {"hit_keep_days": 180,
                                        "inject_keep_days": 180})
        # 同 diff 同 id（确定性指纹，防重提的地基）
        again = evolve_config.propose(self.root, {"hit_keep_days": 30,
                                                  "inject_keep_days": 365})
        self.assertEqual(again["proposal"]["id"], prop["id"])
        # propose 账行在场（「全过程账本行」从提案起步）
        rows = [r for r in self.evolve_rows() if r["phase"] == "propose"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(json.loads(rows[0]["diff"]), prop["diff"])

    def test_noop_signal_no_row(self):
        rec = evolve_config.propose(self.root, {"hit_keep_days": 180})
        self.assertTrue(rec["ok"])
        self.assertTrue(rec["noop"])
        self.assertIsNone(rec.get("proposal"))
        self.assertEqual(self.evolve_rows(), [])   # 无事件不落账

    def test_unknown_key_raises(self):
        with self.assertRaises(ValueError):
            evolve_config.propose(self.root, {"search_limit": 8})   # 死配置键
        with self.assertRaises(ValueError):
            evolve_config.propose(self.root, {"nonexistent": 1})


class BGuard(Base):
    """B guard：held-out 零回归 + 多样性约束（「guard 注入必滚」）。"""

    def test_green_passes(self):
        prop = self.proposal({"hit_keep_days": 90})
        g = evolve_config.guard(self.root, prop, M_BASE,
                                {"recall@5": 0.55, "hit@1": 0.40})
        self.assertTrue(g["ok"], g)
        self.assertEqual(g["regressions"], {})
        rows = [r for r in self.evolve_rows() if r["phase"] == "guard"]
        self.assertEqual(len(rows), 1)
        v = json.loads(rows[0]["verdict"])
        self.assertTrue(v["ok"])
        self.assertEqual(v["baseline"], M_BASE)   # 指标凭据冻结进账行

    def test_nan_inf_rejected_by_validators(self):
        """数值校验器 NaN/±inf 必拒（2026-11-24 评审必改·evolve.py:115 的
        回归钉）：NaN 的比较恒 False 会穿透下界闸（nan<min 不成立→放行），
        守卫判据中毒——isfinite fail-fast 后 _v_num_min/_v_unit（unit 走
        num_min 的闭包，一并钉）对三种非有限值全部 EvolveError。"""
        for v in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=v):
                with self.assertRaises(evolve.EvolveError):
                    evolve._v_num_min(0.0)(v, "钉")
                with self.assertRaises(evolve.EvolveError):
                    evolve._v_unit(v, "钉")
        # bool 是 int 子类，同在被拒面（_v_num_min 的 isinstance(bool) 防线）
        with self.assertRaises(evolve.EvolveError):
            evolve._v_num_min(0.0)(True, "钉")

    def test_injected_regression_rolls(self):
        """guard 注入必滚：held-out 任一指标倒退 → 红 + apply 必拒 + 写盘
        零发生（上一轮反馈钉的验收条款）。"""
        self.seed_toml()
        before = self.toml.read_bytes()
        head0 = gitops.status(self.root)["head"]
        prop = self.proposal({"hit_keep_days": 90})
        g = evolve_config.guard(self.root, prop, M_BASE,
                                {"recall@5": 0.60, "hit@1": 0.35})   # hit@1 倒退
        self.assertFalse(g["ok"])
        self.assertEqual(g["why"], "regression")
        self.assertEqual(g["regressions"], {"hit@1": [0.40, 0.35]})
        a = self.apply(prop)   # 连人审阀都显式打开，账面仍必拒
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "guard-red")
        self.assertTrue(a["rolled"])
        self.assertEqual(self.toml.read_bytes(), before)   # 写盘零发生
        self.assertEqual(gitops.status(self.root)["head"], head0)  # 无 commit
        self.assertEqual([r["phase"] for r in self.evolve_rows()],
                         ["propose", "guard"])             # 无 apply 账行

    def test_diversity_step_floor(self):
        """微扰凑数即滚：改动 < max(1, |base|·5%) 不算新提案。"""
        prop = self.proposal({"hit_keep_days": 183})   # |Δ|=3 < 9（180·5%）
        g = evolve_config.guard(self.root, prop, M_BASE,
                                {m: v + 0.1 for m, v in M_BASE.items()})
        self.assertFalse(g["ok"])
        self.assertEqual(g["why"], "diversity-step:hit_keep_days")

    def test_repeat_rejected(self):
        """已评估过的提案不再是新知识（防循环重提）。"""
        prop = self.proposal({"hit_keep_days": 90})
        g1 = evolve_config.guard(self.root, prop, M_BASE,
                                 {m: v + 0.1 for m, v in M_BASE.items()})
        self.assertTrue(g1["ok"])
        g2 = evolve_config.guard(self.root, prop, M_BASE,
                                 {m: v + 0.1 for m, v in M_BASE.items()})
        self.assertFalse(g2["ok"])
        self.assertEqual(g2["why"], "repeat")

    def test_bad_metrics_fail_closed(self):
        """没得判 ≠ 判通过：指标缺/形态不对一律红（宁拒不猜）。"""
        prop = self.proposal({"hit_keep_days": 90})
        good = {m: v + 0.1 for m, v in M_BASE.items()}
        self.assertFalse(evolve_config.guard(
            self.root, prop, M_BASE, {}).get("ok"))
        self.assertFalse(evolve_config.guard(
            self.root, prop, M_BASE, {"recall@5": 0.6}).get("ok"))  # 键集不齐
        self.assertFalse(evolve_config.guard(
            self.root, prop, M_BASE, {"recall@5": "x", "hit@1": 0.5}).get("ok"))
        self.assertFalse(evolve_config.guard(
            self.root, prop, {}, good).get("ok"))

    def test_nan_metrics_fail_closed(self):
        """非有限指标 fail-closed（M8-G1 第2轮评审必改④）：float() 对
        NaN/±inf 不抛，而 NaN 的一切比较恒 False → `cd[m] < bl[m] - _EPS`
        不成立 → 零回归假绿（评审探针实跑 guard ok=True 且 apply 真实写盘
        ——同仓库两个 guard，evolve.py:115 对旋钮值已修、这里补齐）。
        baseline/candidate 任一侧、任一指标非有限都必须红。"""
        prop = self.proposal({"hit_keep_days": 90})
        good = {m: v + 0.1 for m, v in M_BASE.items()}
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=bad):
                self.assertEqual(evolve_config.guard(
                    self.root, prop, {**M_BASE, "recall@5": bad},
                    good)["why"], "bad-metrics")
                self.assertEqual(evolve_config.guard(
                    self.root, prop, M_BASE, {**good, "recall@5": bad})["why"],
                    "bad-metrics")

    def test_malformed_proposal_rejected(self):
        """手植残缺提案逐形拒绝（防线不依赖 propose 的自律）。"""
        good = {m: v + 0.1 for m, v in M_BASE.items()}
        for prop, why in [
            ({"id": "ev-x", "diff": {}}, "empty-diff"),
            ({"id": "", "diff": {"hit_keep_days": 90},
              "base": {"hit_keep_days": 180}}, "no-id"),
            ({"id": "ev-x", "diff": {"search_limit": 8},
              "base": {"search_limit": 8}}, "unknown-key:search_limit"),
            ({"id": "ev-x", "diff": {"hit_keep_days": 999},
              "base": {"hit_keep_days": 180}}, "out-of-bounds:hit_keep_days"),
            ({"id": "ev-x", "diff": {"hit_keep_days": 90},
              "base": {}}, "no-base:hit_keep_days"),
        ]:
            g = evolve_config.guard(self.root, prop, M_BASE, good)
            self.assertFalse(g["ok"], (prop, g))
            self.assertEqual(g["why"], why)

    def test_tampered_diff_and_base_cannot_reach_apply(self):
        """apply 侧两洞（提案 dict 未必过 guard 的入参形态）回归钉：同 id
        换 diff 的偷改提案必拒（diff-tampered——提案身份只锚 id 不锚内容时
        偷改能越过 guard 裁定直接写盘）；base 残缺在触盘前收口（no-base，
        此前 KeyError 炸响在写回路径正中）。两条都断言写盘零发生。"""
        self.seed_toml()
        before = self.toml.read_bytes()
        prop = self.green_proposal({"hit_keep_days": 90})
        tampered = dict(prop, diff={"hit_keep_days": 360},
                        base={"hit_keep_days": 180})
        a = self.apply(tampered)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "diff-tampered")
        self.assertFalse(a["written"])
        a2 = self.apply(dict(prop, base={}))
        self.assertFalse(a2["ok"], a2)
        self.assertEqual(a2["why"], "no-base:hit_keep_days")
        self.assertFalse(a2["written"])
        self.assertEqual(self.toml.read_bytes(), before)   # 写盘零发生
        # 原提案（判据不误伤）照常 apply
        self.assertTrue(self.apply(prop)["ok"])

    def test_nan_verdict_in_ledger_cannot_reach_apply(self):
        """账内凭据 NaN 复核闸（M8-G1 第2轮评审必改④，apply 侧纵深）：
        evolve_log 的 verdict 是 JSON 文本、json.loads 默认接受 NaN 字面量
        ——手植绿行凭据（baseline/candidate 带 NaN）在账内复核路上不闸，
        `float(cd[m]) < float(bl[m]) - _EPS` 恒 False 又是假绿。修后：
        recheck-regression 拒、写盘零发生。"""
        self.seed_toml()
        before = self.toml.read_bytes()
        prop = self.proposal({"hit_keep_days": 90})
        # 手植一条 verdict ok=true 但凭据带 NaN 的 guard 绿行（绕过 guard
        # 判据直接构造账面——正是纵深防线要拦的形态）
        verdict = json.dumps(
            {"ok": True, "why": "", "regressions": {},
             "baseline": {"recall@5": float("nan"), "hit@1": 0.4},
             "candidate": {"recall@5": float("nan"), "hit@1": 0.5}},
            sort_keys=True)   # json.dumps 默认 allow_nan=True → 字面量 NaN
        import sqlite3
        conn = sqlite3.connect(self.rp / "eco.db")
        try:
            from memory_ecology import evolve as ev
            self.assertTrue(ev.ensure(conn))
            conn.execute(
                "INSERT INTO evolve_log(ts, step, proposal_id, diff, verdict,"
                " ref, note) VALUES (?,?,?,?,?,?,?)",
                ("2026-11-24T00:00:00", "guard", prop["id"],
                 json.dumps(prop["diff"], sort_keys=True), verdict, "", "手植"))
            conn.commit()
        finally:
            conn.close()
        a = self.apply(prop)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "recheck-regression")
        self.assertFalse(a["written"])
        self.assertEqual(self.toml.read_bytes(), before)   # 写盘零发生


class CApply(Base):
    """C apply：config 写回 diff + git commit + propose-only 默认。"""

    def test_write_back_exact_diff(self):
        """「config 写回 diff 测试」：行级 diff 恰好只有目标键行，其余
        （含注释行）逐字节不动；commit/账行/ref 三方对账。"""
        before = self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})
        a = self.apply(prop)
        self.assertTrue(a["ok"], a)
        self.assertTrue(a["applied"] and a["committed"])
        # 行级 diff 恰好一行，且就是目标键
        d = self.line_diff(before.decode("utf-8"),
                           self.toml.read_bytes().decode("utf-8"))
        self.assertEqual(d, ["hit_keep_days = 180 -> hit_keep_days = 90"])
        # 生效面：config.get 实读（白名单的消费语义）
        self.assertEqual(config.get(self.rp, "HIT_KEEP_DAYS"), 90)
        # git 面：configs pathspec 入库、subject 形态可对账、ref↔账行
        # （seed 的快照 commit 也在史里——history 只看最新一条的 subject）
        st = gitops.status(self.root)
        self.assertTrue(st["head"])
        self.assertEqual(a["ref"], st["head"])
        hist = gitops.history(self.root)
        self.assertEqual(len(hist), 2)
        self.assertTrue(hist[0]["subject"].startswith("eco evolve apply ("))
        self.assertIn("keys=hit_keep_days", hist[0]["subject"])
        rows = [r for r in self.evolve_rows() if r["phase"] == "apply"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ref"], st["head"])
        self.assertEqual(json.loads(rows[0]["diff"]), {"hit_keep_days": 90})

    def test_propose_only_default(self):
        """propose-only 默认断言：不带 allow_apply 一律拒、零写盘。"""
        before = self.seed_toml()
        prop = self.proposal({"hit_keep_days": 90})
        a = evolve_config.apply(self.root, prop)   # 缺省：人审未发生
        self.assertFalse(a["ok"])
        self.assertEqual(a["why"], "propose-only")
        self.assertTrue(a["rolled"])
        self.assertEqual(self.toml.read_bytes(), before)
        # head 只停在 seed 的快照 commit（apply 拒绝零 commit）
        head = gitops.status(self.root)["head"]
        hist = gitops.history(self.root)
        self.assertTrue(head)
        self.assertFalse(hist[0]["subject"].startswith("eco evolve apply ("))
        self.assertEqual([r["phase"] for r in self.evolve_rows()],
                         ["propose"])

    def test_no_guard_no_apply(self):
        """账面裁定：绿行不在场必拒（不认调用方口头）。"""
        before = self.seed_toml()
        prop = self.proposal({"hit_keep_days": 90})
        a = self.apply(prop)
        self.assertFalse(a["ok"])
        self.assertEqual(a["why"], "no-guard")
        self.assertEqual(self.toml.read_bytes(), before)

    def test_write_back_segment_boundary_cases(self):
        """_edit_toml 段边界四形（2026-11-24 评审必改①两代修复的回归钉）：
        段头在场但段内零键行（注释段/裸段头 EOF/段头后仅换行/他段在前）缺键
        必须**补插进既有段**，不许去文件尾再起一个 [evolve]（双段头 →
        tomllib 'Cannot declare … twice' → config.load fail-open 回全默认）；
        段内有键行但末行无尾换行，插入块不许拼进末行。"""
        import tomllib
        cases = [
            # (名字, 输入字节)——四种双段头复现输入 + 上代两形回归 +
            # 注释段后接他段（键须落 [evolve] 段内，不许漏进 [other]）
            ("comment-section", b'[evolve]\n# machine section\n'),
            ("bare-header-eof", b'[evolve]'),
            ("header-only", b'[evolve]\n'),
            ("after-other-section", b'[x]\na = 1\n[evolve]'),
            ("comment-then-other-section",
             b'[evolve]\n# comment\n[other]\nx = 1\n'),
            ("key-no-trailing-newline", b'[evolve]\nhit_keep_days = 60'),
        ]
        for name, data in cases:
            with self.subTest(case=name):
                self.toml.parent.mkdir(parents=True, exist_ok=True)
                self.toml.write_bytes(data)
                changed = evolve_config._edit_toml(
                    self.toml, {"hit_keep_days": 100})
                self.assertEqual(changed, ["hit_keep_days"])
                out = self.toml.read_bytes()
                self.assertEqual(out.decode("utf-8").count("[evolve]"), 1,
                                 out)                      # 恰一段头
                parsed = tomllib.loads(out.decode("utf-8"))  # 可解析
                # 键落位：必须出现在 [evolve] 段内（他段在前/在后都一样）
                self.assertEqual(parsed.get("evolve", {}).get("hit_keep_days"),
                                 100, out)
                self.assertIn(b"hit_keep_days = 100\n", out.replace(b"\r\n", b"\n"))
                self.assertNotIn(b"60hit_keep_days", out)  # 不拼行

    def test_reapply_is_already_applied(self):
        self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})
        self.assertTrue(self.apply(prop)["ok"])
        a2 = self.apply(prop)
        self.assertTrue(a2["ok"])
        self.assertEqual(a2["skipped"], "already-applied")
        self.assertFalse(a2["committed"])   # 幂等重放不产第二个 commit

    def test_base_drift_rejected(self):
        """base 快照后有人手改配置 → 拒写，必须重新 propose。"""
        self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})
        self.toml.write_text("[evolve]\nhit_keep_days = 200\n",
                             encoding="utf-8")
        a = self.apply(prop)
        self.assertFalse(a["ok"])
        self.assertEqual(a["why"], "base-drifted")
        self.assertEqual(config.get(self.rp, "HIT_KEEP_DAYS"), 200)  # 未覆写

    def test_readonly_and_no_git_fail_closed(self):
        """只读根/git 缺席 → fail-closed：写回与 commit 同生同死，不留
        无账突变（与 auto_commit 的 fail-open 相反，见模块 docstring）。"""
        before = self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})
        self.root.readonly = True
        a = self.apply(prop)
        self.assertFalse(a["ok"])
        self.assertEqual(a["why"], "root-readonly")
        self.root.readonly = False
        with mock.patch("memory_ecology.gitops.available", return_value=False):
            a2 = self.apply(prop)
        self.assertFalse(a2["ok"])
        self.assertEqual(a2["why"], "no-git")
        self.assertEqual(self.toml.read_bytes(), before)   # 零写盘

    def test_ls_files_failure_not_swallowed(self):
        """ls-files rc 失败态必须收口（2026-11-24 评审必改③的回归钉）：
        原实现 ls-files 的 rc 被下一行 status 的 rc 无条件覆盖，失败时
        tracked='' 使 worktree-dirty 判据恒 False 静默放行。两路同形钉：
        apply 直接注入故障；rollback 先成功 apply（信号错开防 repeat）再
        注入。断言：拒收 + 写盘零发生。"""
        boom = (128, "", "fatal: not a git repository (probe)")
        self.seed_toml()
        self.assertTrue(gitops.ensure_repo(self.rp)["ok"])  # 仓先在场（否则
        # 注入先砸在 ensure_repo 的 init 上，钉不到 ls-files 收口本身）
        with mock.patch.object(evolve_config.gitops, "_git", return_value=boom):
            a = self.apply(self.green_proposal({"hit_keep_days": 90}))
        self.assertFalse(a["ok"], a)
        self.assertTrue(a["why"].startswith("ls-files:"), a)   # 失败态收口
        prop = self.green_proposal({"hit_keep_days": 91})
        self.assertTrue(self.apply(prop)["ok"])   # 回滚要有可回滚的 apply
        before = self.toml.read_bytes()
        with mock.patch.object(evolve_config.gitops, "_git", return_value=boom):
            r = evolve_config.rollback(self.root, prop, allow_apply=True)
        self.assertFalse(r["ok"], r)
        self.assertTrue(r["why"].startswith("ls-files:"), r)
        self.assertEqual(self.toml.read_bytes(), before)   # 零写盘


class EEvolMechFace(Base):
    """E evolve.py 机制面（M8-G1 第2轮评审必改，2026-11-24）——评审批探针
    实锤的三条回归钉（本文件挂 evolve 双 import，机制原语的负面探针在此；
    正面五步闭环判据归 evals/evolve 套件，不重复自造语料）。"""

    def test_nan_scores_fail_closed_in_propose_and_measure(self):
        """propose/measure 对 evaluate 回传 NaN/±inf fail-closed（评审必改④
        机制面半边）：NaN 的一切比较恒 False——train 选择序与 holdout 零回归
        判据都被静默穿透（evolve_config.guard 同判据已在 B 组钉）。"""
        base = {"train": 0.5, "holdout": 0.5}
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=bad):
                def ev_nan(state, bad=bad):
                    return {"train": bad, "holdout": 0.5}
                with self.assertRaises(evolve.EvolveError):
                    evolve.propose(self.root, evaluate=ev_nan)

                def ev_hold_nan(state, bad=bad):
                    return {"train": 0.5, "holdout": bad}
                with self.assertRaises(evolve.EvolveError):
                    evolve.propose(self.root, evaluate=ev_hold_nan)

    def test_propose_connect_failure_releases_gate_lock(self):
        """锁泄漏回归钉（评审必改⑤）：propose 在 proclock.acquire 成功后
        root.connect() 抛 sqlite3.OperationalError（库损坏/盘满）——修前
        connect 在 try/finally 之外，gate 锁永久滞留 _HELD。两分支（idle/
        winner 都要落账）同构钉：注入后锁必须已放行（后续班能正常拿锁）。"""
        import sqlite3
        good = {"train": 0.5, "holdout": 0.5}

        def boom_connect():
            raise sqlite3.OperationalError("boom (probe)")

        for tag, evaluate in (
                ("idle", lambda state: good),          # no-candidate 分支
                ("winner", lambda state: {"train": 0.9, "holdout": 0.9})):
            with self.subTest(branch=tag):
                with mock.patch.object(evolve, "_readonly", return_value=False):
                    with mock.patch.object(self.root, "connect",
                                           side_effect=boom_connect):
                        with self.assertRaises(sqlite3.OperationalError):
                            evolve.propose(self.root, evaluate=evaluate)
                # 锁已放行：下一班不再 already-held-in-process（修前 _HELD
                # 滞留 gate 句柄，这里必拿锁失败）
                lock = proclock.acquire(self.rp, "gate")
                self.assertTrue(lock.get("ok"), lock)
                proclock.release(self.rp, "gate")

    def test_apply_proposal_id_tampered_rejected(self):
        """提案身份与内容绑定对账（评审必改①）：dream_queue 行 subject_id
        与 key 指纹不一致（同 id 换内容）必拒——修前只 SELECT subject_id
        当 diff 消费，held-out 守卫整段被跳过、eco.toml 被写入从未过守卫的
        值。断言：拒收 + 零写盘 + 队列行未消费。"""
        self.seed_toml()
        before = self.toml.read_bytes()
        conn = self.root.connect()
        try:
            from memory_ecology import dream
            self.assertTrue(dream.ensure(conn))
            # key = 真 diff 的指纹、subject_id = 换过的载荷（评审探针同构）
            real_diff = {"threshold.merge": 0.95}
            key = paths.fingerprint("evolve", evolve.SCHEMA,
                                    evolve._canon(real_diff))
            conn.execute(
                "INSERT OR IGNORE INTO dream_queue(key, job, kind, subject_id,"
                " target, evidence, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (key, evolve.JOB, evolve.QUEUE_KIND,
                 '{"threshold.merge": 0.5, "recipe.backend": "scan"}',
                 "threshold", "手植探针", "pending", "2026-11-24T00:00:00"))
            conn.commit()
        finally:
            conn.close()
        ap = evolve.apply(self.root, proposal_id=key, auto=True,
                          reviewer="评审席", note="身份对账探针")
        self.assertFalse(ap["ok"], ap)
        self.assertEqual(ap["error"], "proposal-id-tampered")
        self.assertEqual(self.toml.read_bytes(), before)   # 写盘零发生
        conn = self.root.connect()
        try:
            st = conn.execute("SELECT status FROM dream_queue WHERE key=?",
                              (key,)).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(st, "pending")   # 队列行未被消费（claim-once 未越过）

    def test_apply_ok_when_id_matches_content(self):
        """身份对账不误伤：key=subject_id 载荷的正确指纹时照常生效
        （守卫判据不因对账面收紧而漂）。"""
        from memory_ecology import dream, paths as _paths
        diff = {"threshold.merge": 0.95}
        key = _paths.fingerprint("evolve", evolve.SCHEMA, evolve._canon(diff))
        conn = self.root.connect()
        try:
            self.assertTrue(dream.ensure(conn))
            conn.execute(
                "INSERT OR IGNORE INTO dream_queue(key, job, kind, subject_id,"
                " target, evidence, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (key, evolve.JOB, evolve.QUEUE_KIND, evolve._canon(diff),
                 "threshold", "对账绿路", "pending", "2026-11-24T00:00:00"))
            conn.commit()
        finally:
            conn.close()
        ap = evolve.apply(self.root, proposal_id=key, auto=True,
                          reviewer="评审席", note="绿路")
        self.assertTrue(ap["ok"], ap)
        self.assertEqual(ap["diff"], diff)

    def test_toml_apply_byte_fidelity_crlf(self):
        """_toml_apply 字节保真（M8-G1 第3轮评审必改，2026-11-25）：修前
        read_text+splitlines+\n.join 把用户 eco.toml 整文件 CRLF→LF 归一
        （评审探针实锤 CRLF 计数 1→0），违反 docstring「其他段逐字节不动」、
        与孪生写手 evolve_config._edit_toml 的保真纪律矛盾。修后：CRLF 文件
        的段外行尾逐字节保留、写回仍 CRLF；LF 文件形态不变（对表双钉）。"""
        import tomllib
        body = "# 用户注释行\n[gate]\ngate_stale_days = 30\n"
        comment = "# 用户注释行".encode("utf-8")
        for tag, eol in (("crlf", "\r\n"), ("lf", "\n")):
            with self.subTest(eol=tag):
                self.toml.parent.mkdir(parents=True, exist_ok=True)
                self.toml.write_bytes(
                    body.replace("\n", eol).encode("utf-8"))
                before = self.toml.read_bytes()
                evolve._toml_apply(self.rp, {"merge_threshold": 0.7})
                after = self.toml.read_bytes()
                # 段外行（注释行 + [gate] 行）逐字节保留
                for ln in (comment, b"[gate]", b"gate_stale_days = 30"):
                    self.assertIn(ln + eol.encode(), after,
                                  (tag, ln, after))
                if tag == "crlf":
                    # 整文件不得出现裸 LF 行尾（归一违约的探针判据）
                    self.assertNotIn(b"\n", after.replace(b"\r\n", b""))
                    self.assertEqual(after.count(b"\r\n"),
                                     before.count(b"\r\n") + 3)  # 新段 3 行
                else:
                    self.assertNotIn(b"\r\n", after)
                parsed = tomllib.loads(after.decode("utf-8"))
                self.assertEqual(parsed["evolve"]["merge_threshold"], 0.7)
                self.assertEqual(parsed["gate"]["gate_stale_days"], 30)

    def test_rollback_no_ghost_key_for_user_configured_threshold(self):
        """撤相幽灵键（M8-G1 第4轮评审必改，2026-11-25）：用户在其他段手配
        同名键（[gates] merge_threshold=0.9）→ apply(0.7) → rollback——
        prev_state 快照把手配值当「机制 diff」写回 [evolve] 段（探针实锤
        '[evolve] merge_threshold = 0.9' 在场），用户此后改自己的段恒被靠后
        段遮蔽、手编辑静默失效（config 归一按最后一段）。修后：撤相值等于
        段外手配值 → 整段撤除回「从未写过」形态，config.get 从用户段读回
        手配值（语义无损）。无手配的默认根形态不变（撤相段消失、回常量）。"""
        import tomllib
        self.toml.parent.mkdir(parents=True, exist_ok=True)
        self.toml.write_text("[gates]\nmerge_threshold = 0.9\n",
                             encoding="utf-8")
        self.assertTrue(evolve.apply(self.root, diff={"threshold.merge": 0.7},
                                     auto=True, reviewer="评审席")["ok"])
        self.assertTrue(evolve.rollback(self.root)["ok"])
        txt = self.toml.read_text(encoding="utf-8")
        self.assertNotIn("[evolve]", txt)      # 幽灵键不存在（整段撤除）
        self.assertEqual(config.get(self.rp, "MERGE_THRESHOLD"), 0.9)
        parsed = tomllib.loads(txt)            # 用户段完好可解析
        self.assertEqual(parsed["gates"]["merge_threshold"], 0.9)

    def test_toml_apply_decorated_headers(self):
        """_toml_apply 装饰段头（M8-G1 第4轮组修必改，2026-12-02）：段头/
        段尾判定不剥注释尾时两形都坏——装饰本段段头 '[evolve] # machine'
        认不出 → 去文件尾另起段 → 同名双段头 → tomllib 拒载 → config.load
        fail-open 全默认；装饰后继段段头 '[gates] # main gate' 认不出 →
        段尾误判到文件尾，其后用户行全被收编进重排块、重建段丢 [gates]
        段头，静默腐蚀合法 TOML 零报错。修后（evolve_config._edit_toml
        同款移植）：本段装饰段头原位覆写、后继装饰段头正确截界逐字节
        保留。"""
        import tomllib
        self.toml.parent.mkdir(parents=True, exist_ok=True)
        # 钉 1：装饰本段段头——原位覆写，恰一段头且可解析
        self.toml.write_bytes(
            b'[evolve] # machine section\nmerge_threshold = 0.6\n')
        evolve._toml_apply(self.rp, {"merge_threshold": 0.7})
        out = self.toml.read_bytes()
        self.assertEqual(out.count(b"[evolve]"), 1, out)   # 不另起新段
        parsed = tomllib.loads(out.decode("utf-8"))
        self.assertEqual(parsed["evolve"]["merge_threshold"], 0.7)
        # 钉 2：装饰后继段段头——段界认得出，用户段不被收编（修前
        # gate_stale_days 被并进 [evolve] 重排块、[gates] 段头整行蒸发）
        self.toml.write_bytes(
            b'[evolve]\nmerge_threshold = 0.6\n'
            b'[gates] # main gate\ngate_stale_days = 30\n')
        evolve._toml_apply(self.rp, {"merge_threshold": 0.7})
        out = self.toml.read_bytes()
        parsed = tomllib.loads(out.decode("utf-8"))        # 用户段完好
        self.assertEqual(parsed["evolve"]["merge_threshold"], 0.7)
        self.assertEqual(parsed["gates"]["gate_stale_days"], 30)

    def test_edit_toml_decorated_header_no_double_section(self):
        """装饰段头（L1，M8-G1 第4轮评审必改）：'[evolve] # machine' 缺键时
        必须补插进既有段——修前段头判定被整行 strip 后的 ']' 尾判据挡住、
        去文件尾另起段 → 同名双段头 → tomllib 'Cannot declare … twice' →
        config.load fail-open 全默认、用户全部既有配置静默失效。"""
        import tomllib
        for tag, data in (
                ("decorated", b'[evolve] # machine section\n'),
                ("trailing-ws", b'[evolve]  \n'),
                ("decorated-after-other",
                 b'[other]\nx = 1\n[evolve] # comment\n# note\n')):
            with self.subTest(case=tag):
                self.toml.parent.mkdir(parents=True, exist_ok=True)
                self.toml.write_bytes(data)
                changed = evolve_config._edit_toml(
                    self.toml, {"hit_keep_days": 100})
                out = self.toml.read_bytes()
                self.assertEqual(out.count(b"[evolve]"), 1, out)  # 恰一段头
                parsed = tomllib.loads(out.decode("utf-8"))       # 可解析
                self.assertEqual(parsed.get("evolve", {}).get("hit_keep_days"),
                                 100, out)

    def test_apply_does_not_clobber_untracked_configs(self):
        """untracked 脏闸（L2，M8-G1 第4轮评审必改）：configs 从未 commit
        （tracked=''）时修前整体跳过脏检查——untracked eco.toml 的手改被
        写回直接覆写。修后 tracked 空但 status 有输出（?? 行）同样
        worktree-dirty 拒收；快照后（commit）照常 apply。"""
        self.toml.parent.mkdir(parents=True, exist_ok=True)
        self.toml.write_text("[evolve]\nhit_keep_days = 180\n",
                             encoding="utf-8")     # 只写不 commit（untracked）
        prop = self.green_proposal({"hit_keep_days": 90})
        a = self.apply(prop)
        self.assertFalse(a["ok"], a)
        self.assertEqual(a["why"], "worktree-dirty:untracked")
        self.assertFalse(a["written"])
        self.assertEqual(config.get(self.rp, "HIT_KEEP_DAYS"), 180)
        # 快照后（seed_toml 内 commit）判据放行——untracked 拒收不误伤绿路
        # （同 diff 提案已是 repeat，须新提案：改值即新 id）
        self.seed_toml()
        self.assertEqual(config.get(self.rp, "HIT_KEEP_DAYS"), 180)
        prop2 = self.green_proposal({"hit_keep_days": 120})
        self.assertTrue(self.apply(prop2)["ok"])

    def test_repeat_guard_rows_do_not_block_apply(self):
        """repeat 行不进裁定（L3，M8-G1 第4轮评审必改）：同提案绿后重 guard
        落 repeat 红行——修前 apply 认 last-row，首绿行被永久屏蔽（guard-red
        拒绝，且重试每次多一行 repeat 自强化）。修后：裁定凭据 = 最新非
        repeat 行，绿行在场照常 apply；全 repeat（无实质裁定）仍 no-guard 拒。
        verdict 列是裁定全文 JSON——判定位是 why 字段不是子串前缀。"""
        self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})   # 首次 guard 绿
        g2 = evolve_config.guard(self.root, prop, M_BASE,
                                 {m: v + 0.1 for m, v in M_BASE.items()})
        self.assertFalse(g2["ok"])
        self.assertEqual(g2["why"], "repeat")               # repeat 红行在账
        a = self.apply(prop)
        self.assertTrue(a["ok"], a)                         # 绿行不被屏蔽
        self.assertTrue(a["applied"])
        # 全 repeat 无实质裁定：propose 后手工清掉绿行只留 repeat 形态——
        # 直接构造（不依赖账删除）验证 no-guard 判据对纯 repeat 史成立。
        # 连接即开即关（组级反馈②同款纪律：不关连接是 D:/Temp 残留根因
        # 之一——依赖 refcount 收尾在 Windows 上留句柄窗口，不赌它）。
        import sqlite3
        from memory_ecology import evolve as ev
        conn = sqlite3.connect(self.rp / "eco.db")
        try:
            self.assertTrue(ev.ensure(conn))
        finally:
            conn.close()
        prop3 = self.proposal({"hit_keep_days": 120})
        conn = sqlite3.connect(self.rp / "eco.db")
        try:
            verdict = json.dumps({"ok": False, "why": "repeat",
                                  "regressions": {}, "baseline": {},
                                  "candidate": {}}, sort_keys=True)
            for _ in range(2):
                conn.execute(
                    "INSERT INTO evolve_log(ts, step, proposal_id, diff,"
                    " verdict, ref, note) VALUES (?,?,?,?,?,?,?)",
                    ("2026-11-25T00:00:00", "guard", prop3["id"],
                     json.dumps(prop3["diff"], sort_keys=True), verdict,
                     "", "手植 repeat"))
            conn.commit()
        finally:
            conn.close()
        a3 = self.apply(prop3)
        self.assertFalse(a3["ok"], a3)
        self.assertEqual(a3["why"], "no-guard")   # 无实质裁定 = 拒


class DRollback(Base):
    """D rollback：apply 后坏提案的显式回程 + 全过程账本行。"""

    def test_rollback_restores_bytes_and_full_ledger(self):
        """逐字节还原 + 五阶段（propose/guard/apply/rollback）账行全在。"""
        before = self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})
        self.assertTrue(self.apply(prop)["ok"])
        r = evolve_config.rollback(self.root, prop, allow_apply=True)
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["rolled_back"] and r["committed"])
        self.assertEqual(self.toml.read_bytes(), before)   # 逐字节还原
        self.assertEqual(config.get(self.rp, "HIT_KEEP_DAYS"), 180)
        hist = gitops.history(self.root, limit=5)
        self.assertTrue(hist[0]["subject"].startswith("eco evolve rollback ("))
        phases = [row["phase"] for row in self.evolve_rows()]
        self.assertEqual(phases, ["propose", "guard", "apply", "rollback"])
        self.assertTrue(self.evolve_rows()[-1]["ref"])   # 回滚也带 ref

    def test_rollback_valve_and_ledger_gates(self):
        before = self.seed_toml()
        prop = self.green_proposal({"hit_keep_days": 90})
        r0 = evolve_config.rollback(self.root, prop)   # 缺省阀
        self.assertFalse(r0["ok"])
        self.assertEqual(r0["why"], "propose-only")
        r1 = evolve_config.rollback(self.root, prop, allow_apply=True)
        self.assertFalse(r1["ok"])
        self.assertEqual(r1["why"], "no-apply-record")   # 没应用过无可回滚
        self.assertTrue(self.apply(prop)["ok"])
        self.toml.write_text("[evolve]\nhit_keep_days = 240\n",
                             encoding="utf-8")
        r2 = evolve_config.rollback(self.root, prop, allow_apply=True)
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["why"], "drifted:hit_keep_days")   # 拒盲恢复
        self.assertEqual(config.get(self.rp, "HIT_KEEP_DAYS"), 240)


if __name__ == "__main__":
    unittest.main()
