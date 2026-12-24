from metrics.dedupe import unique_requests
from metrics.job import run
from metrics.report import build_report, percentile

LOG = """timestamp,method,path,status,latency_ms
2026-03-01T10:00:00,GET,/,200,120
2026-03-01T10:00:01,GET,/api/items,200,80
2026-03-01T10:00:01,GET,/api/items,200,80
2026-03-01T10:00:02,POST,/api/items,500,300
2026-03-01T10:00:03,get,/health,200,20
"""


def write_log(tmp_path):
    path = tmp_path / "access.csv"
    path.write_text(LOG)
    return path


def test_report_from_a_log(tmp_path):
    report = run(write_log(tmp_path), use_cache=False)
    assert report.requests == 4
    assert report.error_rate == 0.25
    assert report.mean_latency_ms == 130.0


def test_repeats_are_dropped(tmp_path):
    from metrics.load import load

    assert len(unique_requests(load(write_log(tmp_path)))) == 4


def test_percentile_of_a_hundred_values():
    values = [float(v) for v in range(100)]
    assert percentile(values, 0.95) == 95.0


def test_build_report_counts_server_errors_only(tmp_path):
    from metrics.load import load

    report = build_report(load(write_log(tmp_path)))
    assert report.error_rate == 0.2
