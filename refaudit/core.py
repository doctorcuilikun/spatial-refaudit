# -*- coding: utf-8 -*-
"""Core audit: can this reference represent each candidate population?

The question is deliberately narrow and answerable before any spot is fitted.
For a candidate population P with marker set M:

(profiles are row-normalised first, so every reference type sums to 1)

  n_in_reference   = |M intersect the reference gene universe|
  coverage(P)      = fraction of those markers whose largest normalised value
                     anywhere in the reference reaches ``expr_threshold``
                     (default 1e-4, i.e. 0.01% of a type's transcriptome)
  marker score s(t) = sum over M of the normalised expression in type t
  separability(P)  = sum of s over P's matched row group / best s outside the
                     group; ``statistic="top"`` keeps the legacy top/second ratio

A population is *representable* when coverage >= ``coverage`` (default 0.5)
and separability >= ``min_sep`` (default 2.0), and it has at least one matched
reference row. If either fails, no deconvolution method can recover P from this
reference: the fitted mixture cannot express it, and the mass goes to whatever
type is transcriptionally closest.

Nothing here looks at the spatial data. That is the point: the audit is a
property of the reference alone, so it can be run before data acquisition and
before choosing an algorithm.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Iterable, Optional

import numpy as np
import pandas as pd

REASONS = {
    "ok": "representable",
    "no_markers": "fewer than min_markers found in reference",
    "no_signal": "marker genes carry no signal anywhere in the reference",
    "absent": "population has no row in the reference (proxy ratio reported)",
    "low_coverage": "markers not expressed above threshold",
    "not_separable": "best type not separated from runner-up",
    "off_panel": "markers absent from the targeted panel",
}


@dataclass
class AuditConfig:
    min_sep: float = 2.0
    min_markers: int = 3
    coverage: float = 0.5
    # absolute floor on a marker's row-normalised fraction (0.01% of a type's
    # transcriptome). Relative-to-global thresholds break on real tissue where
    # one abundant type dominates the scale.
    expr_threshold: float = 1e-4
    statistic: str = "own"      # "own" = group score / best outside; "top" = legacy


def to_profiles(counts, labels: Iterable[str], genes: Iterable[str]) -> pd.DataFrame:
    """Sum counts per label -> types x genes DataFrame."""
    counts = np.asarray(counts, dtype=float)
    labels = np.asarray(list(labels)).astype(str)
    genes = [str(g) for g in genes]
    types = sorted(set(labels))
    out = np.vstack([counts[labels == t].sum(axis=0) for t in types])
    return pd.DataFrame(out, index=types, columns=genes)


def normalise(profiles: pd.DataFrame) -> pd.DataFrame:
    """Row-normalise to a composition (each reference type sums to 1)."""
    vals = np.nan_to_num(profiles.values.astype(float), nan=0.0, posinf=0.0, neginf=0.0)
    vals = np.clip(vals, 0.0, None)
    rs = vals.sum(axis=1, keepdims=True)
    vals = np.divide(vals, np.where(rs <= 0, 1.0, rs))
    return pd.DataFrame(vals, index=profiles.index, columns=profiles.columns)


def audit(
    profiles: pd.DataFrame,
    markers: Dict[str, Iterable[str]],
    panel: Optional[Iterable[str]] = None,
    config: AuditConfig | None = None,
    aliases: Optional[Dict[str, Iterable[str]]] = None,
) -> pd.DataFrame:
    """Run the audit. ``profiles`` may be raw or already normalised."""
    cfg = config or AuditConfig()
    P = normalise(profiles)
    genes = list(P.columns)
    gset = set(genes)
    panel_set = set(map(str, panel)) if panel is not None else None

    rows = []
    for cand, mk in markers.items():
        mk = [str(g) for g in mk]
        in_ref = [g for g in mk if g in gset]
        on_panel = [g for g in mk if panel_set is None or g in panel_set]
        row = dict(candidate=cand, n_markers=len(mk), n_in_reference=len(in_ref),
                   n_on_panel=len(on_panel) if panel_set is not None else np.nan)

        if panel_set is not None:
            row["panel_coverage"] = len(on_panel) / max(len(mk), 1)
        if len(in_ref) < cfg.min_markers:
            row.update(coverage=0.0, separability=np.nan, best_type="",
                       representable=False, reason=REASONS["no_markers"])
            rows.append(row)
            continue

        sub = P[in_ref]
        # marker coverage: is each marker expressed anywhere in the reference?
        peak = sub.max(axis=0).values
        cov = float(np.mean(peak >= cfg.expr_threshold))
        # a fine-grained atlas represents a population as a GROUP of rows
        pats = [re.escape(cand.lower())]
        if aliases and cand in aliases:
            pats += [str(a) for a in aliases[cand]]
        group = [r for r in P.index
                 if any(re.search(pt, str(r), re.I) for pt in pats)]
        row["n_rows_in_reference"] = len(group)
        if group:
            inside = sub.loc[group].sum().sum()
            outside = sub.drop(index=group).sum(axis=1)
            runner = float(outside.max()) if len(outside) else 0.0
            if cfg.statistic == "top":      # legacy: dominance of the top type
                order0 = sub.sum(axis=1).sort_values(ascending=False)
                inside = float(order0.iloc[0])
                runner = float(order0.iloc[1]) if len(order0) > 1 else 0.0
            row.update(coverage=cov, separability=float(inside / (runner + 1e-12)),
                       best_type="|".join(map(str, group[:3])) + ("..." if len(group) > 3 else ""),
                       representable=bool(cov >= cfg.coverage and
                                          inside / (runner + 1e-12) >= cfg.min_sep),
                       reason="")
            if not row["representable"]:
                rs = []
                if cov < cfg.coverage:
                    rs.append(REASONS["low_coverage"])
                if inside / (runner + 1e-12) < cfg.min_sep:
                    rs.append(REASONS["not_separable"])
                row["reason"] = "; ".join(rs)
            else:
                row["reason"] = REASONS["ok"]
            if panel_set is not None and len(on_panel) < cfg.min_markers:
                row.update(representable=False, reason=REASONS["off_panel"])
            rows.append(row)
            continue
        score = sub.sum(axis=1)
        order = score.sort_values(ascending=False)
        best = order.index[0]
        if float(order.iloc[0]) <= 1e-12:
            row.update(coverage=cov, separability=np.nan, best_type="",
                       representable=False, reason=REASONS["no_signal"])
            rows.append(row)
            continue
        if cand in score.index:
            # the candidate has its own reference row: how specific is it?
            own = float(score.loc[cand])
            other = score.drop(index=cand)
            runner = float(other.max()) if len(other) else 0.0
            sep = own / (runner + 1e-12)
        else:
            # candidate absent from the reference: does anything stand in for it?
            runner = float(order.iloc[1]) if len(order) > 1 else 0.0
            sep = float(order.iloc[0]) / (runner + 1e-12)

        # no row for this population: no matter how close the proxy looks,
        # the reference structurally cannot represent it
        row.update(coverage=cov, separability=sep, best_type=str(best),
                   representable=False, reason=REASONS["absent"])
        rows.append(row)
        continue

    df = pd.DataFrame(rows).sort_values(
        ["representable", "separability"], ascending=[True, True]
    ).reset_index(drop=True)
    return df


def summarise(df: pd.DataFrame, config: AuditConfig | None = None) -> dict:
    cfg = config or AuditConfig()
    ok = df[df.representable]
    bad = df[~df.representable]
    sep = df.separability.dropna()
    has_row = df[df.get("n_rows_in_reference", pd.Series(0, index=df.index)).fillna(0) > 0]
    return {
        "n_candidates": int(len(df)),
        "n_representable": int(len(ok)),
        "n_not_representable": int(len(bad)),
        "not_representable": bad.candidate.tolist(),
        "max_separability": float(sep.max()) if len(sep) else None,
        "max_separability_among_reference_rows":
            float(has_row.separability.dropna().max()) if len(has_row) else None,
        "n_candidates_absent_from_reference":
            int((df.get("n_rows_in_reference", pd.Series(0, index=df.index)).fillna(0) == 0).sum()),
        "median_separability": float(sep.median()) if len(sep) else None,
        "min_sep_threshold": cfg.min_sep,
        "reference_types": int(df.best_type.replace("", np.nan).nunique()),
        "verdict": ("reference is adequate for the audited populations"
                    if not len(bad) else
                    "reference cannot represent %d of %d audited populations"
                    % (len(bad), len(df))),
    }
