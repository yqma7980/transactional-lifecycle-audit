"""Stage 2 Three-Arm Comparison + G4 Timing + Stage 3 Artifacts & SHA256 Manifest."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
RESULTS = ROOT / "results"
LCMA_SRC = ROOT / "repos" / "transactional-lifecycle-audit" / "studies_r3_sqlite" / "src"
sys.path.insert(0, str(LCMA_SRC))

from r3sqlite.adjudicator import adjudicate as lcma_adjudicate  # noqa: E402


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


def arm3_adjudicate(bundle: dict) -> tuple[str, tuple[str, ...]]:
    obs = bundle["observation"]
    v, reasons = lcma_adjudicate(
        capability_complete=obs["capability_complete"],
        eligible=obs["eligible"],
        signals=obs["signals"],
    )
    return v.value, reasons


def run_g4_timing(bundles_path: Path) -> dict:
    timing_script = ROOT / "arm_timing_worker.py"
    out = {}
    for arm in ("arm1", "arm2", "arm3"):
        all_samples = []
        proc_samples = []
        for _ in range(2):  # 2 fresh processes per arm
            cp = subprocess.run(
                [sys.executable, str(timing_script), arm, str(bundles_path)],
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
    out["arm3_over_arm2_median_ratio"] = round(
        out["arm3"]["median_us_per_adjudication"] / max(out["arm2"]["median_us_per_adjudication"], 1e-9),
        3,
    )
    return out


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    bundles_path = RESULTS / "stage2_native_bundles.json"
    bundles = json.loads(bundles_path.read_text(encoding="utf-8"))

    # Evaluate all 3 arms on identical bundles
    lineage_ids = sorted({b["lineage_id"] for b in bundles})
    arm_map = {
        "Arm1_OutputOnly": arm1_adjudicate,
        "Arm2_EqualInfoRichAssert": arm2_adjudicate,
        "Arm3_LCMA_v6": arm3_adjudicate,
    }

    table_rows = []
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

    for lid in lineage_ids:
        lb = [b for b in bundles if b["lineage_id"] == lid]
        proj = lb[0]["project"]
        coll_ms_list = [b["shared_collection_ns"] / 1e6 for b in lb]
        med_coll_ms = round(statistics.median(coll_ms_list), 3)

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

            det_groups = [bf_res, ff_res, bc_res, fc_res]
            det_ok = sum(1 for grp in det_groups if len(set(grp)) == 1)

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

            localized = ";".join(bf_res[0][1]) if bf_res[0][0] == "DETECTED" else ""
            table_rows.append(
                {
                    "lineage_id": lid,
                    "project": proj,
                    "arm": arm_name,
                    "is_silent_lifecycle_bug": is_silent,
                    "buggy_fault_detected": f"{bf_det}/{len(bf)}",
                    "fixed_fault_fp": f"{ff_fp}/{len(ff)}",
                    "buggy_control_fp": f"{bc_fp}/{len(bc)}",
                    "fixed_control_fp": f"{fc_fp}/{len(fc)}",
                    "tpr_buggy_fault": round(bf_det / len(bf), 4),
                    "fpr_non_buggy_or_control": round((ff_fp + bc_fp + fc_fp) / (len(ff) + len(bc) + len(fc)), 4),
                    "repeat_determinism": f"{det_ok}/4",
                    "primary_verdict_buggy_fault": bf_res[0][0],
                    "localized_obligations_or_reason": localized,
                    "shared_collection_median_ms": med_coll_ms,
                }
            )

    # Non-degeneracy 4-tier priority probe on the 8 lineages' buggy_fault observations
    probe_results = {"Arm2_EqualInfoRichAssert": {"unsupported_correct": 0, "invalid_correct": 0}, "Arm3_LCMA_v6": {"unsupported_correct": 0, "invalid_correct": 0}}
    for lid in lineage_ids:
        b = [x for x in bundles if x["lineage_id"] == lid and x["version"] == "buggy" and x["history"] == "fault"][0]
        # Perturbation A: capability_complete=False -> expected UNSUPPORTED
        b_unsup = json.loads(json.dumps(b))
        b_unsup["observation"]["capability_complete"] = False
        if arm2_adjudicate(b_unsup)[0] == "UNSUPPORTED":
            probe_results["Arm2_EqualInfoRichAssert"]["unsupported_correct"] += 1
        if arm3_adjudicate(b_unsup)[0] == "UNSUPPORTED":
            probe_results["Arm3_LCMA_v6"]["unsupported_correct"] += 1
        # Perturbation B: eligible=False -> expected INVALID
        b_inv = json.loads(json.dumps(b))
        b_inv["observation"]["eligible"] = False
        if arm2_adjudicate(b_inv)[0] == "INVALID":
            probe_results["Arm2_EqualInfoRichAssert"]["invalid_correct"] += 1
        if arm3_adjudicate(b_inv)[0] == "INVALID":
            probe_results["Arm3_LCMA_v6"]["invalid_correct"] += 1

    # G4 pure adjudication timing
    g4_timing = run_g4_timing(bundles_path)

    # Write ROUTEB_RESULTS_TABLE.csv
    table_csv = RESULTS / "ROUTEB_RESULTS_TABLE.csv"
    with table_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table_rows[0].keys()))
        w.writeheader()
        w.writerows(table_rows)

    # Read screening ledger counts
    with (RESULTS / "SCREENING_LEDGER.csv").open(encoding="utf-8") as fh:
        ledger_rows = list(csv.DictReader(fh))
    admitted = [r for r in ledger_rows if r["gate1_status"] == "PASS" and r["gate2_status"] == "PASS"]
    env_hold = [r for r in ledger_rows if r["gate1_status"] == "ENV_HOLD"]
    g2_hold = [r for r in ledger_rows if r["gate2_status"] == "CONTRACT_BINDING_HOLD"]
    no_kw = [r for r in ledger_rows if r["keyword_matched"] != "True"]

    admitted_by_proj = {}
    for r in admitted:
        admitted_by_proj[r["project"]] = admitted_by_proj.get(r["project"], 0) + 1

    # Shared collection timing summary
    all_coll_ms = [b["shared_collection_ns"] / 1e6 for b in bundles]

    summary = {
        "task_id": "TASK-0010",
        "route": "Route B — BugsInPy Cross-Project Lifecycle Contract Admission & 3-Arm Empirical Study",
        "provenance": {
            "bugsinpy_repo": "https://github.com/soarsmu/bugsinpy",
            "bugsinpy_commit": "11c5f1eea954a42132cfd06bf257766a7963e0fd",
            "lcma_repo": "https://github.com/yqma7980/transactional-lifecycle-audit",
            "lcma_tag": "v6.0.0",
            "lcma_commit": "3da104ca3dda1e89989430fbdfd0504141b001d6",
            "screen_script_sha256": sha256_file(ROOT / "screen_bugsinpy.py"),
        },
        "stage1_screening": {
            "excluded_projects": ["django", "celery"],
            "total_projects_scanned": len({r["project"] for r in ledger_rows}),
            "total_bugs_scanned": len(ledger_rows),
            "not_screened_no_keyword": len(no_kw),
            "keyword_matched_candidates": len(ledger_rows) - len(no_kw),
            "gate2_contract_binding_hold": len(g2_hold),
            "gate1_env_hold": len(env_hold),
            "gate1_env_hold_ids": [r["lineage_id"] for r in env_hold],
            "admitted_lineage_count": len(admitted),
            "admitted_project_count": len(admitted_by_proj),
            "admitted_by_project": admitted_by_proj,
            "admitted_lineages": [
                {"lineage_id": r["lineage_id"], "obligations": r["obligation_binding"]} for r in admitted
            ],
            "baseline_threshold_met": len(admitted_by_proj) >= 3 and len(admitted) >= 6,
        },
        "stage2_empirical_study": {
            "design": "8 admitted lineages x 2 versions (buggy, fixed) x 2 histories (fault, control) x 3 fresh subprocesses = 96 native runs",
            "total_native_runs": len(bundles),
            "shared_collection_time_ms": {
                "median_ms": round(statistics.median(all_coll_ms), 3),
                "mean_ms": round(statistics.mean(all_coll_ms), 3),
                "min_ms": round(min(all_coll_ms), 3),
                "max_ms": round(max(all_coll_ms), 3),
            },
            "arm_aggregates": {
                arm: {
                    **vals,
                    "tpr_buggy_fault": round(vals["buggy_fault_detected"] / vals["buggy_fault_total"], 4),
                    "fpr_fixed_fault": round(vals["fixed_fault_false_pos"] / vals["fixed_fault_total"], 4),
                    "fpr_control": round(vals["control_false_pos"] / vals["control_total"], 4),
                    "silent_buggy_fault_recall": round(
                        vals["silent_buggy_fault_detected"] / max(vals["silent_buggy_fault_total"], 1), 4
                    ),
                }
                for arm, vals in agg.items()
            },
            "non_degeneracy_4tier_probe": {
                "total_lineages_probed": len(lineage_ids),
                "results": probe_results,
            },
            "g4_pure_adjudication_timing": g4_timing,
        },
    }

    summary_path = RESULTS / "ROUTEB_SUMMARY.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write SHA256_MANIFEST.txt
    manifest_files = [
        ROOT / "screen_bugsinpy.py",
        ROOT / "update_screening_ledger.py",
        ROOT / "gate1_setup_and_verify.py",
        ROOT / "gate1_run_official_tests.py",
        ROOT / "stage2_worker.py",
        ROOT / "run_stage2_collection.py",
        ROOT / "arm_timing_worker.py",
        ROOT / "run_stage2_arms_and_stage3.py",
        RESULTS / "SCREENING_LEDGER.csv",
        RESULTS / "ROUTEB_RESULTS_TABLE.csv",
        RESULTS / "ROUTEB_SUMMARY.json",
        RESULTS / "stage2_native_bundles.json",
        RESULTS / "gate1_official_test_results.json",
    ]
    manifest_lines = []
    for p in manifest_files:
        if p.exists():
            rel = p.relative_to(ROOT).as_posix()
            manifest_lines.append(f"{sha256_file(p)}  {rel}")
    manifest_path = RESULTS / "SHA256_MANIFEST.txt"
    manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")

    print("=== STAGE 2 & 3 COMPLETE ===")
    for arm, vals in summary["stage2_empirical_study"]["arm_aggregates"].items():
        print(
            f"{arm:26s} | TPR={vals['tpr_buggy_fault']:.4f} ({vals['buggy_fault_detected']}/{vals['buggy_fault_total']}) | "
            f"SilentRecall={vals['silent_buggy_fault_recall']:.4f} ({vals['silent_buggy_fault_detected']}/{vals['silent_buggy_fault_total']}) | "
            f"FPR_fixed={vals['fpr_fixed_fault']:.4f} | FPR_ctrl={vals['fpr_control']:.4f}"
        )
    print("G4 TIMING (us/adjudication):", {k: v["median_us_per_adjudication"] for k, v in g4_timing.items() if isinstance(v, dict)})
    print("Arm3/Arm2 ratio:", g4_timing["arm3_over_arm2_median_ratio"])
    print("4-TIER PROBE:", probe_results)


if __name__ == "__main__":
    main()
