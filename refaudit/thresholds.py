# -*- coding: utf-8 -*-
"""Threshold table and its provenance.

Every number here is a default, not a law. The bands below are calibrated on
the audits run for the accompanying manuscript (see ``docs/validation.md``),
so that a user can read a separability value without re-deriving the scale.

Bands are deliberately coarse: the statistic is a ratio of summed marker
expression, and pretending to three significant figures would be false
precision.
"""
from __future__ import annotations

#: Decision thresholds (used by :class:`refaudit.core.AuditConfig`).
THRESHOLDS = {
    "min_sep": {
        "default": 2.0,
        "meaning": "minimum marker-score ratio between a population and the "
                   "best reference type outside it",
        "why": "below ~2 the two profiles overlap enough that mass moves "
               "between them under any algorithm; 2.0 is the value used "
               "throughout the manuscript",
    },
    "coverage": {
        "default": 0.5,
        "meaning": "minimum fraction of a population's markers that must be "
                   "expressed somewhere in the reference",
        "why": "a population whose markers are mostly absent cannot be fitted "
               "even if a same-named row exists",
    },
    "min_markers": {
        "default": 3,
        "meaning": "minimum number of marker genes present in the reference "
                   "gene universe",
        "why": "one or two genes is not evidence of representability; below 3 "
               "the ratio is dominated by single-gene noise",
    },
    "expr_threshold": {
        "default": 1e-4,
        "meaning": "absolute floor on a marker's row-normalised fraction "
                   "(0.01% of a cell type's transcriptome)",
        "why": "relative-to-global-maximum thresholds collapse on real tissue, "
               "where one abundant type sets the scale",
    },
}

#: Interpretation bands for the separability ratio.
#: ``examples`` are real values from the three audits in the manuscript.
BANDS = [
    {
        "range": "< 1.2",
        "label": "indistinguishable",
        "reading": "the reference cannot tell this population from its "
                   "neighbour; expect mass to leak, report the pair together",
        "examples": "sinoatrial conduction vs SAN_P_cell 1.04; "
                    "interim reference, conduction vs all types 1.00 (tied)",
    },
    {
        "range": "1.2 - 2.0",
        "label": "unstable",
        "reading": "some signal exists but the ratio fails the default "
                   "threshold; results will move with panel, depth or donor",
        "examples": "sinoatrial pericyte 1.72; interim endothelium 1.76",
    },
    {
        "range": "2.0 - 3.0",
        "label": "marginal",
        "reading": "passes, but only just; treat absolute proportions with "
                   "caution and prefer within-reference contrasts",
        "examples": "interim reference maximum 2.66 (legacy statistic); "
                    "sinoatrial glia 2.30; GSE298023 activated fibroblast 2.58",
    },
    {
        "range": "3.0 - 5.0",
        "label": "usable",
        "reading": "the population can be estimated; expect appreciable but "
                   "not dominant leakage under reference degradation",
        "examples": "GSE298023 fibroblast 3.76, smooth muscle 4.17; "
                    "sinoatrial mast 4.13",
    },
    {
        "range": "> 5.0",
        "label": "strong",
        "reading": "markers are specific; omission of this population will "
                   "show up in aggregate error rather than fail silently",
        "examples": "GSE298023 cardiomyocyte 14.65; sinoatrial pericyte 5.53; "
                    "interim cardiomyocyte 5.92",
    },
]

#: What each failure reason means operationally.
FAILURE_MODES = [
    ("population has no row in the reference",
     "structurally unrepresentable: add the population or state it is out of "
     "scope; no algorithm fixes this"),
    ("markers not expressed above threshold",
     "the markers are absent or near-absent; check the panel and the "
     "reference's gene universe before blaming the method"),
    ("markers absent from the targeted panel",
     "the assay, not the atlas, is the limit; choose a panel that contains "
     "the markers before acquisition"),
    ("best type not separated from runner-up",
     "a row exists but overlaps a neighbour; report the two as a pair"),
]


def as_table() -> str:
    """Human-readable threshold table (used by ``refaudit --thresholds``)."""
    lines = ["Decision thresholds", "=" * 19, ""]
    for name, d in THRESHOLDS.items():
        lines.append(f"{name:<15} default={d['default']}")
        lines.append(f"    {d['meaning']}")
        lines.append(f"    rationale: {d['why']}")
        lines.append("")
    lines.append("Interpretation bands for separability")
    lines.append("-" * 37)
    for b in BANDS:
        lines.append(f"{b['range']:<12} {b['label']:<16} {b['reading']}")
        lines.append(f"{'':<12} e.g. {b['examples']}")
    lines.append("")
    lines.append("Failure modes")
    lines.append("-" * 13)
    for reason, meaning in FAILURE_MODES:
        lines.append(f"* {reason}")
        lines.append(f"    -> {meaning}")
    return "\n".join(lines)
