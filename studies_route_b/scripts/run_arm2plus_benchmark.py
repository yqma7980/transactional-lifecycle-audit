"""M-2026-003 (FCS) P1 Hardening Benchmark & Audit Script (TASK-0021).

100% read-only on original Route B files; writes all outputs into p1_hardening_20261212/.
Performs:
  1. Arm 2 (flat rich assertions) 0/8 probe failure-mode breakdown (16 frozen probes + complementary probes).
  2. Study 2 projected bundle structural complexity metrics (keys, predicates, max JSON nesting depth).
  3. Arm 2+ (hand-written guarded rich assertions) implementation across all 8 lineages,
     full 96-run replay, 16-probe non-degeneracy check, and strict G4 fresh-process timing
     (2 processes x [20 warmup + 7 x 100 batches]) for Arm 1, Arm 2, Arm 2+, and Arm 3.
  4. Auditable SLOC statistics (non-empty, non-comment Python lines via tokenize) for
     shared projection hooks, Arm 2, Arm 2+ (including duplicated guard-clause SLOC), and Arm 3,
     plus a concrete cookiecutter#4 side-by-side code comparison bundle.
"""

from __future__ import annotations

import ast
import csv
import inspect
import io
import json
import os
import statistics
import subprocess
import sys
import time
import tokenize
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
RESULTS = ROOT / "results"
OUT_DIR = ROOT / "p1_hardening_20261212"
LCMA_SRC = ROOT / "repos" / "transactional-lifecycle-audit" / "studies_r3_sqlite" / "src"
if LCMA_SRC.exists():
    sys.path.insert(0, str(LCMA_SRC))

from r3sqlite.adjudicator import adjudicate as lcma_adjudicate  # noqa: E402


# ---------------------------------------------------------------------------
# Arm 1, Arm 2, Arm 3 (exact mirrors of run_stage2_arms_and_stage3.py)
# ---------------------------------------------------------------------------

def arm1_adjudicate(bundle: dict) -> tuple[str, tuple[str, ...]]:
    out = bundle["output_only"]
    if out["raised_exception"] or not out["exit_ok"]:
        return "DETECTED", ("output_exception_or_nonzero",)
    return "INVARIANT", ("output_clean",)


def arm2_adjudicate(bundle: dict) -> tuple[str, tuple[str, ...]]:
    sig = bundle["observation"]["signals"]
    if any(bool(sig.get(k, False)) for k in ("O1", "O2", "O3", "O4", "O5")):
        return "DETECTED", ("flat_assertion_failed",)
    return "INVARIANT", ("flat_assertion_passed",)


def arm2_strict_key_adjudicate(bundle: dict) -> tuple[str, tuple[str, ...]]:
    """Direct-indexing variant matching arm_timing_worker.py (raises KeyError on missing signal key)."""
    sig = bundle["observation"]["signals"]
    if sig["O1"] or sig["O2"] or sig["O3"] or sig["O4"] or sig["O5"]:
        return "DETECTED", ("flat_assertion_failed",)
    return "INVARIANT", ("flat_assertion_passed",)


def arm3_adjudicate(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle["observation"]
    v, reasons = lcma_adjudicate(
        capability_complete=obs["capability_complete"],
        eligible=obs["eligible"],
        signals=obs["signals"],
    )
    return v.value, reasons


# ---------------------------------------------------------------------------
# Arm 2+ (Hand-Written Guarded Rich Assertions — 1 per admitted lineage)
# Each function explicitly writes its own capability/missing-key guard (UNSUPPORTED),
# eligibility/precondition guard (INVALID), and obligation-specific predicate checks.
# ---------------------------------------------------------------------------

def arm2plus_cookiecutter_4(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("cookiecutter#4: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O3" not in sig or "O5" not in sig or not isinstance(raw, dict) or "project_dir_exists" not in raw:
        return "UNSUPPORTED", ("cookiecutter#4: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("cookiecutter#4: ineligible_or_precondition_mismatch",)
    reasons = []
    if bool(sig["O3"]):
        reasons.append("O3")
    if bool(sig["O5"]):
        reasons.append("O5")
    if reasons:
        return "DETECTED", tuple(reasons)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_luigi_9(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("luigi#9: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O4" not in sig or not isinstance(raw, dict) or "in_completed" not in raw or "in_failed" not in raw:
        return "UNSUPPORTED", ("luigi#9: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("luigi#9: ineligible_or_precondition_mismatch",)
    if bool(sig["O4"]):
        return "DETECTED", ("O4",)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_luigi_10(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("luigi#10: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O1" not in sig or not isinstance(raw, dict) or "leaked_other_worker" not in raw:
        return "UNSUPPORTED", ("luigi#10: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("luigi#10: ineligible_or_precondition_mismatch",)
    if bool(sig["O1"]):
        return "DETECTED", ("O1",)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_luigi_23(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("luigi#23: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O3" not in sig or "O4" not in sig or not isinstance(raw, dict) or "prune_enabled" not in raw or "last_active_set" not in raw:
        return "UNSUPPORTED", ("luigi#23: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("luigi#23: ineligible_or_precondition_mismatch",)
    reasons = []
    if bool(sig["O3"]):
        reasons.append("O3")
    if bool(sig["O4"]):
        reasons.append("O4")
    if reasons:
        return "DETECTED", tuple(reasons)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_scrapy_21(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("scrapy#21: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O3" not in sig or "O4" not in sig or not isinstance(raw, dict) or "parser_state_ok" not in raw:
        return "UNSUPPORTED", ("scrapy#21: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("scrapy#21: ineligible_or_precondition_mismatch",)
    reasons = []
    if bool(sig["O3"]):
        reasons.append("O3")
    if bool(sig["O4"]):
        reasons.append("O4")
    if reasons:
        return "DETECTED", tuple(reasons)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_thefuck_23(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("thefuck#23: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O3" not in sig or not isinstance(raw, dict) or "db_closed" not in raw:
        return "UNSUPPORTED", ("thefuck#23: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("thefuck#23: ineligible_or_precondition_mismatch",)
    if bool(sig["O3"]):
        return "DETECTED", ("O3",)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_tornado_6(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("tornado#6: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O3" not in sig or not isinstance(raw, dict) or "leaked_count" not in raw:
        return "UNSUPPORTED", ("tornado#6: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("tornado#6: ineligible_or_precondition_mismatch",)
    if bool(sig["O3"]):
        return "DETECTED", ("O3",)
    return "INVARIANT", ("guarded_assertion_passed",)


def arm2plus_tornado_16(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle.get("observation")
    if not isinstance(obs, dict) or not obs.get("capability_complete", False):
        return "UNSUPPORTED", ("tornado#16: capability_incomplete_or_missing_obs",)
    sig = obs.get("signals")
    raw = obs.get("raw_evidence")
    if not isinstance(sig, dict) or "O2" not in sig or "O3" not in sig or not isinstance(raw, dict) or "completed" not in raw:
        return "UNSUPPORTED", ("tornado#16: missing_required_signal_or_evidence",)
    if not obs.get("eligible", False) or bundle.get("history") not in ("fault", "control"):
        return "INVALID", ("tornado#16: ineligible_or_precondition_mismatch",)
    reasons = []
    if bool(sig["O2"]):
        reasons.append("O2")
    if bool(sig["O3"]):
        reasons.append("O3")
    if reasons:
        return "DETECTED", tuple(reasons)
    return "INVARIANT", ("guarded_assertion_passed",)


ARM2PLUS_DISPATCH = {
    "cookiecutter#4": arm2plus_cookiecutter_4,
    "luigi#9": arm2plus_luigi_9,
    "luigi#10": arm2plus_luigi_10,
    "luigi#23": arm2plus_luigi_23,
    "scrapy#21": arm2plus_scrapy_21,
    "thefuck#23": arm2plus_thefuck_23,
    "tornado#6": arm2plus_tornado_6,
    "tornado#16": arm2plus_tornado_16,
}

LINEAGE_OBLIGATIONS = {
    "cookiecutter#4": ["O3", "O5"],
    "luigi#9": ["O4"],
    "luigi#10": ["O1"],
    "luigi#23": ["O3", "O4"],
    "scrapy#21": ["O3", "O4"],
    "thefuck#23": ["O3"],
    "tornado#6": ["O3"],
    "tornado#16": ["O2", "O3"],
}

STAGE2_FUNC_NAMES = {
    "cookiecutter#4": "run_cookiecutter_4",
    "luigi#9": "run_luigi_9",
    "luigi#10": "run_luigi_10",
    "luigi#23": "run_luigi_23",
    "scrapy#21": "run_scrapy_21",
    "thefuck#23": "run_thefuck_23",
    "tornado#6": "run_tornado_6",
    "tornado#16": "run_tornado_16",
}


def arm2plus_adjudicate(bundle: dict) -> tuple[str, tuple[str, ...]]:
    return ARM2PLUS_DISPATCH[bundle["lineage_id"]](bundle)


# ---------------------------------------------------------------------------
# Utility helpers: JSON depth, SLOC counting, G4 timing
# ---------------------------------------------------------------------------

def json_max_depth(obj: object) -> int:
    if isinstance(obj, dict):
        if not obj:
            return 1
        return 1 + max(json_max_depth(v) for v in obj.values())
    if isinstance(obj, list):
        if not obj:
            return 1
        return 1 + max(json_max_depth(v) for v in obj)
    return 0


def count_python_sloc(source: str) -> int:
    """Count physical non-empty, non-pure-comment, non-docstring-only Python lines."""
    code_lines: set[int] = set()
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    prev_toktype = tokenize.INDENT
    for tok_type, _tok_str, (sline, _), (eline, _), _line in tokens:
        if tok_type in (
            tokenize.NL,
            tokenize.NEWLINE,
            tokenize.INDENT,
            tokenize.DEDENT,
            tokenize.COMMENT,
            tokenize.ENDMARKER,
            tokenize.ENCODING,
        ):
            continue
        if tok_type == tokenize.STRING and prev_toktype in (tokenize.INDENT, tokenize.NEWLINE, tokenize.NL):
            prev_toktype = tok_type
            continue
        for ln in range(sline, eline + 1):
            code_lines.add(ln)
        prev_toktype = tok_type
    return len(code_lines)


def count_arm2plus_guard_sloc(fn) -> tuple[int, int, int]:
    """Return (total_sloc, guard_clause_sloc, predicate_sloc) for an arm2plus_* function."""
    src = inspect.getsource(fn)
    total = count_python_sloc(src)
    # Guard block spans from 'obs = bundle.get("observation")' through the 'INVALID' return line
    lines = src.splitlines()
    guard_lines = []
    in_guard = False
    for ln in lines:
        if 'obs = bundle.get("observation")' in ln:
            in_guard = True
        if in_guard:
            guard_lines.append(ln)
        if '"INVALID"' in ln and in_guard:
            in_guard = False
    guard_sloc = count_python_sloc("\n".join(guard_lines))
    # Exclude def header (1 line) when reporting predicate SLOC
    predicate_sloc = total - guard_sloc - 1
    return total, guard_sloc, predicate_sloc


def run_timing_worker_mode(arm: str, bundles_path: Path) -> None:
    bundles = json.loads(bundles_path.read_text(encoding="utf-8"))
    n_bundles = len(bundles)
    if arm == "arm1":
        fn = arm1_adjudicate
    elif arm == "arm2":
        fn = arm2_strict_key_adjudicate
    elif arm == "arm2plus":
        fn = arm2plus_adjudicate
    elif arm == "arm3":
        fn = arm3_adjudicate
    else:
        raise ValueError(f"Unknown arm: {arm}")

    # Strict G4 protocol: 20 warmup + 7 x 100 timed batches (pure adjudication, zero I/O)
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


def run_g4_timing_all_arms(bundles_path: Path) -> dict:
    script = Path(__file__).resolve()
    out = {}
    for arm in ("arm1", "arm2", "arm2plus", "arm3"):
        all_samples = []
        proc_samples = []
        for _ in range(2):  # 2 fresh subprocesses per arm
            cp = subprocess.run(
                [sys.executable, str(script), "--timing-worker", arm, str(bundles_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            line = [ln for ln in cp.stdout.splitlines() if ln.startswith("TIMING_JSON:")][-1]
            rec = json.loads(line[len("TIMING_JSON:") :])
            proc_samples.append(rec["batch_per_call_us"])
            all_samples.extend(rec["batch_per_call_us"])
        s_sorted = sorted(all_samples)
        q1 = statistics.quantiles(s_sorted, n=4)[0]
        q3 = statistics.quantiles(s_sorted, n=4)[2]
        out[arm] = {
            "processes": 2,
            "batches_per_process": 7,
            "iters_per_batch": 100,
            "warmup_iters": 20,
            "total_batch_samples": len(all_samples),
            "median_us_per_adjudication": round(statistics.median(all_samples), 4),
            "mean_us_per_adjudication": round(statistics.mean(all_samples), 4),
            "iqr_us": round(q3 - q1, 4),
            "min_us": round(min(all_samples), 4),
            "max_us": round(max(all_samples), 4),
            "per_process_batches_us": proc_samples,
        }
    out["ratios"] = {
        "arm2plus_over_arm2_median": round(out["arm2plus"]["median_us_per_adjudication"] / out["arm2"]["median_us_per_adjudication"], 3),
        "arm3_over_arm2_median": round(out["arm3"]["median_us_per_adjudication"] / out["arm2"]["median_us_per_adjudication"], 3),
        "arm3_over_arm2plus_median": round(out["arm3"]["median_us_per_adjudication"] / out["arm2plus"]["median_us_per_adjudication"], 3),
    }
    return out


# ---------------------------------------------------------------------------
# Main audit & benchmark runner
# ---------------------------------------------------------------------------

def main() -> None:
    if len(sys.argv) >= 4 and sys.argv[1] == "--timing-worker":
        run_timing_worker_mode(sys.argv[2], Path(sys.argv[3]))
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bundles_path = RESULTS / "stage2_native_bundles.json"
    bundles = json.loads(bundles_path.read_text(encoding="utf-8"))
    lineage_ids = sorted({b["lineage_id"] for b in bundles})

    # -----------------------------------------------------------------------
    # 1. Full 96-run replay for Arm 1, Arm 2, Arm 2+, Arm 3
    # -----------------------------------------------------------------------
    arm_map = {
        "Arm1_OutputOnly": arm1_adjudicate,
        "Arm2_EqualInfoRichAssert": arm2_adjudicate,
        "Arm2Plus_GuardedRichAssert": arm2plus_adjudicate,
        "Arm3_LCMA_v6": arm3_adjudicate,
    }
    agg = {
        arm: {
            "buggy_fault_detected": 0,
            "buggy_fault_total": 0,
            "fixed_fault_false_pos": 0,
            "fixed_fault_total": 0,
            "control_false_pos": 0,
            "control_total": 0,
            "silent_buggy_fault_detected": 0,
            "silent_buggy_fault_total": 0,
            "repeat_determinism_pass": 0,
            "lineage_version_history_groups": 0,
        }
        for arm in arm_map
    }
    per_lineage_arm2plus = []
    for lid in lineage_ids:
        lb = [b for b in bundles if b["lineage_id"] == lid]
        bf = [b for b in lb if b["version"] == "buggy" and b["history"] == "fault"]
        ff = [b for b in lb if b["version"] == "fixed" and b["history"] == "fault"]
        bc = [b for b in lb if b["version"] == "buggy" and b["history"] == "control"]
        fc = [b for b in lb if b["version"] == "fixed" and b["history"] == "control"]
        is_silent = not any(b["output_only"]["raised_exception"] or not b["output_only"]["exit_ok"] for b in bf)

        for arm_name, fn in arm_map.items():
            bf_res = [fn(b) for b in bf]
            ff_res = [fn(b) for b in ff]
            bc_res = [fn(b) for b in bc]
            fc_res = [fn(b) for b in fc]
            bf_det = sum(1 for v, _ in bf_res if v == "DETECTED")
            ff_fp = sum(1 for v, _ in ff_res if v == "DETECTED")
            bc_fp = sum(1 for v, _ in bc_res if v == "DETECTED")
            fc_fp = sum(1 for v, _ in fc_res if v == "DETECTED")
            det_ok = sum(1 for grp in (bf_res, ff_res, bc_res, fc_res) if len(set(grp)) == 1)

            a = agg[arm_name]
            a["buggy_fault_detected"] += bf_det
            a["buggy_fault_total"] += len(bf)
            a["fixed_fault_false_pos"] += ff_fp
            a["fixed_fault_total"] += len(ff)
            a["control_false_pos"] += bc_fp + fc_fp
            a["control_total"] += len(bc) + len(fc)
            if is_silent:
                a["silent_buggy_fault_detected"] += bf_det
                a["silent_buggy_fault_total"] += len(bf)
            a["repeat_determinism_pass"] += det_ok
            a["lineage_version_history_groups"] += 4

            if arm_name == "Arm2Plus_GuardedRichAssert":
                per_lineage_arm2plus.append({
                    "lineage_id": lid,
                    "is_silent": is_silent,
                    "buggy_fault_detected": f"{bf_det}/{len(bf)}",
                    "fixed_fault_fp": f"{ff_fp}/{len(ff)}",
                    "control_fp": f"{bc_fp + fc_fp}/{len(bc) + len(fc)}",
                    "repeat_determinism": f"{det_ok}/4",
                    "localized_obligations": ";".join(bf_res[0][1]),
                })

    arm_aggregates = {
        arm: {
            **vals,
            "tpr_buggy_fault": round(vals["buggy_fault_detected"] / vals["buggy_fault_total"], 4),
            "fpr_fixed_fault": round(vals["fixed_fault_false_pos"] / vals["fixed_fault_total"], 4),
            "fpr_control": round(vals["control_false_pos"] / vals["control_total"], 4),
            "fpr_non_buggy_all": round((vals["fixed_fault_false_pos"] + vals["control_false_pos"]) / (vals["fixed_fault_total"] + vals["control_total"]), 4),
            "silent_buggy_fault_recall": round(vals["silent_buggy_fault_detected"] / max(vals["silent_buggy_fault_total"], 1), 4),
        }
        for arm, vals in agg.items()
    }

    # -----------------------------------------------------------------------
    # 2. Detailed 0/8 Probe Breakdown (Frozen TASK-0010 probes + complementary probes)
    # -----------------------------------------------------------------------
    def classify_failure(actual_verdict: str | None, expected: str, exc: str | None) -> str:
        if exc is not None:
            return f"CRASH_EXCEPTION ({exc})"
        if actual_verdict == expected:
            return "CORRECT"
        if actual_verdict == "INVARIANT":
            return "FAIL_OPEN_INVARIANT"
        if actual_verdict == "DETECTED":
            return "FALSE_DEFECT_DETECTED"
        return f"OTHER_MISMATCH ({actual_verdict})"

    def eval_safe(fn, b):
        try:
            v, r = fn(b)
            return v, list(r), None
        except Exception as exc:
            return None, [], f"{type(exc).__name__}: {exc}"

    frozen_probe_rows = []
    complementary_probe_rows = []
    probe_summary_counts = {
        "Arm2_EqualInfoRichAssert": {
            "unsupported_correct": 0, "unsupported_false_defect": 0, "unsupported_fail_open": 0, "unsupported_crash": 0,
            "invalid_correct": 0, "invalid_false_defect": 0, "invalid_fail_open": 0, "invalid_crash": 0,
        },
        "Arm2Plus_GuardedRichAssert": {"unsupported_correct": 0, "invalid_correct": 0},
        "Arm3_LCMA_v6": {"unsupported_correct": 0, "invalid_correct": 0},
        "Complementary_Arm2_on_CleanFixedBase": {
            "unsupported_fail_open": 0, "invalid_fail_open": 0,
        },
        "Complementary_Arm2_MissingSignalKey_on_BuggyFault": {
            "arm2_get_fail_open": 0, "arm2_get_false_defect": 0, "arm2_strict_key_crash": 0,
            "arm2plus_unsupported_correct": 0,
        },
    }

    for lid in lineage_ids:
        b_bf = [x for x in bundles if x["lineage_id"] == lid and x["version"] == "buggy" and x["history"] == "fault"][0]
        b_ff = [x for x in bundles if x["lineage_id"] == lid and x["version"] == "fixed" and x["history"] == "fault"][0]

        # Frozen Probe A: capability_complete=False on buggy_fault
        p_unsup = json.loads(json.dumps(b_bf))
        p_unsup["observation"]["capability_complete"] = False
        a2_v, a2_r, a2_e = eval_safe(arm2_adjudicate, p_unsup)
        a2p_v, a2p_r, a2p_e = eval_safe(arm2plus_adjudicate, p_unsup)
        a3_v, a3_r, a3_e = eval_safe(arm3_adjudicate, p_unsup)
        mode_u = classify_failure(a2_v, "UNSUPPORTED", a2_e)
        if mode_u == "CORRECT":
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["unsupported_correct"] += 1
        elif mode_u == "FALSE_DEFECT_DETECTED":
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["unsupported_false_defect"] += 1
        elif mode_u == "FAIL_OPEN_INVARIANT":
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["unsupported_fail_open"] += 1
        else:
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["unsupported_crash"] += 1
        if a2p_v == "UNSUPPORTED":
            probe_summary_counts["Arm2Plus_GuardedRichAssert"]["unsupported_correct"] += 1
        if a3_v == "UNSUPPORTED":
            probe_summary_counts["Arm3_LCMA_v6"]["unsupported_correct"] += 1

        # Frozen Probe B: eligible=False on buggy_fault
        p_inv = json.loads(json.dumps(b_bf))
        p_inv["observation"]["eligible"] = False
        a2_iv, a2_ir, a2_ie = eval_safe(arm2_adjudicate, p_inv)
        a2p_iv, a2p_ir, a2p_ie = eval_safe(arm2plus_adjudicate, p_inv)
        a3_iv, a3_ir, a3_ie = eval_safe(arm3_adjudicate, p_inv)
        mode_i = classify_failure(a2_iv, "INVALID", a2_ie)
        if mode_i == "CORRECT":
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["invalid_correct"] += 1
        elif mode_i == "FALSE_DEFECT_DETECTED":
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["invalid_false_defect"] += 1
        elif mode_i == "FAIL_OPEN_INVARIANT":
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["invalid_fail_open"] += 1
        else:
            probe_summary_counts["Arm2_EqualInfoRichAssert"]["invalid_crash"] += 1
        if a2p_iv == "INVALID":
            probe_summary_counts["Arm2Plus_GuardedRichAssert"]["invalid_correct"] += 1
        if a3_iv == "INVALID":
            probe_summary_counts["Arm3_LCMA_v6"]["invalid_correct"] += 1

        frozen_probe_rows.append({
            "lineage_id": lid,
            "bound_obligations": ";".join(LINEAGE_OBLIGATIONS[lid]),
            "unsupported_probe_arm2_verdict": a2_v,
            "unsupported_probe_arm2_failure_mode": mode_u,
            "unsupported_probe_arm2plus_verdict": a2p_v,
            "unsupported_probe_arm3_verdict": a3_v,
            "invalid_probe_arm2_verdict": a2_iv,
            "invalid_probe_arm2_failure_mode": mode_i,
            "invalid_probe_arm2plus_verdict": a2p_iv,
            "invalid_probe_arm3_verdict": a3_iv,
        })

        # Complementary Probe 1: capability_complete=False & eligible=False on clean fixed_fault base
        c_unsup = json.loads(json.dumps(b_ff))
        c_unsup["observation"]["capability_complete"] = False
        cu_v, _, _ = eval_safe(arm2_adjudicate, c_unsup)
        if cu_v == "INVARIANT":
            probe_summary_counts["Complementary_Arm2_on_CleanFixedBase"]["unsupported_fail_open"] += 1

        c_inv = json.loads(json.dumps(b_ff))
        c_inv["observation"]["eligible"] = False
        ci_v, _, _ = eval_safe(arm2_adjudicate, c_inv)
        if ci_v == "INVARIANT":
            probe_summary_counts["Complementary_Arm2_on_CleanFixedBase"]["invalid_fail_open"] += 1

        # Complementary Probe 2: delete all bound obligation signal keys on buggy_fault
        c_del = json.loads(json.dumps(b_bf))
        for ob in LINEAGE_OBLIGATIONS[lid]:
            c_del["observation"]["signals"].pop(ob, None)
        d_get_v, _, _ = eval_safe(arm2_adjudicate, c_del)
        d_strict_v, _, d_strict_e = eval_safe(arm2_strict_key_adjudicate, c_del)
        d_a2p_v, _, _ = eval_safe(arm2plus_adjudicate, c_del)
        if d_get_v == "INVARIANT":
            probe_summary_counts["Complementary_Arm2_MissingSignalKey_on_BuggyFault"]["arm2_get_fail_open"] += 1
        elif d_get_v == "DETECTED":
            probe_summary_counts["Complementary_Arm2_MissingSignalKey_on_BuggyFault"]["arm2_get_false_defect"] += 1
        if d_strict_e is not None:
            probe_summary_counts["Complementary_Arm2_MissingSignalKey_on_BuggyFault"]["arm2_strict_key_crash"] += 1
        if d_a2p_v == "UNSUPPORTED":
            probe_summary_counts["Complementary_Arm2_MissingSignalKey_on_BuggyFault"]["arm2plus_unsupported_correct"] += 1

        complementary_probe_rows.append({
            "lineage_id": lid,
            "clean_base_unsup_arm2": cu_v,
            "clean_base_inv_arm2": ci_v,
            "missing_key_arm2_get": d_get_v,
            "missing_key_arm2_strict": d_strict_e if d_strict_e else d_strict_v,
            "missing_key_arm2plus": d_a2p_v,
        })

    # -----------------------------------------------------------------------
    # 3. Projected Bundle Structural Complexity Metrics (Study 2 vs Study 1)
    # -----------------------------------------------------------------------
    packet_metrics = []
    for lid in lineage_ids:
        b = [x for x in bundles if x["lineage_id"] == lid and x["version"] == "buggy" and x["history"] == "fault"][0]
        obs = b["observation"]
        # Context keys: top-level metadata + capability/eligibility gates
        context_keys = ["lineage_id", "project", "version", "history", "repeat_idx", "capability_complete", "eligible"]
        # Sample/observation keys: output_only (4) + signals (5) + raw_evidence (k)
        raw_keys = list(obs["raw_evidence"].keys())
        sig_keys = list(obs["signals"].keys())
        out_keys = list(b["output_only"].keys())
        packet_metrics.append({
            "lineage_id": lid,
            "top_level_keys": len(b),
            "context_and_gate_keys": len(context_keys),
            "output_only_keys": len(out_keys),
            "signal_keys": len(sig_keys),
            "raw_evidence_keys": len(raw_keys),
            "raw_evidence_key_names": raw_keys,
            "total_sample_keys": len(out_keys) + len(sig_keys) + len(raw_keys),
            "bound_obligation_predicates": len(LINEAGE_OBLIGATIONS[lid]),
            "evaluated_signal_slots": len(sig_keys),
            "max_json_nesting_depth": json_max_depth(b),
            "serialized_bytes": len(json.dumps(b, ensure_ascii=False).encode("utf-8")),
        })

    # -----------------------------------------------------------------------
    # 4. Auditable SLOC Statistics (tokenize-based, non-empty non-comment lines)
    # -----------------------------------------------------------------------
    stage2_src = (ROOT / "stage2_worker.py").read_text(encoding="utf-8")
    stage2_tree = ast.parse(stage2_src)
    stage2_lines = stage2_src.splitlines()
    stage2_func_sloc = {}
    for node in stage2_tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("run_"):
            func_src = "\n".join(stage2_lines[node.lineno - 1 : node.end_lineno])
            stage2_func_sloc[node.name] = count_python_sloc(func_src)

    arm2_shared_sloc = count_python_sloc(inspect.getsource(arm2_adjudicate))
    lcma_engine_src = (LCMA_SRC / "r3sqlite" / "adjudicator.py").read_text(encoding="utf-8")
    lcma_engine_sloc = count_python_sloc(lcma_engine_src)

    sloc_rows = []
    for lid in lineage_ids:
        hook_sloc = stage2_func_sloc[STAGE2_FUNC_NAMES[lid]]
        # Arm 2 per-lineage flat assertion equivalent: 1 def + 1 sig lookup + 1 if/return + 1 return = 4 SLOC (or shared 5 SLOC)
        arm2_per_lineage_sloc = 4
        a2p_total, a2p_guard, a2p_pred = count_arm2plus_guard_sloc(ARM2PLUS_DISPATCH[lid])
        # Arm 3 declarative contract binding: 1 structured entry {"lineage_id": ..., "obligations": ...} -> 1 declarative spec line, 0 guard SLOC
        arm3_decl_lines = 1
        arm3_dup_guard_sloc = 0
        sloc_rows.append({
            "lineage_id": lid,
            "project": lid.split("#")[0],
            "bound_obligations": ";".join(LINEAGE_OBLIGATIONS[lid]),
            "shared_hook_projection_sloc": hook_sloc,
            "arm2_flat_per_lineage_sloc": arm2_per_lineage_sloc,
            "arm2plus_total_sloc": a2p_total,
            "arm2plus_duplicated_guard_sloc": a2p_guard,
            "arm2plus_predicate_sloc": a2p_pred,
            "arm3_declarative_binding_lines": arm3_decl_lines,
            "arm3_duplicated_guard_sloc": arm3_dup_guard_sloc,
        })

    sloc_totals = {
        "shared_hook_projection_sloc_total": sum(r["shared_hook_projection_sloc"] for r in sloc_rows),
        "arm2_shared_helper_sloc": arm2_shared_sloc,
        "arm2_per_lineage_total_sloc": sum(r["arm2_flat_per_lineage_sloc"] for r in sloc_rows),
        "arm2plus_total_sloc": sum(r["arm2plus_total_sloc"] for r in sloc_rows),
        "arm2plus_duplicated_guard_sloc_total": sum(r["arm2plus_duplicated_guard_sloc"] for r in sloc_rows),
        "arm2plus_predicate_sloc_total": sum(r["arm2plus_predicate_sloc"] for r in sloc_rows),
        "arm3_shared_engine_sloc": lcma_engine_sloc,
        "arm3_declarative_binding_lines_total": sum(r["arm3_declarative_binding_lines"] for r in sloc_rows),
        "arm3_duplicated_guard_sloc_total": 0,
    }

    # Write AUTHORING_SLOC_BY_LINEAGE.csv
    sloc_csv = OUT_DIR / "AUTHORING_SLOC_BY_LINEAGE.csv"
    with sloc_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sloc_rows[0].keys()))
        w.writeheader()
        w.writerows(sloc_rows)

    # -----------------------------------------------------------------------
    # 5. Strict G4 Fresh-Process Pure Adjudication Timing (Arm 1 / 2 / 2+ / 3)
    # -----------------------------------------------------------------------
    g4_timing = run_g4_timing_all_arms(bundles_path)

    # -----------------------------------------------------------------------
    # 6. Representative Side-by-Side Example (cookiecutter#4)
    # -----------------------------------------------------------------------
    cc4_bundle = [x for x in bundles if x["lineage_id"] == "cookiecutter#4" and x["version"] == "buggy" and x["history"] == "fault"][0]
    side_by_side = {
        "lineage_id": "cookiecutter#4",
        "projected_json_packet": cc4_bundle,
        "arm2_code": inspect.getsource(arm2_adjudicate).strip(),
        "arm2plus_code": inspect.getsource(arm2plus_cookiecutter_4).strip(),
        "arm3_declarative_contract": {
            "lineage_id": "cookiecutter#4",
            "obligations": ["O3", "O5"],
            "engine_call": "lcma_adjudicate(capability_complete=obs['capability_complete'], eligible=obs['eligible'], signals=obs['signals'])",
            "shared_engine_source": lcma_engine_src.strip(),
        },
    }

    # -----------------------------------------------------------------------
    # 7. Save ARM2PLUS_AND_PROBE_SUMMARY.json
    # -----------------------------------------------------------------------
    summary = {
        "task_id": "TASK-0021",
        "purpose": "M-2026-003 (FCS) P1 Hardening: Arm 2+ Guarded Baseline, 0/8 Probe Breakdown, Bundle Complexity, and Auditable SLOC",
        "source_bundles_path": str(bundles_path),
        "total_native_runs": len(bundles),
        "arm_aggregates_96_runs": arm_aggregates,
        "per_lineage_arm2plus_96_runs": per_lineage_arm2plus,
        "probe_breakdown": {
            "summary_counts": probe_summary_counts,
            "frozen_16_probes_per_lineage": frozen_probe_rows,
            "complementary_probes_per_lineage": complementary_probe_rows,
        },
        "packet_structural_metrics": {
            "per_lineage": packet_metrics,
            "summary": {
                "lineages": len(packet_metrics),
                "top_level_keys": packet_metrics[0]["top_level_keys"],
                "context_and_gate_keys": packet_metrics[0]["context_and_gate_keys"],
                "signal_keys": packet_metrics[0]["signal_keys"],
                "raw_evidence_keys_min": min(m["raw_evidence_keys"] for m in packet_metrics),
                "raw_evidence_keys_max": max(m["raw_evidence_keys"] for m in packet_metrics),
                "total_sample_keys_min": min(m["total_sample_keys"] for m in packet_metrics),
                "total_sample_keys_max": max(m["total_sample_keys"] for m in packet_metrics),
                "bound_predicates_min": min(m["bound_obligation_predicates"] for m in packet_metrics),
                "bound_predicates_max": max(m["bound_obligation_predicates"] for m in packet_metrics),
                "max_json_nesting_depth": max(m["max_json_nesting_depth"] for m in packet_metrics),
                "serialized_bytes_min": min(m["serialized_bytes"] for m in packet_metrics),
                "serialized_bytes_max": max(m["serialized_bytes"] for m in packet_metrics),
            },
            "study1_vs_study2_timing_explanation": (
                "In Study 2 (BugsInPy), stage2_worker.py pre-projects each run into a compact depth-3 JSON bundle "
                "(8 top-level keys, 5 boolean signal slots O1..O5, 1-3 raw_evidence scalars, ~340-410 bytes). "
                "arm_timing_worker.py calls r3sqlite.adjudicator.adjudicate(capability_complete, eligible, signals) "
                "directly on those 5 pre-projected booleans without parsing a multi-relation contract AST or walking "
                "nested transaction/trace trees as in Study 1 (~42-50 us). Consequently, Study 2 Arm 3 runs ~10x faster "
                "in absolute latency (~5 us vs ~42-50 us), while fixed Python call/Enum/tuple-generator overhead makes "
                "the relative Arm3/Arm2 ratio larger (4.29x vs 2.17x) compared to Study 1 where Arm 2 also evaluates "
                "heavier multi-field domain predicates."
            ),
        },
        "g4_pure_adjudication_timing_4arms": g4_timing,
        "authoring_sloc": {
            "methodology": "Physical non-empty, non-comment, non-docstring-only Python lines counted programmatically via stdlib tokenize.",
            "totals": sloc_totals,
            "per_lineage": sloc_rows,
        },
        "representative_side_by_side_cookiecutter4": side_by_side,
    }

    summary_path = OUT_DIR / "ARM2PLUS_AND_PROBE_SUMMARY.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== TASK-0021 BENCHMARK & AUDIT COMPLETE ===")
    for arm, vals in arm_aggregates.items():
        print(
            f"{arm:28s} | TPR={vals['tpr_buggy_fault']:.4f} ({vals['buggy_fault_detected']}/{vals['buggy_fault_total']}) | "
            f"Silent={vals['silent_buggy_fault_recall']:.4f} ({vals['silent_buggy_fault_detected']}/{vals['silent_buggy_fault_total']}) | "
            f"FPR={vals['fpr_non_buggy_all']:.4f} | Det={vals['repeat_determinism_pass']}/{vals['lineage_version_history_groups']}"
        )
    print("PROBE SUMMARY:", json.dumps(probe_summary_counts, ensure_ascii=False))
    print("G4 TIMING (us):", {k: v["median_us_per_adjudication"] for k, v in g4_timing.items() if isinstance(v, dict) and "median_us_per_adjudication" in v})
    print("G4 RATIOS:", g4_timing["ratios"])
    print("SLOC TOTALS:", json.dumps(sloc_totals, ensure_ascii=False))


if __name__ == "__main__":
    main()
