import os
import sys

import numpy as np
import pandas as pd

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)

RESULTS_CSV = os.path.join(LAB3_ROOT, "bench", "results", "bench.csv")
SUMMARY_CSV = os.path.join(LAB3_ROOT, "bench", "results", "summary.csv")
SCALING_CSV = os.path.join(LAB3_ROOT, "bench", "results", "scaling.csv")
CORR_CSV = os.path.join(LAB3_ROOT, "bench", "results", "correlation.csv")

FILE_SIZE_ORDER = ["m1m", "m10m", "m100m"]


def load_results() -> pd.DataFrame:
    if not os.path.exists(RESULTS_CSV):
        print(f"No results file found at {RESULTS_CSV}", file=sys.stderr)
        sys.exit(1)
    return pd.read_csv(RESULTS_CSV)


def summary_table(df: pd.DataFrame) -> pd.DataFrame:
    rows_out = []
    for (version, file_name), group in df.groupby(["version", "file"]):
        group = group.sort_values("run")
        wall = group["wall_s"]
        cpu_user = group["cpu_user_s"]
        cpu_sys = group["cpu_sys_s"]
        rss = group["peak_rss_bytes"]

        rows_count = int(group["rows"].iloc[0])
        stations_count = int(group["stations"].iloc[0])
        n_runs = len(group)

        median_s = wall.median()
        min_s = wall.min()
        q1 = wall.quantile(0.25)
        q3 = wall.quantile(0.75)
        iqr_s = q3 - q1
        cv_pct = 100 * wall.std() / median_s if median_s > 0 else 0.0

        ns_per_row = median_s / rows_count * 1e9
        data_path = os.path.join(LAB3_ROOT, "data", f"{file_name}.txt")
        file_bytes = os.path.getsize(data_path) if os.path.exists(data_path) else rows_count * 20
        mb_per_s = (file_bytes / (1024 * 1024)) / median_s if median_s > 0 else 0.0

        cpu_total = cpu_user + cpu_sys
        cpu_util = float(cpu_total.median() / median_s) if median_s > 0 else 0.0
        sys_share_pct = (
            float(100 * (cpu_sys / cpu_total).median())
            if (cpu_total > 0).all()
            else 0.0
        )

        peak_rss_mb = rss.max() / (1024 * 1024)
        rss_per_row_bytes = rss.median() / rows_count if rows_count > 0 else 0.0

        rows_out.append(
            {
                "version": version,
                "file": file_name,
                "rows": rows_count,
                "stations": stations_count,
                "runs": n_runs,
                "median_s": round(median_s, 4),
                "min_s": round(min_s, 4),
                "iqr_s": round(iqr_s, 4),
                "cv_pct": round(cv_pct, 2),
                "ns_per_row": round(ns_per_row, 2),
                "mb_per_s": round(mb_per_s, 2),
                "cpu_util": round(cpu_util, 3),
                "sys_share_pct": round(sys_share_pct, 1),
                "peak_rss_mb": round(peak_rss_mb, 1),
                "rss_per_row_bytes": round(rss_per_row_bytes, 2),
            }
        )

    summary = pd.DataFrame(rows_out)
    version_order = ["v1-dict", "v2-class", "v3-slots", "v4-chunks"]
    summary["_v_order"] = summary["version"].map(
        {v: i for i, v in enumerate(version_order)}
    )
    summary["_f_order"] = summary["file"].map(
        {f: i for i, f in enumerate(FILE_SIZE_ORDER)}
    )
    summary = summary.sort_values(["_v_order", "_f_order"]).drop(
        columns=["_v_order", "_f_order"]
    )
    return summary


def speedup_analysis(summary: pd.DataFrame) -> pd.DataFrame:
    summary = summary.copy()
    summary["speedup_vs_prev"] = np.nan
    summary["speedup_cumulative"] = np.nan

    version_order = ["v1-dict", "v2-class", "v3-slots", "v4-chunks"]
    for file_name in FILE_SIZE_ORDER:
        sub = summary[summary["file"] == file_name].copy()
        if sub.empty:
            continue

        sub_median = sub.groupby("version")["median_s"].median()
        sub_median = sub_median.reindex(
            [v for v in version_order if v in sub_median.index]
        )
        medians = sub_median.values
        versions = sub_median.index.tolist()
        for i in range(1, len(medians)):
            if medians[i - 1] > 0 and medians[i] > 0:
                sp = medians[i - 1] / medians[i]
                mask = (summary["version"] == versions[i]) & (
                    summary["file"] == file_name
                )
                summary.loc[mask, "speedup_vs_prev"] = round(sp, 3)
        if medians[0] > 0:
            for i in range(len(medians)):
                sp = medians[0] / medians[i]
                mask = (summary["version"] == versions[i]) & (
                    summary["file"] == file_name
                )
                summary.loc[mask, "speedup_cumulative"] = round(sp, 3)

    return summary


def scaling_exponent(df: pd.DataFrame) -> pd.DataFrame:
    rows_out = []
    grouped = df.groupby(["version", "rows"])["wall_s"].median().reset_index()
    version_order = ["v1-dict", "v2-class", "v3-slots", "v4-chunks"]
    grouped["_v_order"] = grouped["version"].map({v: i for i, v in enumerate(version_order)})
    for version, group in grouped.sort_values("_v_order").groupby("version", sort=False):
        group = group.sort_values("rows")
        n = group["rows"].values.astype(float)
        t = group["wall_s"].values.astype(float)
        mask = (n > 0) & (t > 0)
        if mask.sum() >= 2:
            k, b = np.polyfit(np.log10(n[mask]), np.log10(t[mask]), 1)
            rows_out.append(
                {
                    "version": version,
                    "k": round(k, 3),
                    "b": round(b, 3),
                    "n_points": int(mask.sum()),
                }
            )
        else:
            rows_out.append(
                {
                    "version": version,
                    "k": None,
                    "b": None,
                    "n_points": int(mask.sum()),
                }
            )
    return pd.DataFrame(rows_out)


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["wall_s", "cpu_user_s", "cpu_sys_s", "peak_rss_bytes"]
    corr = df[cols].corr()
    return corr.round(3)


def main() -> None:
    df = load_results()
    summary = summary_table(df)
    summary = speedup_analysis(summary)

    os.makedirs(os.path.dirname(SUMMARY_CSV), exist_ok=True)
    summary.to_csv(SUMMARY_CSV, index=False)
    print(f"Summary -> {SUMMARY_CSV}")
    print(summary.to_string(index=False))

    scaling = scaling_exponent(df)
    scaling.to_csv(SCALING_CSV, index=False)
    print(f"\nScaling -> {SCALING_CSV}")
    print(scaling.to_string(index=False))

    corr = correlation_matrix(df)
    corr.to_csv(CORR_CSV)
    print(f"\nCorrelation -> {CORR_CSV}")
    print(corr.to_string())


if __name__ == "__main__":
    main()
