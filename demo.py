# -*- coding: utf-8 -*-
"""Run the three validation checks described in README.md.

    python demo.py                     # from the repository root
"""
from __future__ import annotations

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _root():
    """Archive layout: demo.py lives in <archive>/refaudit/, data sits beside it.
    Repository layout: demo.py lives at the root, so the root is the repository.
    """
    d = HERE
    for _ in range(2):
        if os.path.isdir(os.path.join(d, "data")) or os.path.isfile(
                os.path.join(d, "environment.yml")):
            return d
        d = os.path.dirname(d)
    return HERE


ROOT = _root()
RES = os.path.join(ROOT, "results")
HCA = os.path.join(ROOT, "data", "external", "heartcellatlas")


FAILED = []


def run(args, outs=()):
    cmd = [sys.executable, "-m", "refaudit"] + args
    print("\n$ refaudit " + " ".join(args), flush=True)
    pkg = os.path.join(ROOT, "refaudit")
    rc = subprocess.run(cmd, cwd=pkg if os.path.isdir(pkg) else ROOT, check=False).returncode
    missing = [os.path.basename(o) for o in outs if not os.path.isfile(o)]
    if rc != 0 or missing:
        FAILED.append("rc=%d missing=%s" % (rc, missing))
        print(f"[FAILED] refaudit exited {rc}; missing outputs: {missing}", flush=True)


def main() -> int:
    os.makedirs(RES, exist_ok=True)

    interim = os.path.join(ROOT, "data", "processed", "pseudobulk.npz")
    if os.path.exists(interim):
        a = os.path.join(RES, "refaudit_interim.csv")
        j = os.path.join(RES, "refaudit_interim.json")
        run(["--ref", interim, "--out", a, "--json", j], [a, j])
        mk = os.path.join(RES, "markers_st1c.csv")
        if os.path.exists(mk):
            a = os.path.join(RES, "refaudit_legacy.csv")
            j = os.path.join(RES, "refaudit_legacy.json")
            run(["--ref", interim, "--markers", mk, "--no-alias", "--min-markers", "2",
                 "--statistic", "top", "--quiet", "--out", a, "--json", j], [a, j])
    else:
        # this reference ships with the package, so a missing copy is a failure, not a skip
        FAILED.append(f"shipped input missing: {interim}")
        print(f"[FAILED] shipped input missing: {interim}")

    san = os.path.join(HCA, "visium-FFPE_SAN_lognormalised.h5ad")
    panel = os.path.join(RES, "xenium_477_panel.txt")
    if os.path.exists(san):
        a = os.path.join(RES, "refaudit_san.csv")
        j = os.path.join(RES, "refaudit_san.json")
        run(["--ref", san, "--prop", "obsm/prop", "--out", a, "--json", j], [a, j])
        if os.path.exists(panel):
            a = os.path.join(RES, "refaudit_san_xeniumpanel.csv")
            j = os.path.join(RES, "refaudit_san_xeniumpanel.json")
            run(["--ref", san, "--prop", "obsm/prop", "--panel", panel, "--quiet",
                 "--out", a, "--json", j], [a, j])
    else:
        print(f"[skip] {san} not found (external data, not redistributed)")
    if FAILED:
        print("demo: %d step(s) failed: %s" % (len(FAILED), FAILED))
        return 1
    print("demo: shipped-input checks completed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
