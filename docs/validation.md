# Validation

Three checks, each reproducible from public data. Run them all with `python demo.py`
after placing:

```
data/processed/pseudobulk.npz                     # interim reference
results/markers_st1c.csv                          # original marker list
results/xenium_477_panel.txt                      # targeted panel gene list
data/external/heartcellatlas/visium-FFPE_SAN_lognormalised.h5ad
```

A missing shipped input is a failure; missing external data are skipped with a `[skip]` line. The outputs below are the shipped
result files of the deposited analysis archive (`results/refaudit_*.csv`).

## 1. Legacy reproduction — 2.66×

The interim marker-calibrated reference used in the manuscript gives **2.66×** maximum
separability among the populations its exact-name matching could place at all
(`refaudit_legacy.json`, `max_separability_among_reference_rows`; Neuronal) when audited
with its original marker list:

```bash
refaudit --ref pseudobulk.npz --markers markers_st1c.csv \
         --no-alias --min-markers 2 --statistic top
```

The recommended run (group matching, own/runner statistic) gives **4.28×** on the same
reference, because it counts subtype rows the exact-name variant misses. Both numbers are
correct; they answer slightly different questions. The legacy value is kept so that the
manuscript's figure can be reproduced exactly.

## 2. Real atlas — confusable pairs are named before fitting

On a 49-type human sinoatrial-node reference:

| population | separability | verdict |
|---|---|---|
| cardiomyocyte | 3.98 | representable |
| fibroblast | 5.37 | representable |
| macrophage | 4.24 | representable |
| endothelial | 6.9–9.0 | representable |
| pericyte | 1.72 | unstable |
| **conduction** | **1.04** | **not separated from the pacemaker row `SAN_P_cell`** |

These are the separabilities of `results/refaudit_san.csv`; conduction is the only
cardiac population whose best match is the pacemaker row rather than a distinct row.

The ablation in the manuscript is a separate read-out and a different pair: dropping the
`SAN_P_cell` row sends 0.298 of its mass to `NC2_glial_NGF+`, the neighbouring glial row
(`results/kanemaru_conduction_ablation_FFPE.csv`). The audit names the pair that will
trade mass; it does not, on its own, predict which row absorbs a deletion.

## 3. Panel audit — the assay can be the limit

Against the 477-gene Xenium panel, **17 of 24** populations fail; conduction retains
**1 of 11** markers and glia 1 of 10.

```bash
refaudit --ref atlas.h5ad --labels cell_type --panel xenium_477.txt
```

A targeted panel can make a population invisible no matter how complete the atlas is.
This is the check to run *before* buying a panel.

## Reproduction notes

- All three runs are read-only; no network access is required.
- The unit tests include the split-conformal cutoff (`tests/test_conformal.py`): the
  exact rule is the `k = ceil((n+1)(1-alpha))`-th smallest score, and it returns `inf`
  when the calibration set is too small rather than clamping to the maximum.
- The unit tests (`pytest tests -q`) exercise absent populations, shared markers
  (a ratio near 1), low coverage, panel blocking and alias matching on synthetic data.

### Reproducing the archived audit tables

`refaudit_interim.csv`, `refaudit_interim_st1c.csv` and `refaudit_legacy.csv` predate two
defaults of the released tool, so a plain `python demo.py` run does **not**
reproduce them cell for cell:

* coverage used the relative rule "marker peak reaches 2% of the reference's global
  maximum", recorded in the sidecars as `expr_threshold: 0.02`. In the current absolute
  row-normalised units that is 1.36646e-05 for this reference; any floor in
  (0, 7.411e-05] reproduces the archived coverage column (bisection against the shipped
  table). The shipped default 1e-4 is outside that interval and changes 19 of 24 coverage
  cells, while every separability value stays identical to 1e-6.
* the built-in alias set now matches one reference row for the myeloid candidates where
  those runs grouped `Macro` with `Lymphoid`, which moves 4 separability cells
  (`Macrophage`, `Macrophage_LYVEhi`, `Macrophage_SPP1hi`, `Monocyte`) and flips the
  archived `representable` verdict of `Macrophage_LYVEhi` (2.88 in the archived table and
  in the registry, 1.88 with today's built-in aliases).

Both differences are now expressible from the command line, and with them the archived
tables reproduce **cell for cell** (measured: 24/24 on `coverage`, `separability`,
`n_rows_in_reference` and `representable` for `refaudit_interim.csv`; 19/19 for the other
two, which need only the threshold):

```bash
refaudit --ref data/processed/pseudobulk.npz \
         --expr-threshold 1.36646e-05 --alias refaudit/aliases_archived.csv \
         --out results/refaudit_interim.csv --json results/refaudit_interim.json

refaudit --ref data/processed/pseudobulk.npz --markers results/markers_st1c.csv \
         --expr-threshold 1.36646e-05 \
         --out results/refaudit_interim_st1c.csv --json results/refaudit_interim_st1c.json

refaudit --ref data/processed/pseudobulk.npz --markers results/markers_st1c.csv \
         --no-alias --min-markers 2 --statistic top --expr-threshold 1.36646e-05 \
         --out results/refaudit_legacy.csv --json results/refaudit_legacy.json
```

The manuscript quotes separability values from these tables (for example
`Macrophage_LYVEhi 2.88`); they belong to the archived run configuration above, and the
archived `--thresholds` record documents the defaults in force at that time.
