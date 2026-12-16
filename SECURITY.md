# Security policy

This tool reads a reference matrix (`.csv`, `.npz` or `.h5ad`) and writes a CSV/JSON report.
It makes no network access and does not execute anything from its inputs. The `.h5ad` and
`.npz` readers rely on `anndata`/`numpy`, which deserialise HDF5/npz payloads: only open
such files from sources you trust.

Report vulnerabilities privately through the repository's *Security* tab
(GitHub private vulnerability reporting). Please do not open a public issue first.
