#!/usr/bin/env python3
"""
Privacy-preserving scorp aggregator, weighted scorer, deviance tracker, and
confidence calculator for wasm.fyi.

Reads full per-workload scorp results from the private directory
(`../scorp/results/wasmfyi-data` by default), computes aggregate metrics ONLY,
and merges the compact `scorp` summary block into public `data/results/...`.

NEVER writes any individual scorp workload ID, hash, or per-workload timing
into public `data/`.
"""
import argparse
import glob
import gzip
import hashlib
import json
import math
import os
import re
import statistics
import sys

PUBLIC_WEIGHT = 150
SCORP_WEIGHT = 150
REF_ENGINE = "v8-turbofan"


def sha256_file(path):
    if not path or not os.path.isfile(path):
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path, obj):
    raw = (json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8")
    if path.endswith(".gz"):
        with gzip.open(path, "wb", compresslevel=9) as f:
            f.write(raw)
    else:
        with open(path, "wb") as f:
            f.write(raw)


def geomean(vals):
    pos = [v for v in vals if v is not None and v > 0 and math.isfinite(v)]
    if not pos:
        return 0.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def cell_median_ms(cell):
    if not isinstance(cell, dict):
        return None
    v = cell.get("med")
    if v is None:
        v = cell.get("median_ns")
    if v is None or v <= 0:
        return None
    return v / 1e6


def cell_rel_ci(cell):
    if not isinstance(cell, dict):
        return None
    med = cell.get("med") or cell.get("median_ns")
    ci = cell.get("ci95")
    if isinstance(ci, list) and len(ci) == 2:
        lo, hi = ci[0], ci[1]
    else:
        lo, hi = cell.get("ci_low_ns"), cell.get("ci_high_ns")
    if not med or med <= 0 or lo is None or hi is None:
        return None
    return max(0.0, (hi - lo) / (2.0 * med))


def report_public_steady_gm(rep):
    vals = []
    for wid, wr in (rep.get("results") or {}).items():
        if wid.startswith("calls/"):
            continue
        if wr.get("status") != "ok":
            continue
        ms = cell_median_ms(wr.get("steady"))
        if ms and ms > 0:
            vals.append(ms)
    return geomean(vals)


def sanitize_error(err_str):
    if not err_str:
        return ""
    # Strip any filesystem paths or .wasm filenames to prevent leaking scorp workload names.
    s = re.sub(r"/[^\s\"':,]+\.wasm", "<scorp.wasm>", str(err_str))
    s = re.sub(r"/tmp/scorp-ephemeral-[^\s\"':,]+", "<scorp>", s)
    s = re.sub(r"/var/folders/[^\s\"':,]+/scorp-ephemeral-[^\s\"':,]+", "<scorp>", s)
    s = re.sub(r"\b(?:as|c|cpp|go|rust|zig|oss-c|oss-libs|oss-rust)/[a-z0-9_-]+\b", "<scorp>", s)
    return s[:200]


def summarize_scorp_report(rep, vault_sha):
    results = rep.get("results") or {}
    passed = failed = unsupported = timeout = 0
    steady_ms = []
    compile_ms = []
    inst_ms = []
    first_ms = []
    e2e_ms = []
    rss_compile = []
    rss_inst = []
    rss_first = []
    rss_steady = []
    rel_cis = []

    for wid in sorted(results.keys()):
        wr = results[wid]
        st = wr.get("status", "failed")
        chk = bool(wr.get("checksum_ok", False))
        c = cell_median_ms(wr.get("compile"))
        ins = cell_median_ms(wr.get("inst"))
        fi = cell_median_ms(wr.get("first"))
        s = cell_median_ms(wr.get("steady"))
        e = cell_median_ms(wr.get("e2e"))

        base_rss = int(wr.get("baseline_rss") or 0)
        comp_rss = base_rss + int(wr.get("compile_rss_delta") or 0)
        inst_rss = base_rss + int(wr.get("inst_rss_delta") or 0)
        peak_rss = int(wr.get("peak_rss") or 0)

        if st == "ok" and chk:
            passed += 1
            if s:
                steady_ms.append(s)
            if c:
                compile_ms.append(c)
            if ins:
                inst_ms.append(ins)
            if fi:
                first_ms.append(fi)
            if e:
                e2e_ms.append(e)
            if comp_rss > 0:
                rss_compile.append(comp_rss)
            if inst_rss > 0:
                rss_inst.append(inst_rss)
            if peak_rss > 0:
                rss_first.append(peak_rss)
                rss_steady.append(peak_rss)
            rc = cell_rel_ci(wr.get("steady"))
            if rc is not None:
                rel_cis.append(rc)
        elif st == "unsupported":
            unsupported += 1
        elif st == "timeout":
            timeout += 1
        else:
            failed += 1

    def avg_int(xs):
        return int(round(sum(xs) / len(xs))) if xs else 0

    def avg_ms(xs):
        return round(sum(xs) / len(xs), 4) if xs else 0.0

    count = max(len(results), SCORP_WEIGHT) if results else SCORP_WEIGHT
    pol = rep.get("policy") or {}
    return {
        "corpus_count": len(results) if results else SCORP_WEIGHT,
        "passed": passed,
        "failed": failed,
        "unsupported": unsupported,
        "timeout": timeout,
        "shuffled": False,
        "vault_sha256": vault_sha or rep.get("corpus_sha256", ""),
        "wall_time_s": round(float(rep.get("wall_time_s") or 0.0), 3),
        "launches": int(pol.get("launches") or 0),
        "iterations": int(pol.get("iterations") or 0),
        "steady_geomean_ms": round(geomean(steady_ms), 4),
        "steady_mean_ms": avg_ms(steady_ms),
        "steady_total_ms": round(sum(steady_ms), 3),
        "compile_geomean_ms": round(geomean(compile_ms), 4),
        "compile_mean_ms": avg_ms(compile_ms),
        "inst_geomean_ms": round(geomean(inst_ms), 4),
        "inst_mean_ms": avg_ms(inst_ms),
        "first_geomean_ms": round(geomean(first_ms), 4),
        "first_mean_ms": avg_ms(first_ms),
        "e2e_geomean_ms": round(geomean(e2e_ms), 4),
        "rss_compile_bytes": avg_int(rss_compile),
        "rss_inst_bytes": avg_int(rss_inst),
        "rss_first_bytes": avg_int(rss_first),
        "rss_steady_bytes": avg_int(rss_steady),
        "peak_rss_bytes": avg_int(rss_steady),
        "mean_rel_ci": round(sum(rel_cis) / len(rel_cis), 5) if rel_cis else 0.0,
        "_weight_n": count,
    }


def weighted_gm(pub_gm, scorp_gm, pub_n=PUBLIC_WEIGHT, scorp_n=SCORP_WEIGHT):
    if pub_gm <= 0 or scorp_gm <= 0:
        return 0.0
    return math.exp(
        (pub_n * math.log(pub_gm) + scorp_n * math.log(scorp_gm)) / (pub_n + scorp_n)
    )


def canonical_hist_id(eid):
    return "wago-go" if eid == "wago-railshot" else eid


def exec_class(eid, kind):
    k = (kind or "").lower()
    if k == "interpreter" or "interp" in eid or "ipint" in eid or "fast-int" in eid:
        return "interpreter"
    return "compiler"


def is_tiered_default(eid, kind):
    return (kind or "").lower() == "tiered-jit" or eid in ("v8-default", "jsc-default")


def report_public_stats(rep):
    res = rep.get("results") or {}
    vals = []
    ok = tot = 0
    for wid, wr in res.items():
        if wid.startswith("calls/"):
            continue
        tot += 1
        if wr.get("status") == "ok" and wr.get("checksum_ok", True):
            ok += 1
            s = cell_median_ms(wr.get("steady"))
            if s:
                vals.append(s)
    return ok, tot, geomean(vals)


def compute_confidence(
    peer_ratio,
    cov_gap,
    scorp_fail_rate,
    rel_self_drift,
    rel_last_step,
    n_versions,
    mean_rel_ci,
    has_complete_base=True,
):
    """Anti-gamification confidence score (0..100) using multiplicative vetoes.

    Punishes uncanny public-vs-scorp divergence (public anomalously faster than
    blind scorp relative to same-class peers), blind-corpus coverage asymmetry
    (passing public while failing unseen scorp), and persistent peer-normalized
    release jumps that signal benchmark overfitting or gamification.
    """
    flags = []

    # 1. Asymmetric peer-class generalization penalty (steep cliff when Public >> Scorp)
    ln_peer = math.log(peer_ratio) if peer_ratio and peer_ratio > 0 else 0.0
    if ln_peer > 0:
        exc = max(0.0, ln_peer - 0.04)
        p_peer = math.exp(-7.5 * exc - 24.0 * exc * exc)
        if peer_ratio > 1.10:
            flags.append(f"public-fast-vs-peers (+{(peer_ratio - 1.0) * 100.0:.1f}%)")
    else:
        # Scorp faster than public (tiered JIT warmup, etc.) is NOT gaming; gentle floor only
        neg = max(0.0, -ln_peer - 0.25)
        p_peer = math.exp(-0.15 * neg)

    # 2. Coverage asymmetry & blind scorp failure penalty
    p_cov = math.exp(-4.5 * max(0.0, scorp_fail_rate)) * math.exp(-14.0 * max(0.0, cov_gap))
    if cov_gap > 0.025:
        flags.append(f"scorp-coverage-gap (+{cov_gap * 100.0:.1f}%)")
    elif scorp_fail_rate > 0.02:
        flags.append(f"scorp-failures ({scorp_fail_rate * 100.0:.1f}%)")

    # 3. Peer-normalized uncanny version jump / persistent self-drift
    ln_self = math.log(rel_self_drift) if rel_self_drift and rel_self_drift > 1.0 else 0.0
    ln_last = math.log(rel_last_step) if rel_last_step and rel_last_step > 1.0 else 0.0
    # Guard against mean-reversion false positives when prior release dipped below multi-release median
    eff_last = min(ln_last, max(0.0, ln_self + 0.03)) if n_versions >= 4 else ln_last
    drift = max(ln_self, 0.90 * eff_last)
    exc_d = max(0.0, drift - 0.05)
    p_shock = math.exp(-6.5 * exc_d - 18.0 * exc_d * exc_d)
    if rel_self_drift > 1.12:
        flags.append(f"uncanny-self-drift (+{(rel_self_drift - 1.0) * 100.0:.1f}%)")
    elif eff_last > math.log(1.12):
        flags.append(f"uncanny-release-jump (+{(math.exp(eff_last) - 1.0) * 100.0:.1f}%)")

    # 4. Compounding multi-signal gamification veto
    p_compound = 1.0
    if peer_ratio > 1.10 and (cov_gap > 0.025 or rel_self_drift > 1.10 or eff_last > math.log(1.10)):
        p_compound = 0.60
        flags.append("multi-signal-gaming-risk")

    # 5. Lineage, baseline integrity & measurement precision
    p_lin = 1.0 if n_versions >= 2 else 0.94
    p_base = 1.0 if has_complete_base else 0.92
    p_prec = max(0.80, min(1.0, 1.0 - max(0.0, mean_rel_ci - 0.02) / 0.25))

    score = round(100.0 * p_peer * p_cov * p_shock * p_compound * p_lin * p_base * p_prec, 1)
    peer_pct = (peer_ratio - 1.0) * 100.0 if peer_ratio else 0.0
    drift_pct = (math.exp(max(ln_self, eff_last)) - 1.0) * 100.0
    if score >= 85.0 and peer_pct <= 9.0 and cov_gap <= 0.01 and drift_pct <= 10.0:
        tier = "high"
    elif score >= 65.0 and peer_pct <= 12.0 and cov_gap <= 0.025 and drift_pct <= 14.0:
        tier = "moderate"
    else:
        tier = "investigate"
    return score, tier, flags


def load_private_scorp(scorp_data_dir, vault_sha):
    """Returns:
    by_latest[(mid, eid)] = summary
    by_date[(mid, date, eid)] = summary
    by_ver[(mid, eid, ver)] = summary
    """
    by_latest = {}
    by_date = {}
    by_ver = {}
    results_root = os.path.join(scorp_data_dir, "results")
    if not os.path.isdir(results_root):
        return by_latest, by_date, by_ver

    for mid in sorted(os.listdir(results_root)):
        mdir = os.path.join(results_root, mid)
        if not os.path.isdir(mdir):
            continue
        for f in sorted(glob.glob(os.path.join(mdir, "latest", "*.json"))):
            rep = read_json(f)
            eid = (rep.get("engine") or {}).get("id") or os.path.basename(f)[:-5]
            ver = (rep.get("engine") or {}).get("version") or ""
            s = summarize_scorp_report(rep, vault_sha)
            by_latest[(mid, eid)] = s
            if ver:
                by_ver[(mid, eid, ver)] = s
        for f in sorted(glob.glob(os.path.join(mdir, "history", "*", "*.json.gz"))):
            date = os.path.basename(os.path.dirname(f))
            rep = read_json(f)
            eid = (rep.get("engine") or {}).get("id") or os.path.basename(f)[:-8]
            ver = (rep.get("engine") or {}).get("version") or ""
            s = summarize_scorp_report(rep, vault_sha)
            by_date[(mid, date, eid)] = s
            if ver and (mid, eid, ver) not in by_ver:
                by_ver[(mid, eid, ver)] = s
    return by_latest, by_date, by_ver


def audit_no_leakage(data_dir, public_manifest_path):
    pub_manifest = read_json(public_manifest_path)
    allowed_wids = {w["id"] for w in pub_manifest.get("workloads", [])}
    leaks = []
    for pattern in [
        os.path.join(data_dir, "results", "*", "latest", "*.json"),
        os.path.join(data_dir, "results", "*", "history", "*", "*.json.gz"),
    ]:
        for path in glob.glob(pattern):
            rep = read_json(path)
            for wid in (rep.get("results") or {}).keys():
                if wid not in allowed_wids:
                    leaks.append((path, wid))
                    if len(leaks) >= 20:
                        return leaks
            sc_wls = ((rep.get("scorp") or {}).get("workloads") or {})
            for swid in sc_wls.keys():
                if not re.match(r"^scorp/\d{3}$", swid):
                    leaks.append((path, f"scorp.workloads:{swid}"))
                    if len(leaks) >= 20:
                        return leaks
    return leaks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data", help="Public wasm-fyi/data directory")
    ap.add_argument(
        "--scorp-data",
        default="corpora/scorp/repo/results/wasmfyi-data",
        help="Private scorp results directory",
    )
    ap.add_argument(
        "--vault",
        default="corpora/scorp/repo/manifest.json",
        help="Path to scorp manifest/vault (for vault_sha256 only)",
    )
    ap.add_argument("--public-manifest", default="corpora/manifest.json")
    ap.add_argument("--ref-engine", default=REF_ENGINE)
    ap.add_argument("--audit-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.audit_only:
        leaks = audit_no_leakage(args.data, args.public_manifest)
        if leaks:
            print(f"FAIL: found {len(leaks)} non-public workload IDs in {args.data}:")
            for p, w in leaks:
                print(f"  {p}: {w}")
            sys.exit(1)
        print(f"OK: zero scorp workload leakage in {args.data}")
        return

    vault_sha = sha256_file(args.vault)
    by_latest, by_date, by_ver = load_private_scorp(args.scorp_data, vault_sha)
    print(
        f"Loaded private scorp reports: {len(by_latest)} latest, "
        f"{len(by_date)} dated history, {len(by_ver)} unique (machine,engine,ver)"
    )

    pub_manifest = read_json(args.public_manifest)
    wth_sha = next(
        (w["sha256"] for w in pub_manifest["workloads"] if w["id"] == "calls/wasm-to-host"),
        "",
    )

    results_root = os.path.join(args.data, "results")
    updated_files = 0

    for mid in sorted(os.listdir(results_root)):
        mdir = os.path.join(results_root, mid)
        if not os.path.isdir(mdir):
            continue

        # 1. Discover earliest (t0) public + scorp geomean AND peer-normalized history per engine
        first_baseline = {}  # ceid -> (ver, pub_gm, scorp_gm)
        hist_rel = {}  # ceid -> list of (date, ver, rel_sp)
        hist_dates = sorted(
            d for d in os.listdir(os.path.join(mdir, "history"))
            if os.path.isdir(os.path.join(mdir, "history", d))
        ) if os.path.isdir(os.path.join(mdir, "history")) else []

        date_peer_meds = {}  # date -> {cls: median S/P}
        for d in hist_dates:
            day_items = []
            for f in sorted(glob.glob(os.path.join(mdir, "history", d, "*.json.gz"))):
                rep = read_json(f)
                eid = (rep.get("engine") or {}).get("id") or os.path.basename(f)[:-8]
                ceid = canonical_hist_id(eid)
                ver = (rep.get("engine") or {}).get("version") or ""
                sc = by_date.get((mid, d, eid)) or by_ver.get((mid, eid, ver))
                if not sc or sc["steady_geomean_ms"] <= 0:
                    continue
                pok, ptot, pgm = report_public_stats(rep)
                if pgm <= 0:
                    continue
                if ceid not in first_baseline:
                    first_baseline[ceid] = (ver, pgm, sc["steady_geomean_ms"])
                if pok >= 120 and sc["passed"] >= 120:
                    kind = (rep.get("engine") or {}).get("kind")
                    day_items.append((
                        ceid, ver, exec_class(eid, kind), is_tiered_default(eid, kind),
                        pok, ptot, sc["passed"], sc["corpus_count"], sc["steady_geomean_ms"] / pgm,
                    ))
            med = {}
            for cls in ("compiler", "interpreter"):
                vals = [x[8] for x in day_items if x[2] == cls and not x[3] and x[4] == x[5] and x[6] == x[7]]
                if not vals:
                    vals = [x[8] for x in day_items if x[2] == cls and not x[3]]
                med[cls] = statistics.median(vals) if vals else 0.0
            date_peer_meds[d] = med
            for ceid, ver, cls, _, _, _, _, _, sp in day_items:
                if med.get(cls, 0.0) > 0:
                    seq = hist_rel.setdefault(ceid, [])
                    if not seq or seq[-1][1] != ver:
                        seq.append((d, ver, sp / med[cls]))

        # Compute latest peer medians & fallback baselines
        latest_pub_gm = {}
        latest_scorp_gm = {}
        latest_sp_items = []
        for f in sorted(glob.glob(os.path.join(mdir, "latest", "*.json"))):
            rep = read_json(f)
            eid = (rep.get("engine") or {}).get("id") or os.path.basename(f)[:-5]
            ceid = canonical_hist_id(eid)
            ver = (rep.get("engine") or {}).get("version") or ""
            pok, ptot, pgm = report_public_stats(rep)
            latest_pub_gm[eid] = pgm
            sc = by_latest.get((mid, eid)) or by_ver.get((mid, eid, ver))
            if sc and sc["steady_geomean_ms"] > 0:
                latest_scorp_gm[eid] = sc["steady_geomean_ms"]
                if ceid not in first_baseline and pgm > 0:
                    first_baseline[ceid] = (ver, pgm, sc["steady_geomean_ms"])
                if pgm > 0:
                    kind = (rep.get("engine") or {}).get("kind")
                    latest_sp_items.append((
                        eid, exec_class(eid, kind), is_tiered_default(eid, kind),
                        pok, ptot, sc["passed"], sc["corpus_count"], sc["steady_geomean_ms"] / pgm,
                    ))

        latest_peer_med = {}
        for cls in ("compiler", "interpreter"):
            vals = [x[7] for x in latest_sp_items if x[1] == cls and not x[2] and x[3] == x[4] and x[5] == x[6]]
            if not vals:
                vals = [x[7] for x in latest_sp_items if x[1] == cls and not x[2]]
            latest_peer_med[cls] = statistics.median(vals) if vals else 1.0

        ref_pub = latest_pub_gm.get(args.ref_engine, 0.0)
        ref_scorp = latest_scorp_gm.get(args.ref_engine, 0.0)

        def enrich(rep, sc_raw, ref_p, ref_s, peer_meds, up_to_date=None):
            eng_meta = rep.get("engine") or {}
            eid = eng_meta.get("id", "")
            ceid = canonical_hist_id(eid)
            ver = eng_meta.get("version", "")
            cls = exec_class(eid, eng_meta.get("kind"))
            pok, ptot, pgm = report_public_stats(rep)
            sgm = sc_raw["steady_geomean_ms"]
            sc = {k: v for k, v in sc_raw.items() if not k.startswith("_")}
            sc["weighted_geomean_ms"] = round(
                weighted_gm(pgm, sgm, PUBLIC_WEIGHT, sc["corpus_count"] or SCORP_WEIGHT),
                4,
            )

            # Longitudinal deviance vs runtime's own earliest captured version (t0)
            if ceid in first_baseline and pgm > 0 and sgm > 0:
                t0_ver, t0_pub, t0_scorp = first_baseline[ceid]
                g_pub = pgm / t0_pub
                g_scorp = sgm / t0_scorp
                d_hist = g_scorp / g_pub if g_pub > 0 else 1.0
                sc["baseline_first_version"] = t0_ver
                sc["public_vs_first_ratio"] = round(g_pub, 4)
                sc["scorp_vs_first_ratio"] = round(g_scorp, 4)
                sc["deviance_ratio"] = round(d_hist, 4)
                sc["deviance_pct"] = round((d_hist - 1.0) * 100.0, 2)

            # Cross-runtime deviance vs ref_engine (v8-turbofan)
            if ref_p > 0 and ref_s > 0 and pgm > 0 and sgm > 0:
                r_pub = pgm / ref_p
                r_scorp = sgm / ref_s
                d_ref = r_scorp / r_pub if r_pub > 0 else 1.0
                sc["ref_engine"] = args.ref_engine
                sc["ref_deviance_ratio"] = round(d_ref, 4)
                sc["ref_deviance_pct"] = round((d_ref - 1.0) * 100.0, 2)

            # Peer-class deviance & peer-normalized uncanny drift
            p_med = peer_meds.get(cls, 0.0) or latest_peer_med.get(cls, 1.0)
            sp = (sgm / pgm) if pgm > 0 and sgm > 0 else 0.0
            peer_ratio = (sp / p_med) if sp > 0 and p_med > 0 else 1.0
            sc["peer_deviance_ratio"] = round(peer_ratio, 4)
            sc["peer_deviance_pct"] = round((peer_ratio - 1.0) * 100.0, 2)

            prior = [
                rel for (dt, v, rel) in hist_rel.get(ceid, [])
                if v != ver and (up_to_date is None or dt < up_to_date)
            ]
            n_versions = len(prior) + 1
            rel_self_drift = (peer_ratio / statistics.median(prior)) if prior else 1.0
            rel_last_step = (peer_ratio / prior[-1]) if prior else 1.0
            sc["self_drift_pct"] = round((rel_self_drift - 1.0) * 100.0, 2)

            pub_pass_rate = pok / max(1, ptot)
            scorp_pass_rate = sc["passed"] / max(1, sc["corpus_count"])
            cov_gap = max(0.0, pub_pass_rate - scorp_pass_rate)
            scorp_fail_rate = max(0.0, 1.0 - scorp_pass_rate)
            sc["coverage_gap_pct"] = round(cov_gap * 100.0, 2)

            wth = (rep.get("results") or {}).get("calls/wasm-to-host") or {}
            has_base = (wth.get("sha256") == wth_sha) and (pgm > 0)
            conf, tier, flags = compute_confidence(
                peer_ratio,
                cov_gap,
                scorp_fail_rate,
                rel_self_drift,
                rel_last_step,
                n_versions,
                sc["mean_rel_ci"],
                has_base,
            )
            sc["confidence"] = conf
            sc["confidence_tier"] = tier
            if flags:
                sc["confidence_flags"] = flags
            else:
                sc.pop("confidence_flags", None)
            return sc

        # 2. Update latest/
        rows = []
        for f in sorted(glob.glob(os.path.join(mdir, "latest", "*.json"))):
            rep = read_json(f)
            eid = (rep.get("engine") or {}).get("id") or os.path.basename(f)[:-5]
            ver = (rep.get("engine") or {}).get("version") or ""
            sc_raw = by_latest.get((mid, eid)) or by_ver.get((mid, eid, ver))
            if not sc_raw:
                continue
            sc = enrich(rep, sc_raw, ref_pub, ref_scorp, latest_peer_med, up_to_date=None)
            rep["scorp"] = sc
            if not args.dry_run:
                write_json(f, rep)
            updated_files += 1
            rows.append((eid, ver, sc))

        # 3. Update history/
        for d in hist_dates:
            # Find ref_engine on this date (fallback to latest)
            rp_d, rs_d = ref_pub, ref_scorp
            ref_path = os.path.join(mdir, "history", d, f"{args.ref_engine}.json.gz")
            if os.path.isfile(ref_path):
                rrep = read_json(ref_path)
                rver = (rrep.get("engine") or {}).get("version") or ""
                rsc = by_date.get((mid, d, args.ref_engine)) or by_ver.get((mid, args.ref_engine, rver))
                if rsc and rsc["steady_geomean_ms"] > 0:
                    rp_cand = report_public_steady_gm(rrep)
                    if rp_cand > 0:
                        rp_d, rs_d = rp_cand, rsc["steady_geomean_ms"]

            for f in sorted(glob.glob(os.path.join(mdir, "history", d, "*.json.gz"))):
                rep = read_json(f)
                eid = (rep.get("engine") or {}).get("id") or os.path.basename(f)[:-8]
                ver = (rep.get("engine") or {}).get("version") or ""
                sc_raw = by_date.get((mid, d, eid)) or by_ver.get((mid, eid, ver))
                if not sc_raw:
                    continue
                rep["scorp"] = enrich(rep, sc_raw, rp_d, rs_d, date_peer_meds.get(d, {}), up_to_date=d)
                if not args.dry_run:
                    write_json(f, rep)
                updated_files += 1

        if rows:
            print(f"\n=== [{mid}] Latest scorp summary ({len(rows)} engines) ===")
            print(
                f"{'Engine':<24} {'Pass':>7} {'ScorpGM':>8} "
                f"{'WtGM':>7} {'PeerDev':>8} {'SelfDrf':>8} {'CovGap':>7} {'Conf':>6} {'Tier':<11} Flags"
            )
            for eid, _, sc in sorted(rows, key=lambda x: -x[2]["confidence"]):
                fl = " ".join(sc.get("confidence_flags") or [])
                print(
                    f"{eid:<24} {sc['passed']:>3}/{sc['corpus_count']:<3} "
                    f"{sc['steady_geomean_ms']:>8.2f} {sc['weighted_geomean_ms']:>7.2f} "
                    f"{sc.get('peer_deviance_pct', 0):>+7.1f}% {sc.get('self_drift_pct', 0):>+7.1f}% "
                    f"{sc.get('coverage_gap_pct', 0):>+6.1f}% {sc['confidence']:>6.1f} "
                    f"{sc['confidence_tier']:<11} {fl}"
                )

    print(f"\nUpdated {updated_files} public report files.")
    leaks = audit_no_leakage(args.data, args.public_manifest)
    if leaks:
        print(f"ERROR: detected {len(leaks)} leaked workload IDs!", file=sys.stderr)
        sys.exit(1)
    print("Audit OK: zero scorp workload leakage in public data/.")


if __name__ == "__main__":
    main()
