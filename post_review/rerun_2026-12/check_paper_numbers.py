#!/usr/bin/env python3
"""Check numbers printed in the paper against the shipped result files.

    python3 -I post_review/rerun_2026-12/check_paper_numbers.py

Reads only files shipped in post_review/ (no store needed) and prints one line
per claim: OK when the value computed from the files rounds to the printed
value, XX otherwise. The claims are the numeric statements of the main text,
Table 1, Table 2 and Figure 2. Table 1 and the supplement tables are also
checked row by row by rebuilding camera_ready/table_bodies/ (README step 2).
Needs pandas and scikit-learn (both in requirements-lock.txt).
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

P = Path(__file__).resolve().parents[1]
SA = P / "selector_analyses/results/rebuttal_20261027"
FL = P / "family_library_analyses"
rows = []


def plain(value):
    if isinstance(value, (tuple, list)):
        return "(" + ", ".join(plain(v) for v in value) + ")"
    if hasattr(value, "item") and getattr(value, "ndim", 0) == 0:
        value = value.item()
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def check(claim, value, ok):
    rows.append(bool(ok))
    print(("OK  " if ok else "XX  ") + claim + "  ->  " + plain(value))


def rounds_to(value, printed, nd):
    return round(value, nd) == round(printed, nd)


# Figure 1 and the reference-library ratios
f1 = json.loads((P / "camera_ready/figure1/fig_efficiency_source_data.json").read_text())
amb = {(r["domain"], r["method"], r["budget"]): r["residual_weighted_ambiguity"] for r in f1["figure1_ambiguity_rows"]}
pen = {(r["domain"], r["budget"]): r["wrong_regime_penalty_ratio"] for r in f1["figure1_penalty_rows"]}
for dom, meth, printed, nd in [("subset", "unweighted_disagreement", 1.43, 2), ("scheduling", "unweighted_disagreement", 1.78, 2),
                               ("subset", "random", 61.7, 1), ("scheduling", "random", 112.3, 1)]:
    v = amb[(dom, meth, 8)] / amb[(dom, "rulereveal_direct", 8)]
    check(f"B=8 shifted, {meth}/RuleReveal, {dom} = {printed}", round(v, 3), rounds_to(v, printed, nd))
check("wrong-regime penalty, subset B=8 = 1.56", round(pen[("subset", 8)], 4), rounds_to(pen[("subset", 8)], 1.56, 2))
check("wrong-regime penalty, scheduling B=16 = 2.02", round(pen[("scheduling", 16)], 4), rounds_to(pen[("scheduling", 16)], 2.02, 2))

so = pd.read_csv(SA / "suite_overlap.csv")
m = so[(so.comparison_type == "strategies_same_mixture") & (so.left_strategy == "matched_weighted")
       & (so.right_strategy == "shifted_weighted") & (so.left_lambda == 0)]
j = m[(m.domain == "subset") & (m.budget == 8)].jaccard.iloc[0]
check("subset matched/shifted suites share 3 of 8 menus (Jaccard 3/13)", round(j, 4), abs(j - 3 / 13) < 1e-9)
for b in (4, 8):
    jj = m[(m.domain == "scheduling") & (m.budget == b)].jaccard.iloc[0]
    check(f"scheduling suites coincide at B={b}", jj, jj == 1)

sd = pd.read_csv(SA / "suite_diagnostics.csv").groupby(["domain", "target", "budget", "method"]).A.mean()
r16 = sd[("scheduling", "matched_deployment", 16, "unweighted_disagreement")] / sd[("scheduling", "matched_deployment", 16, "rulereveal")]
check("matched scheduling B=16, unweighted leaves 0.69 times", round(r16, 3), rounds_to(r16, 0.69, 2))
js = pd.read_csv(SA / "j5_scale_diagnostics.csv")
check("RuleReveal resolves over 99.9% of pair weight in every setting", round(js.normalized_coverage_rulereveal.min(), 5),
      js.normalized_coverage_rulereveal.min() > 0.999)

# held-out prediction
cs = pd.read_csv(SA / "cross_selector_summary.csv")


def mae(dom, tgt, pop, meth="rulereveal", readout="action_signature"):
    x = cs[(cs.domain == dom) & (cs.target == tgt) & (cs.budget == 8) & (cs.population == pop) & (cs.method == meth)]
    x = x[x.readout == readout] if readout != "regret" else x[x.readout != "action_signature"]
    return x.mae.iloc[0], x


for dom, a_p, r_p, all_a, all_r in [("subset", 0.0025, 0.0027, 0.0129, 0.0102), ("scheduling", 0.0012, 0.0011, 0.0191, 0.0134)]:
    v, x = mae(dom, "matched_deployment", "represented_family_test")
    check(f"{dom} represented-family action MAE = {a_p}", round(v, 5), rounds_to(v, a_p, 4))
    v, _ = mae(dom, "matched_deployment", "represented_family_test", readout="regret")
    check(f"{dom} represented-family regret-vector MAE = {r_p}", round(v, 5), rounds_to(v, r_p, 4))
    v, _ = mae(dom, "matched_deployment", "all_original_test")
    check(f"{dom} all-agent action MAE = {all_a}", round(v, 5), rounds_to(v, all_a, 4))
    v, _ = mae(dom, "matched_deployment", "all_original_test", readout="regret")
    check(f"{dom} all-agent regret-vector MAE = {all_r}", round(v, 5), rounds_to(v, all_r, 4))
for dom, printed in [("subset", 0.101), ("scheduling", 0.068)]:
    _, x = mae(dom, "matched_deployment", "represented_family_test")
    check(f"{dom} eight-menu diagnostic radius = {printed}", x.diagnostic_radius.iloc[0], rounds_to(x.diagnostic_radius.iloc[0], printed, 3))

boot = pd.read_csv(FL / "J1/bootstrap_ci.csv")
for dom, printed in [("subset", (1.75, 0.50, 3.09)), ("scheduling", (0.36, 0.002, 0.707))]:
    x = boot[(boot.domain == dom) & (boot.regime == "shifted") & (boot.B == 8) & (boot.readout == "action")
             & (boot.selector == "unweighted_disagreement")].iloc[0]
    got = (x.diff_vs_rulereveal * 1000, x.diff_ci_lo * 1000, x.diff_ci_hi * 1000)
    nds = [2, 2 if dom == "subset" else 3, 2 if dom == "subset" else 3]
    check(f"{dom} shifted margin and 95% interval (x1e-3) = {printed}", tuple(round(g, 4) for g in got),
          all(rounds_to(g, p, n) for g, p, n in zip(got, printed, nds)))

# Table 2: family removal under matched deployment at B=8
fe = pd.read_csv(FL / "N1/family_exclusion.csv")
b = fe[(fe.fold_type == "broad") & (fe.selector == "rulereveal_direct") & (fe.readout == "action") & (fe.regime == "matched")]
table2 = [("subset", "latent_threshold", 12, .0027, .0022, .0217), ("subset", "linear_utility", 44, .0024, .0170, .0683),
          ("scheduling", "latent_threshold", 9, .0001, .0001, .1898), ("scheduling", "linear_utility", 46, .0014, .0245, .0550)]
for dom, fam, n, intact, rand, removed in table2:
    x = b[(b.domain == dom) & (b.family == fam)]
    got = (int(x[x.condition == "intact"].n_test_family.iloc[0]), x[x.condition == "intact"].mae_family.iloc[0],
           x[x.condition.str.startswith("sizematched")].mae_family.mean(), x[x.condition == "excluded"].mae_family.iloc[0])
    draws = int(x.condition.str.startswith("sizematched").sum())
    ok = got[0] == n and draws == 10 and all(rounds_to(g, p, 4) for g, p in zip(got[1:], (intact, rand, removed)))
    check(f"Table 2 {dom} {fam}: n={n}, {intact}, {rand}, {removed} (10 random draws)",
          (got[0],) + tuple(round(g, 4) for g in got[1:]) + (draws,), ok)
x = b[(b.domain == "scheduling") & (b.family == "latent_threshold") & (b.condition == "excluded")].iloc[0]
check("scheduling threshold removed: library mean 0.0608, 104 references left", (round(x.mae_family_null, 4), int(x.library_size)),
      rounds_to(x.mae_family_null, 0.0608, 4) and x.library_size == 104)
check("abstention accepts 1 of 9 scheduling threshold agents after removal", int(x.accepted_family), x.accepted_family == 1)
x = b[(b.domain == "subset") & (b.family == "latent_threshold") & (b.condition == "excluded")].iloc[0]
check("subset threshold removed: 5 accepted with MAE 0.019", (int(x.accepted_family), round(x.accepted_mae_family, 4)),
      x.accepted_family == 5 and rounds_to(x.accepted_mae_family, 0.019, 3))
ex = b[(b.condition == "excluded") & b.family.isin(["latent_threshold", "linear_utility"])]
uw = fe[(fe.fold_type == "broad") & (fe.selector != "rulereveal_direct") & (fe.readout == "action") & (fe.regime == "matched")
        & (fe.condition == "excluded") & fe.family.isin(["latent_threshold", "linear_utility"])]
k = int((uw.set_index(["domain", "family"]).mae_family < ex.set_index(["domain", "family"]).mae_family).sum())
check("unweighted lower in 3 of 4 matched family-removal comparisons", k, k == 3)
ps = pd.read_csv(FL / "N2/proximity_summary.csv")
ps = ps[(ps.source == ps.source.iloc[0]) & (ps.regime == "matched")]
for dom, printed in [("subset", 0.00045), ("scheduling", 0.00008)]:
    v = ps[ps.domain == dom].dmin_median.iloc[0]
    check(f"{dom} median regret distance to nearest reference = {printed}", v, rounds_to(v, printed, 5))
ls = pd.read_csv(FL / "N2/library_size.csv")
for dom, printed in [("subset", 0.011), ("scheduling", 0.015)]:
    x = ls[(ls.domain == dom) & (ls.L == 32) & (ls.selector == "rulereveal_direct") & (ls.readout == "action") & (ls.regime == "matched")]
    v = x.mae_rep_median.iloc[0]
    check(f"{dom} 32-reference median MAE = {printed}", round(v, 5), rounds_to(v, printed, 3))

# Figure 2 and the abstention paragraph
f2 = json.loads((P / "camera_ready/figure2/fig_outoflibrary_source_data.json").read_text())
d = pd.DataFrame(f2["figure2_novelty_rows"])
d["mm"] = (d.novelty_score * 8).round().astype(int)
counts = {("subset", "in_library_family"): {0: 34, 1: 22}, ("subset", "outside_family"): {2: 1, 3: 1, 6: 1, 7: 1},
          ("subset", "deployed_algorithm"): {0: 4, 1: 4, 2: 2, 3: 5, 4: 3, 5: 3, 6: 3},
          ("subset", "llm"): {0: 1, 2: 2, 4: 2, 5: 1, 6: 10, 7: 2, 8: 1},
          ("scheduling", "in_library_family"): {0: 41, 1: 14}, ("scheduling", "outside_family"): {0: 1, 7: 1, 8: 4},
          ("scheduling", "deployed_algorithm"): {1: 1, 4: 1, 6: 2, 7: 6, 8: 4}}
accepted = {("subset", "in_library_family"): 56, ("subset", "outside_family"): 2, ("subset", "deployed_algorithm"): 15,
            ("subset", "llm"): 3, ("scheduling", "in_library_family"): 55, ("scheduling", "outside_family"): 1,
            ("scheduling", "deployed_algorithm"): 1}
for (dom, origin), cnt in counts.items():
    t = d[(d.domain == dom) & (d.origin == origin)]
    got = {int(k): int(v) for k, v in t.mm.value_counts().sort_index().items()}
    acc = int((t.decision == "accept").sum())
    check(f"Figure 2A {dom} {origin}: counts {cnt}, accepted {accepted[(dom, origin)]} of {len(t)}", (got, acc),
          got == cnt and acc == accepted[(dom, origin)])
for dom, cut in [("subset", 3), ("scheduling", 2)]:
    th = d[d.domain == dom].threshold.unique()
    check(f"Figure 2 cutoff {dom} = {cut} mismatches", th, len(th) == 1 and round(th[0] * 8) == cut)
for dom, rho, auc in [("subset", 0.39, 1.00), ("scheduling", 0.33, 0.90)]:
    t = d[(d.domain == dom) & d.origin.isin(["in_library_family", "outside_family"])]
    s = spearmanr(t.novelty_score, t.prediction_error).statistic
    a = roc_auc_score(t.origin == "outside_family", t.novelty_score)
    check(f"{dom} Spearman {rho}, AUROC {auc}", (round(s, 3), round(a, 3)), rounds_to(s, rho, 2) and rounds_to(a, auc, 2))
    acc = t[t.decision == "accept"]
    printed = (58, 60, 0.0039) if dom == "subset" else (56, 61, 0.0011)
    check(f"{dom} test agents accepted {printed[0]} of {printed[1]}, MAE {printed[2]}",
          (len(acc), len(t), round(acc.prediction_error.mean(), 5)),
          (len(acc), len(t)) == printed[:2] and rounds_to(acc.prediction_error.mean(), printed[2], 4))
for dom, origin, a_p, r_p in [("subset", "deployed_algorithm", 0.048, 0.111), ("scheduling", "deployed_algorithm", 0.007, 0.203),
                              ("subset", "llm", 0.019, 0.400)]:
    t = d[(d.domain == dom) & (d.origin == origin)]
    a = t[t.decision == "accept"].prediction_error.mean()
    r = t[t.decision != "accept"].prediction_error.mean()
    check(f"{dom} {origin}: accepted MAE {a_p}, abstained {r_p}", (round(a, 4), round(r, 4)),
          rounds_to(a, a_p, 3) and rounds_to(r, r_p, 3))

print(f"\n{sum(rows)} of {len(rows)} checks OK")
sys.exit(0 if all(rows) else 1)
