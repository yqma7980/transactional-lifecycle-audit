import json
import os
import subprocess
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
WORKTREES = ROOT / "worktrees"
VENVS = ROOT / "venvs"

# (lineage_id, project, test_args) matching official BugsInPy run_test.sh
TESTS = [
    ("cookiecutter#4", "cookiecutter", ["-m", "pytest", "tests/test_hooks.py::TestExternalHooks::test_run_failing_hook"]),
    ("luigi#9", "luigi", ["-m", "pytest", "test/execution_summary_test.py::ExecutionSummaryTest::test_status_with_task_retry"]),
    ("luigi#10", "luigi", ["-m", "pytest", "test/scheduler_test.py::SchedulerWorkerTest::test_get_pending_tasks_with_many_done_tasks"]),
    ("luigi#23", "luigi", ["-m", "pytest", "test/worker_external_task_test.py::WorkerExternalTaskTest::test_external_dependency_completes_later"]),
    ("scrapy#21", "scrapy", ["-m", "unittest", "-q", "tests.test_downloadermiddleware_robotstxt.RobotsTxtMiddlewareTest.test_robotstxt_immediate_error"]),
    ("tornado#3", "tornado", ["-m", "unittest", "-q", "tornado.test.httpclient_test.SyncHTTPClientSubprocessTest"]),
    ("tornado#6", "tornado", ["-m", "unittest", "-q", "tornado.test.asyncio_test.LeakTest.test_ioloop_close_leak"]),
    ("tornado#16", "tornado", ["-m", "unittest", "-q", "tornado.test.gen_test.WaitIteratorTest.test_no_ref"]),
    ("thefuck#23", "thefuck", ["-m", "pytest", "tests/test_utils.py::TestCache::test_with_blank_cache"]),
]

results = []
for lid, proj, args in TESTS:
    py = str(VENVS / proj / "Scripts" / "python.exe")
    safe = lid.replace("#", "_")
    rec = {"lineage_id": lid, "project": proj}
    for tag in ("buggy", "fixed"):
        wt = WORKTREES / f"{safe}_{tag}"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(wt)
        cp = subprocess.run(
            [py, *args],
            cwd=str(wt),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        rec[f"{tag}_rc"] = cp.returncode
        combined = (cp.stdout + "\n" + cp.stderr).strip()
        rec[f"{tag}_tail"] = "\n".join(combined.splitlines()[-10:])
    gate1_ok = (rec["buggy_rc"] != 0) and (rec["fixed_rc"] == 0)
    rec["gate1_pass"] = gate1_ok
    results.append(rec)
    print(f"{lid:16s} | buggy_rc={rec['buggy_rc']} | fixed_rc={rec['fixed_rc']} | GATE1_PASS={gate1_ok}")
    if not gate1_ok:
        print("  --- BUGGY TAIL ---")
        print("  " + rec["buggy_tail"].replace("\n", "\n  "))
        print("  --- FIXED TAIL ---")
        print("  " + rec["fixed_tail"].replace("\n", "\n  "))

(ROOT / "results" / "gate1_official_test_results.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("SAVED gate1_official_test_results.json")
