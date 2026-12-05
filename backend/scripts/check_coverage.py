#!/usr/bin/env python
"""覆盖率门禁：低于 COV_MIN（默认 80）时以非零码退出，让 CI 作业失败。

用法：
    python scripts/check_coverage.py [coverage.xml] [--min 80]
未传 --min 时读环境变量 COV_MIN，再缺省 80。
"""

from __future__ import annotations

import argparse
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DEFAULT_MIN = 80.0


def parse_report(path: Path) -> tuple[float, int, int]:
    """返回 (覆盖率百分比, 已覆盖行数, 总行数)。"""
    root = ET.parse(path).getroot()
    line_rate = root.get("line-rate")
    if line_rate is None:
        raise ValueError(f"{path} 缺少 line-rate 属性，不是 coverage.py 生成的 XML")
    covered = valid = 0
    for element in root.findall("packages/package/classes/class"):
        for line in element.findall("lines/line"):
            hits = int(line.get("hits", "0"))
            valid += 1
            covered += 1 if hits > 0 else 0
    if valid == 0:
        valid, covered = 0, 0
    return float(line_rate) * 100.0, covered, valid


def resolve_min(raw: str | None) -> float:
    value = raw if raw not in (None, "") else os.environ.get("COV_MIN") or str(DEFAULT_MIN)
    minimum = float(value)
    if minimum < 0 or minimum > 100:
        raise ValueError(f"COV_MIN 必须在 0~100 之间，收到 {minimum}")
    return minimum


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="fail when coverage is below COV_MIN")
    parser.add_argument("report", nargs="?", default="coverage.xml")
    parser.add_argument("--min", dest="minimum", default=None)
    args = parser.parse_args(argv)

    path = Path(args.report)
    if not path.is_file():
        print(f"::error::找不到覆盖率报告 {path}（pytest 是否真的带 --cov-report=xml）")
        return 2

    try:
        percent, covered, valid = parse_report(path)
        minimum = resolve_min(args.minimum)
    except (ET.ParseError, ValueError) as exc:
        print(f"::error::{exc}")
        return 2

    print(f"coverage = {percent:.2f}%  (lines {covered}/{valid})  COV_MIN = {minimum:.2f}%")
    if percent + 1e-9 < minimum:
        print(f"::error::覆盖率 {percent:.2f}% 低于 COV_MIN {minimum:.2f}%")
        return 1
    print("::notice::覆盖率达标")
    return 0


if __name__ == "__main__":
    sys.exit(main())
