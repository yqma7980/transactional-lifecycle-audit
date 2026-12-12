"""Save the manually audited n=50 non-keyword BugsInPy false-negative sample
(seed=20261212) and compute exact Clopper-Pearson binomial confidence intervals.
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

from scipy.stats import beta

FCS_ROOT = Path(os.environ.get("M003_ROUTEB_ROOT", str(Path(__file__).resolve().parents[1])))
OUT_DIR = FCS_ROOT / "data" / "bugsinpy_routeb"

# Every entry manually audited from BugsInPy_20260904 bug_patch.txt & run_test.sh
AUDIT_ROWS: list[tuple[str, str, bool, str]] = [
    ("ansible#4", "config/template validation", False, "Adds static/template warning for CollectionSearch collections attribute."),
    ("black#18", "formatting/newline I/O", False, "Wraps binary stdout with TextIOWrapper newline=newline to preserve CRLF/LF."),
    ("fastapi#4", "OpenAPI schema dedup", False, "Deduplicates operation parameter dicts by name during OpenAPI generation."),
    ("fastapi#8", "API route forwarding", False, "Forwards custom APIRoute subclass via route_class_override in include_router."),
    ("fastapi#10", "serialization option", False, "Applies skip_defaults when serializing Pydantic BaseModel response."),
    ("fastapi#12", "HTTP auth flag", False, "Honors auto_error=False when Bearer scheme mismatches."),
    ("keras#9", "doc generator slicing", False, "Fixes docstring slice bound using section_end when double newline absent."),
    ("keras#28", "numerical sequence index", False, "Fixes off-by-one end_index+1 bound in TimeseriesGenerator."),
    ("keras#43", "array shape utility", False, "Strips trailing singleton axis before flattening in to_categorical."),
    ("luigi#28", "string case match", False, "Lowercases Hive table name before checking membership in CLI stdout."),
    ("matplotlib#14", "kwarg evaluation order", False, "Updates fontproperties before bbox in Text.update so bbox sees updated font."),
    ("matplotlib#16", "numeric overflow", False, "Casts integer vmin/vmax to float in nonsingular to avoid numpy int8 overflow."),
    ("matplotlib#23", "coordinate transform", False, "Applies forward transform instead of inverted transform in aspect calculation."),
    ("matplotlib#28", "scale/limit validation", False, "Fetches old x-limits only when log-scale non-positive check needs them."),
    ("pandas#3", "type exception check", False, "Raises explicit TypeError instead of AssertionError for non-Period/DatetimeIndex."),
    ("pandas#7", "index distance math", False, "Computes elementwise np.abs on Index subtraction directly for tz-aware indices."),
    ("pandas#20", "freq metadata propagation", False, "Drops explicit mismatched freq argument in DateOffset _simple_new."),
    ("pandas#25", "timezone timestamp math", False, "Converts non-UTC DatetimeArray to local timestamps before build_isocalendar_sarray."),
    ("pandas#37", "dtype conversion", False, "Adds StringArray.astype support for nullable IntegerDtype."),
    ("pandas#42", "test assertion dtype check", False, "Changes OR to AND when matching left/right interval/extension dtypes."),
    ("pandas#71", "binning coercion", False, "Converts nullable IntegerArray to object array with NaN before cut binning."),
    ("pandas#87", "pivot column indexing", False, "Selects inserted dummy column label accurately after crosstab pivot."),
    ("pandas#103", "groupby fill default", False, "Defaults fill_method=None to pad/limit=0 in GroupBy.pct_change."),
    ("pandas#106", "index compatibility check", False, "Requires target.is_all_dates alongside self.is_all_dates in Index."),
    ("pandas#108", "scalar dtype inference", False, "Handles Interval scalars in infer_dtype_from_scalar."),
    ("pandas#116", "merge key attribute", False, "Uses index._values instead of index.values in asof merge."),
    ("pandas#134", "calendar date bound", False, "Extends AbstractHolidayCalendar.end_date from 2030 to 2200."),
    ("pandas#138", "bool coercion in cut", False, "Coerces boolean inputs to int64 before numeric binning in _coerce_to_type."),
    ("pandas#143", "argument forwarding", False, "Forwards limit parameter through RangeIndex.get_indexer fallback."),
    ("pandas#152", "tuple concat helper", False, "Uses extend instead of list addition when appending tuple of Series."),
    ("pandas#155", "rolling axis target", False, "Selects obj.columns rather than obj.index when rolling along axis=1."),
    ("sanic#3", "URL routing host split", False, "Splits host prefix from route URI when building external url_for."),
    ("scrapy#6", "image palette conversion", False, "Converts palette 'P' images through RGBA onto white background."),
    ("scrapy#11", "gzip EOF slicing", False, "Slices gzip extrabuf by -f.extrasize on premature EOF."),
    ("scrapy#16", "URL encoding fallback", False, "Adds _safe_ParseResult and UTF-8 fallback in canonicalize_url."),
    ("scrapy#19", "Python 3 request properties", False, "Adds property wrappers (full_url, host, type, origin_req_host)."),
    ("scrapy#25", "HTML form base URL", False, "Resolves relative form action with urljoin and get_base_url."),
    ("scrapy#28", "persistence reload / O4-adj", True, "Missing file.seek(0) on 'a+' requests.seen skips loading persisted fingerprints on restart (regex FN; persistence-state boundary)."),
    ("spacy#2", "dict config merge", False, "Merges user overrides into component config dict in load_model_from_path."),
    ("thefuck#9", "CLI IndexError guard", False, "Catches IndexError when popping trailing -u option in git_push rule."),
    ("thefuck#19", "CLI rule template string", False, "Substitutes --force-with-lease for --force in git_push_force rule."),
    ("thefuck#21", "CLI split length guard", False, "Checks len(splited_script) > 1 before indexing word 1 in git_fix_stash."),
    ("thefuck#22", "empty sequence guard", False, "Guards self._cached non-empty before indexing self._cached[0] in _realise."),
    ("tornado#5", "periodic timer math", False, "Advances _next_timeout on backwards wall-clock jump in PeriodicCallback math."),
    ("tornado#14", "ownership exclusivity / O1", True, "Inverted IOLoop.current(instance=False) is not None guard fails to reject conflicting current IOLoop ownership when make_current=True (regex FN; O1 ownership boundary)."),
    ("tqdm#3", "boolean dunder operator", False, "Implements __bool__/__nonzero__ on tqdm progress objects."),
    ("tqdm#7", "CLI regex word boundary", False, "Adds negative lookbehind (?<!\\S) in RE_SHLEX option regex."),
    ("youtube-dl#11", "string-to-int guard", False, "Returns early in str_to_int when input is not compat_str."),
    ("youtube-dl#28", "HTML entity ValueError guard", False, "Catches ValueError for out-of-range numeric HTML character entities."),
    ("youtube-dl#30", "generator empty check", False, "Materializes formats generator before iteration in selector_function."),
]


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    low = 0.0 if k == 0 else float(beta.ppf(alpha / 2.0, k, n - k + 1))
    high = 1.0 if k == n else float(beta.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    return low, high


def main() -> None:
    assert len(AUDIT_ROWS) == 50
    manifest = json.loads(
        (FCS_ROOT / "qa" / "regex_fn_sample_50_manifest.json").read_text(encoding="utf-8")
    )
    assert [r[0] for r in AUDIT_ROWS] == [m["lineage_id"] for m in manifest], "Lineage order mismatch!"

    csv_path = OUT_DIR / "REGEX_FN_AUDIT_50.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sample_idx", "lineage_id", "project", "bug_id", "bug_category", "lifecycle_fn_candidate", "audit_note"])
        for m, (lid, cat, fn_flag, note) in zip(manifest, AUDIT_ROWS):
            w.writerow([m["sample_idx"], lid, m["project"], m["bug_id"], cat, fn_flag, note])

    k = sum(1 for r in AUDIT_ROWS if r[2])
    n = len(AUDIT_ROWS)
    ci_low, ci_high = clopper_pearson(k, n, 0.05)
    summary = {
        "population_unmatched_bugs": 451,
        "sample_size": n,
        "sampling_fraction": round(n / 451.0, 4),
        "prng_seed": 20261212,
        "non_lifecycle_bugs": n - k,
        "lifecycle_fn_candidates": k,
        "fn_rate": round(k / n, 4),
        "clopper_pearson_95ci": [round(ci_low, 4), round(ci_high, 4)],
        "fn_lineages": [r[0] for r in AUDIT_ROWS if r[2]],
        "estimated_missed_across_451": round(451 * k / n, 1),
        "notes": "Includes 1 clear O1 ownership guard (tornado#14) and 1 persistence-reload initialization defect (scrapy#28).",
    }
    (OUT_DIR / "REGEX_FN_AUDIT_SUMMARY.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
