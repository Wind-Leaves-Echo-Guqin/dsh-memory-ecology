#!/usr/bin/env python3
"""任务导向虚拟视图测试（M7-G4-3）——验收口径的可执行化身。

真源：docs/超越SOTA蓝图-v3.5.0-设计.md §4㊺ 机制行「机制来源：任务导向虚拟
视图（/by-topic /timeline /skills 按需物化，视图选择挂㉚预算路由）」+「机制：
虚拟视图=物化视图家族新成员；视图选择挂㉚预算路由」。验收口径原文（上一轮
评审给定，按此落库）：「视图物化 golden+路由联动测试——挂上限表 ㊺ 机制来源」。

验收口径 ↔ 分组对应（不冒充冻结题集评测）：
  G1 视图物化 golden   三面载荷（by-topic/timeline/skills）与手写 golden
              **整载荷**相等——组序、ids、计数、字段值全是 golden 的组成物，
              漂一处即红；物化文件（canonical JSON，generated_at 剔除）与
              index.json 同钉——「视图物化 golden」的完整面
  G2 路由联动（㉚）    「视图选择挂㉚预算路由」的可执行证明：serve 的档位/
              丢弃/记账 ≡ 测试侧独立拼装候选后调用 inject.route 的结果
              （多预算 × 三视图参数化）；预算阶梯手钉——长正文条目档位
              差价真实存在时路由行为钉进字面（abstract 卡住、便宜条目升
              满，非单调沿优先序——inject.route docstring 的如实条款在
              视图面同样成立）；行文本 ≡ inject.derive_tier 同档单源
  G3 按需物化联动      serve 即物化（文件落 .eco/views/、read_materialized
              读回一致）；materialize 幂等（重写逐位不变，除 generated_at）；
              index.json 并集合并不丢不重；readonly 根不落盘（written=False）
              载荷照常；read_materialized fail-open（损坏/错 schema/未知
              视图 → None——与 retrieve.read_materialized 同口径）
  G4 确定性重放        第二根按内容重放（写入序倒置）→ 三面载荷 canonical
              逐位一致且与首根相等；载荷不含绝对根路径（换根换名输出不动
              ——golden 可钉的前提，test_vfs G2 同款构成物）
  G5 边界与掩码面      unknown view fail-closed（VIEWS 注册表外不现造，
              read_materialized 连路径都不拼）；空根零噪音；scope 过滤
              （global 条目同见、他圈条目不串场）；注入面掩码网关（凭据
              正文 serve 出 [pii:*]、原始凭据不出任何输出面、FS 真相源
              逐字节不动、masked 账透出）；UNTAGGED/UNDATED 组如实可见

**本项边界（如实钉住）**：㊺ 判据表的「evals/xafs（≥6× ∧ 非劣 ≤2pp）+同台
表」半边属 evals/xafs 工作项（上限表 ㊺ 行），本文件只承「机制来源」的
golden+路由联动半边；CLI/serve 面接线（`eco views <view>` 子命令）随接线批，
本文件只承视图原语。

运行：
    python tests/test_views.py            # 全部（core 档实跑，无 extra 依赖）
    python tests/test_views.py -v
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "src"))

from memory_ecology import inject, paths, skills, store, views     # noqa: E402
from memory_ecology import root as rootmod                         # noqa: E402

# ── 种子语料（golden 的构成物；改一个字 = golden 重钉）────────────────

BRAISE_FM = {"id": "braise", "type": "semantic", "scope": "work",
             "created": "2026-11-20T10:00:00"}
BRAISE_BODY = "红烧肉做法：五花肉先焯水去腥，再炒糖色收汁。焯水一步不能省。"
BLANCH_FM = {"id": "blanch", "type": "lesson", "scope": "global",
             "created": "2026-11-20T11:00:00"}
BLANCH_BODY = "焯水过久肉质变柴的教训：焯水只去血沫，不要煮透。"
CACHE_FM = {"id": "cache", "type": "procedural", "scope": "work",
            "created": "2026-11-21T09:30:00"}
CACHE_BODY = "缓存刷新流程：缓存键改版本号、写失效标记、预热热点缓存。"
# untagged + undated 双组钉子：纯标点正文无任务词（topic_of → ""）；
# created 解析不出（timeline 归 UNDATED 恒末位）
VAGUE_FM = {"id": "vague", "type": "semantic", "scope": "work",
            "created": "not-a-date"}
VAGUE_BODY = "？？？"
# 宇宙过滤钉子：topic 落在「焯水」组但 fate=superseded → 三面全不见
GHOST_FM = {"id": "ghost", "type": "semantic", "scope": "work",
            "created": "2026-11-18T08:00:00", "fate": "superseded"}
GHOST_BODY = "焯水旧版说法：焯水要煮透。"

# 技能种子（skills.render_body 单源出正文；frontmatter 标量按盘上形态是串）
SKILL_A_FM = {"id": "skill-a1b2c3d4e5f6", "schema": "skill/1",
              "status": "approved", "version": 1, "title": "检索环",
              "trigger": "调研任务自动量化", "steps": "web_search,web_fetch",
              "step_count": 2, "support_occurrences": 3,
              "support_sessions": 2, "verify_ratio": 0.8,
              "verify_observed": 5, "updated": "2026-11-22T08:00:00"}
SKILL_B_FM = {"id": "skill-0a0b0c0d0e0f", "schema": "skill/1",
              "status": "approved", "version": 1, "title": "迁移环",
              "trigger": "数据迁移双写核对", "steps": "dump,restore,verify",
              "step_count": 3, "support_occurrences": 5,
              "support_sessions": 3, "verify_ratio": 0.9,
              "verify_observed": 6, "updated": "2026-11-23T08:00:00"}
SKILL_PEND_FM = {"id": "skill-9f8e7d6c5b4a", "schema": "skill/1",
                 "status": "pending", "version": 0, "title": "未审环",
                 "trigger": "人审前不进视图", "steps": "noop",
                 "step_count": 1, "support_occurrences": 9,
                 "support_sessions": 9, "verify_ratio": 0.5,
                 "verify_observed": 1, "updated": "2026-11-23T09:00:00"}

# 手写 golden（G1）：组序/ids/计数逐字钉死——topic 词面派生的产出也是
# golden 的组成物（topic_of 改口径必重钉，这正是钉子要拦的漂移）。
GOLDEN_BY_TOPIC = {
    "ok": True, "schema": views.SCHEMA, "view": "by-topic", "total": 4,
    "groups": [
        {"topic": "焯水", "count": 2, "ids": ["blanch", "braise"]},
        {"topic": "缓存", "count": 1, "ids": ["cache"]},
        {"topic": "untagged", "count": 1, "ids": ["vague"]},
    ],
}
# timeline 新在前（时间线读法）；UNDATED 恒末位；同日同时刻 id 字典序
GOLDEN_TIMELINE = {
    "ok": True, "schema": views.SCHEMA, "view": "timeline", "total": 4,
    "days": [
        {"date": "2026-11-21", "count": 1, "ids": ["cache"]},
        {"date": "2026-11-20", "count": 2, "ids": ["blanch", "braise"]},
        {"date": "undated", "count": 1, "ids": ["vague"]},
    ],
}
# skills：行键与 skills.list_skills 逐字一致（载荷单源就是那个公开面），
# id 序（_load_all 排序）——pending 不进 approved 视图（人审生效点）
GOLDEN_SKILLS = {
    "ok": True, "schema": views.SCHEMA, "view": "skills", "count": 2,
    "skills": [
        {"id": "skill-0a0b0c0d0e0f", "status": "approved", "version": "1",
         "title": "迁移环", "step_count": "3", "support_occurrences": "5",
         "support_sessions": "3", "updated": "2026-11-23T08:00:00"},
        {"id": "skill-a1b2c3d4e5f6", "status": "approved", "version": "1",
         "title": "检索环", "step_count": "2", "support_occurrences": "3",
         "support_sessions": "2", "updated": "2026-11-22T08:00:00"},
    ],
    "damaged": [],
}
GOLDEN_INDEX_VIEWS = ["by-topic", "skills", "timeline"]   # 排序定死


def canonical(payload: dict) -> bytes:
    """payload → canonical JSON 字节（逐位比较的统一口径；test_vfs 同款）。"""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def golden_faces() -> dict[str, dict]:
    """三面载荷 golden（G4 重放闭环的钉子：重放产物必须回到这些字典上）。"""
    return {"by-topic": GOLDEN_BY_TOPIC, "timeline": GOLDEN_TIMELINE,
            "skills": GOLDEN_SKILLS}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eco-views-"))
        self.root = rootmod.Root(self.tmp / "root").open(create=True)
        self.root.detail.mkdir(parents=True, exist_ok=True)
        self.seed()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seed(self, root=None):
        """写满固定语料（store.md_write 透明写：plain 根明文、vault 根密文
        ——同一份种子喂两种根模式，载荷不因根模式漂）。"""
        r = root or self.root
        r.detail.mkdir(parents=True, exist_ok=True)
        for fm, body in ((BRAISE_FM, BRAISE_BODY), (BLANCH_FM, BLANCH_BODY),
                         (CACHE_FM, CACHE_BODY), (VAGUE_FM, VAGUE_BODY),
                         (GHOST_FM, GHOST_BODY)):
            store.md_write(r, r.detail / (fm["id"] + ".md"),
                           store.dump_frontmatter(fm, body))
        self.seed_skills(r)

    def seed_skills(self, root=None):
        """skill md 落盘（.eco/skills/，store.dump_frontmatter + render_body
        单源出形——与 distill 产物同形，不在测试里另造技能正文格式）。"""
        r = root or self.root
        d = skills.skill_dir(r)
        d.mkdir(parents=True, exist_ok=True)
        for fm in (SKILL_B_FM, SKILL_A_FM, SKILL_PEND_FM):   # 落盘序故意乱
            store.md_write(r, d / (fm["id"] + ".md"),
                           store.dump_frontmatter(fm, skills.render_body(fm)))

    def snapshot(self, root=None) -> dict[str, bytes]:
        """三面载荷 → canonical JSON 字节（逐位比较的统一物料）。"""
        r = root or self.root
        return {v: canonical(views.payload(r, v)) for v in views.VIEWS}

    def replay_content(self, src, dst):
        """把 src 根的**内容**重放到 dst（store.md_read 透明读 → store.md_write
        透明写，写入序倒置）：重放 = 「同内容可从任意根再生产」的最小演示，
        G4 的 rebuild 语义由此不是同函数再跑一遍（test_vfs 同款纪律）。"""
        (dst.detail).mkdir(parents=True, exist_ok=True)
        for fm, body in ((GHOST_FM, GHOST_BODY), (VAGUE_FM, VAGUE_BODY),
                         (CACHE_FM, CACHE_BODY), (BLANCH_FM, BLANCH_BODY),
                         (BRAISE_FM, BRAISE_BODY)):
            store.md_write(dst, dst.detail / (fm["id"] + ".md"),
                           store.dump_frontmatter(fm, body))
        d = skills.skill_dir(dst)
        d.mkdir(parents=True, exist_ok=True)
        for fm in (SKILL_PEND_FM, SKILL_A_FM, SKILL_B_FM):
            store.md_write(dst, d / (fm["id"] + ".md"),
                           store.dump_frontmatter(fm, skills.render_body(fm)))


# ── G1 视图物化 golden ────────────────────────────────────────────────

class TestGolden(Base):
    def test_by_topic_golden(self):
        self.assertEqual(views.payload(self.root, "by-topic"),
                         GOLDEN_BY_TOPIC)

    def test_timeline_golden(self):
        self.assertEqual(views.payload(self.root, "timeline"),
                         GOLDEN_TIMELINE)

    def test_skills_golden(self):
        self.assertEqual(views.payload(self.root, "skills"), GOLDEN_SKILLS)

    def test_materialized_file_golden(self):
        """物化文件 = 载荷 golden + scope/generated_at（generated_at 是易变
        态，剔除后逐位——载荷本体逐字回到 golden 上，不是只比「像不像」）。"""
        for v in views.VIEWS:
            out = views.materialize(self.root, v)
            self.assertTrue(out["ok"] and out["written"])
            data = views.read_materialized(self.root, v)
            self.assertIsNotNone(data)
            self.assertEqual(data.pop("generated_at").startswith("2026-"), True)
            self.assertEqual(data, {**golden_faces()[v], "scope": ""})

    def test_index_golden_and_merge(self):
        """index.json = 已物化视图累计清单（并集合并）：逐个按需物化，清单
        单调长大且排序定死；重复物化不重复登记。"""
        seq = []
        for v in ("timeline", "by-topic", "skills", "timeline"):
            views.materialize(self.root, v)
            idx = json.loads(paths.read_text(
                views.views_dir(self.root) / "index.json"))
            seq.append(idx["views"])
        self.assertEqual(seq, [["timeline"], ["by-topic", "timeline"],
                               GOLDEN_INDEX_VIEWS, GOLDEN_INDEX_VIEWS])


# ── G2 路由联动（㉚）─────────────────────────────────────────────────

LADDER_SENT = ("账本核对第%d步：逐条比对总账与明细账的科目余额，"
               "差异要当场记账并复核，不能隔天再补。")
LEDGER_FM = {"id": "ledger", "type": "procedural", "scope": "work",
             "created": "2026-11-22T09:00:00"}
LEDGER_BODY = "".join(LADDER_SENT % i for i in range(10))   # >400 字符：四档差价真实


class TestRouteLinkage(Base):
    """「视图选择挂㉚预算路由」的联动证明（G2）。"""

    def independent_cands(self, root, view) -> list[dict]:
        """测试侧独立拼装的候选（同一行序同一披露文本，但**不经过 serve**——
        联动钉的是「选档出自 inject.route」，候选拼装复用 views 的行序单源
        topic_of/排序键，路由决策面则完全独立复算）。种子语料无 PII，掩码
        网关缺省开但为恒等变换（pii.mask 无规则命中原文不动）——测试侧不做
        掩码与 serve 同形。"""
        if view == "skills":
            units = sorted((r for r in skills.list_skills(root, "approved")
                            .get("skills") or []),
                           key=lambda r: (-int(r.get("support_occurrences")
                                               or 0), str(r.get("id") or "")))
            bodies = {e["fm"]["id"]: e["body"]
                      for e in skills._load_all(root)[0]}
            units = [{**u, "body": bodies[u["id"]]} for u in units]
        else:
            items = root.items()
            units = (views._rows_by_topic(items, None, {}) if view == "by-topic"
                     else views._rows_timeline(items, None))
        return [{"id": u["id"],
                 "tiers": {t: inject.tier_payload(u["id"], t, u["body"])
                           for t in inject.TIERS}}
                for u in units]

    def assert_linkage(self, view, budget):
        """serve 的选档结果 ≡ 独立调用 inject.route（多预算参数化的断言点）：
        (id, tier) 序列、dropped、over_budget、used_tokens 四件逐一对上。"""
        got = views.serve(self.root, view, budget_tokens=budget)
        self.assertTrue(got["ok"])
        cands = self.independent_cands(self.root, view)
        sel, dropped, over, used = inject.route(
            cands, inject.DEFAULT_BUDGET_TOKENS if budget is None else budget)
        self.assertEqual([(r["id"], r["tier"]) for r in got["rows"]],
                         [(s["id"], s["tier"]) for s in sel],
                         "view=%s budget=%r 档位与路由器不一致" % (view, budget))
        self.assertEqual(got["dropped"], dropped)
        self.assertEqual(got["over_budget"], over)
        self.assertEqual(got["used_tokens"], used)

    def test_route_linkage_across_budgets(self):
        for view in views.VIEWS:
            for budget in (0, 5, 12, 28, 45, 60, 400,
                           inject.DEFAULT_BUDGET_TOKENS, None):
                self.assert_linkage(view, budget)

    def test_ladder_hand_pinned(self):
        """长正文条目的预算阶梯（字面钉死，不靠实现反推）：四档差价真实存在
        时（catalog 45 / abstract 42 / overview 193 / full 210 tokens——
        tokens=chars//2 与 inject 同一把尺），预算 60 下队首长条目只能停在
        abstract、便宜的短条目升满——**档位沿优先序非单调**（inject.route
        docstring 的如实条款在视图面同样成立）；预算 200 下长条目仍卡
        abstract（升 overview 的差价 151 一次性装不下），短条目全满。
        丢弃序 = 候选序的队尾起（优先序语义，route 锐角条款）。"""
        self.seed_extra(LEDGER_FM, LEDGER_BODY)
        got = views.serve(self.root, "timeline", budget_tokens=60)
        self.assertEqual([(r["id"], r["tier"]) for r in got["rows"]],
                         [("ledger", "abstract"), ("cache", "full")])
        self.assertEqual(got["dropped"], ["vague", "braise", "blanch"])
        self.assertTrue(got["over_budget"])
        self.assertEqual(got["used_tokens"], 56)
        got2 = views.serve(self.root, "timeline", budget_tokens=200)
        self.assertEqual([(r["id"], r["tier"]) for r in got2["rows"]],
                         [("ledger", "abstract"), ("cache", "full"),
                          ("blanch", "full"), ("braise", "full"),
                          ("vague", "full")])
        self.assertEqual(got2["dropped"], [])
        self.assertFalse(got2["over_budget"])
        self.assertEqual(got2["used_tokens"], 84)

    def test_row_text_is_derive_tier_single_source(self):
        """serve 行文本 ≡ inject.derive_tier 同档单源（披露文本不在本模块
        另造一把尺——视图行的四档文本与 inject.assemble 逐字同源）。"""
        self.seed_extra(LEDGER_FM, LEDGER_BODY)
        got = views.serve(self.root, "timeline", budget_tokens=60)
        bodies = {LEDGER_FM["id"]: LEDGER_BODY, CACHE_FM["id"]: CACHE_BODY}
        for r in got["rows"]:
            self.assertEqual(r["text"],
                             inject.derive_tier(bodies[r["id"]], r["tier"]))

    def test_default_budget_echoed(self):
        """budget_tokens=None → DEFAULT_BUDGET_TOKENS（㉔ 同一默认）并如实
        回显；显式 ≤0 原样透传（路由器关闭档，全员满档）。"""
        got = views.serve(self.root, "by-topic")
        self.assertEqual(got["budget_tokens"], inject.DEFAULT_BUDGET_TOKENS)
        got0 = views.serve(self.root, "by-topic", budget_tokens=0)
        self.assertEqual(got0["budget_tokens"], 0)
        self.assertEqual(sorted({r["tier"] for r in got0["rows"]}), ["full"])
        self.assertEqual(got0["dropped"], [])
        self.assertFalse(got0["over_budget"])

    def seed_extra(self, fm, body):
        store.md_write(self.root, self.root.detail / (fm["id"] + ".md"),
                       store.dump_frontmatter(fm, body))


# ── G3 按需物化联动 ──────────────────────────────────────────────────

class TestMaterialize(Base):
    def test_serve_materializes_on_demand(self):
        """serve 即物化：请求哪个视图才落哪个文件（按需的字面义），读回
        载荷与 serve 的物化旗标一致；未请求的视图不落盘。"""
        got = views.serve(self.root, "timeline", budget_tokens=60)
        self.assertTrue(got["materialized"])
        for v in ("by-topic", "skills"):
            self.assertIsNone(views.read_materialized(self.root, v))
        data = views.read_materialized(self.root, "timeline")
        self.assertIsNotNone(data)
        self.assertEqual(data["view"], "timeline")
        self.assertEqual(data["days"], GOLDEN_TIMELINE["days"])
        self.assertFalse((views.views_dir(self.root) / "by-topic.json")
                         .exists())

    def test_materialize_idempotent(self):
        """同视图重物化：内容逐位不变（generated_at 是唯一易变态，剔除后
        canonical 相等）——物化是派生面重建，不是追加账。"""
        a = views.materialize(self.root, "by-topic")
        first = paths.read_text(Path(a["file"]))
        b = views.materialize(self.root, "by-topic")
        second = paths.read_text(Path(b["file"]))
        strip = lambda s: json.dumps({k: v for k, v in json.loads(s).items()
                                      if k != "generated_at"},
                                     ensure_ascii=False, sort_keys=True)
        self.assertEqual(strip(first), strip(second))

    def test_read_materialized_fail_open(self):
        """损坏/错 schema/未知视图一律 None（fail-open：宁可少注一段，不把
        半截 JSON 塞进系统提示词）；未知视图连路径都不拼。"""
        views.materialize(self.root, "timeline")
        d = views.views_dir(self.root)
        paths.write_atomic(d / "timeline.json", "{not-json")
        self.assertIsNone(views.read_materialized(self.root, "timeline"))
        paths.write_atomic(d / "timeline.json",
                           json.dumps({"ok": True, "schema": 99}))
        self.assertIsNone(views.read_materialized(self.root, "timeline"))
        self.assertIsNone(views.read_materialized(self.root, "no-such-view"))

    def test_readonly_root_skips_disk(self):
        """readonly 根：载荷照常出、落盘跳过（written=False 如实带标）——
        读面零写，物化是缓存性质不是正确性要求。"""
        ro = rootmod.Root(self.root.path).open(create=False)
        ro.readonly = True
        ro.reason = "probe"
        pl = views.payload(ro, "by-topic")
        self.assertEqual(pl, GOLDEN_BY_TOPIC)
        mat = views.materialize(ro, "by-topic")
        self.assertTrue(mat["ok"])
        self.assertFalse(mat["written"])
        self.assertEqual(mat["file"], "")
        got = views.serve(ro, "timeline", budget_tokens=60)
        self.assertTrue(got["ok"])
        self.assertFalse(got["materialized"])
        self.assertFalse(views.views_dir(self.root).exists())


# ── G4 确定性重放 ─────────────────────────────────────────────────────

class TestReplay(Base):
    def test_second_root_replay_bit_identical(self):
        """第二根按内容重放（写入序倒置）→ 三面载荷 canonical 逐位一致且
        与首根相等（golden↔rebuild 闭环：回到 golden 钉子上，不是
        self-vs-self）；载荷不含绝对根路径（换根换名输出不动）。"""
        first = self.snapshot()
        for v, data in golden_faces().items():
            self.assertEqual(first[v], canonical(data))
        other = rootmod.Root(self.tmp / "replay").open(create=True)
        self.replay_content(self.root, other)
        second = self.snapshot(other)
        self.assertEqual(second, first)
        for v in views.VIEWS:
            self.assertNotIn(str(self.tmp).encode("utf-8"), second[v])


# ── G5 边界与掩码面 ──────────────────────────────────────────────────

CRED_FM = {"id": "cred", "type": "semantic", "scope": "work",
           "created": "2026-11-23T09:00:00"}
CRED_BODY = "部署凭据备忘：AKIAIOSFODNN7EXAMPLE 是示例键。"
CRED_SECRET = "AKIAIOSFODNN7EXAMPLE"


class TestEdges(Base):
    def test_unknown_view_fail_closed(self):
        """VIEWS 注册表外不现造：payload/serve/materialize 同一回执形状
        （fail-closed），read_materialized 连路径都不拼（None）。"""
        for fn in (lambda: views.payload(self.root, "by-week"),
                   lambda: views.serve(self.root, "by-week"),
                   lambda: views.materialize(self.root, "by-week")):
            out = fn()
            self.assertFalse(out["ok"])
            self.assertEqual(out["error"], "unknown-view")
        self.assertIsNone(views.read_materialized(self.root, "by-week"))
        self.assertFalse((views.views_dir(self.root) / "by-week.json")
                         .exists())

    def test_empty_root_zero_noise(self):
        """空根：三面零噪音空形——groups/days/skills 空表不报错不现造。"""
        empty = rootmod.Root(self.tmp / "empty").open(create=True)
        empty.detail.mkdir(parents=True, exist_ok=True)
        self.assertEqual(views.payload(empty, "by-topic"),
                         {"ok": True, "schema": views.SCHEMA,
                          "view": "by-topic", "total": 0, "groups": []})
        self.assertEqual(views.payload(empty, "timeline"),
                         {"ok": True, "schema": views.SCHEMA,
                          "view": "timeline", "total": 0, "days": []})
        pl = views.payload(empty, "skills")
        self.assertEqual((pl["count"], pl["skills"], pl["damaged"]),
                         (0, [], []))
        got = views.serve(empty, "by-topic", budget_tokens=60)
        self.assertEqual((got["count"], got["rows"], got["dropped"],
                          got["over_budget"], got["used_tokens"]),
                         (0, [], [], False, 0))

    def test_scope_filter(self):
        """圈过滤（inject._universe 同一口径）：圈内 + global 条目同见，
        他圈条目不串场——by-topic 只剩 global 的 blanch。"""
        pl = views.payload(self.root, "by-topic", scope="solo")
        self.assertEqual(pl, {
            "ok": True, "schema": views.SCHEMA, "view": "by-topic",
            "total": 1,
            "groups": [{"topic": "焯水", "count": 1, "ids": ["blanch"]}]})
        pl2 = views.payload(self.root, "timeline", scope="solo")
        self.assertEqual(pl2["days"],
                         [{"date": "2026-11-20", "count": 1,
                           "ids": ["blanch"]}])

    def test_topic_of_pins(self):
        """topic_of 词面派生的确定性钉子：重复词胜出（焯水位）、拉丁整词、
        纯标点/无词位 → ""（UNTAGGED）。"""
        self.assertEqual(views.topic_of(CACHE_BODY), "缓存")
        self.assertEqual(views.topic_of("deploy deploy pipeline"), "deploy")
        self.assertEqual(views.topic_of(VAGUE_BODY), "")
        self.assertEqual(views.topic_of(""), "")

    def test_masked_wire_face(self):
        """注入面掩码网关（与 inject.assemble 同一把尺）：凭据正文 serve 出
        [pii:aws-access-key]、原始凭据不出任何输出面（含物化文件——载荷
        本就不带正文，双保险）、FS 真相源逐字节不动、masked 账透出。"""
        store.md_write(self.root, self.root.detail / "cred.md",
                       store.dump_frontmatter(CRED_FM, CRED_BODY))
        got = views.serve(self.root, "by-topic", budget_tokens=0)
        row = next(r for r in got["rows"] if r["id"] == "cred")
        self.assertIn("[pii:aws-access-key]", row["text"])
        self.assertNotIn(CRED_SECRET, row["text"])
        self.assertEqual(got["masked"], ["cred"])
        self.assertNotIn(CRED_SECRET.encode("utf-8"),
                         canonical(got))          # 整载荷不含凭据本体
        views.materialize(self.root, "by-topic")
        self.assertNotIn(CRED_SECRET,
                         paths.read_text(views.views_dir(self.root)
                                         / "by-topic.json"))
        # FS 真相源逐字节不动（掩码只在 wire 面）
        raw = store.md_read(self.root.path,
                            self.root.detail / "cred.md", strict=True)
        self.assertIn(CRED_SECRET, raw)

    def test_skill_damaged_visible(self):
        """damaged skill 随载荷透出（H2「读不了必须可见」：坏文件从视图
        无痕消失 = 人审面失明）；serve 不让 damaged 行进路由（不可服务不进
        选取）但 damage 清单随回执透出（2026-11-24 评审必改⑤：曾整只丢弃）。"""
        d = skills.skill_dir(self.root)
        paths.write_atomic(d / "skill-000000000000.md", "{bad frontmatter")
        pl = views.payload(self.root, "skills")
        self.assertEqual(pl["damaged"],
                         [{"file": "skill-000000000000.md",
                           "why": "schema-mismatch"}])
        got = views.serve(self.root, "skills", budget_tokens=0)
        self.assertNotIn("skill-000000000000",
                         [r["id"] for r in got["rows"]])
        self.assertEqual(got["damaged"],
                         [{"file": "skill-000000000000.md",
                           "why": "schema-mismatch"}])


if __name__ == "__main__":
    unittest.main(verbosity=2)
