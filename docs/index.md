# refaudit

> **Install**: `pip install .` from the repository root; import name and command are `refaudit`.

**Ask, before you fit anything: can this reference represent the population at all?**

`refaudit` scores a single-cell or spot-proportion reference against a list of candidate
populations and reports, per population, whether the reference can represent it. It never
looks at the spatial data. That is deliberate: the audit is a property of the reference
alone, so it can run before acquisition, before algorithm choice, and before the results
section is written.

The failure it catches is *silent*. When a reference lacks a rare population, reconstruction
error barely moves, because the missing mass is absorbed by the transcriptionally nearest
type. Aggregate accuracy will not tell you. This will.

## Install

```bash
pip install .                     # numpy + pandas only
pip install ".[h5ad]"             # + anndata/h5py for .h5ad input
```

The distribution name is `spatial-refaudit` and there is **no PyPI release yet**: the
PyPI name `refaudit` belongs to an unrelated project. Install from a clone; the import
name and the command are both `refaudit`.

## Thirty-second example

```bash
refaudit --ref docs/example_reference.csv --markers docs/example_markers.csv --out refaudit_example.csv
```

```
candidate  n_in_reference  n_rows_in_reference n_on_panel coverage separability best_type                                                        reason
PACEMAKER               3                    0                1.00         1.01      RARE population has no row in the reference (proxy ratio reported)
     RARE               3                    1                1.00         1.01      RARE                        best type not separated from runner-up
       FB               3                    1                1.00         2.39        FB                                                 representable
       CM               3                    1                1.00         2.99        CM                                                 representable
       EC               3                    1                1.00         3.96        EC                                                 representable
reference cannot represent 2 of 5 audited populations: PACEMAKER, RARE
max separability 3.96 (threshold 2.0) -> refaudit_example.csv

```

Read it as: this reference can estimate `FB`, `CM` and `EC`, it cannot separate `RARE`
from its neighbour `NEUR` (the ratio stays near 1), and `PACEMAKER` has no row at all --
no algorithm recovers a population the reference never contained.

Both inputs ship in this repository (`docs/example_reference.csv`,
`docs/example_markers.csv`), so the block above is what the command prints, not an
illustration: 6 types x 12 genes, 5 candidates, 2 not representable, maximum
separability 3.96 against the default 2.0 cutoff. The run writes
`refaudit_example.csv` into the current directory.
## The four numbers

| quantity | definition |
|---|---|
| `n_in_reference` | markers present in the reference's gene universe |
| `n_rows_in_reference` | subtype rows matched to the population (a fine atlas represents `CM` as `aCM1..aCM4`, `vCM1..vCM6`) |
| `coverage` | fraction of markers reaching 0.01% of a type's transcriptome (`--expr-threshold`) |
| `separability` | marker score of the population's row group ÷ best score outside it |

A population is **representable** when coverage ≥ 0.5 and separability ≥ 2.0.
A population with **no matching row** is always reported as not representable, with the
closest proxy's ratio kept as a diagnostic — a close proxy is exactly what makes the
subsequent failure silent.

## Three things it is used for

1. **Before fitting** — decide whether the atlas can support the question at all.
2. **Before acquisition** — `--panel xenium_477.txt` tells you whether a targeted panel
   can even see your population (in our data, 17 of 24 populations fail on a 477-gene
   panel; conduction keeps 1 of 11 markers).
3. **In review** — a machine-readable verdict per population instead of "we think the
   reference is adequate".

## Links

- [Thresholds](thresholds.md) — what the numbers mean, and where they come from
- [Validation](validation.md) — three checks against published data
- [API](api.md) — use it from Python

## Caveats

- Marker sets are probes, not truth. Supply your own (`--markers markers.csv`) and extend
  name matching (`--alias aliases.csv`).
- `separability` is a ratio of summed marker expression, not a classifier accuracy. Passing
  means "worth fitting"; failing means "do not expect recovery".
- Thresholds are conventions. If you change them, state the values you used.

MIT licensed.
