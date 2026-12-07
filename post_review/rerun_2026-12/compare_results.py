#!/usr/bin/env python3
"""Compare a rerun of the post-review analyses with the shipped results.

    python3 -I post_review/rerun_2026-12/compare_results.py <working_root> [--out comparison.csv]

<working_root> is the folder made by tools/make_working_root.py after steps 1
to 5 of post_review/README.md. Each regenerated CSV is compared with the file
shipped in this package: "identical" (same bytes), "same values" (every number
within 1e-12), or the largest absolute difference and the number of rows that
differ, per column. Row order is taken as is.
"""
import argparse, csv, sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
FL, LLM = HERE / "family_library_analyses", HERE / "llm_invalid_rule" / "results"
PAIRS = [  # (regenerated path under <root>/results, shipped path)
    ("n0/family_registry.csv", FL / "N0/family_registry.csv"),
    ("n0/fold_eligibility.csv", FL / "N0/fold_eligibility.csv"),
    ("n1/family_exclusion.csv", FL / "N1/family_exclusion.csv"),
    ("n1/library_masks.csv", FL / "N1/library_masks.csv"),
    ("n1/family_exclusion_fixed_suite.csv", FL / "N1/family_exclusion_fixed_suite.csv"),
    ("n1/family_exclusion_aggregate.csv", FL / "N1/family_exclusion_aggregate.csv"),
    ("n1/paired_differences.csv", FL / "N1/paired_differences.csv"),
    ("n2/library_size.csv", FL / "N2/library_size.csv"),
    ("n2/nearest_deployment_distance.csv", FL / "N2/nearest_deployment_distance.csv"),
    ("n2/proximity_summary.csv", FL / "N2/proximity_summary.csv"),
    ("n2/nearest_deployment_distance_j2folds.csv", FL / "N2/nearest_deployment_distance_j2folds.csv"),
    ("n2/prop6_bound_check.csv", FL / "N2/prop6_bound_check.csv"),
    ("n2/prop6_bound_summary.csv", FL / "N2/prop6_bound_summary.csv"),
    ("n3/llm_attrition.csv", FL / "N3/llm_attrition.csv"),
    ("n3/llm_coverage_audit.csv", FL / "N3/llm_coverage_audit.csv"),
    ("n4/score_aliasing.csv", FL / "N4/score_aliasing.csv"),
    ("n4/score_aliasing_examples.csv", FL / "N4/score_aliasing_examples.csv"),
    ("j1/cross_selector_summary.csv", FL / "J1/cross_selector_summary.csv"),
    ("j1/bootstrap_ci.csv", FL / "J1/bootstrap_ci.csv"),
    ("j1/suites.csv", FL / "J1/suites.csv"),
    ("j2_multi/summary.csv", FL / "J2/multisplit_summary.csv"),
    ("j2_multi/split_cells.csv", FL / "J2/multisplit_cells.csv"),
    ("j3/wrong_regime_ratios.csv", FL / "J3/wrong_regime_ratios.csv"),
    ("j3/mixture_grid.csv", FL / "J3/mixture_grid.csv"),
    ("j3/bank_controls.csv", FL / "J3/bank_controls.csv"),
    ("j4/cutoff_rule_audit.csv", FL / "J4/cutoff_rule_audit.csv"),
    ("j4/risk_coverage.csv", FL / "J4/risk_coverage.csv"),
    ("j4/threshold_sensitivity.csv", FL / "J4/threshold_sensitivity.csv"),
    ("j5/diagnostic_scale.csv", FL / "J5/diagnostic_scale.csv"),
]


def compare(new: Path, old: Path) -> str:
    if new.read_bytes().replace(b"\r\n", b"\n") == old.read_bytes().replace(b"\r\n", b"\n"):
        return "identical"
    a, b = pd.read_csv(new), pd.read_csv(old)
    if a.shape != b.shape or list(a.columns) != list(b.columns):
        return f"different shape or columns {a.shape} vs {b.shape}"
    notes = []
    for col in a.columns:
        x, y = a[col], b[col]
        if (pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y)
                and not pd.api.types.is_bool_dtype(x)):
            if (x.isna() != y.isna()).any():
                notes.append(f"{col}: missing values differ")
            d = (x - y).abs()[~(x.isna() & y.isna())]
            if len(d) and d.max() > 1e-12:
                notes.append(f"{col}: max diff {d.max():.3g} in {int((d > 1e-12).sum())} rows")
        else:
            n = int((x.astype(str) != y.astype(str)).sum())
            if n:
                notes.append(f"{col}: {n} cells differ")
    return "same values" if not notes else "; ".join(notes)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    rows = []
    pairs = list(PAIRS)
    for f in sorted((args.root / "results").glob("n3_invalid*/**/*")):
        if f.is_file():
            rel = f.relative_to(args.root / "results")
            pairs.append((str(rel), LLM / rel))
    for rel, shipped in pairs:
        new = args.root / "results" / rel
        if not new.exists() or not shipped.exists():
            status = "missing"
        elif new.suffix == ".csv":
            status = compare(new, shipped)
        else:
            status = "identical" if new.read_bytes() == shipped.read_bytes() else "bytes differ"
        rows.append({"regenerated": rel, "shipped": str(shipped.relative_to(HERE)), "result": status})
        print(f"{rel:48s} {status}")
    if args.out:
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["regenerated", "shipped", "result"])
            w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    sys.exit(main())
