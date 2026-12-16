# -*- coding: utf-8 -*-
"""Reference loaders.

Supported inputs
----------------
*.h5ad   cells x genes with a label column          --labels cell_type
         or spots x genes with a proportion matrix  --prop obsm/prop
*.npz    pre-aggregated: keys profiles / types / genes (our pipeline format)
*.csv    type x gene matrix (first column = type)   or cells x genes with
*.tsv    a label column named by --labels
*.mtx directory (10x style) is not supported here; convert with scanpy first.
"""
from __future__ import annotations

import os
from typing import Iterable, Optional, Tuple

import numpy as np
import pandas as pd


def _read_table(path: str) -> pd.DataFrame:
    sep = "\t" if path.endswith((".tsv", ".txt")) else ","
    return pd.read_csv(path, sep=sep, index_col=0, low_memory=False)


def load_profiles(
    path: str,
    labels: Optional[str] = None,
    prop: Optional[str] = None,
    layer: Optional[str] = None,
) -> Tuple[pd.DataFrame, Optional[set]]:
    """Return (type x gene profiles, gene universe or None)."""
    ext = os.path.splitext(path)[1].lower()

    if ext == ".npz":
        z = np.load(path, allow_pickle=True)
        prof = z["profiles"]
        if isinstance(prof, np.ndarray) and prof.dtype == object:
            prof = prof[0]
        prof = np.asarray(prof, dtype=float)
        if prof.ndim == 3:          # (replicate, type, gene) -> first replicate
            prof = prof[0]
        types = [str(t) for t in z["types"]]
        genes = [str(g) for g in z["genes"]]
        return pd.DataFrame(prof, index=types, columns=genes), None

    if ext in (".h5ad", ".h5"):
        try:
            import anndata as ad
        except ImportError as e:  # pragma: no cover
            raise SystemExit("reading .h5ad needs anndata: pip install 'refaudit[h5ad]'") from e
        A = ad.read_h5ad(path)
        genes = [str(g) for g in A.var_names]
        X = A.layers[layer] if (layer and layer in A.layers) else A.X
        X = np.asarray(X.todense()) if hasattr(X, "todense") else np.asarray(X)
        X = np.nan_to_num(X.astype(float), nan=0.0, posinf=0.0, neginf=0.0)

        if prop:
            key = prop.split("/")[-1]
            obj = A.obsm[key] if key in A.obsm else A.obs[key]
            P = obj.values if hasattr(obj, "values") else np.asarray(obj)
            P = np.nan_to_num(np.asarray(P, dtype=float), nan=0.0)
            cols = list(getattr(obj, "columns", [f"t{i}" for i in range(P.shape[1])]))
            prof = P.T @ X
            return pd.DataFrame(prof, index=[str(c) for c in cols], columns=genes), None

        if not labels or labels not in A.obs:
            raise SystemExit(
                "for cell-level .h5ad pass --labels <obs column> "
                "(or --prop <obsm key> for spot-level proportions)"
            )
        lab = A.obs[labels].astype(str).values
        types = sorted(set(lab))
        prof = np.vstack([X[lab == t].sum(axis=0) for t in types])
        return pd.DataFrame(prof, index=types, columns=genes), None

    if ext in (".csv", ".tsv", ".txt"):
        df = _read_table(path)
        if labels and labels in df.columns:
            lab = df.pop(labels).astype(str).values
            X = np.nan_to_num(df.values.astype(float), nan=0.0)
            types = sorted(set(lab))
            prof = np.vstack([X[lab == t].sum(axis=0) for t in types])
            return pd.DataFrame(prof, index=types, columns=[str(g) for g in df.columns]), None
        # assume pre-aggregated type x gene
        df.index = df.index.astype(str)
        return df.astype(float), None

    raise SystemExit(f"unsupported reference format: {ext}")


def load_markers(path: Optional[str]) -> dict:
    if not path:
        from .markers import MARKERS
        return {k: list(v) for k, v in MARKERS.items()}
    df = pd.read_csv(path)
    cols = {c.lower(): c for c in df.columns}
    c_cand = cols.get("candidate") or cols.get("cell_type") or df.columns[0]
    c_gene = cols.get("gene") or cols.get("marker") or df.columns[1]
    out = {}
    for cand, sub in df.groupby(c_cand):
        out[str(cand)] = [str(g) for g in sub[c_gene].tolist()]
    if not out:
        raise SystemExit(f"no markers parsed from {path}")
    return out


def load_panel(path: Optional[str]) -> Optional[set]:
    """A gene panel (one gene per line, or a CSV with a gene column)."""
    if not path:
        return None
    if path.endswith((".csv", ".tsv")):
        df = pd.read_csv(path, sep="\t" if path.endswith(".tsv") else ",")
        col = next((c for c in df.columns if c.lower() in ("gene", "genes", "symbol")),
                   df.columns[0])
        return set(df[col].astype(str))
    with open(path, encoding="utf-8") as f:
        return {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
