"""Populate complete Gate 1 & Gate 2 verdicts for all 50 keyword-matched BugsInPy bugs."""

from __future__ import annotations

import csv
import os
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
LEDGER = ROOT / "results" / "SCREENING_LEDGER.csv"

# Complete honest audit of all 50 keyword-matched candidates:
# lineage_id -> (gate1_status, gate2_status, obligation_binding, adjudication_notes)
AUDITS: dict[str, tuple[str, str, str, str]] = {
    # --- 8 ADMITTED LINEAGES (5 projects: cookiecutter, luigi, scrapy, thefuck, tornado) ---
    "cookiecutter#4": (
        "PASS",
        "PASS",
        "O3;O5",
        "Admitted: failed pre_gen_project hook must abort and remove project_dir (O3 rollback/cleanup, O5 rejected-output escape); official test fails on buggy (rc=1) and passes on fixed (rc=0).",
    ),
    "luigi#9": (
        "PASS",
        "PASS",
        "O4",
        "Admitted: task failing once then succeeding on retry remains in failed set (O4 post-retry lifecycle state consistency); official test fails on buggy (rc=1) and passes on fixed (rc=0).",
    ),
    "luigi#10": (
        "PASS",
        "PASS",
        "O1",
        "Admitted: Worker.get_pending_tasks leaks tasks owned by other workers when worker task count exceeds pending set (O1 ownership/scope boundary); official test fails on buggy (rc=1) and passes on fixed (rc=0).",
    ),
    "luigi#23": (
        "PASS",
        "PASS",
        "O3;O4",
        "Admitted: local CentralPlannerScheduler omits prune_on_get_work and Worker.last_active init, leaving stale worker-task lifecycle state unpruned (O3 teardown/prune, O4 state consistency); buggy rc=1, fixed rc=0.",
    ),
    "scrapy#21": (
        "PASS",
        "PASS",
        "O3;O4",
        "Admitted: RobotsTxtMiddleware._robots_error pops netloc before callback instead of clearing _parsers[netloc]=None, corrupting parser cache on immediate error (O3 error-path teardown, O4 cache consistency); buggy rc=1, fixed rc=0.",
    ),
    "thefuck#23": (
        "PASS",
        "PASS",
        "O3",
        "Admitted: utils.cache uses raw context manager on shelve.open instead of contextlib.closing, failing resource close discipline for close()-only handles (O3 resource teardown/close); buggy rc=1, fixed rc=0 with -p no:typeguard.",
    ),
    "tornado#6": (
        "PASS",
        "PASS",
        "O3",
        "Admitted: BaseAsyncIOLoop.close fails to deregister asyncio_loop from IOLoop._ioloop_for_asyncio and initialize omits dead-loop purge, leaking closed loops (O3 teardown deregistration); buggy rc=1, fixed rc=0.",
    ),
    "tornado#16": (
        "PASS",
        "PASS",
        "O2;O3",
        "Admitted: WaitIterator.next lacks active-future strong ref callback, allowing premature GC teardown before completion boundary (O2 completion boundary, O3 lifecycle retention); buggy rc=1, fixed rc=0.",
    ),
    # --- GATE 2 PASS, GATE 1 ENV_HOLD (4 lineages) ---
    "tornado#3": (
        "ENV_HOLD",
        "PASS",
        "O3",
        "Gate 2 PASS (AsyncHTTPClient.close destructor cache cleanup); Gate 1 ENV_HOLD: SyncHTTPClientSubprocessTest passes on both buggy and fixed under CPython 3.8.20 (CPython 3.7 weakref destructor timing dependency).",
    ),
    "keras#21": (
        "ENV_HOLD",
        "PASS",
        "O3",
        "Gate 2 PASS (EarlyStopping restore_best_weights on stop); Gate 1 ENV_HOLD: legacy Keras 2.x + TensorFlow 1.x unavailable on Windows Python 3.8 isolated env.",
    ),
    "keras#29": (
        "ENV_HOLD",
        "PASS",
        "O3",
        "Gate 2 PASS (Model stateful_metric_functions.reset_states omitted for dict metrics); Gate 1 ENV_HOLD: legacy Keras 2.x + TensorFlow 1.x unavailable on Windows Python 3.8 isolated env.",
    ),
    "keras#41": (
        "ENV_HOLD",
        "PASS",
        "O3;O5",
        "Gate 2 PASS (GeneratorEnqueuer error propagation & manager shutdown); Gate 1 ENV_HOLD: legacy Keras 2.x + TensorFlow 1.x unavailable on Windows Python 3.8 isolated env.",
    ),
    # --- GATE 2 CONTRACT_BINDING_HOLD (38 lineages) ---
    "ansible#10": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Doubly-linked list pointer null check in pamd rule removal; no transactional lifecycle contract."),
    "ansible#11": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "IOS banner CLI diff formatting; 'state' is Ansible module parameter name, not lifecycle obligation."),
    "ansible#15": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "EOS eAPI VRF config command generation; 'state' is desired-config flag, not runtime lifecycle contract."),
    "ansible#18": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "CLI argument default in ansible-galaxy; 'context' is CLI context object."),
    "black#3": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Click CLI callback return code on invalid config; no transactional lifecycle state."),
    "black#23": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Python 2 grammar token list update; 'context' is parser context."),
    "cookiecutter#1": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "UTF-8 JSON decoding of cookiecutter.json; 'context' is template variable dict."),
    "cookiecutter#2": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Support multiple hook scripts per hook name; collection feature, not lifecycle rollback/consistency."),
    "httpie#2": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Forward max_redirects integer parameter to requests.Session; pure argument forwarding."),
    "httpie#3": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Skip None header value before .decode('utf8') in Session.update_headers; input null-guard bug."),
    "keras#15": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "CSVLogger newline flag on Windows Python 2/3; file formatting bug."),
    "keras#18": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Forward TensorFlow run_options/run_metadata kwargs; API forwarding bug."),
    "keras#19": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "RNN cell output state size shape validation; tensor shape check."),
    "keras#24": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "TensorBoard multi-input/output histogram indexing; visualization bug."),
    "keras#32": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "ReduceLROnPlateau patience off-by-one comparison; hyperparameter logic bug."),
    "keras#37": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Bidirectional wrapper initial_state tensor spec forwarding; layer API feature/bug."),
    "matplotlib#1": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Renderer cache invalidation for tight_layout bounding box calculation; graphics layout bug."),
    "pandas#15": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "TimedeltaArray arithmetic/type coercion; keywords only in surrounding module text."),
    "pandas#17": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Datetimelike indexing coercion; keywords only in surrounding module text."),
    "pandas#90": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Feature expansion adding URL/buffer support to to_pickle/read_pickle; not an isolated lifecycle defect."),
    "pandas#93": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Datetimelike array method refactor; no transactional lifecycle contract."),
    "pandas#94": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Datetimelike index frequency/reset metadata; data-structure indexing bug."),
    "pandas#100": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "NDFrame method attribute restoration; pure DataFrame API bug."),
    "pandas#104": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "GroupBy result index restoration; pure aggregation indexing bug."),
    "pandas#107": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "DataFrame.reset_index level handling; pure tabular API bug."),
    "pandas#120": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "GroupBy reset_index/aggregation column naming; pure tabular API bug."),
    "scrapy#4": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Spider contracts callback argument parsing; test-contract parser bug."),
    "scrapy#5": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Response.follow callback parameter handling; URL helper API bug."),
    "scrapy#20": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "SitemapSpider callback regex matching; URL routing bug."),
    "scrapy#23": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "HttpProxyMiddleware proxy URL encoding; keyword 'retry' only in test filename."),
    "scrapy#33": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Logging migration replacing extra={'failure': f} with exc_info; pure logging refactor."),
    "scrapy#39": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Spider closed/close attribute deprecation helper; pure API wiring."),
    "spacy#10": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Error message catalog string formatting; no runtime lifecycle behavior."),
    "thefuck#17": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "Bash/Zsh alias parsing; 'cache' is shell alias cache decorator context."),
    "tornado#12": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "OAuth2Mixin callback parameter validation; HTTP auth parameter bug."),
    "tornado#13": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "HTTP1Connection keep-alive getattr(start_line, 'method', None); HTTP header parsing bug."),
    "tqdm#2": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "ANSI escape sequence reset '\\033[0m' in disp_trim; terminal string formatting bug."),
    "youtube-dl#32": ("NOT_RUN_GATE2_HOLD", "CONTRACT_BINDING_HOLD", "", "JSONP callback regex stripping in strip_jsonp; pure regex parsing bug."),
}

with LEDGER.open(encoding="utf-8") as fh:
    rows = list(csv.DictReader(fh))
    fieldnames = list(rows[0].keys())

seen = set()
for r in rows:
    lid = r["lineage_id"]
    if r["keyword_matched"] == "True":
        assert lid in AUDITS, f"Missing audit for {lid}"
        g1, g2, ob, note = AUDITS[lid]
        r["gate1_status"] = g1
        r["gate2_status"] = g2
        r["obligation_binding"] = ob
        r["adjudication_notes"] = note
        seen.add(lid)

assert len(seen) == 50, f"Expected 50 audited rows, got {len(seen)}"

with LEDGER.open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=fieldnames)
    w.writeheader()
    w.writerows(rows)

counts = {}
for r in rows:
    key = (r["gate1_status"], r["gate2_status"])
    counts[key] = counts.get(key, 0) + 1
print("UPDATED SCREENING_LEDGER.csv:", len(rows), "rows")
for k, v in sorted(counts.items()):
    print(f"  {k}: {v}")
