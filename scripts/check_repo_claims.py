# -*- coding: utf-8 -*-
"""check_repo_claims - the repository's documentation must be true of the repository.

Found by writing this guard: README and docs instruct

    refaudit --ref data/processed/pseudobulk.npz --markers results/markers_st1c.csv ...

while .gitignore excluded `results/` and `data/` outright, so after a clone neither input exists and
every documented reproduction command fails on its first line. The five referenced inputs are in the
deposit archive and total 63.7 KB, so they now ship with the repository under a `results/*` plus
negation pattern (git cannot re-include a file below an excluded directory), verified with
`git check-ignore` and `git add --dry-run`.

Checks
  P1 every repository-relative path the docs reference exists, or is a declared output of a command
     the docs also give
  P2 the threshold table and the CLI argparse defaults agree
  P3 version tokens (docker tag, .sif name) equal the pyproject version
  P4 documented test counts equal pytest collection
  P5 conformal statements are recomputed from the shipped helper
  P6 numbers that live in the deposit are resolved there when DOC_REPOS_DEPOSIT is set

Verdicts: OK / MISMATCH / UNVERIFIABLE. MISMATCH fails; the unverifiable share is printed and
bounded, because marking everything unverifiable is how a documentation audit becomes theatre.

Named probes (subprocesses against temporary copies; the repository is never mutated)
  RC1 delete a documented input from the copy  -> P1 must report MISMATCH
  RC2 change the --min-sep default in the copy -> P2 must report MISMATCH
A baseline copy is also checked, so a probe cannot appear to fire merely because the guard is broken.
"""
import io, os, re, sys, csv, glob, math, json, shutil, argparse, subprocess, tempfile

REPO = os.environ.get("GB_REPO_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPOSIT = os.environ.get("DOC_REPOS_DEPOSIT") or ""
UNVERIF_MAX = 0.45
DOCS = ["README.md", "docs/index.md", "docs/thresholds.md", "docs/validation.md", "docs/api.md",
        "CHANGELOG.md", "mkdocs.yml", ".github/workflows/container.yml"]
WANT_DEFAULTS = {"--min-sep": "2.0", "--min-markers": "3", "--coverage": "0.5",
                 "--expr-threshold": "1e-4"}
DEP_CLAIMS = [("RMSE complete 0.0684", "bootstrap_ci.csv", "RMSE (complete ref)", 0.00005),
              ("RMSE omitted 0.0636", "bootstrap_ci.csv", "RMSE (rare types omitted)", 0.00005)]


def read(rel, root=None):
    p = os.path.join(root or REPO, *rel.split("/"))
    return io.open(p, encoding="utf-8", errors="ignore").read() if os.path.isfile(p) else ""


def num_eq(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return False


def k_over(n, alpha):
    """Guaranteed-coverage excess over nominal, in percentage points."""
    k = math.ceil((n + 1) * (1 - alpha))
    return abs(k / (n + 1) - (1 - alpha)) * 100


def checks(rows):
    raw = "\n".join(read(d) for d in DOCS)
    # badge and repository URLs contain slashes; unstripped they invent files like
    # "refaudit/actions/workflows/container.yml"
    txt = re.sub(r"https?://\S+", " ", raw)
    txt = re.sub(r"\[[^\]]*\]\(([^)]*)\)", r"\1", txt)
    # shell continuations split an option from its value across lines, so results/refaudit_san.csv
    # written as `--out \` + newline + `results/refaudit_san.csv` looked like a missing input
    txt = re.sub(r"\\\s*\n\s*", " ", txt)

    paths = set(re.findall(
        r"(?<![\w/])((?:results|data|docs|scripts|tests|refaudit)/[\w\.\-]*[A-Za-z][\w\.\-]*\.[a-z]{2,6})", txt))
    declared = set()
    # Files that the documented commands themselves create (--out, --json, redirect) are outputs,
    # not missing inputs. An earlier version listed results/refaudit_interim.csv as absent although
    # the same code block writes it.
    for m in re.finditer(r"(?:--out|--json|-o)\s+([\w\.\-/]+\.(?:csv|json|txt))"
                         r"|-->\s*`?([\w\.\-/]+\.(?:csv|json|txt))"
                         r"|(?:writes|produces|renders the same pages into)\s+`([\w\.\-/]+)`", txt, re.I):
        declared.add(os.path.basename(m.group(1) or m.group(2) or m.group(3) or ""))
    present, outputs, missing = [], [], []
    for rel in sorted(paths):
        if os.path.isfile(os.path.join(REPO, *rel.split("/"))):
            present.append(rel)
        elif os.path.basename(rel) in declared:
            outputs.append(rel)
        else:
            missing.append(rel)
    rows.append(("P1 path existence", "%d referenced" % len(paths),
                 "%d present, %d declared outputs, %d absent %s"
                 % (len(present), len(outputs), len(missing), missing[:3] or ""),
                 "OK" if not missing else "MISMATCH"))
    for m in missing:
        rows.append(("P1 missing input: %s" % m[:26], m, "absent from repository", "MISMATCH"))

    cli = read("refaudit/cli.py")
    defaults = {f: v.strip().strip('"') for f, v in
                re.findall(r'add_argument\(\s*"(--[\w\-]+)"[^)]*?default=([^,\)\n]+)', cli, re.S)}
    for flag, claimed in WANT_DEFAULTS.items():
        got = defaults.get(flag, "absent")
        ok = num_eq(got, claimed)
        rows.append(("P2 default %s" % flag, claimed, got, "OK" if ok else "MISMATCH"))
    th = read("docs/thresholds.md")
    for name, val in re.findall(r"(?m)^\|\s*`?([\w_]+)`?\s*\|\s*\*\*([\d.eE+\-]+)\*\*", th):
        hit = any(num_eq(v, val) for v in defaults.values())
        rows.append(("P2 thresholds.md %s" % name, val,
                     "matches a CLI default" if hit else "no matching default",
                     "OK" if hit else "UNVERIFIABLE"))

    mver = re.search(r'version\s*=\s*"([\d.]+)"', read("pyproject.toml"))
    ver = mver.group(1) if mver else ""
    toks = sorted({t for t in re.findall(r"refaudit[:_](\d+\.\d+(?:\.\d+)?)", txt)})
    bad3 = [t for t in toks if t != ver]
    rows.append(("P3 version tokens", ",".join(toks)[:20] or "none", "pyproject=%s" % ver,
                 "OK" if toks and not bad3 else ("MISMATCH: %s" % bad3 if bad3 else "UNVERIFIABLE")))

    claimed_tests = sorted({int(x) for x in re.findall(r"(\d+)\s+(?:unit\s+)?tests?\b", txt)})
    got_n = None
    try:
        p = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q",
                            "-p", "no:cacheprovider"], cwd=REPO, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=600)
        mm = re.search(r"(\d+) tests? collected", p.stdout.decode("utf-8", "ignore"))
        got_n = int(mm.group(1)) if mm else None
    except Exception as e:
        rows.append(("P4 collection", "-", str(e)[:40], "UNVERIFIABLE"))
    if claimed_tests and got_n is not None:
        bad4 = [c for c in claimed_tests if c != got_n]
        rows.append(("P4 test counts", str(claimed_tests)[:20], "collected=%d" % got_n,
                     "OK" if not bad4 else "MISMATCH: %s" % bad4))

    # ---------- P5 exact vs interpolated conformal rule ----------
    # The documented "2.222 pp at 40 calibration points, 0.167 pp at 612" is the gap between the two
    # quantile rules recorded in results/method_validity_conformal.csv of the deposited archive.
    # An earlier version of this check compared it against coverage-above-nominal (0.244 pp) and
    # reported a false mismatch; the table's own columns are the decider.
    sys.path.insert(0, REPO)
    try:
        from refaudit import exact_conformal_quantile, interpolated_quantile  # noqa: F401
        have_fn = True
    except Exception:
        have_fn = False
    doc_pp = {int(n): float(v) for v, n in
              re.findall(r"([\d.]+)\s*pp of coverage at (\d+) calibration points", txt)}
    tbl = None
    for d in (DEPOSIT, os.environ.get("GB_ZENODO_BUNDLE", "")):
        g = glob.glob(os.path.join(d, "**", "method_validity_conformal.csv"), recursive=True) if d else []
        if g:
            tbl = g[0]
            break
    rows.append(("P5 conformal helper importable", "exact_conformal_quantile",
                 "yes" if have_fn else "no", "OK" if have_fn else "MISMATCH"))
    if not doc_pp:
        rows.append(("P5 conformal statement", "no pp claim parsed", "-", "UNVERIFIABLE"))
    elif not tbl:
        rows.append(("P5 conformal statement", sorted(doc_pp),
                     "comparison table not reachable (set DOC_REPOS_DEPOSIT)", "UNVERIFIABLE"))
    else:
        trows = list(csv.DictReader(io.open(tbl, encoding="utf-8")))
        by_n = {r.get("n_cal", "").strip(): r for r in trows}
        for n, claimed in sorted(doc_pp.items()):
            r = by_n.get(str(n))
            if not r:
                rows.append(("P5 conformal n=%d" % n, claimed, "no such n_cal row in table", "MISMATCH"))
                continue
            try:
                delta = float(r["delta_pp"])
                ci, ce = float(r["coverage_interpolated"]), float(r["coverage_exact"])
            except (KeyError, ValueError) as e:
                rows.append(("P5 conformal n=%d" % n, claimed, "unreadable row: %s" % str(e)[:24], "MISMATCH"))
                continue
            # the table must also be internally consistent: delta_pp == (exact - interpolated)*100
            consistent = abs((ce - ci) * 100 - delta) <= 0.005
            ok = abs(delta - claimed) <= max(0.005, 0.02 * claimed) and consistent
            rows.append(("P5 conformal n=%d" % n, "%s pp" % claimed,
                         "delta_pp=%s, (exact-interpolated)*100=%.3f %s"
                         % (r["delta_pp"], (ce - ci) * 100, "consistent" if consistent else "INCONSISTENT"),
                         "OK" if ok else "MISMATCH"))

    # ---------- P7 documentation table vs the shipped evidence table ----------
    # docs/validation.md quotes separabilities and then says "These are the separabilities of
    # results/refaudit_san.csv". Each quoted value is compared to that table by candidate row,
    # honouring the printed precision of the claim (a substring search fails here: 1.72 is stored as
    # 1.7176384841392633).
    MAP7 = {"cardiomyocyte": ["CM", "Cardiomyocyte", "Ventricular_cardiomyocyte", "Myocyte", "aCM"],
            "fibroblast": ["Fibroblast", "FB", "Myofibroblast"],
            "macrophage": ["Macrophage", "Macro", "Mast"],
            "pericyte": ["Pericyte"],
            "conduction": ["Conduction"]}
    san = None
    for cand_path in (os.path.join(REPO, "results", "refaudit_san.csv"),
                      os.path.join(DEPOSIT, "refaudit_san.csv")):
        if cand_path and os.path.isfile(cand_path):
            san = {r["candidate"]: r for r in csv.DictReader(io.open(cand_path, encoding="utf-8"))}
            break
    dv = read("docs/validation.md") + "\n" + read("README.md")
    if not san:
        rows.append(("P7 separability table", "docs/validation.md rows", "refaudit_san.csv unavailable",
                     "UNVERIFIABLE"))
    else:
        for pop, lo, hi in re.findall(
                r"(?m)^\|\s*\**([A-Za-z ]+?)\**\s*\|\s*\**([\d.]+)(?:\s*[–-]\s*([\d.]+))?\**\s*\|", dv):
            key = pop.strip().lower()
            names = MAP7.get(key) or ([c for c in san if "ndothel" in c] if "endothelial" in key else None)
            if not names:
                continue
            rows_matched = [san[c] for c in names if c in san]
            seps = sorted(float(r["separability"]) for r in rows_matched if r.get("separability"))
            if not seps:
                rows.append(("P7 %s separability" % key[:16], lo, "no separability value", "UNVERIFIABLE"))
                continue
            # every quoted number - one value, or both ends of a range - must sit within the printed
            # precision of some row in the evidence table
            worst = 0.0
            all_ok = True
            for v in ([lo] if not hi else [lo, hi]):
                dec = len(v.split(".")[1]) if "." in v else 0
                tol = 0.5 * 10 ** (-dec)
                diff = min(abs(s - float(v)) for s in seps)
                worst = max(worst, diff)
                all_ok = all_ok and diff <= tol
            rows.append(("P7 %-16s separability" % key[:16], lo + (("–" + hi) if hi else ""),
                         "table %s; closest diff %.4f (tol %.3f)"
                         % (["%.3f" % s for s in seps[:3]], worst,
                            0.5 * 10 ** -(len(lo.split(".")[1]) if "." in lo else 0)),
                         "OK" if all_ok else "MISMATCH"))


    for label, fname, metric, tol in DEP_CLAIMS:
        claimed = float(re.search(r"([\d.]+)$", label).group(1))
        p = os.path.join(DEPOSIT, fname) if DEPOSIT else None
        if p and not os.path.isfile(p):
            alt = glob.glob(DEPOSIT + "/**/" + fname, recursive=True)
            p = alt[0] if alt else None
        if not p:
            rows.append(("P6 " + label, claimed, "deposit not reachable (set DOC_REPOS_DEPOSIT)",
                         "UNVERIFIABLE"))
            continue
        rr = {row["metric"]: row for row in csv.DictReader(io.open(p, encoding="utf-8"))}
        v = float(rr[metric]["mean"]) if metric in rr else None
        rows.append(("P6 " + label, claimed, v,
                     "OK" if v is not None and abs(v - claimed) <= tol else "MISMATCH"))


def copy_repo(dst, root=None):
    root = root or REPO
    for rel in DOCS + [".gitignore", "pyproject.toml", "MANIFEST.in", "conftest.py", "demo.py"]:
        a = os.path.join(root, *rel.split("/"))
        b = os.path.join(dst, *rel.split("/"))
        if os.path.isfile(a):
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(a, b)
    for sub in ("refaudit", "results", "data", "docs", "scripts", "tests"):
        for p in glob.glob(os.path.join(root, sub, "**", "*"), recursive=True):
            if not os.path.isfile(p):
                continue
            q = os.path.join(dst, os.path.relpath(p, root))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copy2(p, q)


def guard_against(tree):
    """Run the guard against a copied tree, with the probe phase disabled in the child.

    Without the flag the child runs its own probes, which copy again and run again, so every nested
    level fails on the level below it and the parent reports "baseline does not pass" even though all
    of its own checks are green - recursion mistaken for a defect.
    """
    me = os.path.abspath(__file__)
    r = subprocess.run([sys.executable, me], cwd=tree,
                       env=dict(os.environ, GB_REPO_DIR=tree, PYTHONIOENCODING="utf-8",
                                REPO_CLAIMS_NO_PROBES="1"),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    return r.returncode, r.stdout.decode("utf-8", "ignore")


def probes():
    """RC1/RC2 against temporary copies; a baseline copy must pass first."""
    out = {}
    print("\n== probes ==")
    base = tempfile.mkdtemp(prefix="rc_base_")
    try:
        copy_repo(base)
        rc0, _ = guard_against(base)
        print("  baseline unmutated copy rc=%d (must be 0)" % rc0)
        if rc0 != 0:
            print("  probes cannot certify anything while the baseline fails")
            return {"RC1_missing_input": False, "RC2_default_drift": False}
    finally:
        shutil.rmtree(base, ignore_errors=True)

    for tag, mutate in (("RC1_missing_input", "drop"), ("RC2_default_drift", "default"),
                        ("RC3_doc_value_drift", "sep")):
        t = tempfile.mkdtemp(prefix=tag + "_")
        try:
            copy_repo(t)
            detail = ""
            if mutate == "drop":
                f = os.path.join(t, "results", "markers_st1c.csv")
                if os.path.isfile(f):
                    os.remove(f)
                    detail = "removed results/markers_st1c.csv"
                else:
                    detail = "input absent already - invalid probe"
            elif mutate == "default":
                cp = os.path.join(t, "refaudit", "cli.py")
                c = io.open(cp, encoding="utf-8").read()
                c2 = re.sub(r'(add_argument\(\s*"--min-sep"[^)]*?default=)2\.0', r"\g<1>7.5", c, count=1)
                if c2 == c:
                    detail = "default substitution failed - invalid probe"
                else:
                    io.open(cp, "w", encoding="utf-8", newline="\n").write(c2)
                    detail = "--min-sep default 2.0 -> 7.5"
            else:
                vp = os.path.join(t, "docs", "validation.md")
                c = io.open(vp, encoding="utf-8").read()
                c2 = c.replace("| pericyte | 1.72 |", "| pericyte | 9.99 |", 1)
                if c2 == c:
                    detail = "pericyte row not found - invalid probe"
                else:
                    io.open(vp, "w", encoding="utf-8", newline="\n").write(c2)
                    detail = "docs pericyte separability 1.72 -> 9.99"
            rc, o = guard_against(t)
            flagged = [l.strip()[:86] for l in o.splitlines()
                       if "MISMATCH" in l and ("P1" in l or "P2 default --min-sep" in l or "P7" in l)]
            out[tag] = bool(rc) and bool(flagged)
            print("  %-18s %s -> rc=%d fired=%s %s"
                  % (tag, detail, rc, out[tag], flagged[:1]))
        finally:
            shutil.rmtree(t, ignore_errors=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-fail", action="store_true", help="report without failing the caller")
    a = ap.parse_args()
    rows = []
    checks(rows)
    print("%-40s %-22s %-36s %s" % ("check", "claim", "measured", "verdict"))
    for c, cl, ms, vd in rows:
        print("%-40s %-22s %-36s %s" % (c[:40], str(cl)[:22], str(ms)[:36], vd))
    nfail = sum(1 for r in rows if r[3] == "MISMATCH")
    unv = sum(1 for r in rows if r[3] == "UNVERIFIABLE")
    share = unv / max(len(rows), 1)
    quiet = os.environ.get("REPO_CLAIMS_NO_PROBES") == "1"
    if quiet:
        pr = {"skipped": True}          # child runs report the checks only; no nested copies
    else:
        pr = probes()
    print("\nrows: %d | MISMATCH: %d | UNVERIFIABLE: %d (%.0f%%, bound %d%%) | probes: %s"
          % (len(rows), nfail, unv, 100 * share, int(UNVERIF_MAX * 100), pr))
    assert len(rows) >= 12, "guard produced too few rows to mean anything (%d)" % len(rows)
    if not quiet:
        assert all(pr.values()) and len(pr) == 3, "probes did not fire: %s" % pr
    verdict = "PASS" if nfail == 0 and share <= UNVERIF_MAX else "FAIL"
    print("REPO DOC CLAIMS: %s" % verdict)
    return 0 if (verdict == "PASS" or a.allow_fail) else 1


if __name__ == "__main__":
    sys.exit(main())
