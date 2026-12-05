"""演示文件：一大段没有任何用例覆盖的业务代码，用来验证覆盖率门禁会红。

只存在于 ci/coverage-drop 分支，不合并进 main。真实项目不会提交这种模块。
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

TIER_WEIGHTS = {"basic": 1.0, "pro": 1.6, "enterprise": 2.4}
SEGMENTS = ("new", "growing", "stable", "at_risk")


@dataclass(frozen=True)
class Segment:
    name: str
    lower: int
    upper: int


@dataclass
class MemberRollup:
    org_id: str
    tier: str
    members: int = 0
    fee_cents: int = 0
    tags: list[str] = field(default_factory=list)

    def weighted_members(self) -> float:
        weight = TIER_WEIGHTS.get(self.tier, 1.0)
        return round(self.members * weight, 2)

    def average_fee(self) -> int:
        if self.members <= 0:
            return 0
        return self.fee_cents // self.members


def build_segments() -> list[Segment]:
    bounds = [(0, 3), (3, 8), (8, 20), (20, 10**9)]
    return [
        Segment(name=name, lower=low, upper=high)
        for name, (low, high) in zip(SEGMENTS, bounds, strict=True)
    ]


def classify(total: int) -> str:
    for segment in build_segments():
        if segment.lower <= total < segment.upper:
            return segment.name
    return "unknown"


def normalize_tier(raw: str) -> str:
    cleaned = raw.strip().lower()
    if cleaned in TIER_WEIGHTS:
        return cleaned
    if cleaned.startswith("pro"):
        return "pro"
    if cleaned.startswith("ent"):
        return "enterprise"
    return "basic"


def quarter_of(moment: dt.date) -> int:
    month = moment.month
    if month <= 3:
        return 1
    if month <= 6:
        return 2
    if month <= 9:
        return 3
    return 4


def quarter_bounds(year: int, quarter: int) -> tuple[dt.date, dt.date]:
    start_month = (quarter - 1) * 3 + 1
    start = dt.date(year, start_month, 1)
    end = dt.date(year + 1, 1, 1) if start_month >= 10 else dt.date(year, start_month + 3, 1)
    return start, end


def rollup_by_tier(rows: list[dict[str, object]], org_id: str) -> list[MemberRollup]:
    buckets: dict[str, MemberRollup] = {}
    for row in rows:
        tier = normalize_tier(str(row.get("tier", "basic")))
        bucket = buckets.get(tier)
        if bucket is None:
            bucket = MemberRollup(org_id=org_id, tier=tier)
            buckets[tier] = bucket
        bucket.members += 1
        bucket.fee_cents += int(row.get("fee_cents", 0) or 0)
        tag = row.get("tag")
        if isinstance(tag, str) and tag:
            bucket.tags.append(tag)
    return [buckets[key] for key in sorted(buckets)]


def rebalance(points: dict[str, int], minimum: int, maximum: int) -> dict[str, int]:
    result: dict[str, int] = {}
    for key, value in points.items():
        clamped = value
        if clamped < minimum:
            clamped = minimum
        if clamped > maximum:
            clamped = maximum
        result[key] = clamped
    return result


def describe_delta(before: MemberRollup, after: MemberRollup) -> str:
    delta = after.members - before.members
    if delta == 0:
        return "flat"
    if delta > 0:
        if delta > 100:
            return "surge"
        return f"up:{delta}"
    if delta < -50:
        return "churn-risk"
    return f"down:{abs(delta)}"


def summarize(rollups: list[MemberRollup]) -> dict[str, object]:
    total_members = sum(item.members for item in rollups)
    total_fees = sum(item.fee_cents for item in rollups)
    weighted = sum(item.weighted_members() for item in rollups)
    segment = classify(total_members)
    leaders = sorted(rollups, key=lambda item: item.members, reverse=True)[:3]
    averages = [item.average_fee() for item in rollups if item.members > 0]
    return {
        "total_members": total_members,
        "total_fees": total_fees,
        "weighted_members": weighted,
        "segment": segment,
        "leaders": [item.tier for item in leaders],
        "average_fee": sum(averages) // len(averages) if averages else 0,
    }


def to_csv(rollups: list[MemberRollup], moment: dt.date) -> str:
    year, quarter = moment.year, quarter_of(moment)
    start, end = quarter_bounds(year, quarter)
    header = "org,tier,members,fee_cents,quarter_start,quarter_end"
    lines = [header]
    for item in rollups:
        lines.append(f"{item.org_id},{item.tier},{item.members},{item.fee_cents},{start},{end}")
    return "\n".join(lines) + "\n"


def split_by_tag(rollups: list[MemberRollup], tag: str) -> tuple[list[MemberRollup], list[int]]:
    matched: list[MemberRollup] = []
    counts: list[int] = []
    for item in rollups:
        if tag in item.tags:
            matched.append(item)
            counts.append(item.tags.count(tag))
    return matched, counts
