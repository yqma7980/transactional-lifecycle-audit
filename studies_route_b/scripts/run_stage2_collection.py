"""Orchestrate Stage 2 native collection: 8 lineages x 2 versions x 2 histories x 3 fresh processes = 96 runs."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
WORKTREES = ROOT / "worktrees"
VENVS = ROOT / "venvs"
WORKER_SCRIPT = ROOT / "stage2_worker.py"
RESULTS = ROOT / "results"

LINEAGES = [
    ("cookiecutter#4", "cookiecutter"),
    ("luigi#9", "luigi"),
    ("luigi#10", "luigi"),
    ("luigi#23", "luigi"),
    ("scrapy#21", "scrapy"),
    ("thefuck#23", "thefuck"),
    ("tornado#6", "tornado"),
    ("tornado#16", "tornado"),
]

REPEATS = 3


def main() -> None:
    bundles = []
    for lid, proj in LINEAGES:
        py = str(VENVS / proj / "Scripts" / "python.exe")
        safe = lid.replace("#", "_")
        for version in ("buggy", "fixed"):
            wt = WORKTREES / f"{safe}_{version}"
            env = os.environ.copy()
            env["PYTHONPATH"] = str(wt)
            for history in ("fault", "control"):
                for rep in range(1, REPEATS + 1):
                    cp = subprocess.run(
                        [py, str(WORKER_SCRIPT), lid, version, history],
                        cwd=str(wt),
                        env=env,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=60,
                    )
                    if cp.returncode != 0:
                        raise RuntimeError(
                            f"Worker failed for {lid} {version} {history} rep={rep}:\nSTDOUT:\n{cp.stdout}\nSTDERR:\n{cp.stderr}"
                        )
                    json_line = None
                    for line in cp.stdout.splitlines():
                        if line.startswith("STAGE2_JSON:"):
                            json_line = line[len("STAGE2_JSON:") :]
                    if json_line is None:
                        raise RuntimeError(f"Missing STAGE2_JSON for {lid} {version} {history}:\n{cp.stdout}\n{cp.stderr}")
                    rec = json.loads(json_line)
                    rec["repeat_idx"] = rep
                    bundles.append(rec)

        # Print compact summary per lineage
        bf = [b for b in bundles if b["lineage_id"] == lid and b["version"] == "buggy" and b["history"] == "fault"][0]
        ff = [b for b in bundles if b["lineage_id"] == lid and b["version"] == "fixed" and b["history"] == "fault"][0]
        bc = [b for b in bundles if b["lineage_id"] == lid and b["version"] == "buggy" and b["history"] == "control"][0]
        fc = [b for b in bundles if b["lineage_id"] == lid and b["version"] == "fixed" and b["history"] == "control"][0]
        print(
            f"{lid:15s} | "
            f"buggy_fault(exc={bf['output_only']['raised_exception']}, sig={[k for k,v in bf['observation']['signals'].items() if v]}) | "
            f"fixed_fault(exc={ff['output_only']['raised_exception']}, sig={[k for k,v in ff['observation']['signals'].items() if v]}) | "
            f"buggy_ctrl(sig={[k for k,v in bc['observation']['signals'].items() if v]}) | "
            f"fixed_ctrl(sig={[k for k,v in fc['observation']['signals'].items() if v]})"
        )

    out_path = RESULTS / "stage2_native_bundles.json"
    out_path.write_text(json.dumps(bundles, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TOTAL_BUNDLES={len(bundles)} -> {out_path}")


if __name__ == "__main__":
    main()
