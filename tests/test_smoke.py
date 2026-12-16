# -*- coding: utf-8 -*-
"""Smoke tests: python -m pytest refaudit/tests -q"""
import numpy as np
import pandas as pd

from refaudit.core import AuditConfig, audit, normalise, summarise

GENES = ["A1", "A2", "A3", "B1", "B2", "B3", "C1", "C2", "C3", "X1", "X2"]
TYPES = ["Alpha", "Beta", "Gamma"]


def make_profiles():
    """Alpha, Beta and Gamma each carry a private 3-gene block."""
    P = pd.DataFrame(0.0, index=TYPES, columns=GENES)
    P.loc["Alpha", ["A1", "A2", "A3"]] = [10, 8, 6]
    P.loc["Beta", ["B1", "B2", "B3"]] = [9, 7, 5]
    P.loc["Gamma", ["C1", "C2", "C3"]] = [7, 6, 4]
    P["X1"] = 1.0   # shared background
    P["X2"] = 0.5
    return P


def test_normalise_rows_sum_to_one():
    P = normalise(make_profiles())
    assert np.allclose(P.sum(axis=1).values, 1.0)


def test_present_and_separable_is_representable():
    df = audit(make_profiles(), {"Alpha": ["A1", "A2", "A3"]},
               config=AuditConfig(min_sep=2.0))
    row = df.set_index("candidate").loc["Alpha"]
    assert bool(row.representable)
    assert row.separability > 2.0
    assert row.n_rows_in_reference == 1


def test_absent_population_is_never_representable():
    df = audit(make_profiles(), {"Delta": ["A1", "A2", "A3"]},
               config=AuditConfig(min_sep=1.0))
    row = df.set_index("candidate").loc["Delta"]
    assert not bool(row.representable)
    assert "no row" in row.reason


def test_shared_markers_are_not_separable():
    # same block used by two types -> ratio ~1, must be flagged
    P = make_profiles()
    P.loc["Beta", ["A1", "A2", "A3"]] = [10, 8, 6]
    df = audit(P, {"Alpha": ["A1", "A2", "A3"]},
               config=AuditConfig(min_sep=2.0))
    row = df.set_index("candidate").loc["Alpha"]
    assert not bool(row.representable)


def test_panel_can_block_a_population():
    df = audit(make_profiles(), {"Alpha": ["A1", "A2", "A3"]},
               panel={"A1"}, config=AuditConfig(min_sep=2.0))
    row = df.set_index("candidate").loc["Alpha"]
    assert not bool(row.representable)
    assert "panel" in row.reason


def test_low_coverage_flagged():
    P = make_profiles()
    P[["A2", "A3"]] = 0.0
    df = audit(P, {"Alpha": ["A1", "A2", "A3"]},
               config=AuditConfig(min_sep=2.0, coverage=0.5))
    row = df.set_index("candidate").loc["Alpha"]
    assert not bool(row.representable)


def test_alias_matches_subtypes():
    P = make_profiles()
    P.index = ["aCM1", "aCM2", "FB1"]
    df = audit(P, {"Cardiomyocyte": ["A1", "A2", "A3"]},
               aliases={"Cardiomyocyte": [r"cm\d"]},
               config=AuditConfig(min_sep=2.0))
    row = df.set_index("candidate").loc["Cardiomyocyte"]
    assert row.n_rows_in_reference == 2
    assert bool(row.representable)


def test_summary_counts():
    df = audit(make_profiles(), {"Alpha": ["A1", "A2", "A3"],
                                 "Delta": ["B1", "B2", "B3"]})
    s = summarise(df)
    assert s["n_candidates"] == 2
    assert s["n_not_representable"] == 1
    assert s["not_representable"] == ["Delta"]
    assert s["max_separability"] > 0
