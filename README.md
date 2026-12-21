# refaudit

[![CI](https://github.com/doctorcuilikun/spatial-refaudit/actions/workflows/container.yml/badge.svg)](https://github.com/doctorcuilikun/spatial-refaudit/actions/workflows/container.yml)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **Install**: `pip install ./refaudit`（在本归档或仓库根目录运行）。截至本版本尚未发布到 PyPI：`refaudit` 名称已被无关包占用，若日后发布将使用 `spatial-refaudit`；import 名与命令行均为 `refaudit`。
>
> The CI workflow itself is committed at `.github/workflows/container.yml`
> (three jobs: unit tests, minimal CLI image build, and — in the deposited
> archive repository, where the payload is present — a full reproducibility
> image that runs the verification chain inside the container).

**Ask, before you fit anything: does this reference contain the population at all?**

`refaudit` scores a single-cell (or spot-proportion) reference against a list of
candidate populations and reports, per population, whether the reference can
represent it. It never looks at the spatial data. That is deliberate: the audit is
a property of the reference alone, so it can be run before data acquisition,
before choosing an algorithm, and before writing the results section.

The failure it is designed to catch is *silent*: when a reference lacks a rare
population, reconstruction error barely moves, because the missing mass is
absorbed by the transcriptionally nearest type. Aggregate accuracy will not tell
you. This will.

## Install

```bash
pip install -e ./refaudit            # numpy + pandas only
pip install -e './refaudit[h5ad]'    # + anndata/h5py for .h5ad input
```

## Use

```bash
# cell-level reference with a label column
# for an atlas the tool was not calibrated on: ordering only, no cutoff
refaudit --ref atlas.h5ad --labels cell_type --rank

# if you have labelled outcomes on that reference: refit the cutoff
refaudit --ref atlas.h5ad --labels cell_type --calibrate labels.csv   # labels.csv: columns candidate,unrepresentable (bring your own)

refaudit --ref atlas.h5ad --labels cell_type

# spot-level reference described by per-spot proportions (cell2location output)
refaudit --ref visium.h5ad --prop prop

# pre-aggregated type x gene matrix
refaudit --ref pseudobulk.csv

# test a targeted panel before buying it
refaudit --ref atlas.h5ad --labels cell_type --panel xenium_477.txt

# fail a pipeline when a population is unrepresentable
refaudit --ref atlas.h5ad --labels cell_type --strict
```

Outputs a per-population CSV (`--out`), an optional summary JSON (`--json`), and a
one-screen table. Exit code 2 with `--strict` when any audited population fails.

## What the numbers mean

For candidate population *P* with marker set *M*:

| quantity | definition |
|---|---|
| `n_in_reference` | markers of *M* present in the reference's gene universe |
| `n_rows_in_reference` | reference rows (subtypes) matched to *P* — a fine-grained atlas represents *P* as a group (`CM` → `aCM1..aCM4`, `vCM1..vCM6`) |
| `coverage` | fraction of *M* reaching 0.01% of a type's transcriptome (`--expr-threshold`, default 1e-4) |
| `separability` | marker score of *P*'s row group ÷ best score outside the group |
| `representable` | coverage ≥ 0.5 **and** separability ≥ `--min-sep` (default 2.0) |

A population with **no row at all** is always reported as not representable, with
the best proxy's ratio kept as a diagnostic — a close proxy is exactly what makes
the subsequent failure silent.

## Reading the output

- `representable` — fine, this population can be estimated.
- `population has no row in the reference` — add it, or state that it is out of
  scope. No algorithm fixes this.
- `not separable` — a row exists but its markers do not distinguish it from a
  neighbour. Expect the two to trade mass; report them as a pair.
- `markers absent from the targeted panel` — the panel, not the atlas, is the
  limit.

## Validation

### Test suite and reproducible environment

The CI workflow (`.github/workflows/container.yml`) runs the unit tests on
Python 3.10–3.13, builds the documentation with mkdocs, and builds the
minimal CLI image, exercising its command modes. All 20 unit tests pass locally
(Python 3.11 and 3.13).

```bash
python -m pytest tests -q                       # 20 passed
refaudit --demo-removal                          # no external data needed
```

`Dockerfile.cli` builds a minimal Python 3.11 CLI image (~200 MB). It needs no
external data, and it is the image CI builds:

```bash
docker build -f Dockerfile.cli -t refaudit:1.1.0 .
docker run --rm refaudit:1.1.0 --demo-removal

# Singularity/Apptainer from the same definition
apptainer build refaudit_1.1.0.sif docker-daemon://refaudit:1.1.0
```

The pinned analysis stack used for the full analysis is recorded in `environment.yml`
and `environment.lock.yml` in the deposited archive; this repository ships only the
minimal CLI image.

`docs/` is published with mkdocs (`python -m mkdocs build -f mkdocs.yml -d site`, also
run in CI); `python scripts/build_docs.py` renders the same pages into `site/` with
nothing but `markdown` installed, for machines without mkdocs.

Three checks ship with the repo. `python demo.py` reads

```
data/processed/pseudobulk.npz                     # interim reference, type x gene
results/markers_st1c.csv                          # the original marker list
results/xenium_477_panel.txt                      # targeted panel gene list
data/external/heartcellatlas/visium-FFPE_SAN_lognormalised.h5ad
```

and skips, with a `[skip]` line, whatever is absent:

1. **Legacy reproduction.** The interim marker-calibrated reference used in the
   manuscript gives **2.66×** maximum separability (`results/refaudit_legacy.json`,
   `max_separability_among_reference_rows`, Neuronal) when audited with the original
   marker list, `--no-alias --min-markers 2 --statistic top` — the best of the two
   populations that exact-name matching could place at all. The recommended
   (group-matched, own/runner) run gives **4.28×** on the same reference, because
   it counts subtypes the exact-name variant misses.
2. **Real atlas.** On the 49-type human sinoatrial-node atlas
   (`results/refaudit_san.csv`) the audit separates cardiomyocyte, fibroblast,
   endothelial, macrophage, adipocyte and mast populations (3.2–9.0×) and flags
   **conduction** as inseparable from the pacemaker row `SAN_P_cell` (1.04×): the two
   will trade mass whichever method is fitted. The ablation in the manuscript is a
   separate read-out on a different pair — dropping the `SAN_P_cell` row sends 0.298
   of its mass to `NC2_glial_NGF+`, the neighbouring glial row
   (`results/kanemaru_conduction_ablation_FFPE.csv`).
3. **Panel audit.** Against the 477-gene Xenium panel, 17 of 24 populations fail;
   conduction retains **1 of 11** markers, glia 1 of 10. A targeted panel can make
   a population invisible no matter how good the atlas is.

### Reference-removal demo (no data needed)

`refaudit --demo-removal` builds a fixed-seed synthetic panel, deletes the rare
row from the reference, and prints the resulting recall collapse, the absorption
of the missing mass into the most similar retained type, and the pre-fit audit
flagging that deletion before any fit.

    refaudit --demo-removal

The synthetic numbers illustrate the mechanism, not an effect size. The
manuscript's aggregate-error values (RMSE 0.0684 -> 0.0636 over 20 seeds) come
from the analysis archive accompanying the submission, where they are
re-derived by its verification script.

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
The deposited archive provides these three commands as `code/reproduce_tables.py`
(`python code/reproduce_tables.py`), which also compares every regenerated cell against the
shipped copies and exits non-zero on any difference.

## Caveats

- Marker sets are probes, not truth. Supply your own with `--markers
  markers.csv` (columns `candidate,gene`) and extend name matching with
  `--alias aliases.csv` (columns `candidate,regex`).
- `separability` is a ratio of summed marker expression, not a classifier
  accuracy. It is a screen, not a guarantee: passing means "worth fitting",
  failing means "do not expect recovery".
- Thresholds are conventions. `--min-sep 1.5` will pass more populations; state
  the threshold you used.

## License and code availability

MIT — an OSI-approved permissive license (https://opensource.org/licenses/MIT).
This repository holds the `refaudit` package; the full analysis code, result
tables and figures are deposited in a versioned Zenodo archive accompanying the
manuscript. See the manuscript's Code availability section for the archive
identifier and license statement. There are no restrictions on use by
non-academics.


## Exact conformal quantiles (v1.1.0)

`refaudit.exact_conformal_quantile(scores, alpha)` returns the finite-sample split-conformal cutoff: the `k`-th smallest score, `k = ceil((n+1)(1-alpha))`. When `k > n` the calibration set is too small for that level and the function returns `inf` (an unbounded interval) rather than an anti-conservative cutoff. `refaudit.empirical_coverage(cal, test, alpha)` applies it. Earlier manuscript tables used an interpolated `np.quantile`; the two differ by up to 2.2 percentage points of coverage in our benchmarks. `interpolated_quantile` is retained only to reproduce those historical tables
(the comparison is `results/method_validity_conformal.csv`: 2.222 pp of coverage at
40 calibration points, 0.167 pp at 612).

```python
from refaudit import exact_conformal_quantile
q = exact_conformal_quantile(calibration_scores, alpha=0.1)
```
