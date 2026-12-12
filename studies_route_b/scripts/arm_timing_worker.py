"""Fresh-process G4 pure adjudication timing worker (20 warmup + 7 x 100 batches)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
LCMA_SRC = ROOT / "repos" / "transactional-lifecycle-audit" / "studies_r3_sqlite" / "src"
sys.path.insert(0, str(LCMA_SRC))

from r3sqlite.adjudicator import adjudicate as lcma_adjudicate  # noqa: E402


def arm1_eval(bundle: dict) -> str:
    out = bundle["output_only"]
    return "DETECTED" if (out["raised_exception"] or not out["exit_ok"]) else "INVARIANT"


def arm2_eval(bundle: dict) -> str:
    sig = bundle["observation"]["signals"]
    return "DETECTED" if (sig["O1"] or sig["O2"] or sig["O3"] or sig["O4"] or sig["O5"]) else "INVARIANT"


def arm3_eval(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle["observation"]
    verdict, reasons = lcma_adjudicate(
        capability_complete=obs["capability_complete"],
        eligible=obs["eligible"],
        signals=obs["signals"],
    )
    return verdict.value, reasons


FUNCS = {
    "arm1": arm1_eval,
    "arm2": arm2_eval,
    "arm3": arm3_eval,
}


def main() -> None:
    arm = sys.argv[1]
    bundles_path = Path(sys.argv[2])
    bundles = json.loads(bundles_path.read_text(encoding="utf-8"))
    fn = FUNCS[arm]
    n_bundles = len(bundles)

    # G4 protocol: 20 warmup + 7 x 100 timed batches
    for _ in range(20):
        for b in bundles:
            fn(b)

    batch_per_call_us = []
    for _ in range(7):
        t0 = time.perf_counter_ns()
        for _ in range(100):
            for b in bundles:
                fn(b)
        dt_ns = time.perf_counter_ns() - t0
        batch_per_call_us.append((dt_ns / (100 * n_bundles)) / 1000.0)

    print("TIMING_JSON:" + json.dumps({"arm": arm, "n_bundles": n_bundles, "batch_per_call_us": batch_per_call_us}))


if __name__ == "__main__":
    main()
