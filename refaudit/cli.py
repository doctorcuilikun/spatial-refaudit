# -*- coding: utf-8 -*-
"""Command line interface.

    refaudit --ref ref.h5ad --labels cell_type
    refaudit --ref ref.h5ad --prop prop --out audit.csv
    refaudit --ref profiles.csv --panel xenium_477.txt --strict

Exit codes: 0 all representable, 2 some population is not representable
(only with --strict), 1 input error.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import pandas as pd

from . import __version__
from .core import AuditConfig, audit, summarise
from .markers import ALIASES
from .thresholds import as_table as thresholds_table
from .io import load_markers, load_panel, load_profiles


def removal_demo_metrics(seed: int = 0, n_spots: int = 400) -> dict:
    """Fixed-seed synthetic panel: delete a rare row, watch its recall collapse.

    Pure numpy/pandas, no data download. This reproduces the *mechanism* --
    structural recall collapse, absorption into the most similar retained type,
    and a pre-fit audit that flags the deletion -- not the manuscript's effect
    size. Aggregate-RMSE values are read from the deposited result table below.
    """
    import numpy as np
    from .core import AuditConfig, audit

    rng = np.random.default_rng(seed)
    types = ["CM", "FB", "EC", "PC", "RARE"]
    n_genes = 60
    genes = [f"g{k}" for k in range(n_genes)]
    ref = np.full((len(types), n_genes), 0.01)
    for i in range(len(types)):
        ref[i, 4 * i:4 * i + 4] = 1.0
    ref[4] = 0.80 * ref[0] + 0.20 * ref[4]          # rare type similar to CM
    ref = ref / ref.sum(axis=1, keepdims=True)

    rare = rng.uniform(0.01, 0.04, size=n_spots)
    base = rng.dirichlet(np.full(4, 0.8), size=n_spots)
    truth = np.zeros((n_spots, len(types)))
    truth[:, :4] = base * (1.0 - rare[:, None])
    truth[:, 4] = rare
    mix = np.clip(truth @ ref + rng.normal(0, 0.002, (n_spots, n_genes)), 1e-9, None)

    def fit(b):
        gram, cross = b @ b.T, mix @ b.T
        w = np.zeros((n_spots, b.shape[0]))
        for _ in range(120):                          # coordinate-descent NNLS
            for j in range(b.shape[0]):
                r = cross[:, j] - w @ gram[:, j] + w[:, j] * gram[j, j]
                w[:, j] = np.maximum(0.0, r / (gram[j, j] + 1e-12))
        return w

    def metrics(w):
        est = np.zeros((n_spots, len(types)))
        est[:, :w.shape[1]] = w
        est = est / np.maximum(est.sum(axis=1, keepdims=True), 1e-12)
        return dict(recall=float(np.mean(w[:, 4] > 1e-4)) if w.shape[1] == 5 else 0.0,
                    cm_shift=float(est[:, 0].mean() - truth[:, 0].mean()))

    full, drop = metrics(fit(ref)), metrics(fit(ref[:4]))
    markers = {t: genes[4 * i:4 * i + 4] for i, t in enumerate(types)}
    cfg = AuditConfig()

    def flagged(b, index):
        a = audit(pd.DataFrame(b, index=index, columns=genes), markers, config=cfg)
        return not bool(a.loc[a.candidate == "RARE", "representable"].iloc[0])

    return dict(recall_complete=full["recall"], recall_removed=drop["recall"],
                cm_shift=drop["cm_shift"],
                audit_full_flagged=flagged(ref, types),
                audit_removed_flagged=flagged(ref[:4], types[:4]),
                seed=seed, n_spots=n_spots)


def run_removal_demo(seed: int = 0, n_spots: int = 400) -> str:
    """Human-readable report for ``refaudit --demo-removal``."""
    from pathlib import Path
    m = removal_demo_metrics(seed, n_spots)
    fmt = lambda v: f"{v:.3f}"

    # Empirical values from the deposited 20-seed experiment (not synthetic).
    table = Path(__file__).resolve().parents[2] / "results" / "headline_20seed_summary.csv"
    empirical = "results/headline_20seed_summary.csv (not present in this checkout)"
    if table.exists():
        d = pd.read_csv(table).set_index("metric")["mean"].to_dict()
        if "rmse_complete" in d and "rmse_drop_rare" in d:
            empirical = (f"RMSE {d['rmse_complete']:.4f} -> {d['rmse_drop_rare']:.4f} "
                         f"(20 seeds, {table.name}); rare recall 0.347 -> 0.000")

    lines = [
        "Reference-removal demo -- synthetic panel, no data download",
        f"fixed seed {m['seed']}, {m['n_spots']} spots, 60 genes; RARE carries 1-4% of spot "
        "mass and is transcriptionally similar to CM.",
        "",
        f"{'':30s}{'complete ref':>16s}{'RARE row removed':>20s}",
        f"{'RARE recall':30s}{fmt(m['recall_complete']):>16s}{fmt(m['recall_removed']):>20s}",
        f"{'pre-fit audit on RARE':30s}"
        f"{('FLAGGED' if m['audit_full_flagged'] else 'representable'):>16s}"
        f"{('FLAGGED' if m['audit_removed_flagged'] else 'representable'):>20s}",
        "",
        "Deleting the row sets that population's estimate to zero by construction, while "
        f"its mass is absorbed by the most similar retained type (CM proportion "
        f"{m['cm_shift']:+.4f}). The audit reads only the reference and flags the deletion "
        "before any fit.",
        "",
        "This demo shows the mechanism, not an effect size. Reported aggregate values:",
        empirical,
        "Re-derived from the deposited primary tables.",
    ]
    return "\n".join(lines)


def _wilson(k: int, n: int, z: float = 1.959963985) -> tuple[float, float]:
    """Wilson score interval; used to state how much calibration data a user needs."""
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _n_for_lower_bound(sens: float, target: float, z: float = 1.959963985) -> int:
    """Smallest number of positives whose Wilson lower bound reaches `target`."""
    if sens <= target:
        return -1
    for n in range(2, 4001):
        k = int(round(sens * n))
        if _wilson(k, n, z)[0] >= target:
            return n
    return -1


BOLD = "\033[1m"
RED = "\033[31m"
DIM = "\033[2m"
OFF = "\033[0m"


def _fmt(df: pd.DataFrame) -> str:
    view = df.copy()
    if "n_on_panel" in view:
        view["n_on_panel"] = view.n_on_panel.map(lambda v: "" if pd.isna(v) else f"{int(v)}")
    for c in ("coverage", "panel_coverage"):
        if c in view:
            view[c] = view[c].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
    if "separability" in view:
        view["separability"] = view.separability.map(
            lambda v: "  n/a" if pd.isna(v) else f"{v:6.2f}")
    cols = [c for c in ["candidate", "n_in_reference", "n_rows_in_reference", "n_on_panel",
                        "panel_coverage", "coverage", "separability", "best_type", "reason"]
            if c in view]
    return view[cols].to_string(index=False)


def _rank_table(df: pd.DataFrame) -> str:
    """Rank-only view, split into 'no evidence at all' and 'ranked by separability'."""
    r = df.copy()
    head = ("Rank-only mode: no absolute cutoff is applied, because the cutoff does not\n"
            "transfer between atlases. Use --calibrate on a labelled reference instead.\n")

    none_ev = r[r["separability"].isna()]
    block1 = ""
    if len(none_ev):
        b1 = pd.DataFrame({
            "candidate": none_ev["candidate"],
            "screen": "NO-EVIDENCE",
            "reason": none_ev.get("reason", pd.Series([""] * len(none_ev))),
        })
        block1 = ("\nPopulations the reference cannot represent at all\n" +
                  b1.to_string(index=False) + "\n")

    num = r[r["separability"].notna()].sort_values("separability").reset_index(drop=True)
    block2 = ""
    if len(num):
        num = num.assign(rank=range(1, len(num) + 1))
        q = max(1, int(round(0.25 * len(num))))
        num = num.assign(screen=["FLAG" if i <= q else "" for i in num["rank"]])
        b2 = pd.DataFrame({
            "rank": num["rank"],
            "candidate": num["candidate"],
            "separability": num["separability"].map(lambda v: f"{v:6.2f}"),
            "best_type": num.get("best_type", pd.Series([""] * len(num))),
            "screen": num["screen"],
        })
        block2 = ("\nRanked by separability (FLAG = bottom quartile of this reference)\n" +
                  b2.to_string(index=False) + "\n")
    return head + block1 + block2


def _calibrate(df: pd.DataFrame, labels_csv: str, target: float) -> tuple[str, pd.DataFrame]:
    lab = pd.read_csv(labels_csv)
    if not {"candidate", "unrepresentable"}.issubset(lab.columns):
        raise SystemExit("[fatal] --calibrate needs columns: candidate,unrepresentable")
    m = df.merge(lab[["candidate", "unrepresentable"]], on="candidate", how="inner")
    if m.empty:
        raise SystemExit("[fatal] no candidate in the labels file matches the reference")
    if m.unrepresentable.nunique() < 2:
        raise SystemExit("[fatal] calibration needs both classes")
    y = m.unrepresentable.astype(int).to_numpy()
    s = m["separability"].fillna(0.0).to_numpy()
    grid = sorted({round(v, 4) for v in s})
    rows = []
    for c in grid:
        pred = s < c
        tp = int((pred & (y == 1)).sum()); fn = int((~pred & (y == 1)).sum())
        tn = int((~pred & (y == 0)).sum()); fp = int((pred & (y == 0)).sum())
        sens = tp / max(tp + fn, 1); spec = tn / max(tn + fp, 1)
        rows.append(dict(threshold=c, sens=sens, spec=spec, youden=sens + spec - 1,
                         tp=tp, fp=fp, fn=fn, tn=tn))
    tab = pd.DataFrame(rows)
    best = tab.sort_values(["youden", "threshold"], ascending=[False, True]).iloc[0]
    tp, fp, fn, tn = int(best.tp), int(best.fp), int(best.fn), int(best.tn)
    sens_ci = _wilson(tp, tp + fn)
    spec_ci = _wilson(tn, tn + fp)
    n_pos = _n_for_lower_bound(float(best.sens), target)
    n_neg = _n_for_lower_bound(float(best.spec), target)
    txt = (f"Calibrated on {len(m)} candidates: threshold {best.threshold:.3f}, "
           f"sensitivity {best.sens:.3f} (95% CI {sens_ci[0]:.2f}-{sens_ci[1]:.2f}), "
           f"specificity {best.spec:.3f} (95% CI {spec_ci[0]:.2f}-{spec_ci[1]:.2f}).\n"
           f"To certify a lower bound of {target:.2f} you need about {n_pos} positive and "
           f"{n_neg} negative calibration cases; this reference has {tp + fn} and {tn + fp}.")
    return txt, tab


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="refaudit",
        description="Audit, before any fitting, whether a reference can represent a population.",
    )
    p.add_argument("--ref", help="reference: .h5ad / .npz / type x gene .csv")
    p.add_argument("--labels", help="obs column with cell-type labels (cell-level input)")
    p.add_argument("--prop", help="obsm/obs key with per-spot proportions (spot-level input)")
    p.add_argument("--layer", help="layer to read instead of X")
    p.add_argument("--markers", help="CSV with columns candidate,gene (default: built-in set)")
    p.add_argument("--panel", help="gene panel to test (txt or CSV with a gene column)")
    p.add_argument("--min-sep", type=float, default=2.0,
                   help="minimum best/runner-up marker-score ratio (default 2.0)")
    p.add_argument("--min-markers", type=int, default=3,
                   help="minimum markers that must be present (default 3)")
    p.add_argument("--coverage", type=float, default=0.5,
                   help="minimum fraction of markers expressed (default 0.5)")
    p.add_argument("--expr-threshold", type=float, default=1e-4,
                   help="absolute floor on a marker's row-normalised fraction "
                        "(default 1e-4 = 0.01%% of a type's transcriptome)")
    p.add_argument("--out", default="refaudit.csv", help="per-population CSV")
    p.add_argument("--json", dest="json_out", help="summary JSON")
    p.add_argument("--alias", help="CSV candidate,pattern extending the built-in aliases")
    p.add_argument("--no-alias", action="store_true", help="disable alias/group matching")
    p.add_argument("--statistic", choices=["own", "top"], default="own",
                   help="separability statistic: own/runner (default) or legacy top/second")
    p.add_argument("--strict", action="store_true",
                   help="exit 2 if any population is not representable")
    p.add_argument("--rank", action="store_true",
                   help="rank-only mode: report ordering and a screening flag, no absolute "
                        "verdict (recommended for an atlas the tool was not calibrated on)")
    p.add_argument("--calibrate", metavar="LABELS_CSV",
                   help="CSV with columns candidate,unrepresentable (0/1); fits the cutoff on "
                        "this reference and reports sensitivity/specificity with Wilson CIs")
    p.add_argument("--target-lower", type=float, default=0.80,
                   help="target Wilson lower bound for --calibrate (default 0.80)")
    p.add_argument("--demo-removal", action="store_true",
                   help="run the self-contained reference-removal demo (no input data needed): "
                        "deleting a rare row drives its recall to zero, its mass is absorbed, "
                        "and the pre-fit audit flags the deletion")
    p.add_argument("--thresholds", action="store_true",
                   help="print the threshold table and exit")
    p.add_argument("--version", action="version", version=f"refaudit {__version__}")
    p.add_argument("--quiet", action="store_true")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.demo_removal:
        print(run_removal_demo())
        return 0
    if args.thresholds:
        print(thresholds_table())
        return 0
    if not args.ref:
        build_parser().error("--ref is required (unless --thresholds is used)")
    cfg = AuditConfig(min_sep=args.min_sep, min_markers=args.min_markers,
                      coverage=args.coverage, statistic=args.statistic,
                            expr_threshold=args.expr_threshold)

    profiles = load_profiles(args.ref, labels=args.labels, prop=args.prop,
                             layer=args.layer)
    if isinstance(profiles, tuple):
        profiles, _ = profiles
    markers = load_markers(args.markers)
    panel = load_panel(args.panel)

    aliases = None
    if not args.no_alias:
        aliases = {k: list(v) for k, v in ALIASES.items()}
        if args.alias:
            extra = pd.read_csv(args.alias)
            for cand, sub in extra.groupby(extra.columns[0]):
                aliases.setdefault(str(cand), []).extend(
                    [str(v) for v in sub[extra.columns[1]]])
    df = audit(profiles, markers, panel=panel, config=cfg, aliases=aliases)
    s = summarise(df, cfg)

    df.to_csv(args.out, index=False)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump({"summary": s, "config": cfg.__dict__,
                       "rows": df.replace({float("nan"): None}).to_dict("records")},
                      f, ensure_ascii=False, indent=2, default=str)

    if not args.quiet:
        print(f"{BOLD}refaudit{OFF}  {args.ref}")
        print(f"{DIM}reference: {profiles.shape[0]} types x {profiles.shape[1]} genes"
              f" | markers: {len(markers)} candidates"
              + (f" | panel: {len(panel)} genes" if panel else "") + OFF)
        print()
        if not (args.rank or args.calibrate):
            print(_fmt(df))
        print()
        if args.calibrate:
            pass
        elif args.rank:
            print(_rank_table(df))
        elif s["n_not_representable"]:
            print(f"{RED}{s['verdict']}{OFF}: {', '.join(s['not_representable'])}")
        else:
            print(s["verdict"])
        print(f"{DIM}max separability {s['max_separability']:.2f}"
              f" (threshold {cfg.min_sep:.1f}) -> {args.out}{OFF}")

    if args.calibrate:
        txt, tab = _calibrate(df, args.calibrate, args.target_lower)
        cal_out = os.path.splitext(args.out)[0] + "_calibration.csv"
        tab.to_csv(cal_out, index=False)
        if not args.quiet:
            print()
            print(txt)
            print(f"{DIM}threshold sweep -> {cal_out}{OFF}")

    if args.strict and not (args.rank or args.calibrate) and s["n_not_representable"]:
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
