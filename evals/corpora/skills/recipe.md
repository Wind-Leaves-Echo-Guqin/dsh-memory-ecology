# recipe · skills 语料 v1（蓝图 ⑬ 程序性记忆 · M7-G1-1）

recipe-version: v4

蓝图 §4 ⑬（行 437-445）/ 上限表·⑬：**冻结语料 v1 + recipe 公开** → 蒸馏 P/R；
任务重放 token −30% / 成功率 +10pp（内部口径标注，超越主张挂起条款同⑱）。
判据挂 `evals/skills.py`（registry ⑬ 命令 = `python tools/eval.py --suite skills`）。

## 1. 语料源与构造方式（recipe_spec §4 · R1/R3）

**语料源 = 真实 dsh 桌面 v4 会话日志切片**（recipe_spec §4「不得手工虚构工具序列」
的正面落实；measure.py 所读的同一会话面）。本目录 `sessions/main/`（蒸馏主批 7
切片）与 `sessions/variants/`（版本化/否决探针批 3 切片）是**从真实日志按行窗
切出的 NDJSON 原行**——工具调用/回执、任务文本、I/O 字符账全部原样，零虚构、
零改写、零随机自由度。

切片构造规则（一次性 provenance 工具按此切，规则即 recipe）：

- **occurrence 窗口**：每个真值 occurrence 的切片 = 真实会话中
  `[任务陈述行 .. 工序末步 call 行]` 的连续 NDJSON 行（`truth.json`
  `occurrences[].task_line_in_slice / flow_line0_in_slice / flow_line1_in_slice`
  登记行位）；工序界内的每个 tool/call 都以其 tool/result 信封**收口**
  （回执与后续 call 交错时只外扩到回执行为止）——不收口则末事件
  ok/result_chars 缺证，校验账失真；
- **工序界之后的 call 不入切片**：下一 occurrence 的活动（真实日志里工序尾
  常直接续跑下一轮）不收口也不进窗——收进来会给切片多出计划外的出现位；
- **同会话多 occurrence**：合入一个切片文件（文件名 `session-<源会话短码>.jsonl`，
  兼容挖掘面 `session*.jsonl*` glob），occurrence 以行位登记区分；
- **负样本**（recipe_spec §4「不应成技能的日志段」）：两个真实的一次性
  job 收尾段（`job_output→job_kill`，任务域与真值技能零重叠，support=2<3
  压不出簇），按工序±6 行紧切；
- **重放任务集**（recipe_spec §4「冻结任务与期望口径一并冻结」）：
  `truth.json replay_tasks[]`——查询与触发面**共享任务干、措辞为新任务**
  （q-T1 量化交易任务复问；q-T2 新调研任务），期望 top1 逐条登记。

从零重建 = fresh clone 本目录（切片即构造物随 git 入库，R3「字面量直书」
形态——源日志为本机 `~/.dsh/sessions`，不入库亦不可再生，切片本身是唯一
真相）。逐字节校验命令：

```bash
python evals/freeze.py --check
```

同一 recipe-version 下任何内容变更都会被 manifest 对账报红（冻结纪律，
freeze_protocol §1）。

## 2. 真值标签（R4 标签单源）

`truth.json` 与切片同目录冻结，含四节：

- **skills**（真值技能，P/R 的分子分母锚）：
  - `T1 资料检索` `web_search→web_fetch`——全库真实日志中跨会话复现的主形
    （78 会话 397 occurrence；量化交易任务域 occurrence 3）；切片内 6 个
    occurrence 分布 4 会话（量化域 3 + README 调研域 1 + 实证研究/芙宁娜
    调研域各 1，README 域含真实失败步——校验账非平凡，历史成功率 0.8333）；
    v2 修正：v1 truth 漏登记 2887/4109 两会话的裸检索出现位（蒸馏面实测
    support_occurrences=6/support_sessions=4，冻结自描述以机制实跑为锚）；
  - `T2 技能引导检索` `skill→web_search→web_fetch`——调研任务域 3 occurrence
    分布 3 会话（1 个含真实失败步，历史成功率 0.667）；skill 引导步承重
    （去步后 support 持平，机制边界修剪不动刀——2026-11-23 实测钉）。T1/T2
    的 occurrence 认领分区按机制面 `cluster()` 的最长模式优先（skills.py
    出现位认领），truth.json 只登记认领后的归属；
- **rejectable**（人审否决面）：
  - `V2` `skill→pwsh→web_search→web_fetch→web_search`——环境步 pwsh 内插的
    检索环变体（web-access 任务域 3 会话）；步骤含 T1 连续子列 → 蒸馏面出
    v2 草案 supersedes T1（版本化探针），人审以「环的继续圈非新工序」否决
    （reject=留档零投影、已裁决不可改判的断言面）；
  - `NEG` `job_output→job_kill`——一次性收尾段，support=2<3，断言「不聚类
    不出草案」。
- **replay_tasks**：q-T1 / q-T2 冻结查询 + 期望 top1；
- **negative_query**：与任何技能召回面零重叠的负查询（零召回断言）。

标注规程如实声明（单人项目）：真值由本机制作者从真实日志的跨会话复现统计
中圈定（`web_search→web_fetch` 及其 skill 引导扩形是全库复现数最高的两条
任务域工序），**人工复核仅一道**（同手），残差按 R6 声明；标签只登记
步骤序列/行位/任务域与期望召回，不登记任何机制产出的数字。

## 3. 规模与配比（R5）

真值技能 2 条 / 否决候选 1 条 / 负样本段 2 段 / 重放任务 2 条 / 负查询 1 条；
切片 10 个（正 5 + 负 2 + 探针 3），共 1.9MB 真实日志行。recipe_spec §4 未设
数字规模下限；配比上负样本段=字节占比 2%（两段一次性收尾紧切、「P 分母靠
它」的下限压力面）——占比按字节计：正样本 occurrence 窗含检索回执大载荷，
负样本是工序±6 行紧切段，体量天然不对称。

## 4. 外部效度边界与残差声明（R6）

- **同手残差**：出题人与机制设计人同手（蓝图 §0 行 45-46 的 B 级既知残差），
  单人项目内不可消除——真值圈定以**全库复现统计**为锚（非机制产出）缓解，
  不消除；
- **任务域窄**：切片取自本人本机的 agent 研究类会话（中文检索/调研型工作流），
  工具面覆盖 `web_search / web_fetch / skill / pwsh / job_*` 家族——对其他
  工具面/其他语种的泛化未测，⑬ 判据只对本语料口径成立；
- **重放是合成替身**（内部口径）：token=tool I/O 字符 + skill md 字节的字符
  代理账、成功=校验后验（零 LLM，非真模型会话重放）——「公开层接入后升级」
  挂起条款同⑱，本语料出数不据此宣称同轴超越；
- **隐私边界**：切片为本人本机会话日志原行（含真实任务文本与工具载荷、本机
  路径/用户名类信息），仅存本地库（repo 无远端）；若日后开源须先脱敏并
  bump recipe-version 重冻结。
- **v4 脱敏档（2026-12-08 公开发布前置兑现，M7-G1 组修第3次⑥/第4次③登记账
  销账）**：v3 切片与 truth.json 内宿主用户名/绝对路径段归一化（宿主用户名→
  `user`，行内替换、行窗结构/工序列/行位登记零改动——truth 标签只钉行位不
  钉字节数，替换对蒸馏/校验账机制面无影响）；其余内容逐字节原样（零虚构、
  零改写边界对 v3 原文保持）。
