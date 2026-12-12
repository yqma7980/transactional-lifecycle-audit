"""Pre-registered BugsInPy screening script (TASK-0010 Stage 1).

Scans all non-Django / non-Celery projects in official BugsInPy (493 bugs across 17 projects)
using the pre-locked keyword regex and writes SCREENING_LEDGER.csv in deterministic order.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
BUGSINPY_DIR = ROOT / "repos" / "bugsinpy" / "projects"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

EXCLUDED_PROJECTS = {"django", "celery"}
KEYWORDS_PATTERN = re.compile(
    r"\b(rollback|restore|reset|revert|cleanup|close|teardown|cache|state|session|commit|flush|transaction|retry|callback|context)\b",
    re.IGNORECASE,
)


def parse_kv_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def main() -> None:
    rows: list[dict[str, object]] = []
    project_counts: dict[str, dict[str, int]] = {}

    projects = sorted(p for p in BUGSINPY_DIR.iterdir() if p.is_dir())
    total_bugs = 0
    matched_bugs = 0

    for proj_dir in projects:
        proj_name = proj_dir.name
        if proj_name.lower() in EXCLUDED_PROJECTS:
            continue
        proj_info = parse_kv_file(proj_dir / "project.info")
        bugs_dir = proj_dir / "bugs"
        if not bugs_dir.exists():
            continue

        bug_dirs = sorted(
            [b for b in bugs_dir.iterdir() if b.is_dir() and b.name.isdigit()],
            key=lambda p: int(p.name),
        )
        proj_total = 0
        proj_matched = 0

        for bdir in bug_dirs:
            bug_id = int(bdir.name)
            total_bugs += 1
            proj_total += 1
            binfo = parse_kv_file(bdir / "bug.info")
            patch_path = bdir / "bug_patch.txt"
            test_sh_path = bdir / "run_test.sh"

            patch_txt = patch_path.read_text(encoding="utf-8", errors="replace") if patch_path.exists() else ""
            test_sh_txt = test_sh_path.read_text(encoding="utf-8", errors="replace") if test_sh_path.exists() else ""
            combined = f"{patch_txt}\n{test_sh_txt}\n{binfo.get('test_file', '')}"

            hits = sorted({m.group(1).lower() for m in KEYWORDS_PATTERN.finditer(combined)})
            patch_hits = sorted({m.group(1).lower() for m in KEYWORDS_PATTERN.finditer(patch_txt)})
            hit_count_total = len(KEYWORDS_PATTERN.findall(patch_txt))
            keyword_matched = len(hits) > 0
            if keyword_matched:
                matched_bugs += 1
                proj_matched += 1

            # Extract changed file paths from diff
            changed_files = sorted(
                {
                    m.group(1)
                    for m in re.finditer(r"^\+\+\+\s+b/(.+)$", patch_txt, re.MULTILINE)
                }
            )
            buggy_sha = binfo.get("buggy_commit_id", "")
            fixed_sha = binfo.get("fixed_commit_id", "")
            has_pair = bool(buggy_sha and fixed_sha and buggy_sha != fixed_sha)

            rows.append(
                {
                    "lineage_id": f"{proj_name}#{bug_id}",
                    "project": proj_name,
                    "bug_id": bug_id,
                    "github_url": proj_info.get("github_url", ""),
                    "python_version": binfo.get("python_version", ""),
                    "buggy_commit_id": buggy_sha,
                    "fixed_commit_id": fixed_sha,
                    "has_commit_pair": has_pair,
                    "test_file": binfo.get("test_file", ""),
                    "run_test_cmd": " ".join(test_sh_txt.strip().splitlines()),
                    "changed_files": ";".join(changed_files[:6]),
                    "keyword_matched": keyword_matched,
                    "matched_keywords": ";".join(hits),
                    "patch_keywords": ";".join(patch_hits),
                    "patch_hit_count": hit_count_total,
                    "gate1_status": "PENDING" if keyword_matched else "NOT_SCREENED_NO_KEYWORD",
                    "gate2_status": "PENDING" if keyword_matched else "NOT_SCREENED_NO_KEYWORD",
                    "obligation_binding": "",
                    "adjudication_notes": "",
                }
            )

        project_counts[proj_name] = {"total": proj_total, "keyword_matched": proj_matched}

    out_csv = RESULTS_DIR / "SCREENING_LEDGER.csv"
    fieldnames = list(rows[0].keys())
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    script_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    summary = {
        "script_sha256": script_sha,
        "total_projects_scanned": len(project_counts),
        "total_bugs_scanned": total_bugs,
        "keyword_matched_bugs": matched_bugs,
        "project_breakdown": project_counts,
    }
    (RESULTS_DIR / "screening_stage1_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"SCRIPT_SHA256: {script_sha}")
    print(f"PROJECTS: {len(project_counts)}, TOTAL_BUGS: {total_bugs}, KEYWORD_MATCHED: {matched_bugs}")
    for p, c in project_counts.items():
        print(f"  {p:15s}: {c['keyword_matched']:3d} / {c['total']:3d}")


if __name__ == "__main__":
    main()
