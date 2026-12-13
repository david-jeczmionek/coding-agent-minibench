from datetime import datetime, timezone

import pytest

from solution import parse_line, summarize


def test_example():
    out = summarize(["2026-03-14T09:26:53Z ERROR ingest: tile 7 failed", "garbage", "2026-03-14T09:27:00Z INFO ingest: done"])
    assert out == {"total": 2, "malformed": 1, "by_level": {"ERROR": 1, "INFO": 1}, "errors_by_component": {"ingest": 1},
                   "first": "2026-03-14T09:26:53Z", "last": "2026-03-14T09:27:00Z"}


def test_parse_valid_line():
    rec = parse_line("2026-03-14T09:26:53Z WARNING tiler.v2: slow: 3.2 s for tile 7\n")
    assert rec == {"time": datetime(2026, 3, 14, 9, 26, 53, tzinfo=timezone.utc), "level": "WARNING",
                   "component": "tiler.v2", "message": "slow: 3.2 s for tile 7"}
    assert rec["time"].tzinfo is not None and rec["time"].utcoffset().total_seconds() == 0


@pytest.mark.parametrize("line", [
    "", "garbage", "2026-02-30T10:00:00Z INFO a: b", "2026-03-14T25:00:00Z INFO a: b",
    "2026-03-14T09:26:53Z error a: b", "2026-03-14T09:26:53Z INFO A: b", "2026-03-14T09:26:53Z INFO a b",
    "2026-03-14T09:26:53Z INFO a: ", "2026-03-14T09:26:53 INFO a: b", "2026-03-14T09:26:53Z  INFO a: b",
    "2026-03-14T09:26:53Z FATAL a: b", "2026-03-14T09:26:53Z INFO : b", "x2026-03-14T09:26:53Z INFO a: b",
])
def test_parse_invalid(line):
    assert parse_line(line) is None


def test_summarize_empty():
    assert summarize([]) == {"total": 0, "malformed": 0, "by_level": {}, "errors_by_component": {},
                             "first": None, "last": None}


def test_blank_lines_ignored_and_generator_input():
    lines = (l for l in ["", "   ", "\n", "2026-01-01T00:00:00Z DEBUG x: y", "bad line"])
    out = summarize(lines)
    assert out["total"] == 1 and out["malformed"] == 1 and out["by_level"] == {"DEBUG": 1}


def test_out_of_order_first_last():
    lines = ["2026-05-01T12:00:00Z INFO a: m", "2025-12-31T23:59:59Z INFO a: m", "2026-01-15T08:00:00Z INFO a: m"]
    out = summarize(lines)
    assert out["first"] == "2025-12-31T23:59:59Z" and out["last"] == "2026-05-01T12:00:00Z"


def test_error_counts_per_component():
    lines = ["2026-01-01T00:00:0%dZ ERROR %s: boom" % (i, c) for i, c in enumerate("aabca")]
    lines += ["2026-01-01T00:00:09Z INFO b: fine", "2026-01-01T00:00:09Z WARNING c: meh"]
    out = summarize(lines)
    assert out["errors_by_component"] == {"a": 3, "b": 1, "c": 1}
    assert out["by_level"] == {"ERROR": 5, "INFO": 1, "WARNING": 1} and out["total"] == 7


def test_impossible_dates_count_as_malformed():
    out = summarize(["2026-02-29T00:00:00Z INFO a: not a leap year", "2024-02-29T00:00:00Z INFO a: leap year"])
    assert out["total"] == 1 and out["malformed"] == 1 and out["first"] == "2024-02-29T00:00:00Z"
