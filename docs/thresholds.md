# Thresholds

Every number here is a default, not a law. The bands were calibrated on the audits run for
the accompanying manuscript, so a separability value can be read without re-deriving the
scale. Bands are deliberately coarse: the statistic is a ratio of summed marker expression,
and three significant figures would be false precision.

Print this table at any time:

```bash
refaudit --thresholds
```

## Decision thresholds

| parameter | default | meaning | why this value |
|---|---|---|---|
| `min_sep` | **2.0** | ratio between a population's marker score and the best reference type outside it | below ~2 the profiles overlap enough that mass moves between them under any algorithm |
| `coverage` | **0.5** | fraction of a population's markers expressed somewhere in the reference | markers mostly absent cannot be fitted even if a same-named row exists |
| `min_markers` | **3** | markers that must exist in the reference gene universe | one or two genes is not evidence; below 3 the ratio is single-gene noise |
| `expr_threshold` | **1e-4** | absolute floor on a marker's row-normalised fraction (0.01% of a type's transcriptome) | relative-to-global-maximum thresholds collapse on real tissue, where one abundant type sets the scale |

## Interpretation bands

| separability | label | how to read it | real examples |
|---|---|---|---|
| < 1.2 | indistinguishable | cannot tell this population from its neighbour; expect leakage, report the pair together | sinoatrial conduction vs `SAN_P_cell` **1.04**; interim reference, conduction vs all types **1.00** (tied) |
| 1.2 – 2.0 | unstable | some signal, fails the default threshold; results move with panel, depth or donor | sinoatrial pericyte **1.72**; interim endothelium **1.76** |
| 2.0 – 3.0 | marginal | passes, but only just; distrust absolute proportions | interim reference maximum **2.66** (legacy statistic, among the two
 populations the exact-name variant matched); sinoatrial glia **2.30**; activated fibroblast **2.58** |
| 3.0 – 5.0 | usable | can be estimated; appreciable but not dominant leakage under degradation | fibroblast **3.76**, smooth muscle **4.17**, mast **4.13** |
| > 5.0 | strong | markers are specific; omitting this population shows up in aggregate error rather than failing silently | cardiomyocyte **14.65**; curated pericyte **5.53**; interim cardiomyocyte **5.92** |

## Failure modes

| reason | what it means operationally |
|---|---|
| population has no row in the reference | **structurally unrepresentable**: add the population or state it is out of scope; no algorithm fixes this |
| markers not expressed above threshold | markers absent or near-absent; check panel and gene universe before blaming the method |
| markers absent from the targeted panel | the assay is the limit, not the atlas; change the panel before acquisition |
| best type not separated from runner-up | a row exists but overlaps a neighbour; report the two as a pair |

## Changing thresholds

`--min-sep`, `--coverage`, `--min-markers` and `--expr-threshold` are CLI flags
(`AuditConfig`). If you lower `min_sep` to 1.5, say so in the methods — the verdict is only
as meaningful as the stated threshold.
