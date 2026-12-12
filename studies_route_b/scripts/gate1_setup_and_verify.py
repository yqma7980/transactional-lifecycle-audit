import csv
import shutil
import subprocess
import os
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
LEDGER = ROOT / "results" / "SCREENING_LEDGER.csv"
UPSTREAM = ROOT / "repos" / "upstream"
WORKTREES = ROOT / "worktrees"
WORKTREES.mkdir(parents=True, exist_ok=True)

CANDIDATES = [
    "cookiecutter#4",
    "luigi#9",
    "luigi#10",
    "luigi#23",
    "scrapy#21",
    "tornado#3",
    "tornado#6",
    "tornado#16",
    "thefuck#23",
]

with LEDGER.open(encoding="utf-8") as fh:
    by_id = {r["lineage_id"]: r for r in csv.DictReader(fh)}


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


for lid in CANDIDATES:
    r = by_id[lid]
    proj = r["project"]
    repo = UPSTREAM / proj
    buggy = r["buggy_commit_id"]
    fixed = r["fixed_commit_id"]
    ok_b = git(repo, "cat-file", "-e", f"{buggy}^{{commit}}").returncode == 0
    ok_f = git(repo, "cat-file", "-e", f"{fixed}^{{commit}}").returncode == 0
    print(f"{lid:16s} | buggy_ok={ok_b} ({buggy[:8]}) | fixed_ok={ok_f} ({fixed[:8]})")
    if not (ok_b and ok_f):
        continue

    safe = lid.replace("#", "_")
    for tag, sha in [("buggy", buggy), ("fixed", fixed)]:
        wt = WORKTREES / f"{safe}_{tag}"
        if wt.exists():
            continue
        cp = git(repo, "worktree", "add", "--detach", str(wt), sha)
        if cp.returncode != 0:
            print(f"  WARN worktree {wt}: {cp.stderr.strip()}")

    # Copy official BugsInPy test_file(s) from fixed to buggy so the triggering test exists in buggy
    wt_b = WORKTREES / f"{safe}_buggy"
    wt_f = WORKTREES / f"{safe}_fixed"
    for tf in [t.strip() for t in r["test_file"].split(";") if t.strip()]:
        src = wt_f / tf
        dst = wt_b / tf
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
print("WORKTREE_SETUP_DONE")
