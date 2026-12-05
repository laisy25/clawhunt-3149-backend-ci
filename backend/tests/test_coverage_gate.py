"""覆盖率门禁脚本：达标放行、不达标退 1。"""

from __future__ import annotations

from pathlib import Path

import check_coverage
import pytest

XML = """<?xml version="1.0" ?>
<coverage version="7.6.0" line-rate="{rate}" branch-rate="0">
  <packages>
    <package name="app">
      <classes>
        <class name="app.x" filename="app/x.py">
          <lines>
            <line number="1" hits="1"/>
            <line number="2" hits="0"/>
          </lines>
        </class>
      </classes>
    </package>
  </packages>
</coverage>
"""


def _write(tmp_path: Path, rate: str, name: str = "coverage.xml") -> Path:
    path = tmp_path / name
    path.write_text(XML.format(rate=rate), encoding="utf-8")
    return path


def test_parse_report_reads_line_rate(tmp_path: Path) -> None:
    percent, covered, valid = check_coverage.parse_report(_write(tmp_path, "0.875"))
    assert percent == pytest.approx(87.5)
    assert (covered, valid) == (1, 2)


def test_main_passes_above_min(tmp_path: Path) -> None:
    assert check_coverage.main([str(_write(tmp_path, "0.90")), "--min", "80"]) == 0


def test_main_fails_below_min(tmp_path: Path) -> None:
    assert check_coverage.main([str(_write(tmp_path, "0.50")), "--min", "80"]) == 1


def test_main_uses_cov_min_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report = _write(tmp_path, "0.70")
    monkeypatch.setenv("COV_MIN", "90")
    assert check_coverage.main([str(report)]) == 1
    monkeypatch.setenv("COV_MIN", "50")
    assert check_coverage.main([str(report)]) == 0


def test_main_defaults_to_80(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COV_MIN", raising=False)
    assert check_coverage.resolve_min(None) == 80.0
    assert check_coverage.main([str(_write(tmp_path, "0.79"))]) == 1


def test_main_missing_report(tmp_path: Path) -> None:
    assert check_coverage.main([str(tmp_path / "nope.xml")]) == 2


def test_main_invalid_min(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COV_MIN", "abc")
    assert check_coverage.main([str(_write(tmp_path, "0.99"))]) == 2


def test_main_min_out_of_range(tmp_path: Path) -> None:
    assert check_coverage.main([str(_write(tmp_path, "0.99")), "--min", "140"]) == 2


def test_main_report_without_line_rate(tmp_path: Path) -> None:
    path = tmp_path / "bad.xml"
    path.write_text("<coverage><packages/></coverage>", encoding="utf-8")
    assert check_coverage.main([str(path)]) == 2


def test_main_report_not_xml(tmp_path: Path) -> None:
    path = tmp_path / "broken.xml"
    path.write_text("<coverage", encoding="utf-8")
    assert check_coverage.main([str(path)]) == 2
