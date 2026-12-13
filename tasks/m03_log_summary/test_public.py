from solution import summarize


def test_example():
    out = summarize(["2026-03-14T09:26:53Z ERROR ingest: tile 7 failed", "garbage", "2026-03-14T09:27:00Z INFO ingest: done"])
    assert out == {"total": 2, "malformed": 1, "by_level": {"ERROR": 1, "INFO": 1}, "errors_by_component": {"ingest": 1},
                   "first": "2026-03-14T09:26:53Z", "last": "2026-03-14T09:27:00Z"}
