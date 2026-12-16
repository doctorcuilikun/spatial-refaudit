# API

```python
import pandas as pd
from refaudit import audit, summarise, AuditConfig
from refaudit.markers import MARKERS, ALIASES
```

## `audit(profiles, markers, panel=None, config=None, aliases=None)`

| argument | type | notes |
|---|---|---|
| `profiles` | `DataFrame` (type × gene) | raw counts or already normalised; rows are reference types |
| `markers` | `dict[str, list[str]]` | candidate population → marker genes |
| `panel` | `set[str]` or `None` | restrict to genes an assay can measure |
| `config` | `AuditConfig` | thresholds; see [Thresholds](thresholds.md) |
| `aliases` | `dict[str, list[str]]` or `None` | regex patterns mapping a candidate to subtype rows |

Returns a `DataFrame` with one row per candidate: `n_in_reference`,
`n_rows_in_reference`, `coverage`, `separability`, `best_type`, `representable`, `reason`.

## `summarise(df, config=None)`

Returns a dict with counts, the not-representable list, `max_separability`,
`max_separability_among_reference_rows` and a one-line `verdict`.

## `AuditConfig`

```python
AuditConfig(min_sep=2.0, min_markers=3, coverage=0.5,
            expr_threshold=1e-4, statistic="own")
```

## Building a reference from per-spot proportions

```python
from refaudit.io import load_profiles
profiles, _ = load_profiles("visium.h5ad", prop="obsm/prop")
```

`load_profiles` also accepts `labels=` for cell-level `.h5ad`, `.npz` with
`profiles/types/genes`, and type × gene CSV.

## Split-conformal cutoffs

```python
from refaudit import (exact_conformal_quantile, interpolated_quantile,
                      empirical_coverage)
```

| function | returns |
|---|---|
| `exact_conformal_quantile(scores, alpha=0.1)` | the `k`-th smallest score, `k = ceil((n+1)(1-alpha))`; `inf` when `k > n` |
| `interpolated_quantile(scores, alpha=0.1)` | `np.quantile(scores, 1-alpha)`, kept to reproduce the earlier tables |
| `empirical_coverage(cal, test, alpha=0.1, exact=True)` | fraction of `test` at or below the cutoff |

Only the exact rule carries the finite-sample guarantee: the interpolated value is not an
order statistic. The two differ by up to 2.2 points of coverage at 40 calibration points
(`results/method_validity_conformal.csv`), which is why the analysis switched to the exact rule.

## Exit codes

`0` all audited populations representable · `2` at least one fails and `--strict` was given
· `1` input error.
