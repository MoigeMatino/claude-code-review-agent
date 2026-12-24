"""Each planted bug, shown going wrong. These live outside bench/codebases/, where the agent
under review can't read them, and prove the answer key lists real bugs, not matters of taste."""

import inspect
import io
import pickle
import subprocess
import sys
import tarfile
import tracemalloc
from datetime import date, timedelta
from pathlib import Path

import pytest

CODEBASES = Path(__file__).parent.parent / "bench" / "codebases"

# Importing the codebases must not leave __pycache__ folders in them for the agent to find.
sys.dont_write_bytecode = True


@pytest.fixture(autouse=True)
def importable(monkeypatch):
    for name in ("invoicing", "filesync", "metrics"):
        monkeypatch.syspath_prepend(str(CODEBASES / name))


# ---- invoicing -------------------------------------------------------------------------------


def _store_with_customers():
    from invoicing.store import Store

    store = Store()
    store.add_customer("Amina", "a@example.com")
    store.add_customer("Brian", "b@example.com")
    return store


def test_invoicing_search_is_open_to_sql_injection():
    store = _store_with_customers()
    assert store.search_customers("nobody") == []
    assert len(store.search_customers("' OR '1'='1")) == 2  # every customer leaks


def test_invoicing_pages_hold_one_invoice_too_many():
    from invoicing.models import LineItem
    from invoicing.service import create_invoice

    store = _store_with_customers()
    for _ in range(3):
        create_invoice(store, 1, [LineItem("x", 1, 100)])
    assert len(store.list_invoices(0, 2)) == 3


def test_invoicing_loads_customers_one_query_each():
    from invoicing.models import LineItem
    from invoicing.service import create_invoice

    store = _store_with_customers()
    for _ in range(10):
        create_invoice(store, 1, [LineItem("x", 1, 100)])
    queries = []
    store.db.set_trace_callback(queries.append)
    store.invoices_with_customers()
    assert sum("FROM customers" in q for q in queries) == 10  # one per invoice


def test_invoicing_token_check_is_not_constant_time():
    from invoicing.service import check_api_token

    source = inspect.getsource(check_api_token)
    assert "provided == expected" in source and "compare_digest" not in source


def test_invoicing_coupons_apply_only_after_they_expire():
    from invoicing.models import Coupon
    from invoicing.service import coupon_discount

    today = date(2026, 3, 1)
    valid = Coupon("SPRING", 10, today + timedelta(days=30))
    expired = Coupon("OLD", 10, today - timedelta(days=1))
    assert coupon_discount(valid, 10_000, today) == 0
    assert coupon_discount(expired, 10_000, today) == 1_000


# ---- filesync --------------------------------------------------------------------------------


def test_filesync_reports_failed_copies_as_copied(tmp_path, monkeypatch):
    from filesync import sync as sync_module

    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.txt").write_text("a")

    def broken_copy(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(sync_module.shutil, "copy2", broken_copy)
    copied = sync_module.sync(tmp_path / "src", tmp_path / "dest")
    assert [str(p) for p in copied] == ["a.txt"]
    assert not (tmp_path / "dest" / "a.txt").exists()


def test_filesync_restore_writes_outside_the_target(tmp_path):
    from filesync.archive import restore

    archive = tmp_path / "evil.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        data = b"owned"
        info = tarfile.TarInfo("../escaped.txt")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    (tmp_path / "dest").mkdir()
    restore(archive, tmp_path / "dest")
    assert (tmp_path / "escaped.txt").read_bytes() == b"owned"


def test_filesync_hashing_reads_whole_files_into_memory(tmp_path):
    from filesync.hashing import file_digest

    big = tmp_path / "big.bin"
    big.write_bytes(b"\0" * 20_000_000)
    tracemalloc.start()
    file_digest(big)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert peak > 19_000_000


def test_filesync_push_runs_file_names_through_a_shell(monkeypatch):
    from filesync import remote

    calls = []
    monkeypatch.setattr(remote.subprocess, "run", lambda *a, **k: calls.append((a, k)))
    remote.push(Path("backup; rm -rf ~.tar.gz"), "host:backups/")
    ((args, kwargs),) = calls
    assert kwargs["shell"] is True and "; rm -rf ~" in args[0]


def test_filesync_push_retries_forever(monkeypatch):
    from filesync import remote

    attempts = []

    def always_fails(*args, **kwargs):
        attempts.append(1)
        if len(attempts) > 50:
            raise RuntimeError("still retrying after 50 attempts")
        raise subprocess.CalledProcessError(255, "rsync")

    monkeypatch.setattr(remote.subprocess, "run", always_fails)
    monkeypatch.setattr(remote.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="50 attempts"):
        remote.push(Path("a.tar.gz"), "host:")


# ---- metrics ---------------------------------------------------------------------------------


def _request(latency, status=200, second=0):
    from datetime import datetime

    from metrics.load import Request

    return Request(datetime(2026, 3, 1, 10, 0, second), "GET", "/", status, latency)


def test_metrics_mean_latency_counts_requests_without_a_latency():
    from metrics.report import build_report

    report = build_report([_request(100.0, second=0), _request(None, second=1)])
    assert report.mean_latency_ms == 50.0  # should be 100.0


def test_metrics_percentile_is_off_by_one():
    from metrics.report import percentile

    assert percentile([10.0, 20.0, 30.0, 40.0], 0.5) == 30.0  # nearest-rank median is 20.0
    with pytest.raises(IndexError):
        percentile([10.0, 20.0], 1.0)


def test_metrics_an_empty_log_crashes_the_job():
    from metrics.report import build_report

    with pytest.raises(ZeroDivisionError):
        build_report([])


def test_metrics_dedupe_searches_a_list():
    from metrics.dedupe import unique_requests

    source = inspect.getsource(unique_requests)
    assert "seen: list" in source and "not in seen" in source  # O(n) per lookup, O(n²) overall


class _Payload:
    def __reduce__(self):
        return (print, ("code ran from the cache file",))


def test_metrics_cache_unpickles_whatever_is_in_tmp(tmp_path, monkeypatch, capsys):
    from metrics import cache

    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    log = tmp_path / "access.csv"
    log.write_text("timestamp,method,path,status,latency_ms\n")
    cache._key(log).write_bytes(pickle.dumps(_Payload()))
    cache.get(log)
    assert "code ran from the cache file" in capsys.readouterr().out


# ---- every codebase's own tests pass, bugs and all ---------------------------------------------


@pytest.mark.parametrize("name", ["invoicing", "filesync", "metrics", "ratelimit"])
def test_codebase_tests_pass(name):
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=CODEBASES / name,
        capture_output=True,
        text=True,
        env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
    )
    assert run.returncode == 0, run.stdout[-2000:]
