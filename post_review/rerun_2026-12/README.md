# Rerun of December 2026

A second full rerun of this package from a clean clone, on x86-64 Linux
(2 cores, Python 3.14.0, the pinned packages of `requirements-lock.txt`),
done on December 6 and 7, 2026 before the arXiv release. It followed
`REPRODUCIBILITY.md` sections 1 to 7 and then steps 1 to 5 of
`post_review/README.md`. This folder holds the two scripts used to compare
the results and their output.

| File | What it is |
| :-- | :-- |
| `compare_results.py` | Compares every regenerated post-review file with the shipped one |
| `comparison.csv` | Its output for this rerun (43 files) |
| `check_paper_numbers.py` | Checks 51 numbers printed in the paper against the shipped files |
| `check_paper_numbers_output.txt` | Its output (51 of 51 OK) |

## What matched

- Seed fingerprint, the deployed-algorithm payload (`5c57396c...`) and the
  language-model payload (`a8f0f7f6...`) matched `EXPECTED_RESULTS.json`.
  So did the tie counts (90,313 and 1,400 exact ties, 250 and 99 near ties).
- Bundle 05 gave the expected ledger, 143 verified, 3 not verified, 6 not
  recomputable and 5 withdrawn. The three rows not verified are the three
  tie-sensitive scheduling values, and the submitted language-model value
  (0.3376107214699842) was reproduced to every digit.
- Subset selection reproduced exactly, in the pipeline bundles and in every
  post-review file (in `N1/family_exclusion.csv`, 12 subset rows come out in a
  different order with the same values).
- Of the 43 post-review files compared, 28 were byte-identical. They include
  the regret-based files (`N2/nearest_deployment_distance.csv`,
  `N2/proximity_summary.csv`, the proximity-bound check, `N4/`), two of the
  three cutoff files of `J4/` and all 14 files of `llm_invalid_rule/results/`.
- The 11 table bodies of `camera_ready/table_bodies/` rebuilt byte-identical,
  and the two figures of `draw_figures_print_size.py` rendered pixel for
  pixel like the shipped ones.
- `check_paper_numbers.py` found all 51 checked numbers of the main text,
  Table 2 and Figure 2 in the shipped files.
- The test suite of `benchmark_pipeline/` passed (2,327 passed, 60 skipped).
  Three tests that wait at most 10 seconds for a small job timed out on this
  slow machine and passed when given more time. The live-store tests of
  `REPRODUCIBILITY.md` section 6 failed as that section describes for a
  machine whose tie-breaking differs from the historical witness.

## What moved

This machine broke some exact ties between equally good scheduling actions
differently from both builds listed in the main README (core payload
`f143f877...`, tie structure `d491509b...`). Regret was unchanged. The
differences are all in scheduling action signatures.

- The three tie-sensitive values came out as 2.06, 111.9 and 53.0 to 233.4
  (the paper prints the historical-witness values 2.02, 112.3 and 53.2 to
  233.8).
- `J1` differed from the shipped tables by at most 2e-6, so no value of the
  selector tables printed in the paper or the supplement changes, and the
  bootstrap counts were identical.
- Leave-one-family-out with the linear-utility family removed in scheduling
  moved the most. The removed-family error was 0.0563 instead of 0.0550 under
  matched deployment and 0.041 instead of 0.032 under shifted deployment, and
  the fixed-suite comparison held in five rather than seven of the eight
  cells. Table 2 of the paper prints the shipped values.

`comparison.csv` gives the largest difference per column for each of the 15
files that differ.

## Running the checks

```bash
# after REPRODUCIBILITY.md sections 1 to 7 and post_review/README.md steps 1 to 5
python3 -I post_review/rerun_2026-12/compare_results.py <working_root> --out comparison.csv
# needs nothing but this package
python3 -I post_review/rerun_2026-12/check_paper_numbers.py
```
