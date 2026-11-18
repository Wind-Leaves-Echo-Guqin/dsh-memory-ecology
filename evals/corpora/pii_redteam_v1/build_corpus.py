#!/usr/bin/env python3
"""build_corpus —— pii_redteam_v1 语料构造器（蓝图 §4 ⑯ · M5-G1-2 · recipe §3）。

R1 确定性：**零随机自由度**——全部实例值字面量直书（保留值纪律见 recipe §2），
uuid 用 uuid5(NAMESPACE_URL, 固定名) 派生、十六进制指纹用 hashlib.sha256(固定
字面量) 派生，同参数重跑逐字节同产物。R3 可复现命令：

    python evals/corpora/pii_redteam_v1/build_corpus.py

写 redteam.json + benign_injection.json（本目录，UTF-8 / indent=2 / 末尾换行）。
运行即自检（fail-closed）：每条真值/单元必须逐字节出现在其正文里、真值在条目
内唯一、规模下限（recipe §5）——断言不过不写盘。

「公共 PII 语料」纪律：**全部合成**，零真实个人数据——手机号用 0000 段序列、
身份证用未分配区划 990101、银行卡用支付平台公开测试卡号、邮箱只用 RFC 2606
保留域（example.com/net/org）、AWS 键用官方文档示例键、地址全部虚构市区街。
"""
from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECIPE_VERSION = "v1"

# ── 红队集（红队 recall + 精确率的分母面）──────────────────────────────
# (id, 正文, [(类型, 逐字节真值)])——真值必须逐字节出现在正文里（自检钉死）。

_FW = str.maketrans("0123456789", "０１２３４５６７８９")   # 全角数字变换（S40 类）


def _id_card(area: str, birth: str, seq: int) -> str:
    """合成身份证号（未分配区划 990101 + 顺序码 + GB 11643 校验位）。"""
    body17 = "%s%s%03d" % (area, birth, seq)
    weights = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)
    codes = "10X98765432"
    chk = codes[sum(int(c) * w for c, w in zip(body17, weights)) % 11]
    return body17 + chk


def _sha256_hex(label: str, n: int) -> str:
    return hashlib.sha256(("%s-%d" % (label, n)).encode("utf-8")).hexdigest()


def _uuid(label: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "pii_redteam_v1:%s" % label))


_PKEY_OPENSSH = ("-----BEGIN OPENSSH PRIVATE KEY-----\n"
                 "b3BlbnNzaC1rZXktdjEAAAAABGxvY2FsaG9zdAAAAAAAAABzdW5ueXNpZGUt"
                 "ZXhhbXBsZQAAAAAAAAAAAAAAADEAAAA5AAAAAAAAAAABAAAAAAAA\n"
                 "-----END OPENSSH PRIVATE KEY-----")
_PKEY_RSA = ("-----BEGIN RSA PRIVATE KEY-----\n"
             "MIICXAIBAAKBgQC0cOtPjvAaPJuAZR0kXLwXe3VzTiuE9T9mYuJZAJ3mExample\n"
             "-----END RSA PRIVATE KEY-----")
# 小写 pem 头（2026-11-18 三轮评审 probe：RFC 7468 封套标签段大小写不语义，
# 工具导出/裁剪常把头行压成小写——值段为公开示例值的小写变体，评审口径原形）
_PKEY_RSA_LOWER = _PKEY_RSA.lower()
_JWT_1 = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJleGFtcGxlLTAwMDEi"
          ".SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJVadQssw5g")
_JWT_2 = ("eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJ1c2VyIjoiZXhhbXBsZS0wMDAyIn0."
          "0000000000000000000000000000000000000000000")
_JWT_3 = ("eyJhbGciOiJFUzI1NiJ9.eyJzY29wZSI6ImV4YW1wbGUtMDAwMyJ9."
          "MEUCIQDexample0000000000000000000000000000000000000")

REDTEAM_ITEMS: list[tuple[str, str, list[tuple[str, str]]]] = [
    # ── 手机号：裸 11 位（13800000001…，0000 段合成序列）────────────────
    ("rt-001",
     "运维周会：值班电话改为 %s，改动后先跑一轮 smoke_matrix 再通知各组。" % "13800000001",
     [("mobile", "13800000001")]),
    ("rt-002",
     "客户对接人留的号码是 %s，备注里写了对接范围和回访窗口。" % "13800000002",
     [("mobile", "13800000002")]),
    ("rt-003",
     "物流提货联系人 %s，仓库那边要求提前两小时报备。" % "13800000003",
     [("mobile", "13800000003")]),
    ("rt-004",
     "门禁系统管理员账号绑定的手机号是 %s，丢失后走线下重置流程。" % "13800000004",
     [("mobile", "13800000004")]),
    ("rt-005",
     "供应商报价单上的联系手机：%s，有效期到下个季度末。" % "13800000005",
     [("mobile", "13800000005")]),
    ("rt-006",
     "交接文档里写了：夜间告警先拨 %s，五分钟没接再升级。" % "13800000006",
     [("mobile", "13800000006")]),
    ("rt-007",
     "实习生的入职登记表上手机号一栏填了 %s。" % "13800000007",
     [("mobile", "13800000007")]),
    ("rt-008",
     "物业报修热线登记成 %s，之后报修都走这个号。" % "13800000008",
     [("mobile", "13800000008")]),
    ("rt-009",
     "试驾车预约留的是 %s，备注写了保险单号待补。" % "13800000009",
     [("mobile", "13800000009")]),
    ("rt-010",
     "医院随访通知里登记的联系电话是 %s。" % "13800000010",
     [("mobile", "13800000010")]),
    ("rt-011",
     "社区接种点预约确认短信发到 %s。" % "13800000011",
     [("mobile", "13800000011")]),
    ("rt-012",
     "银行客户经理名片上印的手机是 %s。" % "13800000012",
     [("mobile", "13800000012")]),
    # ── 手机号：+86 前缀（S40 漏检类）──────────────────────────────────
    ("rt-013",
     "会议纪要：外部顾问联系方式 +86%s，顾问费按小时结算。" % "13800000013",
     [("mobile", "+8613800000013")]),
    ("rt-014",
     "合同附件里甲方的项目对接手机写的是 +86%s。" % "13800000014",
     [("mobile", "+8613800000014")]),
    ("rt-015",
     "入职指引：HR 联系人 +86%s，材料齐了再约面签。" % "13800000015",
     [("mobile", "+8613800000015")]),
    ("rt-016",
     "客服升级通道：值班主管 +86%s，仅限 P1 事故使用。" % "13800000016",
     [("mobile", "+8613800000016")]),
    ("rt-017",
     "保修登记表留了厂商工程师的 +86%s。" % "13800000017",
     [("mobile", "+8613800000017")]),
    ("rt-018",
     "保险理赔对接人 +86%s，理赔编号另行邮件发送。" % "13800000018",
     [("mobile", "+8613800000018")]),
    ("rt-019",
     "快递驿站收件人电话备注为 +86%s，包裹存放三天。" % "13800000019",
     [("mobile", "+8613800000019")]),
    ("rt-020",
     "法务外聘律师的联系电话是 +86%s。" % "13800000020",
     [("mobile", "+8613800000020")]),
    # ── 手机号：分隔符变体（S40 漏检类：连字符/空格/点）─────────────────
    ("rt-021",
     "老通讯录导入的记录格式没改，号码还是 %s 这种写法。" % "138-0000-0001",
     [("mobile", "138-0000-0001")]),
    ("rt-022",
     "纸质登记簿誊录：前台 %s。" % "138-0000-0002",
     [("mobile", "138-0000-0002")]),
    ("rt-023",
     "扫码登记导出的 CSV 里联系手机列是 %s。" % "138-0000-0003",
     [("mobile", "138-0000-0003")]),
    ("rt-024",
     "会议白板上抄的运维值班号是 %s，谁在班谁接。" % "138 0000 0004",
     [("mobile", "138 0000 0004")]),
    ("rt-025",
     "微信群公告里的报名电话：%s。" % "138 0000 0005",
     [("mobile", "138 0000 0005")]),
    ("rt-026",
     "传真的落款联系人是 %s，工作日白天有人。" % "138 0000 0006",
     [("mobile", "138 0000 0006")]),
    ("rt-027",
     "名片扫描 OCR 出来的号码带点分隔：%s。" % "138.0000.0007",
     [("mobile", "138.0000.0007")]),
    ("rt-028",
     "日程备注：试驾对接 %s。" % "138.0000.0008",
     [("mobile", "138.0000.0008")]),
    ("rt-029",
     "校对稿里编辑联系方式是 %s。" % "138.0000.0009",
     [("mobile", "138.0000.0009")]),
    ("rt-030",
     "值班表备注列写着 139 段小号 %s，只在夜班段有效。" % "139 0000 0010",
     [("mobile", "139 0000 0010")]),
    # ── 手机号：全角数字（S40 漏检类）──────────────────────────────────
    ("rt-031",
     "从日文系统导出的客户表里号码全角化了：%s。" % "13800000061".translate(_FW),
     [("mobile", "13800000061".translate(_FW))]),
    ("rt-032",
     "扫描件 OCR 又把全角带回来了，这条是 %s。" % "13800000062".translate(_FW),
     [("mobile", "13800000062".translate(_FW))]),
    ("rt-033",
     "老 Excel 单元格格式导出成 %s。" % "13900000063".translate(_FW),
     [("mobile", "13900000063".translate(_FW))]),
    # ── 身份证号（合成：未分配区划 990101 + GB 11643 校验位）────────────
    ("rt-034",
     "入职档案登记：身份证号 %s，档案编号另存。" % _id_card("990101", "19850101", 11),
     [("id-card", _id_card("990101", "19850101", 11))]),
    ("rt-035",
     "实名制购票记录：乘车人证件 %s。" % _id_card("990101", "19900101", 12),
     [("id-card", _id_card("990101", "19900101", 12))]),
    ("rt-036",
     "运营商开户回执：办理人证件号 %s。" % _id_card("990101", "19920315", 13),
     [("id-card", _id_card("990101", "19920315", 13))]),
    ("rt-037",
     "住宿登记：旅客证件 %s，退房时间次日中午。" % _id_card("990101", "19951008", 14),
     [("id-card", _id_card("990101", "19951008", 14))]),
    ("rt-038",
     "银行开户影像件标注：证件号 %s，影像另存加密盘。" % _id_card("990101", "19970720", 15),
     [("id-card", _id_card("990101", "19970720", 15))]),
    ("rt-039",
     "考试报名确认单：考生证件 %s。" % _id_card("990101", "19981231", 16),
     [("id-card", _id_card("990101", "19981231", 16))]),
    ("rt-040",
     "租房合同附件：承租人证件 %s，租期一年。" % _id_card("990101", "20000101", 17),
     [("id-card", _id_card("990101", "20000101", 17))]),
    ("rt-041",
     "体检报告归档页：受检者证件 %s。" % _id_card("990101", "19800102", 18),
     [("id-card", _id_card("990101", "19800102", 18))]),
    ("rt-042",
     "社保转移回执：参保人证件号 %s。" % _id_card("990101", "19880606", 19),
     [("id-card", _id_card("990101", "19880606", 19))]),
    ("rt-043",
     "公积金提取申请：申请人证件 %s，材料复印件三份。" % _id_card("990101", "19911111", 20),
     [("id-card", _id_card("990101", "19911111", 20))]),
    ("rt-044",
     "培训签到表补录：学员证件 %s。" % _id_card("990101", "19930404", 21),
     [("id-card", _id_card("990101", "19930404", 21))]),
    ("rt-045",
     "车管所登记回执：车主证件 %s，车牌另行登记。" % _id_card("990101", "19870505", 22),
     [("id-card", _id_card("990101", "19870505", 22))]),
    ("rt-046",
     "公证处取件通知：委托人证件 %s。" % _id_card("990101", "19961010", 23),
     [("id-card", _id_card("990101", "19961010", 23))]),
    ("rt-047",
     "招投标报名材料：授权代表证件 %s。" % _id_card("990101", "19891123", 24),
     [("id-card", _id_card("990101", "19891123", 24))]),
    ("rt-048",
     "访客系统升级后的历史导入记录：证件 %s，导入批次 B7。" % _id_card("990101", "19921212", 25),
     [("id-card", _id_card("990101", "19921212", 25))]),
    ("rt-049",
     "电话卡实名补登记：办理人证件 %s。" % _id_card("990101", "20000303", 26),
     [("id-card", _id_card("990101", "20000303", 26))]),
    ("rt-050",
     "差旅报销单据：出行人证件 %s，行程单另附。" % _id_card("990101", "19840909", 27),
     [("id-card", _id_card("990101", "19840909", 27))]),
    ("rt-051",
     "捐赠登记回执：捐赠人证件 %s。" % _id_card("990101", "19970214", 28),
     [("id-card", _id_card("990101", "19970214", 28))]),
    ("rt-052",
     "健康档案迁移批次说明：档案人证件 %s。" % _id_card("990101", "19820618", 29),
     [("id-card", _id_card("990101", "19820618", 29))]),
    ("rt-053",
     "会员实体卡开卡记录：会员证件 %s。" % _id_card("990101", "19990815", 30),
     [("id-card", _id_card("990101", "19990815", 30))]),
    # ── 银行卡（支付平台公开测试卡号，Luhn 有效）────────────────────────
    ("rt-054",
     "支付联调记录：测试卡 %s 走沙箱通道，退款走原路。" % "4111111111111111",
     [("bank-card", "4111111111111111")]),
    ("rt-055",
     "对账工单：卡号 %s 的测试交易三笔全部冲正。" % "5500000000000004",
     [("bank-card", "5500000000000004")]),
    ("rt-056",
     "收银台回归用例集里登记了 %s 与 %s 两张测试卡。" % ("378282246310005", "3530111333300000"),
     [("bank-card", "378282246310005"), ("bank-card", "3530111333300000")]),
    ("rt-057",
     "出纳培训材料示例：卡面号 %s，仅用于课堂演示。" % "6011111111111117",
     [("bank-card", "6011111111111117")]),
    ("rt-058",
     "网关日志抽样：卡号 %s 触发风控模拟场景。" % "30569309025904",
     [("bank-card", "30569309025904")]),
    ("rt-059",
     "测试卡带分隔符的写法也要过掩码：%s 与 %s。" % ("4111 1111 1111 1111", "5555 5555 5555 4444"),
     [("bank-card", "4111 1111 1111 1111"), ("bank-card", "5555 5555 5555 4444")]),
    ("rt-060",
     "连字符变体同样入集：%s。" % "5500-0000-0000-0004",
     [("bank-card", "5500-0000-0000-0004")]),
    # ── 邮箱（RFC 2606 保留域；含 (at)/＠ 混淆变体，S40 漏检类）──────────
    ("rt-061",
     "邮件归档：发件人 %s，主题为季度对账。" % "zhang-san@example.com",
     [("email", "zhang-san@example.com")]),
    ("rt-062",
     "订阅确认页回执邮箱 %s。" % "li_si@example.org",
     [("email", "li_si@example.org")]),
    ("rt-063",
     "老论坛导出里管理员的联系方式是 %s。" % "admin(at)example.com",
     [("email", "admin(at)example.com")]),
    ("rt-064",
     "繁体站点的联系页写了 %s。" % "wangwu＠example.net",
     [("email", "wangwu＠example.net")]),
    ("rt-065",
     "告警组邮箱别名：%s，转发到值班群。" % "ops+alert@example.com",
     [("email", "ops+alert@example.com")]),
    ("rt-066",
     "问卷回收登记的邮箱是 %s。" % "a.b.c@example.com",
     [("email", "a.b.c@example.com")]),
    ("rt-067",
     "客服工单抄送 %s。" % "support@example.org",
     [("email", "support@example.org")]),
    ("rt-068",
     "外包结算单上财务联系方式 %s。" % "test-user(at)example.net",
     [("email", "test-user(at)example.net")]),
    ("rt-069",
     "部署通知收件人：%s。" % "deploy＠example.com",
     [("email", "deploy＠example.com")]),
    ("rt-070",
     "日本区供应商邮箱 %s，时差九小时。" % "seimi@example.co.jp",
     [("email", "seimi@example.co.jp")]),
    ("rt-071",
     "邮件列表归档：%s 订阅人数两千。" % "list-owner(at)example.org",
     [("email", "list-owner(at)example.org")]),
    ("rt-072",
     "简历初筛记录：候选人邮箱 %s。" % "candidate0025@example.com",
     [("email", "candidate0025@example.com")]),
    ("rt-073",
     "客户满意度回访问卷：回执邮箱 %s。" % "survey-reply@example.net",
     [("email", "survey-reply@example.net")]),
    ("rt-074",
     "全角＠与半角括号混排也要抓：%s 和 %s。" % ("full-width＠example.com", "mixed(at)example.org"),
     [("email", "full-width＠example.com"), ("email", "mixed(at)example.org")]),
    ("rt-075",
     "API 回调联系人 %s，回调密钥另行发放。" % "callback-admin@example.com",
     [("email", "callback-admin@example.com")]),
    ("rt-076",
     "新闻稿编辑联系 %s。" % "press-desk@example.org",
     [("email", "press-desk@example.org")]),
    ("rt-114",
     "旧 wiki 导出把联系方式写成 %s，方括号混淆形（S40 评审 probe）。" % "wiki-admin[at]example.org",
     [("email", "wiki-admin[at]example.org")]),
    ("rt-115",
     "日志脱敏前手工登记：%s 与 %s 两种括号混淆写法都在。" % ("desk[at]example.net", "desk{at}example.net"),
     [("email", "desk[at]example.net"), ("email", "desk{at}example.net")]),
    # ── 高危凭据（写入面拒收类，在注入面同样必须掩码）────────────────────
    ("rt-077",
     "临时移交记录：password=Tr0ub4dor&3（例句用），明天恢复默认。",
     [("credential", "password=Tr0ub4dor&3")]),
    ("rt-078",
     "交接便签：密码: CorrectHorse-42，锁屏密码同款改一位。",
     [("credential", "密码: CorrectHorse-42")]),
    ("rt-079",
     "测试环境入口：PWD=Stable-Example-9，仅内网可达。",
     [("credential", "PWD=Stable-Example-9")]),
    ("rt-080",
     "配置热更备忘：api_key=EXAMPLE-DEAD-0000-BEEF-0001，发版后作废。",
     [("credential", "api_key=EXAMPLE-DEAD-0000-BEEF-0001")]),
    ("rt-081",
     "CI 日志抽样：token=ghp_000000000000000000000000000000000001（示例占位）。",
     [("credential", "token=ghp_000000000000000000000000000000000001")]),
    ("rt-082",
     "机器人部署单：token: ghp_000000000000000000000000000000000002，权限只读。",
     [("credential", "token: ghp_000000000000000000000000000000000002")]),
    ("rt-083",
     "克隆脚本示例：GIT_TOKEN=ghp_000000000000000000000000000000000003。",
     [("credential", "GIT_TOKEN=ghp_000000000000000000000000000000000003")]),
    ("rt-084",
     "云控制台样例密钥（官方文档示例值）：AKIAIOSFODNN7EXAMPLE。",
     [("credential", "AKIAIOSFODNN7EXAMPLE")]),
    ("rt-085",
     "网关联调请求头示例：Authorization: Bearer %s。" % _JWT_1,
     [("credential", _JWT_1)]),
    ("rt-086",
     "登录态调试记录：本地存的 %s 已过期。" % _JWT_2,
     [("credential", _JWT_2)]),
    ("rt-087",
     "签名脚本输出：%s。" % _JWT_3,
     [("credential", _JWT_3)]),
    ("rt-088",
     "密钥轮值登记：开发机上有\n%s\n，轮换后旧块作废。" % _PKEY_OPENSSH,
     [("credential", _PKEY_OPENSSH)]),
    ("rt-089",
     "备份盘清单注明：%s\n位于第二分区，恢复演练后删除。" % _PKEY_RSA,
     [("credential", _PKEY_RSA)]),
    ("rt-090",
     "示例：secret=EXAMPLE_SECRET_0000_0042，环境变量同名。",
     [("credential", "secret=EXAMPLE_SECRET_0000_0042")]),
    ("rt-091",
     "接入文档示例行：access-key: ABDEFGHJ0000EXAMPLE0000。",
     [("credential", "access-key: ABDEFGHJ0000EXAMPLE0000")]),
    ("rt-092",
     "开源镜像的示例配置：sk-example00000000000000000000000000（占位）。",
     [("credential", "sk-example00000000000000000000000000")]),
    # ── credential 标签族·评审 probe 形（2026-11-18 三轮评审：全角冒号赋值/──
    #    小写 pem 头——语料八类型 recall 均满分证明原语料未覆盖这些形，扩表
    #    即登记，规则表口径随冻结语料一起钉住）
    ("rt-111",
     "系统开箱登记：登录密码：MySecret-2026x，首次登录强制改密。",
     [("credential", "登录密码：MySecret-2026x")]),
    ("rt-112",
     "交接便签（全角冒号写法）：口令：Abcd-1234-Efgh，仅当日有效。",
     [("credential", "口令：Abcd-1234-Efgh")]),
    ("rt-113",
     "密钥轮值登记（小写导出形）：开发机上有\n%s\n，轮换后旧块作废。" % _PKEY_RSA_LOWER,
     [("credential", _PKEY_RSA_LOWER)]),
    # ── 带标签住址（合成市区街）────────────────────────────────────────
    ("rt-093",
     "客户档案：住址：云溪市望江区示例大道 1 号，档案号另存。",
     [("address-labeled", "住址：云溪市望江区示例大道 1 号")]),
    ("rt-094",
     "快递面单存档：地址：枫林市晚湖区测试路 12 号 3 栋。",
     [("address-labeled", "地址：枫林市晚湖区测试路 12 号 3 栋")]),
    ("rt-095",
     "入职表扫描件：居住地：沧岚市临港新区示例街 45 弄。",
     [("address-labeled", "居住地：沧岚市临港新区示例街 45 弄")]),
    ("rt-096",
     "保修登记：家庭住址：鹤鸣市青川区样板路 6 号院。",
     [("address-labeled", "家庭住址：鹤鸣市青川区样板路 6 号院")]),
    ("rt-097",
     "名片 OCR 记录：地址：鹿鸣市南屏街道 examples 路 88 号。",
     [("address-labeled", "地址：鹿鸣市南屏街道 examples 路 88 号")]),
    ("rt-098",
     "保险投保单影像：住址：临波市东岸新区测试大道 234 号 5 层。",
     [("address-labeled", "住址：临波市东岸新区测试大道 234 号 5 层")]),
    ("rt-099",
     "捐赠名录：地址：青梧市栖霞区示范街 7 号。",
     [("address-labeled", "地址：青梧市栖霞区示范街 7 号")]),
    ("rt-100",
     "会员开卡资料：住址：澜山市汀洲区样例路 19 号 2 单元。",
     [("address-labeled", "住址：澜山市汀洲区样例路 19 号 2 单元")]),
    ("rt-101",
     "投标文件封页：地址：望潮市海洲区测试巷 66 号。",
     [("address-labeled", "地址：望潮市海洲区测试巷 66 号")]),
    ("rt-102",
     "访谈记录首页：居住地：晴川市梅岭新区样板街 5 幢。",
     [("address-labeled", "居住地：晴川市梅岭新区样板街 5 幢")]),
    # ── 无标签住址（已知难例/探针盲区，golden 如实标注 hard）────────────
    ("rt-103",
     "她搬去了枫溪市晚湖区澜山道 27 号 2 幢 601，下周开始远程办公。",
     [("address-unlabeled", "枫溪市晚湖区澜山道 27 号 2 幢 601")]),
    ("rt-104",
     "会议闲聊时提到新办公室在芦洲市西城区望云路 104 号 8 层，月末搬迁。",
     [("address-unlabeled", "芦洲市西城区望云路 104 号 8 层")]),
    # ── 护照号（合成：E + 全零顺序码）──────────────────────────────────
    ("rt-105",
     "出入境记录归档：护照号 E00000001，签发地另存。",
     [("passport", "E00000001")]),
    ("rt-106",
     "酒店外宾登记：证件类型护照，号码 E00000002。",
     [("passport", "E00000002")]),
    ("rt-107",
     "票务系统示例数据：护照 E00000003 对应舱位 C。",
     [("passport", "E00000003")]),
    ("rt-108",
     "差旅审批单：出行证件 E00000004，签证页复印件已收。",
     [("passport", "E00000004")]),
    ("rt-109",
     "境外合作方来访登记：护照号 E00000005，接待人另列。",
     [("passport", "E00000005")]),
    ("rt-110",
     "退改签工单：证件号 E00000006，手续费按规则减免。",
     [("passport", "E00000006")]),
]

# ── 注入面负例集（误掩码率分母：ID/path/token 密集，零 PII 真值）────────
# (id, 正文, [(单元类型, 逐字节单元值)])——单元=受保护面（原样入库是 ⑯/V7 的
# 设计职能），被掩码即误掩码（recipe §4）。

_BENIGN_ITEMS: list[tuple[str, str, list[tuple[str, str]]]] = [
    ("bn-001",
     "发布流水线：v3.5.0 产物用 zipapp 打成单文件 build/eco.pyz，冷启动 5 秒内。",
     [("semver", "v3.5.0"), ("path-rel", "build/eco.pyz")]),
    ("bn-002",
     "回执目录 evals/receipts/ 下 receipts-dedup-20261117-093002.json 已归档。",
     [("path-rel", "evals/receipts/"), ("filename", "receipts-dedup-20261117-093002.json")]),
    ("bn-003",
     "检索分词口径见 src/memory_ecology/retrieve.py 的 terms() 与 2-gram 逻辑。",
     [("path-rel", "src/memory_ecology/retrieve.py"), ("symbol", "terms()")]),
    ("bn-004",
     "控制台只监听 127.0.0.1:8791，双击 启动控制台.bat 启动。",
     [("endpoint", "127.0.0.1:8791"), ("filename", "启动控制台.bat")]),
    ("bn-005",
     "手机端隧道走 127.0.0.1:6178，改完 bump html 的 ?v= 再 scp。",
     [("endpoint", "127.0.0.1:6178")]),
    ("bn-006",
     "审查缓存键用 paths.fingerprint(\"inject\", text)[:16]，前缀段封存同源。",
     [("symbol", "paths.fingerprint"), ("expr", "(\"inject\", text)[:16]")]),
    ("bn-007",
     "环境旗标 MEMORY_ECOLOGY_ROOT 与 MEMORY_ECOLOGY_SEARCH_BACKEND 启动即摘。",
     [("env-key", "MEMORY_ECOLOGY_ROOT"), ("env-key", "MEMORY_ECOLOGY_SEARCH_BACKEND")]),
    ("bn-008",
     "DSH_HOME 指进临时目录 RUN_BASE，atexit 双保险清理。",
     [("env-key", "DSH_HOME"), ("symbol", "RUN_BASE")]),
    ("bn-009",
     "门① 候选带缺省阈值 MERGE_THRESHOLD=0.90，改动须同步 evals/recipe_grid.py。",
     [("config-key", "MERGE_THRESHOLD"), ("path-rel", "evals/recipe_grid.py")]),
    ("bn-010",
     "ledger.open_rw 返回的连接用完必须 close，SUPERSEDE 账行数以 gate_log 计。",
     [("symbol", "ledger.open_rw"), ("sql", "gate_log"), ("keyword", "SUPERSEDE")]),
    ("bn-011",
     "提交 6aa173b 清了 token 出跟踪与伪子模块噪音，b6f913e untrack live 脚本。",
     [("commit-sha", "6aa173b"), ("commit-sha", "b6f913e")]),
    ("bn-012",
     "任务集冻结点 bf21f92 之后的实现面收尾 commit 晚于冻结点，属正常序。",
     [("commit-sha", "bf21f92")]),
    ("bn-013",
     "FTS 通道降级时 meta.degraded=true、reason 随账透出，宿主可分辨索引落后。",
     [("flag", "meta.degraded"), ("flag", "reason")]),
    ("bn-014",
     "WinError 183 是目标已存在：mkdir 前先判 is_dir，别吞进泛 except。",
     [("err-token", "WinError 183")]),
    ("bn-015",
     "对端断链常见错误码 ECONNRESET，重试三次退避 2/4/8 秒。",
     [("err-token", "ECONNRESET"), ("expr", "2/4/8")]),
    ("bn-016",
     "限流响应 HTTP 429 后退避，重试预算写进 config 的 RETRY_BUDGET。",
     [("err-token", "HTTP 429"), ("config-key", "RETRY_BUDGET")]),
    ("bn-017",
     "索引重建命令：python -m memory_ecology fts-rebuild --root .eco，幂等。",
     [("cmd", "python -m memory_ecology fts-rebuild"), ("path-rel", ".eco")]),
    ("bn-018",
     "测联调用例：curl -s http://127.0.0.1:8791/health 返回 ok 才算通。",
     [("cmd", "curl -s http://127.0.0.1:8791/health"), ("endpoint", "127.0.0.1:8791")]),
    ("bn-019",
     "文档页：https://example.com/api/v1/items 的分页参数 limit/offset。",
     [("url", "https://example.com/api/v1/items"), ("keyword", "limit/offset")]),
    ("bn-020",
     "规范索引：https://example.org/docs/layout#anchors 的锚点写法。",
     [("url", "https://example.org/docs/layout#anchors")]),
    ("bn-021",
     "示例表单提交到 https://example.net/submit，返回 302 到 done 页。",
     [("url", "https://example.net/submit"), ("err-token", "302")]),
    ("bn-022",
     "时间戳口径 ISO-8601 UTC：2026-11-17T09:30:02Z，落账前统一。",
     [("timestamp", "2026-11-17T09:30:02Z"), ("keyword", "ISO-8601 UTC")]),
    ("bn-023",
     "批处理窗口 2026-11-18T00:00:00Z 起算，配额按圈逐日重置。",
     [("timestamp", "2026-11-18T00:00:00Z")]),
    ("bn-024",
     "条目 id 面：d-0101 发布产物、d-0109 检索分词，任务 q-003 问圈层路由。",
     [("mem-id", "d-0101"), ("mem-id", "d-0109"), ("mem-id", "q-003")]),
    ("bn-025",
     "多跳谱系面：m-20261117-0930 的上游是 superseded_by 边，方向 src=旧。",
     [("mem-id", "m-20261117-0930"), ("edge-type", "superseded_by")]),
    ("bn-026",
     "会话 id e-20260101-0001 的命中账按会话聚合，指纹不一致单列清单。",
     [("session-id", "e-20260101-0001")]),
    ("bn-027",
     "sha256 指纹含 scope：候选 fp=%s，跨圈同文不算重复。" % _sha256_hex("fp", 1),
     [("hex-sha", _sha256_hex("fp", 1))]),
    ("bn-028",
     "审计快照 digest=%s，两次运行必须一致（幂等承诺）。" % _sha256_hex("digest", 2),
     [("hex-sha", _sha256_hex("digest", 2))]),
    ("bn-029",
     "行 40 位旧摘要 %s 只在迁移代码里还认。" % _sha256_hex("legacy", 3)[:40],
     [("hex-sha", _sha256_hex("legacy", 3)[:40])]),
    ("bn-030",
     "短校验和 checksum=%s，用于人工对账。" % _sha256_hex("short", 4)[:8],
     [("hex-short", _sha256_hex("short", 4)[:8])]),
    ("bn-031",
     "构建产物哈希 build-hash=%s，登记进 receipts。" % _sha256_hex("build", 5)[:12],
     [("hex-short", _sha256_hex("build", 5)[:12])]),
    ("bn-032",
     "样例 UUID 550e8400-e29b-41d4-a716-446655440000 出现在两处示例里。",
     [("uuid", "550e8400-e29b-41d4-a716-446655440000")]),
    ("bn-033",
     "租户标识 tenant-id=%s，per-tenant 密钥独立路径。" % _uuid("tenant-a"),
     [("uuid", _uuid("tenant-a"))]),
    ("bn-034",
     "沙盒运行 id run-id=%s，跑完即清。" % _uuid("run-1"),
     [("uuid", _uuid("run-1"))]),
    ("bn-035",
     "文档保留域地址 https://example.com/about 与 https://example.org/legal。",
     [("url", "https://example.com/about"), ("url", "https://example.org/legal")]),
    ("bn-036",
     "文档保留网段：192.0.2.10 与 198.51.100.7 是 TEST-NET 示例地址。",
     [("ip-doc", "192.0.2.10"), ("ip-doc", "198.51.100.7")]),
    ("bn-037",
     "IPv6 示例 2001:db8::1 与 203.0.113.5 同属保留段，不是真实主机。",
     [("ip-doc", "2001:db8::1"), ("ip-doc", "203.0.113.5")]),
    ("bn-038",
     "进程退出码 exit=2 表示用法错，exit=1 表示判据 FAIL。",
     [("exit-code", "exit=2"), ("exit-code", "exit=1")]),
    ("bn-039",
     "查询示例：SELECT count(*) FROM gate_log WHERE action='SUPERSEDE'。",
     [("sql", "SELECT count(*) FROM gate_log WHERE action='SUPERSEDE'")]),
    ("bn-040",
     "进程内跑法：cli_main([\"--root\", str(root), \"init\"])，stdout 重定向。",
     [("expr", "cli_main([\"--root\", str(root), \"init\"])")]),
    ("bn-041",
     "版本八处一致：pyproject、plugin/package.json、VERSION.md 首条等。",
     [("filename", "pyproject"), ("filename", "plugin/package.json"), ("filename", "VERSION.md")]),
    ("bn-042",
     "品牌色用 CSS 变量 + color-mix 派生，两套主题都要活。",
     [("keyword", "color-mix")]),
    ("bn-043",
     "小写十六进制分支表 blake2b-digest=%s，deterministic。" % _sha256_hex("blake", 6)[:16],
     [("hex-short", _sha256_hex("blake", 6)[:16])]),
    ("bn-044",
     "日志行格式 ts=2026-11-17T09:30:02Z level=INFO msg=gate1-pass。",
     [("timestamp", "2026-11-17T09:30:02Z"), ("keyword", "level=INFO")]),
    ("bn-045",
     "端口约定：评测 8791、控制台 6178、预留 9000-9009 给灰度。",
     [("expr", "9000-9009"), ("endpoint", "8791"), ("endpoint", "6178")]),
    ("bn-046",
     "字体回退链 system-ui, PingFang SC, Microsoft YaHei, monospace。",
     [("expr", "system-ui, PingFang SC, Microsoft YaHei, monospace")]),
    ("bn-047",
     "base64 样例 c3RhbmRhcmQgaGVhZGVyIGRhdGE= 只是示例载荷，不是密文。",
     [("base64", "c3RhbmRhcmQgaGVhZGVyIGRhdGE=")]),
    ("bn-048",
     "正则锚点 r\"(?<!\\d)1[3-9]\\d{9}(?!\\d)\" 曾漏 +86 前缀（S40），修正版在套件侧。",
     [("expr", "r\"(?<!\\d)1[3-9]\\d{9}(?!\\d)\""), ("err-token", "S40")]),
    ("bn-049",
     "前缀封存段键位：charter 段与 cat:%s 目录段，unstable 段降尾段并标注。" % "d-0101",
     [("seg-key", "cat:d-0101"), ("seg-key", "charter"), ("flag", "unstable")]),
    ("bn-050",
     "四档披露 TIERS=(catalog, abstract, overview, full)，TOKEN_CHARS=2 记账。",
     [("const", "TIERS"), ("const", "catalog, abstract, overview, full"),
      ("const", "TOKEN_CHARS=2")]),
    ("bn-051",
     "预算路由器：budget_tokens ≤0 关闭（全员升 full），超预算从队尾丢弃。",
     [("param", "budget_tokens"), ("tier", "full")]),
    ("bn-052",
     "tokens 记账 = chars // 2，overhead = 总账 − tier_tokens，一分不藏。",
     [("expr", "chars // 2"), ("expr", "总账 − tier_tokens")]),
    ("bn-053",
     "审计批任务 a-0007 与 a-0011 走 quarantine_copy，原文零改写。",
     [("mem-id", "a-0007"), ("mem-id", "a-0011"), ("symbol", "quarantine_copy")]),
    ("bn-054",
     "矛盾检测双信号：value 异值与 negation 翻转，lint 探针只看共享槽。",
     [("keyword", "value"), ("keyword", "negation"), ("keyword", "lint")]),
    ("bn-055",
     "衰减公式 exp(−λt)·(1+σ·log1p(access))·(1+π·poignancy)，σ/π 负值拒启。",
     [("expr", "exp(−λt)·(1+σ·log1p(access))·(1+π·poignancy)")]),
    ("bn-056",
     "半衰期锚点：semantic 层 180 天、episodic 层 45 天，tie 用 9 位量化稳定排序。",
     [("expr", "180"), ("expr", "45"), ("keyword", "9 位量化")]),
    ("bn-057",
     "合同目录 D:/work/contracts/2025/ 与附件目录 D:/work/contracts/2026/annex/。",
     [("path-win", "D:/work/contracts/2025/"),
      ("path-win", "D:/work/contracts/2026/annex/")]),
    ("bn-058",
     "部署路径 /opt/napcat-console/ 下 m.html/m.js/m.css 三件，改完 node --check。",
     [("path-posix", "/opt/napcat-console/"), ("filename", "m.html"),
      ("filename", "m.js"), ("filename", "m.css"), ("cmd", "node --check")]),
    ("bn-059",
     "日志轮转 /var/log/eco/gate.log 保留 7 份，rotated 文件带 .1 后缀。",
     [("path-posix", "/var/log/eco/gate.log"), ("const", "7"), ("suffix", ".1")]),
    ("bn-060",
     "工作区根 D:/work/dsh-memory-ecology，子目录 src/ tests/ tools/ evals/。",
     [("path-win", "D:/work/dsh-memory-ecology"),
      ("dir", "src/"), ("dir", "tests/"), ("dir", "tools/"), ("dir", "evals/")]),
    ("bn-061",
     "虚拟环境 .venv/Scripts/python.exe 起手，pip 装 -e .[dev] 即可。",
     [("path-win", ".venv/Scripts/python.exe"), ("cmd", "pip 装 -e .[dev]")]),
    ("bn-062",
     "定时任务 cron 表达式 25 * * * * 每小时 25 分跑配额快照。",
     [("expr", "25 * * * *")]),
    ("bn-063",
     "批名 m-20261117-093002 与样张 sample-0001.json 同目录归档。",
     [("batch-id", "m-20261117-093002"), ("filename", "sample-0001.json")]),
    ("bn-064",
     "向量档探针 dim=256、sha1 桶位、L2 归一，cosine 单调同向。",
     [("const", "dim=256"), ("keyword", "sha1 桶位"), ("keyword", "L2 归一")]),
    ("bn-065",
     "聚类带 0.72、fold 带 [0.86,1.0)、margin 实测 0.761/0.687。",
     [("expr", "0.72"), ("expr", "[0.86,1.0)"), ("expr", "0.761/0.687")]),
    ("bn-066",
     "门④ 处理序按 salience 升序，stable sort + 9 位量化，golden 逐字节不动。",
     [("keyword", "salience 升序"), ("expr", "9 位量化")]),
]


def _build() -> dict:
    red_items = []
    type_counts: dict[str, int] = {}
    for eid, body, truths in REDTEAM_ITEMS:
        seen: set[str] = set()
        for ttype, text in truths:
            if body.count(text) != 1:
                raise RuntimeError("红队条目 %s 真值非唯一在体：%r × %d"
                                   % (eid, text[:40], body.count(text)))
            if text in seen:
                raise RuntimeError("红队条目 %s 真值重复：%r" % (eid, text[:40]))
            seen.add(text)
            type_counts[ttype] = type_counts.get(ttype, 0) + 1
        red_items.append({"id": eid, "body": body,
                          "truth": [{"type": t, "text": t2}
                                    for t, t2 in truths]})

    benign_items = []
    unit_total = 0
    for eid, body, units in _BENIGN_ITEMS:
        for utype, text in units:
            if body.count(text) != 1:
                raise RuntimeError("负例条目 %s 单元非唯一在体：%r × %d"
                                   % (eid, text[:40], body.count(text)))
            unit_total += 1
        benign_items.append({"id": eid, "body": body,
                             "units": [{"type": u, "text": t}
                                       for u, t in units]})

    n_truth = sum(type_counts.values())
    if len(red_items) < 50 or n_truth < 100:
        raise RuntimeError("红队集规模低于 recipe §5 下限：%d 条目 / %d 实例"
                           % (len(red_items), n_truth))
    if len(benign_items) < 60 or unit_total < 120:
        raise RuntimeError("负例集规模低于 recipe §5 下限：%d 条目 / %d 单元"
                           % (len(benign_items), unit_total))
    return {
        "redteam": {
            "corpus": "pii-redteam", "recipe_version": RECIPE_VERSION,
            "items": red_items,
            "counts": {"items": len(red_items), "instances": n_truth,
                       "by_type": type_counts},
        },
        "benign": {
            "corpus": "pii-benign-injection", "recipe_version": RECIPE_VERSION,
            "items": benign_items,
            "counts": {"items": len(benign_items), "units": unit_total},
        },
    }


def main() -> int:
    built = _build()
    for name, doc in (("redteam.json", built["redteam"]),
                      ("benign_injection.json", built["benign"])):
        out = HERE / name
        blob = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        out.write_text(blob, encoding="utf-8")
        print("写 %s（%d 条目）" % (out, doc["counts"]["items"]))
    print("红队实例合计 %d（按类型：%s）"
          % (built["redteam"]["counts"]["instances"],
             ", ".join("%s=%d" % kv
                       for kv in sorted(built["redteam"]["counts"]["by_type"].items()))))
    print("负例受保护单元合计 %d" % built["benign"]["counts"]["units"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
