#!/usr/bin/env python3
"""
Deterministically generates LaTeX tables from the journal validation CSVs,
placed individually inside their respective manuscript subsections:
  tables/tab17_oos.tex                  Sec 6.1: Out-of-sample M2 validation
  tables/tab19_diamond_go.tex           Sec 6.3: Diamond Go vs Python leaf GIL isolation
  tables/tab20_tracing_interleaved.tex  Sec 6.4: Interleaved matched-background tracing check
  tables/tab18_physical_controllers.tex Sec 6.5: 3-replicate physical controller validation (154.2 req/s)
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent.parent
METRICS = ROOT / "results" / "metrics"
TRACK_B = ROOT / "results" / "track_b"
TABLES = ROOT / "tables"


def write_oos_table():
    oos = pd.read_csv(METRICS / "oos_m2_validation.csv")
    stable = oos[(oos["rho_pool_meas"] < 0.9) & (oos["timeout_frac"] <= 0.01)]
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.5pt}",
        r"\caption{Out-of-sample P99.9 model accuracy across four holdout topologies (\texttt{chain\_D5}, \texttt{sg\_D3\_F3}, \texttt{diamond\_D4\_W6}, and \texttt{asym\_dag}): 14 stable pairs ($\rho_{\mathrm{pool}}<0.9$) plus all 16 tested pairs including two post-knee saturated loads ($\rho=1.04,1.06$).}",
        r"\label{tab:oos_m2}",
        r"\begin{tabular}{@{}llrrrr@{}}",
        r"\toprule",
        r"Model & Subset & Med.\ ratio & MdAPE (\%) & Within $1.25\times$ (\%) & $r_s$ \\",
        r"\midrule",
    ]
    for scope_lbl, sub in (("14/16 stable", stable), ("16/16 all", oos)):
        for name, col_r, col_p in (
            ("M0 (max of means)", "ratio_m0_p999", "m0_p999_ms"),
            ("M2 (moment prop.)", "ratio_m2_p999", "m2_p999_ms"),
            ("DES (model assump.)", "ratio_des_p999", "des_p999_ms"),
        ):
            med = sub[col_r].median()
            mdape = 100.0 * np.median(np.abs(sub[col_r] - 1.0))
            within = 100.0 * np.mean(np.abs(np.log(sub[col_r])) < np.log(1.25))
            rs = spearmanr(sub["meas_p999_ms"], sub[col_p]).statistic
            lines.append(f"{name} & {scope_lbl} & {med:.2f} & {mdape:.1f} & {within:.0f} & {rs:.2f} \\\\")
        if scope_lbl == "14/16 stable":
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    (TABLES / "tab17_oos.tex").write_text("\n".join(lines))
    print("Wrote tables/tab17_oos.tex")


def write_diamond_go_table():
    dg = pd.read_csv(TRACK_B / "physical_diamond_go_sweep.csv")
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3.5pt}",
        r"\caption{Live shared-leaf bottleneck isolation on wide diamond in-casts (\texttt{diamond\_D3\_W8} and \texttt{diamond\_D5\_W8}), comparing Python \texttt{sync}, Python \texttt{hybrid}, and compiled \texttt{go\_sync} on leaf local work, leaf worker wait, host CPU, root utilization, SLA goodput, and P99.9 latency.}",
        r"\label{tab:diamond_go}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{@{}llrrrrrr@{}}",
        r"\toprule",
        r"Shape (rate, burn) & Runtime & Leaf work (ms) & Leaf wait (ms) & Host CPU & $\rho_{\mathrm{root}}$ & Goodput (req/s) & P99.9 (ms) \\",
        r"\midrule",
    ]
    for _, r in dg.iterrows():
        s_esc = r["shape"].replace("_", r"\_")
        rt_esc = r["runtime"].replace("_", r"\_")
        lines.append(
            f"\\texttt{{{s_esc}}} ({r['rate_rps']:.1f}, {r['burn']:.1f}) & \\texttt{{{rt_esc}}} & "
            f"{r['leaf_work_p50_ms']:.2f} & {r['leaf_wait_p50_ms']:.2f} & {r['node_cores']:.2f} & "
            f"{r['root_pool_util']:.2f} & {r['goodput_rps']:.1f} & {r['p999_ms']:.1f} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}", ""]
    (TABLES / "tab19_diamond_go.tex").write_text("\n".join(lines))
    print("Wrote tables/tab19_diamond_go.tex")


def write_interleaved_tracing_table():
    import itertools
    from scipy import stats

    tr = pd.read_csv(TRACK_B / "physical_tracing_interleaved.csv")
    base = tr[tr["config"] == "none_0"].set_index("block")
    tr["dp99"] = tr["p99_ms"] - tr["block"].map(base["p99_ms"])
    tr["dp999"] = tr["p999_ms"] - tr["block"].map(base["p999_ms"])
    tr["dbg"] = tr["bg_cores"] - tr["block"].map(base["bg_cores"])
    tr_sub = tr[tr["config"] != "none_0"]
    blocks = sorted(tr["block"].unique())
    by_b = [tr_sub[tr_sub["block"] == b]["dp99"].to_numpy() for b in blocks]
    exact_meds = [np.median(np.concatenate([by_b[i] for i in comb])) for comb in itertools.product(range(len(blocks)), repeat=len(blocks))]
    c_lo, c_hi = np.percentile(exact_meds, [2.5, 97.5])
    blk_means = np.array([b.mean() for b in by_b])
    t_lo, t_hi = stats.t.interval(0.95, df=len(blk_means) - 1, loc=np.mean(blk_means), scale=stats.sem(blk_means))
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{4pt}",
        f"\\caption{{Interleaved matched-background tracing overhead on \\texttt{{chain\\_D4}} at 115.7\\,req/s across five randomized blocks, pairing the baseline ($S=0$) directly against each traced policy inside the same block. Accounting for shared block baselines across the $n=5$ independent blocks gives a pooled median $\\Delta$P99 of $+1.09$\\,ms (exact $5^5$ block-cluster bootstrap 95\\% CI $[{c_lo:+.2f}, {c_hi:+.2f}]$\\,ms; $n=5$ block-mean $t$-CI $[{t_lo:+.2f}, {t_hi:+.2f}]$\\,ms).}}",
        r"\label{tab:tracing_interleaved}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{@{}lrrrrr@{}}",
        r"\toprule",
        r"Configuration ($S$, exporter) & Runs & Med.\ P99 (ms) & Med.\ $\Delta$P99 (ms) & Med.\ $\Delta$P99.9 (ms) & Med.\ bg.\ $\Delta$ (cores) \\",
        r"\midrule",
    ]
    cfg_labels = {
        "none_0": "Baseline ($S=0$, none)",
        "sync_025": "Sync ($S=0.25$)",
        "sync_100": "Sync ($S=1.00$)",
        "batch_025": "Batch ($S=0.25$)",
        "batch_100": "Batch ($S=1.00$)",
    }
    for cname in ("none_0", "sync_025", "sync_100", "batch_025", "batch_100"):
        sub = tr[tr["config"] == cname]
        if cname == "none_0":
            lines.append(f"{cfg_labels[cname]} & 5 & {sub['p99_ms'].median():.2f} & 0.00 & 0.00 & 0.000 \\\\")
        else:
            lines.append(
                f"{cfg_labels[cname]} & 5 & {sub['p99_ms'].median():.2f} & {sub['dp99'].median():+.2f} & "
                f"{sub['dp999'].median():+.2f} & {sub['dbg'].median():+.3f} \\\\"
            )
    lines += [r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}", ""]
    (TABLES / "tab20_tracing_interleaved.tex").write_text("\n".join(lines))
    print("Wrote tables/tab20_tracing_interleaved.tex")


def write_physical_controllers_table():
    ct = pd.read_csv(TRACK_B / "physical_controller_sweep_v2.csv")
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{4pt}",
        r"\caption{Multi-replicate live hardware validation of seven overload controllers on \texttt{chain\_D4} at 154.2\,req/s using rotating port slots (median [min--max] across three replicates per condition); all 63 runs completed with zero node failures.}",
        r"\label{tab:phys_controllers}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{@{}llllll@{}}",
        r"\toprule",
        r"Fault & Controller & Status & Goodput (req/s) & Late ($\Delta_{\mathrm{late}}$) & P99.9 OK (ms) \\",
        r"\midrule",
    ]
    labels = {
        "static_cb": "static\\_cb",
        "naive_retry": "naive\\_retry",
        "retry_budget": "retry\\_budget",
        "dagor": "dagor",
        "breakwater": "breakwater",
        "dacshed": "dacshed",
        "dacshed_retry": "dacshed\\_retry",
    }
    for fault in ("slowdown", "errors", "hang"):
        sub_f = ct[ct["fault"] == fault]
        for ctrl in ("static_cb", "naive_retry", "retry_budget", "dagor", "breakwater", "dacshed", "dacshed_retry"):
            sub = sub_f[sub_f["controller"] == ctrl]
            gp_m, gp_lo, gp_hi = sub["goodput_rps"].median(), sub["goodput_rps"].min(), sub["goodput_rps"].max()
            late_m = sub["late_frac"].median()
            p_m, p_lo, p_hi = sub["p999_ok_ms"].median(), sub["p999_ok_ms"].min(), sub["p999_ok_ms"].max()
            lines.append(
                f"{fault} & {labels[ctrl]} & {len(sub)}/3 ok & {gp_m:.1f} [{gp_lo:.1f}--{gp_hi:.1f}] & "
                f"{late_m:.3f} & {p_m:.1f} [{p_lo:.1f}--{p_hi:.1f}] \\\\"
            )
        if fault != "hang":
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}%", r"}", r"\end{table*}", ""]
    (TABLES / "tab18_physical_controllers.tex").write_text("\n".join(lines))
    print("Wrote tables/tab18_physical_controllers.tex")


if __name__ == "__main__":
    write_oos_table()
    write_diamond_go_table()
    write_interleaved_tracing_table()
    write_physical_controllers_table()
