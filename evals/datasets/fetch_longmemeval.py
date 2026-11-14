#!/usr/bin/env python3
"""fetch_longmemeval —— LongMemEval-S 语料 pinned 下载脚本（蓝图 ㊴/M0-G2-1 一批审计）。

只钉一批承重口径要用的两个文件（审计表：evals/datasets/audit_batch1.md）：
  - longmemeval_s_cleaned.json —— S 档语料（500 题 haystack，① 主张轴）；
  - longmemeval_oracle.json   —— 金证据子集口径对照（钉 1 分母协议）。
源 = 官方 HF 仓 xiaowu0162/longmemeval-cleaned（上游 README 下载指令指向它，
2025-09 去噪清洗版；v1 原始仓 xiaowu0162/longmemeval 不钉）。M 档（2.55 GiB）与
V2 全量（7.12 GiB，判可得但归挑战轴另批预算）**不进本清单**——存储预算在审计表
里记账，超预算的体积不悄悄进机器。

pinned 清单的 sha256 取自 HF LFS oid（2026-11-12 实证），改动即破坏版本锚点
（上限表 ① 钉 2：数据集版本/sha 双方入 receipts）——要换源必须先改审计表再改这里。

用法（标准库实现，零第三方依赖）：
  python evals/datasets/fetch_longmemeval.py            # 下载缺失/不符的 pinned 文件
  python evals/datasets/fetch_longmemeval.py --check    # 离线校验：sha256 一致性
                                                        # + 审计表钉定清单↔PINNED 逐行断言
  python evals/datasets/fetch_longmemeval.py --mirror https://hf-mirror.com
                                                        # huggingface.co 不可达时换镜像

退出码：0=全部 pinned 文件在位且 sha256 一致、审计表↔PINNED 断言过；1=有文件
sha256/大小不符（损坏，删除重下）或审计表↔PINNED 断言失败，或下载失败（网络/
源侧不可达）；2=--check 有文件缺失（先跑下载，--check 绝不联网）。落盘目录默认
<repo>/data/evals/longmemeval/（.gitignore 的 /data/ 已盖——原始数据绝不入库）。
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_DEST = REPO / "data" / "evals" / "longmemeval"
DEFAULT_MIRROR = "https://huggingface.co"
HF_REPO = "xiaowu0162/longmemeval-cleaned"
AUDIT_MD = REPO / "evals" / "datasets" / "audit_batch1.md"

# ── pinned 清单（sha256/size 实证于 2026-11-12，HF API tree/main 的 LFS oid；
#    判定源=audit_batch1.md 钉定清单，本表是执行抄本——两边逐字一致由 --check
#    的 _assert_audit_pins 机器断言钉死，单方改一侧必红）──

PINNED: dict[str, dict] = {
    "longmemeval_s_cleaned.json": {
        "sha256": "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442",
        "size": 277383467,
        "why": "LongMemEval-S 语料（S 档 500 题 haystack，① 主张轴）",
    },
    "longmemeval_oracle.json": {
        "sha256": "821a2034d219ab45846873dd14c14f12cfe7776e73527a483f9dac095d38620c",
        "size": 15388478,
        "why": "金证据子集口径对照（钉 1 分母协议；v1 与 cleaned 逐字节同物）",
    },
}

_CHUNK = 1 << 20  # 流式哈希/下载的缓冲块：1 MiB


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(_CHUNK):
            h.update(block)
    return h.hexdigest()


def _parse_audit_pin_table(md_text: str) -> dict[str, tuple[int, str]]:
    """重解析审计表的钉定清单 md 表格（表头含 文件 / size (B) / sha256 列）→
    {文件名: (size, sha256)}。判定源是审计表，脚本 PINNED 只是执行抄本——本函数
    把「两边逐字一致」交给 _assert_audit_pins 机器断言（此前只是 audit_batch1.md
    §1 的注释约定，单方改一侧 --check 依旧绿，评审必改）。表头无该三列的表格
    （§0 一览、档位规模表等）与非数据行跳过，不炸；同名文件多行即 raise
    ValueError（last-wins 会静默吞掉旧行冲突——评审必改同款）。"""
    pins: dict[str, tuple[int, str]] = {}
    header: list[str] | None = None
    for line in md_text.splitlines():
        if not line.lstrip().startswith("|"):
            header = None                     # 表格中断（回正文）→ 退出当前表
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            if ("文件" in cells and "sha256" in cells
                    and any(c.startswith("size") for c in cells)):
                header = cells                # 钉定清单表头 → 开始收数据行
            continue
        if all(c.strip("-: ") == "" for c in cells):
            continue                          # 表头分隔行 |---|---|

        def cell(col: str) -> str:
            if col in header and header.index(col) < len(cells):
                return cells[header.index(col)].strip("` ")
            return ""

        name, sha, size_raw = cell("文件"), cell("sha256"), \
            cell("size (B)").replace(",", "")   # 审计表千分位先剥离再验数字
        if not name or not sha or not size_raw.isdigit():
            continue                          # 非数据行（防御性跳过，不炸）
        if name in pins:
            raise ValueError("钉定清单同名文件出现多行：%s（last-wins 会静默吞掉"
                             "旧行——先在审计表消歧）" % name)
        pins[name] = (int(size_raw), sha)
    return pins


def _assert_audit_pins() -> int:
    """审计表钉定清单 ↔ PINNED 逐行机器断言（执行抄本↔判定源「两边逐字一致」
    的可执行化身，exit 1 不 fail-open）：本脚本每个 pin 必须在 audit_batch1.md
    钉定清单有同名行且 size/sha256 逐字一致（换源只改一侧 → 红）。一批两脚本
    （fetch_longmemeval/fetch_halumem）共分该表一张钉定清单，各自断言自己那一
    半，审计新增行由对应脚本随后抄齐——反向不互拦（二批的唯一执行抄本
    fetch_batch2 才做双向断言）。"""
    try:
        audit_pins = _parse_audit_pin_table(AUDIT_MD.read_text(encoding="utf-8"))
    except ValueError as exc:                 # 同名文件多行 → 约定门红，不裸 traceback
        print("❌ 审计表断言失败：%s" % exc, file=sys.stderr)
        return 1
    for name, pin in PINNED.items():
        row = audit_pins.get(name)
        if row is None:
            print("❌ 审计表断言失败：%s 在 %s 钉定清单无同名行（判定源缺行/被改名，"
                  "执行抄本无从对起）" % (name, AUDIT_MD.name), file=sys.stderr)
            return 1
        if row[1] != pin["sha256"] or row[0] != pin["size"]:
            print("❌ 审计表断言失败：%s 的 size/sha256 两处不一致——审计表 "
                  "size=%s sha=%s ≠ 本脚本 PINNED size=%d sha=%s（以审计表为单源改齐）"
                  % (name, row[0], row[1], pin["size"], pin["sha256"]), file=sys.stderr)
            return 1
    print("✅ 审计表断言过：%s 钉定清单与本脚本 PINNED %d 行逐行一致"
          % (AUDIT_MD.name, len(PINNED)))
    return 0


def check(dest: Path) -> int:
    """离线校验：逐文件比对大小与 sha256 + 审计表↔PINNED 断言，不联网。
    退出码契约见模块 docstring。"""
    missing, bad = [], []
    for name, pin in PINNED.items():
        path = dest / name
        if not path.is_file():
            missing.append(name)
            print("缺  %s（先跑下载）" % name)
            continue
        actual_size = path.stat().st_size
        if actual_size != pin["size"]:
            bad.append(name)
            print("❌ %s 大小不符：actual=%d pinned=%d" % (name, actual_size, pin["size"]))
            continue
        actual = _file_sha256(path)
        if actual != pin["sha256"]:
            bad.append(name)
            print("❌ %s sha256 不符：actual=%s pinned=%s" % (name, actual, pin["sha256"]))
        else:
            print("✅ %s sha256 一致（%s）" % (name, _mib(pin["size"])))
    rc = _assert_audit_pins()   # 口径漂移先于缺失报出（次序与二批脚本同款）
    if bad:
        print("❌ %d 个文件损坏（删除后重跑下载）" % len(bad), file=sys.stderr)
        return 1
    if rc != 0:
        return rc
    if missing:
        print("❌ %d 个文件缺失——--check 离线不补，先跑：python %s"
              % (len(missing), Path(__file__).name), file=sys.stderr)
        return 2
    print("✅ pinned 清单 %d/%d 全部在位且 sha256 一致" % (len(PINNED), len(PINNED)))
    return 0


def fetch(dest: Path, mirror: str) -> int:
    """下载缺失/损坏的 pinned 文件：流式落 .part 临时文件，哈希/大小双验后原子改名。"""
    dest.mkdir(parents=True, exist_ok=True)
    url_base = "%s/datasets/%s/resolve/main" % (mirror.rstrip("/"), HF_REPO)
    for name, pin in PINNED.items():
        path = dest / name
        if path.is_file() and path.stat().st_size == pin["size"] \
                and _file_sha256(path) == pin["sha256"]:
            print("✅ %s 已在位（跳过）" % name)
            continue
        url = "%s/%s" % (url_base, name)
        print("⬇ %s（%s）" % (name, _mib(pin["size"])))
        fd, tmp_name = tempfile.mkstemp(prefix=name + ".part-", dir=dest)
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            try:
                with urllib.request.urlopen(url, timeout=120) as resp, \
                        tmp.open("wb") as out:
                    got = 0
                    while block := resp.read(_CHUNK):
                        out.write(block)
                        got += len(block)
            except (OSError, http.client.HTTPException) as exc:
                # 网络错不许裸 traceback（退出码契约见模块 docstring，网络错归 1：
                # 下载未成）：urlopen 超时/DNS 失败/HTTP 4xx-5xx 都以 URLError/
                # HTTPError/TimeoutError 形态出现（OSError 子类），传输中途断流是
                # http.client.IncompleteRead——约定 ❌ + exit 1，.part 由外层
                # finally 清理不泄漏，重跑即重试。
                print("❌ %s 下载失败（网络/源侧不可达）：%s——重跑即重试"
                      % (name, exc), file=sys.stderr)
                return 1
            if got != pin["size"] or _file_sha256(tmp) != pin["sha256"]:
                print("❌ %s 下载后校验不过（got=%d sha=%s）——弃置"
                      % (name, got, _file_sha256(tmp)), file=sys.stderr)
                return 1
            os.replace(tmp, path)  # 原子落位：半截文件永不占用正式名
        finally:
            if tmp.exists():
                tmp.unlink()
        print("✅ %s 落位并过 sha256 校验" % name)
    return check(dest)


def _mib(n: int) -> str:
    return "%.1f MiB" % (n / (1 << 20))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - pythonw 下 stdout 为 None
            pass
    ap = argparse.ArgumentParser(description="LongMemEval-S pinned 下载/校验（蓝图 ㊴）")
    ap.add_argument("--check", action="store_true",
                    help="离线校验已下载文件的 sha256（不联网；缺失计 exit 2）")
    ap.add_argument("--dest", default=str(DEFAULT_DEST),
                    help="落盘目录（默认 %s；/data/ 已 ignore，原始数据不入库）" % DEFAULT_DEST)
    ap.add_argument("--mirror", default=DEFAULT_MIRROR,
                    help="HF 端点（默认 %s；不可达时可用 https://hf-mirror.com）" % DEFAULT_MIRROR)
    a = ap.parse_args()
    if a.check:
        return check(Path(a.dest))
    return fetch(Path(a.dest), a.mirror)


if __name__ == "__main__":
    raise SystemExit(main())
