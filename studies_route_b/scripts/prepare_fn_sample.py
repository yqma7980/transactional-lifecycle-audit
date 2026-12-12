"""Reproduce the exact 501 / 50 / 451 BugsInPy partition and draw the preregistered
seed=20261212 n=50 random sample from the 451 unmatched bugs for manual FN audit.
"""
from __future__ import annotations

import csv
import json
import random
import re
import os
from pathlib import Path

BUGSINPY_ROOT = Path(os.environ.get("BUGSINPY_ROOT", "<UPSTREAM_BUGSINPY_CHECKOUT>"))
FCS_ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
LEDGER_50 = FCS_ROOT / "data" / "bugsinpy_routeb" / "SCREENING_LEDGER_50.csv"
OUT_QA = FCS_ROOT / "qa"

KEYWORDS = (
    "rollback",
    "restore",
    "reset",
    "revert",
    "cleanup",
    "close",
    "teardown",
    "cache",
    "state",
    "session",
    "commit",
    "flush",
    "transaction",
    "retry",
    "callback",
    "context",
)
KW_RE = re.compile(r"\b(" + "|".join(KEYWORDS) + r")\b", re.IGNORECASE)


def parse_bug_info(p: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def main() -> None:
    OUT_QA.mkdir(parents=True, exist_ok=True)
    with LEDGER_50.open(encoding="utf-8") as f:
        ledger_rows = list(csv.DictReader(f))
    ledger_ids = {r["lineage_id"] for r in ledger_rows}

    all_bugs: list[dict[str, object]] = []
    matched_ids: set[str] = set()
    unmatched: list[dict[str, object]] = []

    projects = sorted(
        d.name for d in (BUGSINPY_ROOT / "projects").iterdir() if d.is_dir()
    )
    assert len(projects) == 17, f"Expected 17 projects, got {len(projects)}"

    for proj in projects:
        bugs_dir = BUGSINPY_ROOT / "projects" / proj / "bugs"
        bug_dirs = sorted(
            (d for d in bugs_dir.iterdir() if d.is_dir() and d.name.isdigit()),
            key=lambda d: int(d.name),
        )
        for bd in bug_dirs:
            bid = int(bd.name)
            lid = f"{proj}#{bid}"
            info = parse_bug_info(bd / "bug.info")
            patch_txt = (bd / "bug_patch.txt").read_text(encoding="utf-8", errors="replace")
            run_test_cmd = (bd / "run_test.sh").read_text(encoding="utf-8", errors="replace").strip()
            test_file = info.get("test_file", "")
            # Check exact match criterion used in screen_bugsinpy
            text_patch_and_test = patch_txt + "\n" + run_test_cmd + "\n" + test_file
            hits = sorted({m.group(1).lower() for m in KW_RE.finditer(text_patch_and_test)})
            rec = {
                "lineage_id": lid,
                "project": proj,
                "bug_id": bid,
                "test_file": test_file,
                "run_test_cmd": run_test_cmd,
                "patch_txt": patch_txt,
                "hits": hits,
            }
            all_bugs.append(rec)
            if hits:
                matched_ids.add(lid)
            else:
                unmatched.append(rec)

    diff_extra = sorted(matched_ids - ledger_ids)
    diff_missing = sorted(ledger_ids - matched_ids)
    print(f"Total bugs: {len(all_bugs)}, matched: {len(matched_ids)}, unmatched: {len(unmatched)}")
    print(f"Diff vs ledger50 -> extra={diff_extra}, missing={diff_missing}")

    # Partition strictly using ledger_ids complement
    complement = sorted(
        [b for b in all_bugs if b["lineage_id"] not in ledger_ids],
        key=lambda r: (str(r["project"]), int(r["bug_id"])),
    )
    assert len(all_bugs) == 501
    assert len(complement) == 451

    rng = random.Random(20261212)
    sample50 = rng.sample(complement, 50)
    sample50.sort(key=lambda r: (str(r["project"]), int(r["bug_id"])))

    dossier_lines: list[str] = []
    manifest: list[dict[str, object]] = []
    for i, rec in enumerate(sample50, 1):
        patch_preview = "\n".join(str(rec["patch_txt"]).splitlines()[:85])
        dossier_lines.append(
            f"=== [{i:02d}/50] {rec['lineage_id']} ===\n"
            f"test_file: {rec['test_file']}\n"
            f"run_test:  {rec['run_test_cmd']}\n"
            f"patch (first 85 lines):\n{patch_preview}\n"
        )
        manifest.append(
            {
                "sample_idx": i,
                "lineage_id": rec["lineage_id"],
                "project": rec["project"],
                "bug_id": rec["bug_id"],
                "test_file": rec["test_file"],
                "run_test_cmd": rec["run_test_cmd"],
                "patch_lines": len(str(rec["patch_txt"]).splitlines()),
            }
        )

    (OUT_QA / "regex_fn_sample_50_dossier.txt").write_text(
        "\n".join(dossier_lines), encoding="utf-8"
    )
    (OUT_QA / "regex_fn_sample_50_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print("Wrote dossier and manifest for n=50 sample.")


if __name__ == "__main__":
    main()
