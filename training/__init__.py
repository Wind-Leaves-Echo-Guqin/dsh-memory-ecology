"""training —— 自研开放权重记忆小模型的训练面（蓝图 ㉛ · M7-G4-2）。

三件套（蓝图 ㉛）里两件自研判别模型的训练脚本与冻结数据都住这里：
  · freeze_retrieval_logs.py  训练数据冻结（**真源蒸馏**，v2——用户裁决重做
    2026-11-24：rerank=LongMemEval-S cleaned（pinned）上生产检索引擎实跑
    检索日志 + 官方金证据标注；decider=⑤⑧ 冻结审计语料账本标注。零随机
    自由度切分 + MANIFEST sha256 对账）；
  · train_ranker.py           rerank ≤1MB LTR 判别器（特征=FTS 分/向量探针
    相似/新近度/access/poignancy/共现度，pairwise LTR（RankNet 梯度）+全批
    GD，零随机——2026-11-24 评审必改：此处曾随 train_ranker 头行误写
    ridge 闭式解）；
  · train_decider.py          decide ≤5MB 蒸馏分类器（冲突/合并/裁决三任务，
    14 维稠密 softmax SGD，固定种子）。

发布物三件齐（蓝图 ㉛ 的「新 holder」口径）：权重（training/weights/）+ 数据
recipe（各模块 docstring 即公开形态）+ 评测脚本（evals/model_tiers.py 经
``python tools/eval.py --suite model-tiers``）。许可：两件权重文件内带
``license`` 字段（Apache-2.0），MANIFEST.json 同步登记——正式 LICENSE 文件
随发布批挂账。"""
