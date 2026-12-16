"""Tests for the two output modes added for the resubmission (rank / calibrate)."""
import numpy as np
import pandas as pd

from refaudit.cli import _calibrate, main, _n_for_lower_bound, _rank_table, _wilson


def _frame(seps, names=None):
    n = len(seps)
    return pd.DataFrame({
        "candidate": names or [f"c{i}" for i in range(n)],
        "separability": seps,
        "best_type": ["t"] * n,
        "reason": [""] * n,
    })


def test_wilson_matches_known_value():
    lo, hi = _wilson(10, 10)
    assert 0.69 < lo < 0.73 and hi == 1.0


def test_n_for_lower_bound_is_the_smallest():
    n = _n_for_lower_bound(1.0, 0.80)
    assert n == 16
    assert _wilson(n, n)[0] >= 0.80
    assert _wilson(n - 1, n - 1)[0] < 0.80


def test_n_for_lower_bound_impossible_when_sens_below_target():
    assert _n_for_lower_bound(0.75, 0.80) == -1


def test_rank_table_separates_no_evidence_from_ranked():
    df = _frame([np.nan, 0.5, 1.0, 2.0, 8.0],
                ["ghost", "low", "mid", "ok", "great"])
    txt = _rank_table(df)
    assert "NO-EVIDENCE" in txt and "ghost" in txt
    assert txt.index("ghost") < txt.index("Ranked by separability")
    assert "FLAG" in txt


def test_calibrate_recovers_planted_cutoff(tmp_path):
    seps = [0.4, 0.6, 0.8, 1.2, 1.4, 1.6, 2.2, 2.6, 3.0, 4.0]
    truth = [1, 1, 1, 1, 1, 0, 0, 0, 0, 0]
    df = _frame(seps)
    lab = pd.DataFrame({"candidate": df.candidate, "unrepresentable": truth})
    p = tmp_path / "labels.csv"
    lab.to_csv(p, index=False)
    txt, tab = _calibrate(df, str(p), 0.80)
    best = tab.sort_values(["youden", "threshold"], ascending=[False, True]).iloc[0]
    assert 1.4 <= best.threshold <= 2.2
    assert best.sens == 1.0 and best.spec == 1.0
    assert "sensitivity 1.000" in txt
    assert "need about 16 positive" in txt


def test_removal_demo_reproduces_silent_collapse():
    from refaudit.cli import removal_demo_metrics
    m = removal_demo_metrics(seed=0)
    assert m["recall_complete"] > 0.5
    assert m["recall_removed"] == 0.0
    assert m["cm_shift"] > 0                    # missing mass absorbed by CM
    assert m["audit_full_flagged"] is False     # complete reference passes
    assert m["audit_removed_flagged"] is True   # deletion flagged before any fit
def test_expr_threshold_flag_changes_coverage(tmp_path):
    """--expr-threshold must reach AuditConfig and change the coverage column."""
    ref = tmp_path / "ref.csv"
    ref.write_text("type,g1,g2,g3,g4,g5,g6\nA,9,8,7,0,0,0\nB,0,0,0,7,8,9\n",
                   encoding="utf-8")
    mk = tmp_path / "mk.csv"
    mk.write_text("candidate,gene\nA,g1\nA,g2\nA,g3\nB,g4\nB,g5\nB,g6\n",
                  encoding="utf-8")
    out = tmp_path / "o.csv"

    def run(thr):
        rc = main(["--ref", str(ref), "--markers", str(mk), "--expr-threshold", thr,
                   "--out", str(out), "--quiet"])
        assert rc == 0
        return pd.read_csv(out).set_index("candidate")["coverage"].round(6).tolist()

    loose = run("0.000001")
    strict = run("0.9")
    assert loose != strict, "expr_threshold had no effect"
    assert strict == [0.0, 0.0]
