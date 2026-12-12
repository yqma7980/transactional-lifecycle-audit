"""Isolated subprocess native runner & unified observation projector (TASK-0010 Stage 2).

Invoked inside each project's isolated Python 3.8 venv with PYTHONPATH=<worktree>.
Runs real upstream code (buggy or fixed) under either:
  - fault: fault-triggering history
  - control: normal control history
and emits a single JSON line with unified projection observations and shared_collection_ns.
"""

from __future__ import annotations

import gc
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path


def _base_signals() -> dict[str, bool]:
    return {"O1": False, "O2": False, "O3": False, "O4": False, "O5": False}


def run_cookiecutter_4(history: str) -> tuple[dict, dict]:
    from cookiecutter.generate import generate_files

    tmp = Path(tempfile.mkdtemp(prefix="cc4_"))
    try:
        repo_dir = tmp / "repo"
        hooks_dir = repo_dir / "hooks"
        tpl_dir = repo_dir / "{{cookiecutter.project_slug}}"
        out_dir = tmp / "out"
        hooks_dir.mkdir(parents=True)
        tpl_dir.mkdir(parents=True)
        out_dir.mkdir(parents=True)
        (tpl_dir / "README.txt").write_text("hello {{cookiecutter.project_slug}}\n", encoding="utf-8")

        hook_code = "import sys\nsys.exit(1)\n" if history == "fault" else "import sys\nsys.exit(0)\n"
        (hooks_dir / "pre_gen_project.py").write_text(hook_code, encoding="utf-8")

        context = {"cookiecutter": {"project_slug": "demo_proj"}}
        raised = False
        exc_type = None
        try:
            generate_files(repo_dir=str(repo_dir), context=context, output_dir=str(out_dir))
        except Exception as exc:
            raised = True
            exc_type = type(exc).__name__

        project_dir = out_dir / "demo_proj"
        dir_exists = project_dir.exists()
        signals = _base_signals()
        if history == "fault":
            # Failed pre_gen_project hook must clean up project_dir (O3) and prevent output escape (O5)
            signals["O3"] = bool(dir_exists)
            signals["O5"] = bool(dir_exists)
        else:
            signals["O3"] = bool(raised or not dir_exists)
            signals["O5"] = False

        output_only = {
            "exit_ok": not raised,
            "raised_exception": raised,
            "exception_type": exc_type,
            "return_summary": f"raised={raised}",
        }
        obs = {
            "capability_complete": True,
            "eligible": True,
            "signals": signals,
            "raw_evidence": {"project_dir_exists": dir_exists},
        }
        return output_only, obs
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_luigi_9(history: str) -> tuple[dict, dict]:
    import luigi
    from luigi import execution_summary

    class DummyTask(luigi.Task):
        name = luigi.Parameter(default="T")
        def complete(self):
            return True

    t = DummyTask()

    class FakeWorker:
        def __init__(self, hist):
            self._task_history = hist
            self._add_task_history = hist
            self._get_work_response_history = []
            self._run_task_history = hist
            self._scheduled_tasks = {t.task_id: t}
            self._id = "worker_1"

        def _get_task_history(self):
            return self._task_history

    if history == "fault":
        # Task failed once, then succeeded on retry
        hist = [(t, "PENDING", False), (t, "FAILED", False), (t, "DONE", False)]
    else:
        hist = [(t, "PENDING", False), (t, "DONE", False)]

    worker = FakeWorker(hist)
    raised = False
    exc_type = None
    in_completed = False
    in_failed = False
    try:
        # Match luigi.execution_summary._partition_tasks signature across commits
        # Inspect how _partition_tasks reads worker attributes
        worker._add_task_history = [(t, "PENDING", False)]
        if history == "fault":
            worker._add_task_history = [(t, "PENDING", False), (t, "FAILED", False), (t, "DONE", False)]
        else:
            worker._add_task_history = [(t, "PENDING", False), (t, "DONE", False)]
        set_tasks = execution_summary._partition_tasks(worker)
        in_completed = t in set_tasks.get("completed", set())
        in_failed = t in set_tasks.get("failed", set())
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__

    signals = _base_signals()
    # O4: A task that completed after retry must NOT remain in failed set simultaneously
    signals["O4"] = bool(in_completed and in_failed)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"completed={in_completed},failed={in_failed}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {"in_completed": in_completed, "in_failed": in_failed},
    }
    return output_only, obs


def run_luigi_10(history: str) -> tuple[dict, dict]:
    import luigi.scheduler

    raised = False
    exc_type = None
    leaked_other_worker = False
    returned_ids = []
    try:
        sch = luigi.scheduler.Scheduler()
        if history == "fault":
            sch.add_task(worker="NON_TRIVIAL", task_id="A", resources={"a": 1})
            sch.add_task(worker="TRIVIAL", task_id="B", status="PENDING")
            sch.add_task(worker="TRIVIAL", task_id="C", status="DONE")
            sch.add_task(worker="TRIVIAL", task_id="D", status="DONE")
            state = sch._state
            trivial_worker = state.get_worker("TRIVIAL")
            res = list(trivial_worker.get_pending_tasks(state))
            returned_ids = sorted(x.id for x in res)
            leaked_other_worker = any("TRIVIAL" not in x.workers for x in res)
        else:
            sch.add_task(worker="TRIVIAL", task_id="B", status="PENDING")
            state = sch._state
            trivial_worker = state.get_worker("TRIVIAL")
            res = list(trivial_worker.get_pending_tasks(state))
            returned_ids = sorted(x.id for x in res)
            leaked_other_worker = any("TRIVIAL" not in x.workers for x in res)
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__

    signals = _base_signals()
    # O1: ownership/scope violation if tasks belonging to another worker are returned
    signals["O1"] = bool(leaked_other_worker)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"returned={returned_ids}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {"returned_ids": returned_ids, "leaked_other_worker": leaked_other_worker},
    }
    return output_only, obs


def run_luigi_23(history: str) -> tuple[dict, dict]:
    from luigi.interface import WorkerSchedulerFactory
    from luigi.scheduler import Worker

    raised = False
    exc_type = None
    prune_enabled = False
    last_active_set = False
    stale_pruned = False
    try:
        fac = WorkerSchedulerFactory()
        sched = fac.create_local_scheduler()
        prune_enabled = bool(getattr(sched._config, "prune_on_get_work", False))
        w = Worker("w_local")
        last_active_set = w.last_active is not None

        if history == "fault":
            sched.add_task(worker="w_old", task_id="stale_task", status="PENDING")
            old_w = sched._state.get_worker("w_old")
            old_w.last_active = 0.0
            sched.get_work(worker="w_active", host="localhost")
            active_ids = {wk.id for wk in sched._state.get_active_workers(last_active_lt=1e12)}
            stale_pruned = "w_old" not in active_ids
        else:
            sched.add_task(worker="w_active", task_id="fresh_task", status="PENDING")
            sched.get_work(worker="w_active", host="localhost")
            stale_pruned = True
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__

    signals = _base_signals()
    if history == "fault":
        # O3: stale worker-task teardown/pruning omitted on get_work; O4: uninitialized Worker.last_active
        signals["O3"] = bool(not prune_enabled or not stale_pruned)
        signals["O4"] = bool(not last_active_set)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"prune_enabled={prune_enabled},last_active_set={last_active_set},stale_pruned={stale_pruned}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {
            "prune_enabled": prune_enabled,
            "last_active_set": last_active_set,
            "stale_pruned": stale_pruned,
        },
    }
    return output_only, obs


def run_scrapy_21(history: str) -> tuple[dict, dict]:
    from unittest import mock
    from twisted.internet import defer
    from scrapy.http import Request, Response
    from scrapy.settings import Settings
    from scrapy.downloadermiddlewares.robotstxt import RobotsTxtMiddleware

    raised = False
    exc_type = None
    parser_state_ok = False
    netloc = "example.com"
    try:
        crawler = mock.MagicMock()
        crawler.settings = Settings({"ROBOTSTXT_OBEY": True})
        mw = RobotsTxtMiddleware(crawler)
        spider = mock.MagicMock()

        if history == "fault":
            # Immediate synchronous error from downloader.fetch
            def immediate_fail(_req, _spider):
                return defer.fail(RuntimeError("immediate_dns_error"))

            crawler.engine.download.side_effect = immediate_fail
            d = mw.process_request(Request("http://example.com/page"), spider)
            # In twisted, if d is a Deferred that failed synchronously, inspect failure
            if isinstance(d, defer.Deferred):
                err_holder = []
                d.addErrback(lambda f: err_holder.append(f))
                if err_holder:
                    raised = True
                    exc_type = err_holder[0].type.__name__
            # Check _parsers cache consistency: on immediate error, netloc should be None (not KeyError / missing)
            parser_state_ok = (netloc in mw._parsers) and (mw._parsers[netloc] is None)
        else:
            def ok_fetch(_req, _spider):
                return defer.succeed(Response("http://example.com/robots.txt", body=b"User-agent: *\nAllow: /\n"))

            crawler.engine.download.side_effect = ok_fetch
            d = mw.process_request(Request("http://example.com/page"), spider)
            if isinstance(d, defer.Deferred):
                err_holder = []
                d.addErrback(lambda f: err_holder.append(f))
                if err_holder:
                    raised = True
                    exc_type = err_holder[0].type.__name__
            parser_state_ok = (netloc in mw._parsers) and (mw._parsers[netloc] is not None)
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__
        parser_state_ok = False

    signals = _base_signals()
    if history == "fault":
        signals["O3"] = bool(raised or not parser_state_ok)
        signals["O4"] = bool(not parser_state_ok)
    else:
        signals["O3"] = bool(raised)
        signals["O4"] = bool(not parser_state_ok)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"raised={raised},parser_state_ok={parser_state_ok}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {"parser_state_ok": parser_state_ok},
    }
    return output_only, obs


def run_thefuck_23(history: str) -> tuple[dict, dict]:
    from unittest import mock
    import thefuck.utils as tf_utils

    class CloseableOnlyDB(dict):
        def __init__(self):
            super().__init__()
            self.closed = False

        def close(self):
            self.closed = True

    raised = False
    exc_type = None
    db_closed = False
    ret_val = None
    try:
        tf_utils.cache.disabled = False

        @tf_utils.cache("dummy_dep")
        def sample_fn():
            return "computed_value"

        if history == "fault":
            fake_db = CloseableOnlyDB()
            with mock.patch("thefuck.utils.shelve.open", return_value=fake_db):
                ret_val = sample_fn()
            db_closed = fake_db.closed
        else:
            # Standard context-manager-capable db
            class CMDB(CloseableOnlyDB):
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    self.close()

            fake_db = CMDB()
            with mock.patch("thefuck.utils.shelve.open", return_value=fake_db):
                ret_val = sample_fn()
            db_closed = fake_db.closed
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__

    signals = _base_signals()
    # O3: resource close/teardown discipline
    signals["O3"] = bool(not db_closed)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"ret={ret_val},db_closed={db_closed}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {"db_closed": db_closed, "ret_val": ret_val},
    }
    return output_only, obs


def run_tornado_6(history: str) -> tuple[dict, dict]:
    from tornado.ioloop import IOLoop
    from tornado.platform.asyncio import AsyncIOLoop

    raised = False
    exc_type = None
    leaked_count = 0
    try:
        orig_count = len(IOLoop._ioloop_for_asyncio)
        if history == "fault":
            for _ in range(3):
                loop = AsyncIOLoop()
                loop.close()
            leaked_count = max(0, len(IOLoop._ioloop_for_asyncio) - orig_count)
        else:
            loop = AsyncIOLoop()
            is_registered = loop.asyncio_loop in IOLoop._ioloop_for_asyncio
            leaked_count = 0 if is_registered else 1
            loop.close()
            IOLoop._ioloop_for_asyncio.pop(loop.asyncio_loop, None)
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__

    signals = _base_signals()
    # O3: teardown deregistration of closed asyncio loop
    signals["O3"] = bool(leaked_count > 0)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"leaked_count={leaked_count}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {"leaked_count": leaked_count},
    }
    return output_only, obs


def run_tornado_16(history: str) -> tuple[dict, dict]:
    from tornado import gen
    from tornado.concurrent import Future

    raised = False
    exc_type = None
    completed = False
    try:
        f = Future()
        wait_iter = gen.WaitIterator(f)
        next_f = wait_iter.next()
        if history == "fault":
            # Drop external reference while _running_future is active
            del wait_iter
            gc.collect()
            f.set_result(42)
            completed = bool(next_f.done() and next_f.result() == 42)
        else:
            # Normal control: keep wait_iter alive until completion
            f.set_result(42)
            completed = bool(next_f.done() and next_f.result() == 42)
            del wait_iter
    except Exception as exc:
        raised = True
        exc_type = type(exc).__name__

    signals = _base_signals()
    # O2: completion boundary lost; O3: premature GC teardown during active future
    signals["O2"] = bool(not completed)
    signals["O3"] = bool(not completed)

    output_only = {
        "exit_ok": not raised,
        "raised_exception": raised,
        "exception_type": exc_type,
        "return_summary": f"completed={completed}",
    }
    obs = {
        "capability_complete": True,
        "eligible": True,
        "signals": signals,
        "raw_evidence": {"completed": completed},
    }
    return output_only, obs


DISPATCH = {
    "cookiecutter#4": run_cookiecutter_4,
    "luigi#9": run_luigi_9,
    "luigi#10": run_luigi_10,
    "luigi#23": run_luigi_23,
    "scrapy#21": run_scrapy_21,
    "thefuck#23": run_thefuck_23,
    "tornado#6": run_tornado_6,
    "tornado#16": run_tornado_16,
}


def main() -> None:
    lineage_id = sys.argv[1]
    version = sys.argv[2]
    history = sys.argv[3]
    fn = DISPATCH[lineage_id]

    t0 = time.perf_counter_ns()
    output_only, obs = fn(history)
    elapsed_ns = time.perf_counter_ns() - t0

    payload = {
        "lineage_id": lineage_id,
        "project": lineage_id.split("#")[0],
        "version": version,
        "history": history,
        "shared_collection_ns": elapsed_ns,
        "output_only": output_only,
        "observation": obs,
    }
    print("STAGE2_JSON:" + json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
