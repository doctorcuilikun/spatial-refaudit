# Changelog

## 1.1.0 (2026-11-10)

Two output modes, because the fixed 2.0 cutoff does not transfer between atlases.

- `--rank`: ordering only, split into "no evidence at all" and a separability ranking
  with a bottom-quartile screening flag; no absolute verdict, exit code always 0.
- `--calibrate labels.csv`: refits the cutoff on the target reference from columns
  `candidate,unrepresentable`, reports sensitivity and specificity with Wilson
  intervals, and states how many labelled populations are needed for a target lower
  bound (about 16 positives and 16 negatives for 0.80 at observed accuracy 1.00).
- `--target-lower`: target Wilson lower bound for `--calibrate` (default 0.80).
- `--expr-threshold`: the coverage floor is now settable from the command line. Added
  because the archived `refaudit_*.csv` coverage columns were produced under the earlier
  relative rule (2% of the reference's global maximum) and are only reproducible with
  `--expr-threshold 1.36646e-05` on that reference; the default stays 1e-4.
- `--strict` now applies only in threshold mode, so `--rank` never fails a pipeline.
- `refaudit.conformal` ships `exact_conformal_quantile` (the `k = ceil((n+1)(1-alpha))`
  order statistic, `inf` when `k > n`), `interpolated_quantile` for reproducing earlier
  tables, and `empirical_coverage`. In `results/method_validity_conformal.csv` the two
  rules differ by up to 2.2 points of coverage (2.222 pp at 40 calibration points).

## 1.0.0 (2026-11-02)

Named **spatial-refaudit** for a future PyPI release (the name `refaudit` was already
taken by an unrelated package); no PyPI release has been made, so the package is
installed from source. In the deposited analysis archive that is `pip install ./refaudit`;
in the standalone repository it is `pip install .`. Import name and CLI remain `refaudit`.

First release.

- `refaudit` CLI: h5ad (labels / per-spot proportions), npz and CSV inputs
- group matching of candidate populations to subtype rows (regex aliases)
- panel mode: audit a targeted gene panel before acquisition
- `--thresholds`: prints the threshold table and its provenance
- `--statistic own|top`: own/runner ratio (default) or the legacy
  top/second ratio used in the manuscript's interim-reference figure
- exit code 2 with `--strict` when any population fails
- unit tests for the audit core and the CLI modes; three validation checks against
  published data
