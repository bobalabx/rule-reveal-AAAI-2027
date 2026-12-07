#!/usr/bin/env python3
"""Draw Figures 1 and 2 of the paper from their source data, with ReportLab.

This is the drawing used in the current version of the paper: Arial text,
no background grid, direct labels instead of boxed legends where possible.
It reads the same two source-data files as `draw_figures_print_size.py`,
so the numbers in the figures do not depend on which script draws them.

    python3 camera_ready/scripts/draw_figures_reportlab.py \
        --fig1-data camera_ready/figure1/fig_efficiency_source_data.json \
        --fig2-data camera_ready/figure2/fig_outoflibrary_source_data.json \
        --out out/

writes out/fig_efficiency.pdf (504 x 158 pt) and out/fig_outoflibrary.pdf
(504 x 181 pt), both at the full text width of the AAAI format.

Requirements: reportlab (tested with 5.1.3) and an Arial-compatible
TrueType font. The script uses Arial where the system has it (macOS,
Windows) and otherwise Liberation Sans, which has the same character
widths, so every position in the figure is the same with either font.
Pass --font-regular and --font-bold to use other files.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

TEAL = HexColor("#15596a")   # RuleReveal, panel letters, accepted counts
INK = HexColor("#202323")    # text and the second series
GRAY = HexColor("#505352")   # axes, secondary text, the third series
BAND = HexColor("#cbcbc8")   # +-1 standard error band of the random suites
WHITE = HexColor("#ffffff")

REGULAR = "Arial"
BOLD = "Arial-Bold"

FONT_CANDIDATES = {
    REGULAR: [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Arial.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf",
    ],
    BOLD: [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Arial_Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf",
    ],
}


def register_fonts(regular: str | None, bold: str | None) -> None:
    for name, given in ((REGULAR, regular), (BOLD, bold)):
        paths = [given] if given else FONT_CANDIDATES[name]
        for path in paths:
            if path and Path(path).is_file():
                pdfmetrics.registerFont(TTFont(name, path))
                break
        else:
            raise SystemExit(f"no font file found for {name}; pass --font-regular/--font-bold")


def new_canvas(path: Path, width: float, height: float, title: str) -> canvas.Canvas:
    c = canvas.Canvas(str(path), pagesize=(width, height), invariant=1, initialFontName=REGULAR)
    c.setAuthor("RuleReveal authors")
    c.setCreator("anonymous")
    c.setTitle(title)
    return c


def text(c, x, y, s, size=9, bold=False, color=INK, align="left"):
    c.setFillColor(color)
    c.setFont(BOLD if bold else REGULAR, size)
    if align == "center":
        c.drawCentredString(x, y, s)
    elif align == "right":
        c.drawRightString(x, y, s)
    else:
        c.drawString(x, y, s)


def stroke_path(c, points, color, width, dash=()):
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(width)
    c.setDash(list(dash))
    p = c.beginPath()
    p.moveTo(*points[0])
    for pt in points[1:]:
        p.lineTo(*pt)
    c.drawPath(p, stroke=1, fill=0)
    c.restoreState()


def marker(c, kind, x, y, size, color):
    """kind: 'square' (filled), 'dot' (filled circle) or 'ring' (open circle)."""
    c.setStrokeColor(color)
    c.setLineWidth(0.9)
    if kind == "square":
        c.setFillColor(color)
        c.rect(x - size / 2, y - size / 2, size, size, stroke=0, fill=1)
    else:
        c.setFillColor(WHITE if kind == "ring" else color)
        c.circle(x, y, size / 2, stroke=1, fill=1)


def panel_title(c, x, y, letter, title):
    text(c, x, y, letter, size=10, bold=True, color=TEAL)
    text(c, x + 14, y, title, size=10.5, bold=True, color=INK)


def axes_frame(c, left, right, bottom, top):
    stroke_path(c, [(left, top), (left, bottom), (right, bottom)], GRAY, 0.55)


def tick_x(c, x, bottom, label):
    stroke_path(c, [(x, bottom), (x, bottom - 3)], GRAY, 0.55)
    if label is not None:
        text(c, x, bottom - 12, label, align="center")


def tick_y(c, left, y, label):
    stroke_path(c, [(left - 3, y), (left, y)], GRAY, 0.55)
    if label is not None:
        text(c, left - 5, y - 3, label, align="right")


# --------------------------------------------------------------------------
# Figure 1: residual ambiguity by menu budget, and the wrong-regime penalty
# --------------------------------------------------------------------------

def figure1(data: dict, out: Path) -> None:
    rows = [r for r in data["figure1_ambiguity_rows"] if r["budget"] >= 1]
    penalty = {(r["domain"], r["budget"]): r["wrong_regime_penalty_ratio"]
               for r in data["figure1_penalty_rows"]}

    def series(domain, method, key="residual_weighted_ambiguity"):
        got = {r["budget"]: r[key] for r in rows if r["domain"] == domain and r["method"] == method}
        return [got[b] for b in sorted(got)]

    budgets = sorted({r["budget"] for r in rows})
    values = [r[k] for r in rows
              for k in ("residual_weighted_ambiguity", "residual_se_lower", "residual_se_upper")
              if r.get(k) is not None and r[k] > 0]
    # Shared log scale for panels A and B: 0.15 decades below the smallest
    # value and 0.35 decades above the largest, rounded out to 0.05 decades.
    lo = math.floor((math.log10(min(values)) - 0.15) * 20) / 20
    hi = math.ceil((math.log10(max(values)) + 0.35) * 20) / 20
    bottom, top = 43.0, 121.0

    def y_of(v):
        return bottom + (math.log10(v) - lo) / (hi - lo) * (top - bottom)

    c = new_canvas(out, 504, 158, "Reference-pair ambiguity by menu budget")

    panels = [("A", "Subset selection", "subset", 0, 42.0, 151.0, True),
              ("B", "Scheduling", "scheduling", 167, 188.0, 296.0, False)]
    for letter, title, domain, x0, left, right, labelled in panels:
        octave = (right - left) / math.log2(max(budgets))

        def x_of(b, left=left, octave=octave):
            return left + octave * math.log2(b)

        panel_title(c, x0, 146, letter, title)
        axes_frame(c, left, right, bottom, top)
        for b in (1, 2, 4, 8, 16):
            tick_x(c, x_of(b), bottom, str(b))
        for v, lab in ((0.1, "0.1"), (0.001, "0.001"), (0.00001, "0.00001")):
            tick_y(c, left, y_of(v), lab if labelled else None)

        # random suites: +-1 standard error band, then the mean
        upper = series(domain, "random", "residual_se_upper")
        lower = series(domain, "random", "residual_se_lower")
        c.setFillColor(BAND)
        p = c.beginPath()
        p.moveTo(x_of(budgets[0]), y_of(upper[0]))
        for b, v in zip(budgets[1:], upper[1:]):
            p.lineTo(x_of(b), y_of(v))
        for b, v in zip(reversed(budgets), reversed(lower)):
            p.lineTo(x_of(b), y_of(v))
        p.close()
        c.drawPath(p, stroke=0, fill=1)

        styles = [("random", GRAY, 1.1, (1.2, 2.1), "dot", 3.3),
                  ("unweighted_disagreement", INK, 1.1, (4, 2.2), "ring", 3.3),
                  ("rulereveal_direct", TEAL, 1.65, (), "square", 3.3)]
        for method, color, width, dash, kind, size in styles:
            ys = series(domain, method)
            pts = [(x_of(b), y_of(v)) for b, v in zip(budgets, ys)]
            stroke_path(c, pts, color, width, dash)
            for b in (4, 8, 16):
                marker(c, kind, x_of(b), y_of(ys[budgets.index(b)]), size, color)
        text(c, (left + right) / 2, 18, "Menus in suite", align="center")

    text(c, 0, 131, "Residual ambiguity (log scale)", color=GRAY)

    # panel C: wrong-regime penalty ratio
    left, right = 335.0, 442.0
    cb = (4, 8, 16)
    ratios = {d: [penalty[(d, b)] for b in cb] for d in ("subset", "scheduling")}
    ylo = 0.75
    yhi = math.ceil((max(max(v) for v in ratios.values()) + 0.2) * 5) / 5

    def xc(b):
        return left + (right - left) * math.log2(b / cb[0]) / math.log2(cb[-1] / cb[0])

    def yc(v):
        return bottom + (v - ylo) / (yhi - ylo) * (top - bottom)

    panel_title(c, 319, 146, "C", "Cost of using matched weights")
    text(c, 319, 131, "Residual ambiguity ratio", color=GRAY)
    axes_frame(c, left, right, bottom, top)
    for b in cb:
        tick_x(c, xc(b), bottom, str(b))
    for v in range(1, int(math.floor(yhi)) + 1):
        tick_y(c, left, yc(v), str(v))
    stroke_path(c, [(left, yc(1)), (right, yc(1))], GRAY, 0.65, (2, 2))
    for domain, label, color, dash, kind in (("subset", "Subset", INK, (), "square"),
                                             ("scheduling", "Scheduling", GRAY, (3, 1.8), "ring")):
        pts = [(xc(b), yc(v)) for b, v in zip(cb, ratios[domain])]
        stroke_path(c, pts, color, 1.25, dash)
        for x, y in pts:
            marker(c, kind, x, y, 3.6, color)
        text(c, right + 6, pts[-1][1] - 3, label)
    text(c, (left + right) / 2, 18, "Menus in suite", align="center")

    # legend for panels A and B
    for x0, label, color, dash, kind in ((18, "RuleReveal", TEAL, (), "square"),
                                         (110, "Unweighted", INK, (4, 2.2), "ring"),
                                         (212, "Random", GRAY, (1.2, 2.1), "dot")):
        stroke_path(c, [(x0, 5), (x0 + 17, 5)], color, 1.35, dash)
        marker(c, kind, x0 + 8, 5, 3, color)
        text(c, x0 + 22, 2, label)

    c.showPage()
    c.save()


# --------------------------------------------------------------------------
# Figure 2: signature mismatches, abstention, and error among accepted agents
# --------------------------------------------------------------------------

ROW_LABELS = [("in_library_family", "Represented"), ("outside_family", "Outside family"),
              ("deployed_algorithm", "External solver"), ("llm", "LLM")]


def figure2(data: dict, out: Path) -> None:
    rows = data["figure2_novelty_rows"]
    budget = int(data.get("budget", 8))

    def mismatches(r):
        return round(r["novelty_score"] * budget)

    c = new_canvas(out, 504, 181, "Matching the reference library and predicting deployment regret")
    panel_title(c, 0, 168, "A", "How many actions differ from the closest reference?")
    panel_title(c, 309, 168, "B", "Error as more agents are accepted")

    # panel A: one row per population, one column per mismatch count
    col0, step, right_edge = 83.0, 17.0, 291.0
    text(c, col0, 149, f"Mismatches on {'eight' if budget == 8 else budget} menus", color=GRAY)
    text(c, right_edge, 149, "Accepted", bold=True, align="right")
    for k in range(budget + 1):
        text(c, col0 + step * k, 134, str(k), color=GRAY, align="center")
    stroke_path(c, [(0, 129), (right_edge, 129)], GRAY, 0.6)

    y = 116.0
    for domain, section in (("subset", "Subset selection"), ("scheduling", "Scheduling")):
        text(c, 0, y, section, size=9.5, bold=True)
        row_ys = []
        cutoff = None
        for origin, label in ROW_LABELS:
            group = [r for r in rows if r["domain"] == domain and r["origin"] == origin]
            if not group:
                continue
            y -= 13
            row_ys.append(y)
            text(c, 0, y, label)
            for k in range(budget + 1):
                n = sum(1 for r in group if mismatches(r) == k)
                if n:
                    text(c, col0 + step * k, y, str(n), align="center")
            accepted = sum(1 for r in group if r["decision"] == "accept")
            text(c, right_edge, y, f"{accepted} of {len(group)}", bold=True, color=TEAL, align="right")
            thresholds = {round(r["threshold"] * budget) for r in group}
            assert len(thresholds) == 1, f"several cutoffs in {domain}/{origin}"
            cutoff = thresholds.pop() if cutoff is None else cutoff
        x_cut = col0 + step * (cutoff + 0.5)
        stroke_path(c, [(x_cut, row_ys[-1] - 1), (x_cut, row_ys[0] + 8)], GRAY, 0.65)
        y = row_ys[-1] - 20

    # panel B: coverage and mean absolute error at each observed cutoff
    left, right, bottom, top = 331.0, 439.0, 34.0, 133.0
    curves = []
    for domain, origin, labels, color, dash, kind, size in (
            ("subset", "deployed_algorithm", ("Subset", "solvers"), GRAY, (3.8, 2.2), "ring", 3.4),
            ("scheduling", "deployed_algorithm", ("Scheduling", "solvers"), INK, (1.1, 2), "square", 3.4),
            ("subset", "llm", ("Subset", "LLMs"), TEAL, (), "dot", 3.4)):
        group = [r for r in rows if r["domain"] == domain and r["origin"] == origin]
        pts = []
        for k in sorted({mismatches(r) for r in group}):
            errors = [r["prediction_error"] for r in group if mismatches(r) <= k]
            mean = sum(errors) / len(errors)
            se = statistics.stdev(errors) / math.sqrt(len(errors)) if len(errors) >= 2 else None
            pts.append((100 * len(errors) / len(group), mean, se))
        curves.append((pts, labels, color, dash, kind, size))
    ymax = math.ceil(max(m + (s or 0) for pts, *_ in curves for _, m, s in pts) * 10) / 10

    def xb(cov):
        return left + (right - left) * cov / 100

    def yb(v):
        return bottom + (top - bottom) * v / ymax

    text(c, 309, 149, "Mean absolute error", color=GRAY)
    axes_frame(c, left, right, bottom, top)
    for cov in (0, 50, 100):
        tick_x(c, xb(cov), bottom, str(cov))
    for i in range(int(round(ymax * 10)) + 1):
        v = i / 10
        tick_y(c, left, yb(v), "0" if i == 0 else f"{v:.1f}")
    text(c, (left + right) / 2, 8, "Agents accepted (%)", align="center")

    for pts, labels, color, dash, kind, size in curves:
        for cov, mean, se in pts:
            if se is not None:
                stroke_path(c, [(xb(cov), yb(mean - se)), (xb(cov), yb(mean + se))], color, 0.62)
        stroke_path(c, [(xb(cov), yb(m)) for cov, m, _ in pts], color, 1.2, dash)
        for cov, mean, _ in pts:
            marker(c, kind, xb(cov), yb(mean), size, color)
        y_last = yb(pts[-1][1])
        text(c, right + 7, y_last + 1, labels[0], color=color)
        text(c, right + 7, y_last - 9, labels[1], color=color)

    c.showPage()
    c.save()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fig1-data", type=Path, required=True)
    ap.add_argument("--fig2-data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--font-regular")
    ap.add_argument("--font-bold")
    args = ap.parse_args()
    register_fonts(args.font_regular, args.font_bold)
    args.out.mkdir(parents=True, exist_ok=True)
    figure1(json.loads(args.fig1_data.read_text()), args.out / "fig_efficiency.pdf")
    figure2(json.loads(args.fig2_data.read_text()), args.out / "fig_outoflibrary.pdf")
    print("wrote", args.out / "fig_efficiency.pdf", "and", args.out / "fig_outoflibrary.pdf")


if __name__ == "__main__":
    main()
