#!/usr/bin/env python3
"""evals.xafs_harness —— ㊺ 上下文文件系统与 xAFS token 效率 · 公开 harness
（M7-G4-4；蓝图 §4㊺ 行 945-960 / 上限表·㊺；registry ㊺ 命令 =
``python tools/eval.py --suite xafs``；机制层 src/memory_ecology/inject.py
组装管线 + retrieve 混合检索）。

验收口径（挂上限表 ㊺ 判据，蓝图 §4㊺ 目标 1-3；上一轮反馈钉定）：

    ≥6× vs naive full-context（同 harness 口径）∧ 成功率非劣 ≤2pp
    + supermemory 同台实测行或披露行入表 + 公开 harness 可复跑断言
    （判定脚本 sha256 入 receipts）。

**公开 harness（蓝图 ㊺ 目标 1「把不可比打成可比」）**：N 任务 × with/without
记忆 × token 全计 × 判定脚本，全部冻结在本文件里（语料 = 模块字面量档，
dataset sha256 对这份字节负责；判定脚本 = 本文件自身，sha256 随 receipts
入账 + git 历史四查「判定先于实现提交」，⑱ 同款 pin 纪律）。任何人
``python tools/eval.py --suite xafs`` 复跑同表。

**冻结语料 v1（模块字面量内部冻结档；改内容 = bump 版本重出判据）**：

  · 8 域 × 每域 20 条 detail（3 任务目标 + 17 填充）= 160 条。任务目标带
    域内唯一代号（青鸾网关/玄岩缓存……——生造词 2-gram 不与填充串扰，检索
    判别力由构造保证）；填充句 = 17 条冻结模板 × 域名+域词表代入（确定性
    纯函数，零随机——R1 同款纪律），共享域词但不共享代号，让任务不是空转。
  · 任务集 = 24 问（每域 3 问，query 含目标代号，gold = 目标条目）。
    naive full-context 臂按构造是成功率上界（金标必在场）——非劣门槛因此
    钉在 ≤2pp 落到 0.98 下限，即 24 问全过才非劣。

**两臂口径（token 全计）**：

  · **naive full-context 臂**：全库 160 条正文按冻结序拼接成一个转储，逐题
    同文——「无记忆就只能重读一切」的朴素策略的**最省形态**（只拼正文，
    不加 id/装饰头，基线从保守取，ratio 主张不靠灌水基线）。
  · **带记忆臂（主口径 = 任务导向视图面）**：逐题
    ``inject.assemble(root, scope=域, query=问)``——scope 过滤即 /by-topic
    任务导向视图的现机制面（蓝图 ㊺ 机制行的视图族挂㉚预算路由；/timeline
    /skills 视图落地后挂同一 harness，任务面接口不变），token =
    ``accounting.total_tokens``（resident+on_demand，含 overhead——总账一分
    不藏，inject._account 单源）；诊断口径 = 无 scope 全库 query 面
    （global_query_face，只披露不闸）。
  · **xAFS ratio** = mean(naive tokens) / mean(带记忆 tokens)，聚合比口径
    随行注记；成功判定 = harness_judge.covered（全仓同一判据原语）：
    金句是否被服务面 wire 文本词面覆盖。

**同台协议（蓝图 ㊺ 目标 2）**：同台行装配单源在
evals/adapters_supermemory.py——pip/API 可得则实测同表；不可得则披露行入表
（拦因+补齐路径随行），supermemory 自报数同表分列不合并宣称。

**公开可复跑断言（蓝图 ㊺ 目标 1「判定脚本先于实现提交、sha256 入
receipts」）**：本文件字节 sha256（判定脚本自身）+ git 历史四查
（frozen_in_history / head_ancestor / head_matches_disk / freeze_isolated，
evals/task_continuation.py 同款四态账）——非 pinned 态出数一律
``trial_run=true`` 试跑口径且 judge_pinned_pass 红、退出码非零，不与正式
达成无异。另加**复跑确定性自证**（rerun_pass）：带记忆臂全任务二次重跑，
wire 文本逐任务字节一致才算 harness 可复跑。

红线（同 evals/persona / evals/screenqa）：进程启动即摘宿主
MEMORY_ECOLOGY_* 旗标；既有 .eco 根拒绝；receipts 契约单源
evals/schema.json，不过校验不落地；commit 必填，git 不可得先于跑题
fail-fast；limit 不消费（冻结小集无切片语义）。合成替身口径：
dataset_placeholder=true + answering_model_placeholder=true（判定零 LLM）。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (REPO / "src", REPO):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from evals import harness_judge  # noqa: E402
from evals import adapters_supermemory  # noqa: E402
from memory_ecology import (  # noqa: E402
    inject, paths, root as rootmod, similarity, store)

RECEIPTS_KEEP = 50                        # 回执轮换窗口（tools/eval.py 同款口径）

# 宿主旗标摘除名单（evals/persona.py 同款）：dev 直跑时宿主 MEMORY_ECOLOGY_*
# 旗标会把注入预算/检索带位拖出实测标定档。run() 启动即摘。
_ENV_ROOT_KEYS = ("MEMORY_ECOLOGY_ROOT", "MEMORY_ECOLOGY_CONFIG", "ECO_HOME",
                  "MEMORY_ECOLOGY_SIM_BACKEND",
                  "MEMORY_ECOLOGY_SEARCH_BACKEND",
                  "MEMORY_ECOLOGY_TOKENIZER",
                  "MEMORY_ECOLOGY_MODELS")   # 2026-12-07 评审必改：与
                  # bench/eval/其余 evals 同摘 7 键（resolve_root 认 ECO_HOME）

# ── 判据常数（改判据 = bump CRITERIA_VERSION；口径见模块 docstring）────

CRITERIA_VERSION = "xafs-token-eff/1"
CORPUS_VERSION = "xafs-corpus/1"
TH_XAFS = 6.0                             # ≥6× vs naive full-context（上限表·㊺）
TH_NONINFERIOR = 0.02                     # 成功率非劣门槛：差 ≤2pp（同上）
SEED_BACKDATE_DAYS = 30                   # 种子条目回拨（tools/eval.py seed_entries 同款）

# ── 冻结语料 v1（模块字面量内部冻结档）────────────────────────────────
# 每域：(scope, 域名, 域词表×8, 目标×3 = (代号, 正文), 任务×3 = (问, gold 序号))。

TOPICS = [
    ("topic-build", "构建",
     ("编译机", "依赖锁", "产物库", "构建号", "打包器", "缓存层", "流水线", "回滚点"),
     [("青鸾网关", "构建集群的青鸾网关在编译排队超过三百秒时丢弃低优先级任务，"
                    "并在回执里写明降级原因，被丢弃任务的发起方会收到重投递指引"),
      ("玄岩缓存", "玄岩缓存只保存编译产物的哈希索引而不存产物本体，缓存未命中时触发"
                   "全量重编而不是直接报错，重编完成后的产物自动回填索引"),
      ("蜃楼镜像", "蜃楼镜像是构建沙盒的只读基座镜像，每天凌晨四点由定时任务自动重打"
                   "一次，重打期间提交的构建自动改用上一版镜像不排队")],
     [("青鸾网关在编译排队超时后会怎么做？", 0),
      ("玄岩缓存未命中时的行为是什么？", 1),
      ("蜃楼镜像多久重打一次？", 2)]),
    ("topic-release", "发布",
     ("签名机", "渠道仓", "冒烟组", "版本单", "灰度批", "公告板", "回退钮", "放行单"),
     [("白泽签名", "发布产物的白泽签名在打包完成后立即生成，签名失败会阻断发布通道并"
                   "通知值班，被阻断的产物退回暂存区等待人工放行不自动重签"),
      ("烛龙渠道", "烛龙渠道只接收通过冒烟测试的产物，冒烟失败的产物留在暂存区不自动"
                   "清理，同版本号修复重发时暂存区的旧产物按覆盖处理并留账"),
      ("毕方巡检", "毕方巡检每两小时核对一次发布目录与清单的一致性，不一致即挂停发布"
                   "按钮并冻结当批公告，人工核对解除前任何发布都不放行")],
     [("白泽签名失败会怎样？", 0),
      ("烛龙渠道接收什么样的产物？", 1),
      ("毕方巡检发现不一致时会怎样？", 2)]),
    ("topic-vault", "金库",
     ("封条库", "密钥柜", "分片盘", "恢复钥", "审计册", "门禁器", "销毁炉", "押运单"),
     [("穷奇封印", "穷奇封印用于敏感条目的静默销毁，封印后的密钥碎片立即覆盖写入不可"
                   "恢复，封印操作本身只留事件行不留内容摘要，防止被侧信道复原"),
      ("烛阴密钥", "烛阴密钥按条目逐条派生，主密钥轮换时旧条目在读取时透明重封，重封"
                   "失败条目就地冻结并进恢复队列，绝不降级为明文读取"),
      ("九婴分片", "九婴分片把恢复口令拆成五份分别交给五位保管人，任意三份可以在恢复"
                   "演练中重组完整口令，不足三份的重组请求直接拒绝并留审计行")],
     [("穷奇封印用在哪里？", 0),
      ("烛阴密钥轮换时旧条目怎么办？", 1),
      ("九婴分片需要几份才能重组口令？", 2)]),
    ("topic-graph", "图表",
     ("布局器", "渲染树", "折叠阀", "帧缓存", "画布层", "图例栏", "坐标轴", "快照键"),
     [("饕餮布局", "饕餮布局在大图上会自动把超过五百个节点的子图折叠成聚合节点，展开"
                   "时再细化，聚合节点的规模标注随折叠实时更新不滞后一帧"),
      ("梼杌渲染", "梼杌渲染对不可见区域的节点跳过绘制，滚动停止后才补画被跳过的部分，"
                   "补画顺序按视口内预期可见度排序，优先补画用户停留的区域"),
      ("浑沌插值", "浑沌插值用于时间轴动画的过渡帧，帧率不足时自动降为直接跳变不插值，"
                   "降档动作在图上标注插值缺口区间，恢复帧率后自动重算补齐")],
     [("饕餮布局对大图做什么处理？", 0),
      ("梼杌渲染什么时候补画节点？", 1),
      ("浑沌插值在帧率不足时会怎样？", 2)]),
    ("topic-net", "网络",
     ("出口器", "隧道群", "探针组", "限流阀", "路由表", "拨测点", "证书柜", "降级门"),
     [("应龙代理", "应龙代理对内网请求直连，对外网请求统一走出口节点并记录五元组摘要，"
                   "摘要只入审计账不进业务日志，两类请求的分流规则每周复核"),
      ("相柳隧道", "相柳隧道断线后按指数退避重连，连续失败五次转入半开等待人工确认，"
                   "半开期间的探测流量走备用隧道，人工确认前不自动恢复主路"),
      ("乘黄加速", "乘黄加速只对可缓存响应生效，动态请求不进入加速通道，命中加速的响"
                   "应带加速旗标回执，旗标缺失的响应按未加速计入命中率分母")],
     [("应龙代理对内网和外部请求分别怎么走？", 0),
      ("相柳隧道连续失败五次后会怎样？", 1),
      ("乘黄加速对哪些请求生效？", 2)]),
    ("topic-doc", "文档",
     ("校对席", "排版台", "术语表", "压缩匣", "归档架", "锚点簿", "审阅链", "字典档"),
     [("英招校对", "英招校对在文档合并前跑一遍术语一致性检查，不一致术语逐条列出待人"
                   "工裁决，裁决结果回写术语表，同一条术语三十天内不重复裁决"),
      ("陆吾排版", "陆吾排版把代码块与正文分栏渲染，窄屏下自动退化为单栏并保留锚点，"
                   "退化前后的锚点编号保持一致，外部引用的深链在两种形态下都可达"),
      ("帝江压缩", "帝江压缩对归档文档采用无损字典压缩，解压侧不需要原始字典之外的任"
                   "何信息，字典随归档包同行存放，校验不过的包拒绝解压不试错")],
     [("英招校对在什么时候跑？", 0),
      ("陆吾排版在窄屏下怎么办？", 1),
      ("帝江压缩解压需要什么？", 2)]),
    ("topic-perf", "性能",
     ("采样器", "基准台", "火焰塔", "看板墙", "压测群", "水位尺", "分位账", "回归表"),
     [("貔貅采样", "貔貅采样按尾部百分位采集慢请求，采样头会带上触发原因与当次耗时分"
                   "位，同一请求链路只采首跳，下游跟随的请求不再重复采样"),
      ("白鹿基准", "白鹿基准每周固定跑一轮全量性能回归，结果与上周比对后写入趋势看板，"
                   "回退超过阈值的指标自动建单并挂到当周值班名下跟进"),
      ("重明火焰", "重明火焰图保留最深五十层调用栈，更深的栈折叠成单个汇总帧，汇总帧"
                   "标注被折叠的层数与占比，点开汇总帧可以看到折叠区间的头部函数")],
     [("貔貅采样采什么样的请求？", 0),
      ("白鹿基准多久跑一轮？", 1),
      ("重明火焰图保留多深的调用栈？", 2)]),
    ("topic-i18n", "国际化",
     ("词条库", "翻译席", "回退链", "语向表", "审校单", "字符集", "时区尺", "文案柜"),
     [("桃夭术语", "桃夭术语表是翻译的唯一权威来源，术语冲突时以术语表的最近裁决为准，"
                   "裁决记录带表决人签名，回改裁决需要两名审校联署才生效"),
      ("扶桑翻译", "扶桑翻译对未收录词保留原文并标记待审，机器翻译结果不直接上线，待"
                   "审词积压超过百条时冻结该语向的新增翻译并集中人审"),
      ("若木回显", "若木回显按用户语言偏好选择回显文案，缺失翻译时回退到平台默认语言，"
                   "回退发生时在响应头带语向旗标，旗标进入缺翻统计驱动补翻排期")],
     [("桃夭术语冲突时以什么为准？", 0),
      ("扶桑翻译对未收录词怎么处理？", 1),
      ("若木回显缺翻译时怎么办？", 2)]),
]

# 填充模板 ×17（冻结；{t}=域名 {w}=域词——确定性代入，零随机；共享域词不
# 共享代号，判别力锚在代号 2-gram 的域内唯一性上；句长与目标条目同量级，
# naive 臂的转储按真实库形态计量，不虚胖基线）。
FILLER_TEMPLATES = (
    "{t}的例行巡检由值班表轮换负责，异常先在账本登记再处理，不允许跳过登记直接"
    "处理，登记缺失的处置在周复核时按未授权变更回溯追账",
    "{t}相关的每一条变更都要写明动机与影响面，事后补记的变更单独归档，并在复审时"
    "逐条过目确认没有夹带未声明的行为改动",
    "{t}的历史决策记录统一保存在归档区，归档区只读不写，检索可以命中原文但任何"
    "人都不得就地改写，修订只能以追加决议的形式生效",
    "{t}的负责人每个季度复审一次责任清单，过期没有归属的事项先降级冻结，同时通知"
    "补齐责任人，连续两个季度无人认领的条目转入淘汰候选",
    "关于{t}的新提案先放观察区公示，两周之内没有异议的提案再转成正式条目进入执行"
    "面，观察期内产生的改动一律视为试运行并在到期时回滚评估",
    "{t}的会议纪要只记录结论和待办，讨论过程不入正档，需要细节的人去查会议录音；"
    "纪要与录音的条目号一一对应，缺号即视为纪要未生效",
    "{t}的告警分级参考历史频次，近期频繁告警的条目自动降低通知级别避免打扰值班，"
    "但降低动作本身要落账，降级期间升级回来的告警恢复最高级别",
    "{t}的文档更新和代码变更要求同批提交，分开提交的变更会被守门脚本退回重提，"
    "退回记录保留原提交号，重提时必须挂上同一个变更单号",
    "涉及{w}的排期调整需要提前一天在群里周知所有相关同学，未经周知的调整视为无效"
    "并按原排期执行，两次未周知的调整升级到域负责人面谈",
    "{w}的配置项集中在同一个文件里统一管理，动手修改之前先把当前文件备份一份，"
    "备份带日期后缀保留三十天，到期由清理任务统一回收不占常驻空间",
    "关于{w}的问题优先查常见问题清单，清单上查不到的再升级到值班群并附上现场信息"
    "与复现步骤，缺现场的提问先打回补充，不在群里空猜",
    "{w}在业务低峰期会进入休眠档，休眠期内到达的请求转交给邻座组件代为处理，转交"
    "的请求带原始到达时间戳，回应时按原时间戳计时效不按转交时刻计",
    "{t}的复盘会固定安排在周五下午，超时没有讨论完的议题顺延到下周同一时段继续，"
    "顺延两次仍未闭环的议题拆成独立工单单独排期，不再占用复盘会时段",
    "新同学入职第一周只允许阅读{t}的入门文档，不安排参与任何实际变更与值班事务，"
    "第二周起在导师陪同下做只读操作，第四周才独立承担变更",
    "{w}的验收标准以测试清单为准，任何口头确认都不算通过，缺一项就整体退回重验，"
    "重验时全项重跑而不是只跑未过的那项，防止修复引入新的回归",
    "{t}的外部依赖清单每月核对一次，确认失效的依赖就地标记冻结并停止后续引用，"
    "冻结期间确需引用的走临时豁免流程，豁免单一事一议不过夜",
    "关于{w}的历史故障一共有三起，复盘报告全部在归档区可查，新方案评审时必须引用"
    "对应结论说明为什么不重蹈覆辙，不引用的方案直接退回",
)

# 冻结任务集：24 问（每域 3 问），query 含目标代号；gold = 域内目标序号。
TASKS = [(scope, q, ti)
         for scope, _name, _words, _targets, qas in TOPICS
         for (q, ti) in qas]


def corpus_bodies() -> dict[str, str]:
    """冻结语料 → {detail_id: body}（id 规则：``x-<scope 去 topic- 前缀>-t<序>``
    目标 / ``x-<scope 去 topic- 前缀>-f<序>`` 填充；id 冻结=语料冻结的一部分）。"""
    out: dict[str, str] = {}
    for scope, name, words, targets, _qas in TOPICS:
        tag = scope.removeprefix("topic-")
        for i, (_code, body) in enumerate(targets, 1):
            out["x-%s-t%d" % (tag, i)] = body
        for i in range(1, len(FILLER_TEMPLATES) + 1):
            out["x-%s-f%d" % (tag, i)] = FILLER_TEMPLATES[i - 1].format(
                t=name, w=words[(i - 1) % len(words)])
    return out


def corpus_sha256() -> str:
    """冻结语料的规范序列化 sha256（evals.dataset_sha256 同式：sort_keys +
    紧凑分隔符，跨机器逐字节稳定）。"""
    payload = {"version": CORPUS_VERSION,
               "topics": [[s, n, list(w), [list(t) for t in tg], [list(q) for q in qa]]
                          for s, n, w, tg, qa in TOPICS],
               "filler_templates": list(FILLER_TEMPLATES),
               "tasks": [list(t) for t in TASKS]}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def naive_dump() -> str:
    """naive full-context 臂的转储文本：全库正文按冻结序拼接（无 id/装饰头，
    朴素策略的最省形态——基线从保守取，见模块 docstring 两臂口径）。"""
    return "\n".join(corpus_bodies()[k] for k in sorted(corpus_bodies()))


# ── 判定脚本 pin（公开可复跑断言；四查口径 = evals/task_continuation.py）──

JUDGE_PATH = "evals/xafs_harness.py"
ADAPTER_PATH = "evals/adapters_supermemory.py"
IMPL_PREFIX = "src/memory_ecology/"       # ㊺ 实现面（机制层）——冻结 commit 不许携带


def judge_sha256() -> str:
    """判定脚本自身 sha256（现场复算，随 receipts 入账——pinned 口径的一半）。"""
    return hashlib.sha256((REPO / JUDGE_PATH).read_bytes()).hexdigest()


def _git(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO)] + args,
                          capture_output=True, check=False, timeout=30)


def _blob_sha256(rev_path: str) -> str | None:
    r = _git(["show", rev_path])
    if r.returncode != 0:
        return None
    return hashlib.sha256(r.stdout).hexdigest()


def _freeze_commit(rel: str, disk_sha: str) -> str | None:
    """当前磁盘字节在 git 历史里的首次入库 commit（内容级比对，首个相等者）。"""
    r = _git(["log", "--reverse", "--format=%H", "--", rel])
    for line in r.stdout.decode("utf-8", "replace").strip().splitlines():
        c = line.strip()
        if c and _blob_sha256("%s:%s" % (c, rel)) == disk_sha:
            return c
    return None


def _changed_files(commit: str) -> set[str]:
    r = _git(["show", "--name-only", "--format=", commit])
    return {l.strip() for l in r.stdout.decode("utf-8", "replace").splitlines()
            if l.strip()}


def _judge_pin() -> dict:
    """判定基准 pin 四查（baseline = 判定脚本 + 同台适配器，两文件都是公开
    harness 面）。四态：pinned / uncommitted / drifted / co-committed——
    非 pinned 态出数 = trial_run 试跑口径（模块 docstring「公开可复跑断言」）。"""
    baseline = {JUDGE_PATH: judge_sha256(),
                ADAPTER_PATH: hashlib.sha256(
                    (REPO / ADAPTER_PATH).read_bytes()).hexdigest()}
    freezes = {rel: _freeze_commit(rel, sha)
               for rel, sha in sorted(baseline.items())}
    found = [c for c in freezes.values() if c]
    checks = {
        "frozen_in_history": bool(found) and len(found) == len(baseline),
        "head_ancestor": all(
            _git(["merge-base", "--is-ancestor", c, "HEAD"]).returncode == 0
            for c in found),
        "head_matches_disk": all(
            _blob_sha256("HEAD:%s" % rel) == sha
            for rel, sha in sorted(baseline.items())),
        "freeze_isolated": all(
            not any(p.startswith(IMPL_PREFIX) for p in _changed_files(c))
            for c in found),
    }
    if not checks["frozen_in_history"]:
        state = "uncommitted"
        why = "判定基准（判定脚本+同台适配器）当前字节尚未入库——出数=试跑口径"
    elif not (checks["head_matches_disk"] and checks["head_ancestor"]):
        state = "drifted"
        why = "判定基准与 HEAD 漂移：%s" % ", ".join(
            k for k, v in checks.items() if not v)
    elif not checks["freeze_isolated"]:
        state = "co-committed"
        why = ("判定基准冻结 commit 携实现面（src/memory_ecology/**）——判定"
               "无法自证先于实现提交：判定基准须单独先行 commit")
    else:
        state, why = "pinned", ""
    return {"judge_sha256": judge_sha256(), "judge_path": JUDGE_PATH,
            "baseline_files": sorted(baseline), "freeze_commits": freezes,
            "impl_surface": IMPL_PREFIX + "**",
            "state": state, "why": why, "checks": checks}


# ── 语料装填（生产形态 detail 直种；tools/eval.py seed_entries 同款）──────

def _seed(root) -> int:
    """冻结语料 → detail 文件（生产形态 frontmatter，含 fp；回拨 30 天避免
    新近度因子喧宾夺主——本套件量的是 token 效率不是时序）。"""
    detail_dir = root.path / "memories" / "detail"
    created = time.time() - SEED_BACKDATE_DAYS * 86400
    bodies = corpus_bodies()
    n = 0
    for did in sorted(bodies):
        scope = _scope_of(did)
        fm = harness_judge.entry_fm(
            did, scope, bodies[did], created=time.strftime(
                "%Y-%m-%dT%H:%M:%S", time.gmtime(created)),
            source="eval-seed")
        paths.write_atomic(detail_dir / (did + ".md"),
                           store.dump_frontmatter(fm, bodies[did]))
        n += 1
    return n


def _scope_of(did: str) -> str:
    """detail id → 冻结 scope（id 规则单源在 corpus_bodies；这里反向对号）。"""
    tag = did.removeprefix("x-").rsplit("-", 1)[0]
    for scope, _n, _w, _t, _q in TOPICS:
        if scope.removeprefix("topic-") == tag:
            return scope
    raise KeyError("detail id 不在冻结语料规则内：%s" % did)


# ── 主跑 ─────────────────────────────────────────────────────────────

def _arm_rows(main, dump: str) -> list[dict]:
    """逐题跑两臂（naive 臂 = 全量转储同文逐题判定；带记忆臂 = 任务导向视图面，
    见模块 docstring 两臂口径）→ 逐题记录（token 全计 + covered 判定 + 降级旗
    与超预算旗透账）。"""
    bodies = corpus_bodies()
    naive_tokens = len(dump) // inject.TOKEN_CHARS
    rows = []
    for scope, query, ti in TASKS:
        gold = bodies["x-%s-t%d" % (scope.removeprefix("topic-"), ti + 1)]
        payload = inject.assemble(main, scope=scope, query=query)
        acc = payload["accounting"]
        wire = payload["prefix"]["text"] + "\n" + payload["tail"]["text"]
        rows.append({
            "scope": scope, "query": query,
            "naive_tokens": naive_tokens,
            "naive_pass": harness_judge.covered(gold, dump),
            "tokens_with": acc["total_tokens"],
            "overhead_tokens": acc["overhead_tokens"],
            "tier_tokens": acc["tier_tokens"],
            "with_pass": harness_judge.covered(gold, wire),
            "served_sha": paths.fingerprint("xafs", wire)[:16],
            "degraded": bool(acc.get("degraded")),
            "over_budget": bool(acc.get("over_budget")),
        })
    return rows


def _rerun_rows(main, rows: list[dict]) -> bool:
    """复跑确定性自证（rerun_pass）：带记忆臂全任务二次重跑，wire 文本
    （served_sha）逐任务字节一致——同参数不同时刻必须同载荷，harness 才配称
    「任何人可复跑」。"""
    for scope, query, _ti in TASKS:
        payload = inject.assemble(main, scope=scope, query=query)
        wire = payload["prefix"]["text"] + "\n" + payload["tail"]["text"]
        if paths.fingerprint("xafs", wire)[:16] != next(
                r["served_sha"] for r in rows
                if r["scope"] == scope and r["query"] == query):
            return False
    return True


def _global_face(main, dump: str) -> dict:
    """诊断口径：无 scope 全库 query 面（只披露不闸——主口径是任务导向
    视图面，见模块 docstring 两臂口径）。"""
    bodies = corpus_bodies()
    naive_tokens = len(dump) // inject.TOKEN_CHARS
    toks, okc = [], 0
    for scope, query, ti in TASKS:
        gold = bodies["x-%s-t%d" % (scope.removeprefix("topic-"), ti + 1)]
        payload = inject.assemble(main, scope=None, query=query)
        acc = payload["accounting"]
        wire = payload["prefix"]["text"] + "\n" + payload["tail"]["text"]
        toks.append(acc["total_tokens"])
        okc += bool(harness_judge.covered(gold, wire))
    ratio = round(naive_tokens * len(TASKS) / sum(toks), 4) if toks else None
    return {"ratio": ratio, "success": round(okc / len(toks), 4) if toks else None,
            "tokens_mean": round(sum(toks) / len(toks), 1) if toks else None}


def run(*, root: Path, out_dir: Path, limit: int | None = None) -> dict:
    """㊺ xAFS token 效率 eval 的编程入口（分发契约同 evals.persona.run）。

    - ``root``：沙盒根。既有 .eco 根拒绝（本套件 init/seed 是就地写，误传
      生产根=写坏面，同 tools/eval.py 护栏）。
    - ``out_dir``：receipts 落盘目录（receipts-xafs-<stamp>.json）。
    - ``limit``：**不消费**（冻结小集无切片语义）——非 None 显式 ValueError。
    """
    root, out_dir = Path(root), Path(out_dir)
    for _key in _ENV_ROOT_KEYS:              # 启动即摘宿主旗标（口径漂移面）
        os.environ.pop(_key, None)
    if (root / ".eco" / "root.json").is_file():
        raise RuntimeError("--root 指向既有 .eco 根：%s——本套件会 init/seed"
                           "（就地写），拒绝（同 tools/eval.py 护栏）" % root)
    if limit is not None:
        raise ValueError("本套件语料=冻结小集，无 limit 切片语义；正式口径恒跑"
                         "全量，实得 %r" % (limit,))
    commit = harness_judge.commit_probe()   # commit 是 schema 必填，fail-fast
    pin = _judge_pin()
    corpus_sha = corpus_sha256()

    main = rootmod.init_root(root / "main")
    n_seeded = _seed(main)

    # ── 两臂逐题跑分（naive full-context vs 任务导向视图面）──────────────
    dump = naive_dump()
    rows = _arm_rows(main, dump)
    n = len(rows)
    naive_tokens = rows[0]["naive_tokens"] if rows else 0
    tokens_with_mean = round(sum(r["tokens_with"] for r in rows) / n, 1) if n else None
    xafs_ratio = (round(naive_tokens / tokens_with_mean, 4)
                  if tokens_with_mean else None)
    success_naive = round(sum(1 for r in rows if r["naive_pass"]) / n, 4) if n else None
    success_with = round(sum(1 for r in rows if r["with_pass"]) / n, 4) if n else None
    degraded_n = sum(1 for r in rows if r["degraded"])

    # ── 判据四门（挂上限表 ㊺ 判据）───────────────────────────────────────
    xafs_pass = xafs_ratio is not None and xafs_ratio >= TH_XAFS
    noninferior_pass = (success_with is not None and success_naive is not None
                        and success_with >= success_naive - TH_NONINFERIOR)
    rerun_pass = _rerun_rows(main, rows)
    judge_pinned_pass = pin["state"] == "pinned"

    # ── 诊断面（无 scope 全库 query；只披露不闸）─────────────────────────
    gface = _global_face(main, dump)

    # ── 同台表（supermemory 实测行或披露行；装配单源在 adapters）─────────
    peer_table = adapters_supermemory.peer_rows(
        tasks=[{"id": "x-%s-q%d" % (s.removeprefix("topic-"), i + 1),
                "query": q, "gold": "x-%s-t%d" % (s.removeprefix("topic-"), ti + 1)}
               for i, (s, q, ti) in enumerate(TASKS)],
        bodies=corpus_bodies(), naive_tokens=naive_tokens,
        ours_x=xafs_ratio, ours_tokens_mean=tokens_with_mean)
    same_table_pass = any(
        r.get("holder") == "supermemory"
        and r.get("status") in ("measured", "disclosure") for r in peer_table)

    criteria = {
        "version": CRITERIA_VERSION,
        "xafs_ratio": xafs_ratio,
        "xafs_ratio_threshold": TH_XAFS,
        "xafs_pass": xafs_pass,
        "success_naive": success_naive,
        "success_with": success_with,
        "noninferior_pp_threshold": TH_NONINFERIOR,
        "noninferior_pass": noninferior_pass,
        "rerun_pass": rerun_pass,
        "same_table_pass": same_table_pass,
        "judge_pinned_pass": judge_pinned_pass,
        "internal_caliber": {
            "ratio": "聚合比 = mean(naive tokens)/mean(带记忆 tokens)；带记忆"
                     " token = accounting.total_tokens（resident+on_demand 含"
                     " overhead，总账一分不藏）",
            "naive_arm": "全库 160 条正文按冻结序拼接、无 id/装饰头——朴素策略"
                         "最省形态，基线从保守取",
            "view_face": "主口径 = scope 过滤（/by-topic 任务导向视图现机制面，"
                         "蓝图 ㊺ 机制行）；/timeline /skills 视图落地后挂同一 "
                         "harness；global_query_face 为诊断口径只披露不闸",
            "success_judge": "harness_judge.covered 全仓同一判据原语；naive 臂"
                             "按构造是成功率上界（金标必在场）",
            "same_table": "supermemory 自报数（其 harness）与我方数字（公开 "
                          "harness）同表分列、口径各自注记，不合并宣称",
        },
    }
    criteria["passed"] = all(v for k, v in criteria.items() if k.endswith("_pass"))

    notes = (
        "㊺ xAFS token 效率口径（M7-G4-4，%s；语料 %s corpus_sha=%s）：机制层 "
        "src/memory_ecology/inject.py 组装管线（scope 过滤=任务导向视图面 + "
        "㉚ 预算路由 DEFAULT_BUDGET_TOKENS 机制默认）+ retrieve 混合检索。"
        "判据：≥%.0f× vs naive full-context（实测 %.2f×）∧ 成功率非劣 ≤2pp"
        "（naive %.4f / with %.4f）+ 同台实测行或披露行（%s）+ 公开 harness "
        "可复跑断言（judge_sha256=%s… pin 四查 state=%s；复跑确定性 %s）。"
        "任务面 = 24 问（8 域×3）；语料 = 8 域×20 条（3 目标+17 填充）模块"
        "字面量冻结档，naive 臂按构造为成功率上界。诊断面（无 scope 全库 "
        "query）ratio=%s 只披露不闸。降级查询 %d 次（FTS 通道沙盒直种缺席，"
        "scan 兜底排序口径与 eco search 同源，如实透账）。limit 不消费（无"
        "切片语义）。合成替身口径：dataset_placeholder=true + "
        "answering_model_placeholder=true（判定零 LLM）。"
        % (CRITERIA_VERSION, CORPUS_VERSION, corpus_sha[:12], TH_XAFS,
           xafs_ratio or 0.0, success_naive, success_with,
           "实测行" if any(r.get("status") == "measured" for r in peer_table
                           if r.get("holder") == "supermemory") else "披露行",
           pin["judge_sha256"][:12], pin["state"],
           "一致" if rerun_pass else "漂移",
           gface["ratio"], degraded_n))

    record = harness_judge.base_record(
        suite="xafs", dataset="xafs", dataset_version=CORPUS_VERSION,
        dataset_sha=corpus_sha, mode="xafs:%s" % similarity.backend(),
        caliber_notes=notes, commit=commit)
    record["dataset_placeholder"] = True          # 冻结语料模块字面量口径
    record["trial_run"] = pin["state"] != "pinned"
    record["asterisk"] = ("supermemory 自报数（Claude 3.0×/Codex 1.75×）为"
                          "上限表㊺ holder 自宣值，其自家 harness 不公开——"
                          "对表带星号；同台披露行随 peer_table 入账")
    record["judge"] = pin
    record["peer_table"] = peer_table
    record["metrics"] = {
        "xafs_ratio": xafs_ratio,
        "naive_tokens_mean": naive_tokens,
        "tokens_with_mean": tokens_with_mean,
        "success_naive": success_naive,
        "success_with": success_with,
        "overhead_tokens_mean": round(
            sum(r["overhead_tokens"] for r in rows) / n, 1) if n else None,
        "degraded_queries": degraded_n,
    }
    record["criteria"] = criteria
    record["global_query_face"] = gface
    record["tasks"] = rows
    record["seeded_details"] = n_seeded
    record["limit"] = None
    record["platform"] = {"system": sys.platform,
                          "python": sys.version.split()[0]}

    out = harness_judge.write_receipt(record, out_dir, "xafs")
    return {**record, "receipts_path": str(out),
            "scores": {"xafs_ratio": xafs_ratio, "success_with": success_with,
                       "pin_state": pin["state"],
                       "passed": criteria["passed"]}}


def render_markdown(record: dict) -> str:
    """同台表 + 逐任务账 → markdown（人工可读档；render_markdown 同款纪律）。"""
    lines = ["## xAFS 同台表（㊺）", "",
             "| holder | status | xAFS | harness | 备注 |", "|---|---|---|---|---|"]
    for r in record["peer_table"]:
        if r.get("status") == "self-reported":
            xafs = "%s %s×" % (r.get("harness_name"), r.get("xafs"))
        else:
            xafs = "%s×" % r["xafs"] if isinstance(r.get("xafs"), (int, float)) else "—"
        lines.append("| %s | %s | %s | %s | %s |" % (
            r.get("holder"), r.get("status"), xafs,
            r.get("harness") or r.get("install_hint") or "—",
            r.get("reason") or r.get("note") or ""))
    lines += ["", "## 逐任务账（主口径=任务导向视图面）", "",
              "| scope | query | naive tok | with tok | naive | with |",
              "|---|---|---|---|---|---|"]
    for r in record["tasks"]:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["scope"], r["query"], r["naive_tokens"], r["tokens_with"],
            "✓" if r["naive_pass"] else "✗", "✓" if r["with_pass"] else "✗"))
    return "\n".join(lines)


def _prune_receipts(d: Path, keep: int, prefix: str) -> int:
    """回执轮换（RECEIPTS_KEEP）：d 下 receipts-<prefix>-*.json 按 mtime 只留
    最近 keep 份，返回删除数。

    glob 收窄到本套件前缀（2026-11-24 评审必改⑥，multilingual/model-tiers 两
    处已修后的第三处同款残留；tools/eval.py:208-225 同口径——tools 非
    package、跨目录单源 import 不成立，执行体以口径注释对账，改动必须同步）：
    宽配 receipts-*.json 时多套件共用的 receipts/ 是同一个 50 窗，本套件跑满
    即连其他套件（含冻结基准 pinned 回执，gitignored 审计物）一起按 mtime 删
    掉——删了即无对账凭据。收窄后各套件窗口互不相犯；非
    receipts-<prefix>-*.json 文件绝不触碰。"""
    files = sorted(d.glob("receipts-%s-*.json" % prefix),
                   key=lambda p: p.stat().st_mtime)
    stale = files[:max(len(files) - keep, 0)]
    for old in stale:
        old.unlink()
    return len(stale)


if __name__ == "__main__":    # 开发自验直跑入口（python evals/xafs_harness.py）
    tmp = Path(tempfile.mkdtemp(prefix="eco-eval-xafs-"))
    try:
        rec = run(root=tmp / "sandbox", out_dir=REPO / "evals" / "receipts")
        pruned = _prune_receipts(REPO / "evals" / "receipts", RECEIPTS_KEEP,
                                 "xafs")
        print("passed=%s%s" % (rec["criteria"]["passed"],
                               "（轮换清理 %d 份旧回执）" % pruned if pruned else ""))
        print(render_markdown(rec))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
