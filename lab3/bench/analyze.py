from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import RESULTS_DIR, VERSION_ORDER

FILE_ORDER = ["m1m", "m10m", "m100m"]


def _format_chunk_label(mb: float) -> str:
    if mb < 1.0:
        return f"{int(round(mb * 1024))} КБ"
    return f"{int(round(mb))} МБ"


def compute_summary(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["cpu_s"] = df["cpu_user_s"] + df["cpu_sys_s"]
    df["cpu_util"] = df["cpu_s"] / df["wall_s"]
    df["sys_share_pct"] = np.where(df["cpu_s"] > 0, 100.0 * df["cpu_sys_s"] / df["cpu_s"], 0.0)

    summary = (
        df.groupby(["version", "commit", "file", "rows", "file_bytes", "stations"], as_index=False)
        .agg(
            runs=("wall_s", "size"),
            median_s=("wall_s", "median"),
            mean_s=("wall_s", "mean"),
            min_s=("wall_s", "min"),
            max_s=("wall_s", "max"),
            q1_s=("wall_s", lambda s: s.quantile(0.25)),
            q3_s=("wall_s", lambda s: s.quantile(0.75)),
            std_s=("wall_s", "std"),
            cpu_util=("cpu_util", "mean"),
            sys_share_pct=("sys_share_pct", "mean"),
            peak_rss_mb=("peak_rss_bytes", lambda s: s.max() / (1024 * 1024)),
        )
    )
    summary["iqr_s"] = summary["q3_s"] - summary["q1_s"]
    # Exact mathematical definition: CV = std / mean * 100%
    summary["cv_pct"] = 100.0 * summary["std_s"].fillna(0.0) / summary["mean_s"]
    summary["ns_per_row"] = summary["median_s"] / summary["rows"] * 1e9
    summary["mb_per_s"] = (summary["file_bytes"] / (1024 * 1024)) / summary["median_s"]
    # Consistent with peak_rss_mb
    summary["rss_per_row_bytes"] = summary["peak_rss_mb"] * (1024 * 1024) / summary["rows"]

    summary["_v"] = summary["version"].map({v: i for i, v in enumerate(VERSION_ORDER)})
    summary["_f"] = summary["file"].map({f: i for i, f in enumerate(FILE_ORDER)})
    summary = summary.sort_values(["_f", "_v"]).drop(columns=["_v", "_f", "std_s", "mean_s"]).reset_index(drop=True)

    summary["speedup_vs_prev"] = summary.groupby("file")["median_s"].shift(1) / summary["median_s"]
    summary["speedup_cumulative"] = summary["speedup_vs_prev"].fillna(1.0).groupby(summary["file"]).cumprod()
    summary["speedup_vs_prev"] = summary["speedup_vs_prev"].fillna(1.0)

    summary["_v"] = summary["version"].map({v: i for i, v in enumerate(VERSION_ORDER)})
    summary["_f"] = summary["file"].map({f: i for i, f in enumerate(FILE_ORDER)})
    summary = summary.sort_values(["_v", "_f"]).drop(columns=["_v", "_f"]).reset_index(drop=True)

    round_map = {
        "median_s": 4,
        "min_s": 4,
        "max_s": 4,
        "q1_s": 4,
        "q3_s": 4,
        "iqr_s": 4,
        "cv_pct": 2,
        "ns_per_row": 2,
        "mb_per_s": 2,
        "cpu_util": 3,
        "sys_share_pct": 2,
        "peak_rss_mb": 2,
        "rss_per_row_bytes": 2,
        "speedup_vs_prev": 4,
        "speedup_cumulative": 4,
    }
    for col, digits in round_map.items():
        summary[col] = summary[col].round(digits)
    return summary


def compute_scaling(df: pd.DataFrame) -> pd.DataFrame:
    grouped = df.groupby(["version", "rows"], as_index=False)["wall_s"].median()
    rows_out = []
    for version in VERSION_ORDER:
        sub = grouped[grouped["version"] == version].sort_values("rows")
        if len(sub) < 2:
            continue
        n = sub["rows"].to_numpy(dtype=float)
        t = sub["wall_s"].to_numpy(dtype=float)
        k, b = np.polyfit(np.log10(n), np.log10(t), 1)
        slope_s_per_row, intercept_s = np.polyfit(n, t, 1)
        rows_out.append(
            {
                "version": version,
                "k": round(float(k), 4),
                "b": round(float(b), 4),
                "ns_per_row_slope": round(float(slope_s_per_row * 1e9), 2),
                "overhead_ms": round(float(intercept_s * 1e3), 2),
                "n_points": int(len(sub)),
            }
        )
    return pd.DataFrame(rows_out)


def compute_stability(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    group_med = work.groupby(["version", "file"])["wall_s"].transform("median")
    work["dev"] = (work["wall_s"] / group_med - 1.0).abs()
    work["dev_bin"] = pd.cut(
        work["dev"],
        bins=[0.0, 0.01, 0.05, 0.10, np.inf],
        labels=["<1%", "1-5%", "5-10%", ">10%"],
        include_lowest=True,
    )
    return pd.crosstab(work["version"], work["dev_bin"]).reindex(index=VERSION_ORDER, fill_value=0)


def compute_correlations(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    work = df.copy()
    work["cpu_s"] = work["cpu_user_s"] + work["cpu_sys_s"]
    work["cpu_util"] = work["cpu_s"] / work["wall_s"]
    work["peak_rss_mb"] = work["peak_rss_bytes"] / (1024 * 1024)
    cols = ["wall_s", "cpu_s", "cpu_sys_s", "cpu_util", "peak_rss_mb"]

    pooled = work[cols].corr().round(3)
    # Within-configuration relative deviations from group median (avoids Simpson's/confounding across 15 configs)
    group_meds = work.groupby(["version", "file"])[cols].transform("median")
    dev = work[cols] / group_meds.replace(0.0, np.nan) - 1.0
    within = dev.corr().round(3)
    return within, pooled


def main() -> None:
    bench_csv = RESULTS_DIR / "bench.csv"
    if not bench_csv.exists():
        raise FileNotFoundError(f"Missing {bench_csv}")

    md_sections: list[str] = []
    stats_out: dict[str, object] = {}

    def emit(title: str, content: str) -> None:
        print(f"\n=== {title} ===")
        print(content)
        md_sections.append(f"### {title}\n\n{content}\n")

    df = pd.read_csv(bench_csv)
    summary = compute_summary(df)
    summary.to_csv(RESULTS_DIR / "summary.csv", index=False)
    emit("SUMMARY", summary.to_markdown(index=False))

    scaling = compute_scaling(df)
    scaling.to_csv(RESULTS_DIR / "scaling.csv", index=False)
    emit("SCALING", scaling.to_markdown(index=False))

    stability = compute_stability(df)
    stability.to_csv(RESULTS_DIR / "stability.csv")
    emit("STABILITY (runs by abs deviation from group median)", stability.to_markdown())

    corr_within, corr_pooled = compute_correlations(df)
    corr_within.to_csv(RESULTS_DIR / "correlation.csv")
    corr_pooled.to_csv(RESULTS_DIR / "correlation_pooled.csv")
    emit("CORRELATION (within-configuration deviations)", corr_within.to_markdown())
    emit("CORRELATION (pooled across all 15 configs)", corr_pooled.to_markdown())

    stats_out["summary"] = summary.to_dict(orient="records")
    stats_out["scaling"] = scaling.to_dict(orient="records")
    stats_out["correlation_within"] = corr_within.to_dict()
    stats_out["correlation_pooled"] = corr_pooled.to_dict()

    # Optimize chunks (extended 64 KB .. 32 MB)
    opt_chunks_csv = RESULTS_DIR / "optimize_chunks.csv"
    if opt_chunks_csv.exists():
        oc = pd.read_csv(opt_chunks_csv)
        oc["rss_mb"] = oc["peak_rss_bytes"] / (1024 * 1024)
        oc_sum = (
            oc.groupby("chunk_mb", as_index=False)
            .agg(
                median_s=("wall_s", "median"),
                mean_s=("wall_s", "mean"),
                min_s=("wall_s", "min"),
                iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)),
                std_s=("wall_s", "std"),
                sys_s=("cpu_sys_s", "median"),
                peak_rss_mb=("rss_mb", "max"),
            )
            .sort_values("chunk_mb")
        )
        oc_sum["label"] = oc_sum["chunk_mb"].map(_format_chunk_label)
        oc_sum["cv_pct"] = (100.0 * oc_sum["std_s"] / oc_sum["mean_s"]).round(2)
        oc_sum = oc_sum[["label", "chunk_mb", "median_s", "min_s", "iqr_s", "cv_pct", "sys_s", "peak_rss_mb"]].round(4)
        emit("OPTIMIZE: CHUNK SIZES (m10m)", oc_sum.to_markdown(index=False))
        stats_out["optimize_chunks"] = oc_sum.to_dict(orient="records")

    # Optimize variants
    opt_var_csv = RESULTS_DIR / "optimize_variants.csv"
    if opt_var_csv.exists():
        ov = pd.read_csv(opt_var_csv)
        ov["rss_mb"] = ov["peak_rss_bytes"] / (1024 * 1024)
        ov_sum = (
            ov.groupby(["variant", "description"], as_index=False)
            .agg(
                median_s=("wall_s", "median"),
                mean_s=("wall_s", "mean"),
                min_s=("wall_s", "min"),
                iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)),
                std_s=("wall_s", "std"),
                peak_rss_mb=("rss_mb", "max"),
            )
            .sort_values("median_s")
        )
        base_med = float(ov_sum.loc[ov_sum["variant"] == "v5_baseline_8mb", "median_s"].iloc[0])
        ov_sum["speedup_vs_base"] = (base_med / ov_sum["median_s"]).round(4)
        ov_sum["cv_pct"] = (100.0 * ov_sum["std_s"] / ov_sum["mean_s"]).round(2)
        ov_sum = ov_sum.drop(columns=["std_s", "mean_s"]).round(4)
        emit("OPTIMIZE: VARIANTS (m10m)", ov_sum.to_markdown(index=False))
        stats_out["optimize_variants"] = ov_sum.to_dict(orient="records")

    # Cumulative-stage phases
    phases_csv = RESULTS_DIR / "phases.csv"
    if phases_csv.exists():
        ph = pd.read_csv(phases_csv)
        if "stage" in ph.columns:
            loop_med = ph.groupby(["version", "file", "stage"])["phase_loop_s"].median().unstack("stage")
            out_med = ph[ph["stage"] == "full"].groupby(["version", "file"])["phase_output_s"].median()
            ph_sum = pd.DataFrame(
                {
                    "phase_read_s": loop_med["read"],
                    "phase_parse_s": loop_med["parse"] - loop_med["read"],
                    "phase_agg_s": loop_med["aggregate"] - loop_med["parse"],
                    "phase_out_s": out_med,
                    "loop_full_s": loop_med["full"],
                }
            ).reset_index()
            ph_sum["total_s"] = (
                ph_sum["phase_read_s"]
                + ph_sum["phase_parse_s"]
                + ph_sum["phase_agg_s"]
                + ph_sum["phase_out_s"]
            )
            ph_sum = ph_sum.merge(summary[["version", "file", "median_s"]].rename(columns={"median_s": "bench_median_s"}), on=["version", "file"], how="left")
            ph_sum["_v"] = ph_sum["version"].map({v: i for i, v in enumerate(VERSION_ORDER)})
            ph_sum = ph_sum.sort_values(["file", "_v"]).drop(columns=["_v"]).reset_index(drop=True)
            for col in ["phase_read_s", "phase_parse_s", "phase_agg_s", "phase_out_s"]:
                ph_sum[col.replace("_s", "_pct")] = (100.0 * ph_sum[col] / ph_sum["total_s"]).round(1)
            ph_sum = ph_sum.round(4)
            ph_sum.to_csv(RESULTS_DIR / "phases_summary.csv", index=False)
            emit("PHASES (cumulative stages, real loops, perf_counter)", ph_sum.to_markdown(index=False))
            stats_out["phases"] = ph_sum.to_dict(orient="records")

    # cProfile top 5 per version
    cp_csv = RESULTS_DIR / "cprofile.csv"
    if cp_csv.exists():
        cp = pd.read_csv(cp_csv)
        top_cp = cp.sort_values("tottime", ascending=False).groupby("version").head(5)
        top_cp = top_cp.assign(_v=top_cp["version"].map({v: i for i, v in enumerate(VERSION_ORDER)})).sort_values(["_v", "tottime"], ascending=[True, False]).drop(columns=["_v"])
        emit("cPROFILE TOP 5 PER VERSION (m10m)", top_cp.round(3).to_markdown(index=False))

    # Microbenchmark + decomposition
    micro_csv = RESULTS_DIR / "microbenchmark.csv"
    micro_mem_csv = RESULTS_DIR / "microbenchmark_mem.csv"
    if micro_csv.exists():
        mb = pd.read_csv(micro_csv)
        mb_sum = (
            mb.groupby(["scenario", "method"], as_index=False)
            .agg(
                median_ns=("ns_per_op", "median"),
                min_ns=("ns_per_op", "min"),
                iqr_ns=("ns_per_op", lambda s: s.quantile(0.75) - s.quantile(0.25)),
            )
            .round(2)
        )
        if micro_mem_csv.exists():
            mm = pd.read_csv(micro_mem_csv)
            mb_sum = mb_sum.merge(mm[["method", "bytes_per_object"]], on="method", how="left")
        emit("MICROBENCHMARK", mb_sum.to_markdown(index=False))
        stats_out["microbenchmark"] = mb_sum.to_dict(orient="records")

        # Effect decomposition in dict_lookup_update scenario vs real program
        dl = mb_sum[mb_sum["scenario"] == "dict_lookup_update"].set_index("method")["median_ns"]
        ns_idx = summary.set_index(["version", "file"])["ns_per_row"]
        if "StationStats (inline, без вызова)" in dl.index and "только цикл + dict.get" in dl.index:
            decomp = pd.DataFrame(
                [
                    {
                        "эффект": "атрибуты класса vs индексы списка (код в цикле)",
                        "dict+update, нс/строку": round(float(dl["StationStats (inline, без вызова)"] - dl["list [min, sum, max, cnt]"]), 2),
                    },
                    {
                        "эффект": "вызов метода update() vs код в цикле (с __slots__)",
                        "dict+update, нс/строку": round(float(dl["StationStats (__slots__, v3)"] - dl["StationStats (inline, без вызова)"]), 2),
                    },
                    {
                        "эффект": "__slots__ vs без __slots__ (в классе StationStats)",
                        "dict+update, нс/строку": round(float(dl["StationStats (__slots__, v3)"] - dl["StationStats (no __slots__, v2)"]), 2),
                    },
                    {
                        "эффект": "v2-class − v1-dict (суммарно)",
                        "dict+update, нс/строку": round(float(dl["StationStats (no __slots__, v2)"] - dl["list [min, sum, max, cnt]"]), 2),
                    },
                    {
                        "эффект": "dataclass(slots=True) vs dataclass",
                        "dict+update, нс/строку": round(float(dl["dataclass(slots=True)"] - dl["dataclass"]), 2),
                    },
                ]
            )
            emit("MICROBENCHMARK EFFECT DECOMPOSITION", decomp.to_markdown(index=False))
            stats_out["micro_decomposition"] = decomp.to_dict(orient="records")

            compare = pd.DataFrame(
                [
                    {
                        "сравнение": "v2-class − v1-dict",
                        "m10m, нс/строку": round(float(ns_idx["v2-class", "m10m"] - ns_idx["v1-dict", "m10m"]), 2),
                        "m100m, нс/строку": round(float(ns_idx["v2-class", "m100m"] - ns_idx["v1-dict", "m100m"]), 2),
                        "dict+update, нс/строку": round(float(dl["StationStats (no __slots__, v2)"] - dl["list [min, sum, max, cnt]"]), 2),
                    },
                    {
                        "сравнение": "v3-slots − v2-class",
                        "m10m, нс/строку": round(float(ns_idx["v3-slots", "m10m"] - ns_idx["v2-class", "m10m"]), 2),
                        "m100m, нс/строку": round(float(ns_idx["v3-slots", "m100m"] - ns_idx["v2-class", "m100m"]), 2),
                        "dict+update, нс/строку": round(float(dl["StationStats (__slots__, v3)"] - dl["StationStats (no __slots__, v2)"]), 2),
                    },
                ]
            )
            emit("CLASS COST: REAL PROGRAM VS MICROBENCHMARK", compare.to_markdown(index=False))
            stats_out["class_cost_compare"] = compare.to_dict(orient="records")

    # Dict size
    ds_csv = RESULTS_DIR / "dict_size.csv"
    if ds_csv.exists():
        ds = pd.read_csv(ds_csv)
        ds["rss_mb"] = ds["peak_rss_bytes"] / (1024 * 1024)
        ds_sum = (
            ds.groupby(["version", "stations", "rows"], as_index=False)
            .agg(
                median_s=("wall_s", "median"),
                min_s=("wall_s", "min"),
                iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)),
                peak_rss_mb=("rss_mb", "max"),
                file_bytes=("file_bytes", "first") if "file_bytes" in ds.columns else ("rows", "first"),
            )
        )
        if "file_bytes" in ds.columns:
            ds_sum["avg_line_b"] = (ds_sum["file_bytes"] / ds_sum["rows"]).round(2)
        base10 = ds_sum[ds_sum["stations"] == 10].set_index("version")["median_s"]
        ds_sum["ratio_to_10"] = (ds_sum["median_s"] / ds_sum["version"].map(base10)).round(3)
        ds_sum = ds_sum.round(4)
        emit("DICTIONARY SIZE (shuffled stations)", ds_sum.to_markdown(index=False))
        stats_out["dict_size"] = ds_sum.to_dict(orient="records")

    # Resources trace summary (true mean CPU utilization = total_cpu / total_t)
    res_summary = []
    for vname in ["v1-dict", "v5-chunks"]:
        rp = RESULTS_DIR / f"resources_{vname}_m10m.csv"
        if rp.exists():
            tr = pd.read_csv(rp)
            tr["rss_mb"] = tr["rss_bytes"] / (1024 * 1024)
            dt = float(tr["t_s"].iloc[-1] - tr["t_s"].iloc[0])
            dcpu = float(tr["cpu_s"].iloc[-1] - tr["cpu_s"].iloc[0])
            res_summary.append(
                {
                    "version": vname,
                    "samples": int(len(tr)),
                    "duration_s": round(float(tr["t_s"].max()), 3),
                    "cpu_util_mean_pct": round(100.0 * dcpu / dt, 1) if dt > 0 else 0.0,
                    "rss_min_mb": round(float(tr["rss_mb"].min()), 1),
                    "rss_median_mb": round(float(tr["rss_mb"].median()), 1),
                    "rss_max_mb": round(float(tr["rss_mb"].max()), 1),
                }
            )
    if res_summary:
        emit("RESOURCES TRACE SUMMARY (m10m, uv stub excluded)", pd.DataFrame(res_summary).to_markdown(index=False))
        stats_out["resources"] = res_summary

    (RESULTS_DIR / "tables.md").write_text("\n".join(md_sections), encoding="utf-8")
    (RESULTS_DIR / "report_stats.json").write_text(json.dumps(stats_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved tables.md and report_stats.json -> {RESULTS_DIR}")


if __name__ == "__main__":
    main()
