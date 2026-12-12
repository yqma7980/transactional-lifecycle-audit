"""Read-only SHA-256 and internal consistency verifier for studies_route_b."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    sums_lines = (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").strip().splitlines()
    checked = 0
    for ln in sums_lines:
        expected_hex, rel = ln.split("  ", 1)
        p = ROOT / rel
        assert p.is_file(), f"Missing archived file: {rel}"
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        assert actual == expected_hex, f"SHA-256 mismatch on {rel}"
        checked += 1

    routeb = json.loads((ROOT / "data" / "ROUTEB_SUMMARY.json").read_text(encoding="utf-8"))
    arm2p = json.loads((ROOT / "data" / "ARM2PLUS_AND_PROBE_SUMMARY.json").read_text(encoding="utf-8"))
    fn = json.loads((ROOT / "data" / "REGEX_FN_AUDIT_SUMMARY.json").read_text(encoding="utf-8"))

    assert routeb["stage1_screening"]["total_bugs_scanned"] == 501
    assert routeb["stage1_screening"]["admitted_lineage_count"] == 8
    assert arm2p["total_native_runs"] == 96
    assert arm2p["authoring_sloc"]["totals"]["arm2plus_duplicated_guard_sloc_total"] == 72
    assert fn["sample_size"] == 50 and fn["lifecycle_fn_candidates"] == 2

    print(json.dumps({"status": "PASS", "verified_files": checked}, indent=2))


if __name__ == "__main__":
    main()
