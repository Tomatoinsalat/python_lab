from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results"
FIGURES_DIR = BASE_DIR / "figures"
FIGURES_DIR.mkdir(exist_ok=True)

VERSION_ORDER = ["v0_lab1", "v1_class", "v2_slots", "v3_chunks"]


def analyze_versions() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(RESULTS_DIR / "versions.csv")
    df["version"] = pd.Categorical(df["version"], categories=VERSION_ORDER, ordered=True)
    df["cpu_s"] = df["user_s"] + df["sys_s"]
    df["cpu_util"] = df["cpu_s"] / df["wall_s"]
    df["sys_share_%"] = 100 * df["sys_s"] / df["cpu_s"]
    df["ns_per_row"] = df["wall_s"] / df["rows"] * 1e9
    df["mb_per_s"] = df["file_mb"] / df["wall_s"]
    df["bytes_per_row"] = df["max_rss_mb"] * 1024 * 1024 / df["rows"]

    summary = (
        df.groupby(["version", "rows"], observed=True)
        .agg(
            median_s=("wall_s", "median"),
            min_s=("wall_s", "min"),
            max_s=("wall_s", "max"),
            std_s=("wall_s", "std"),
            iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)),
            runs=("wall_s", "size"),
            ns_per_row=("ns_per_row", "median"),
            mb_per_s=("mb_per_s", "median"),
            cpu_util=("cpu_util", "mean"),
            sys_share=("sys_share_%", "mean"),
            max_rss_mb=("max_rss_mb", "max"),
            bytes_per_row=("bytes_per_row", "max"),
        )
        .reset_index()
    )
    summary["cv_%"] = 100 * summary["std_s"] / summary["median_s"]
    summary = summary.sort_values(["rows", "version"]).reset_index(drop=True)

    summary["step_speedup"] = summary.groupby("rows")["median_s"].shift(1) / summary["median_s"]
    summary["total_speedup"] = summary["step_speedup"].fillna(1.0).groupby(summary["rows"]).cumprod()
    summary["place"] = summary.groupby("rows")["median_s"].rank()

    summary.to_csv(RESULTS_DIR / "summary.csv", index=False)

    scale_rows = []
    for ver in VERSION_ORDER:
        sub = summary[summary["version"] == ver]
        k, b = np.polyfit(np.log10(sub["rows"]), np.log10(sub["median_s"]), 1)
        scale_rows.append({"version": ver, "k": k, "log10_c": b})
    scaling = pd.DataFrame(scale_rows)

    med = df.groupby(["version", "rows"], observed=True)["wall_s"].transform("median")
    df["dev"] = (df["wall_s"] / med - 1).abs()
    df["dev_bin"] = pd.cut(df["dev"], bins=[0, 0.01, 0.05, 0.1, np.inf], labels=["<1%", "1-5%", "5-10%", ">10%"], include_lowest=True)
    stab = pd.crosstab(df["version"], df["dev_bin"])

    corr = df[["wall_s", "cpu_s", "sys_s", "max_rss_mb", "cpu_util"]].corr()
    return df, summary, scaling, stab, corr


def plot_versions(df: pd.DataFrame, summary: pd.DataFrame, scaling: pd.DataFrame, corr: pd.DataFrame) -> None:
    s100 = summary[summary["rows"] == 100_000_000].set_index("version").loc[VERSION_ORDER]
    fig, ax = plt.subplots(figsize=(7, 4))
    yerr = [s100["median_s"] - s100["min_s"], s100["max_s"] - s100["median_s"]]
    bars = ax.bar(s100.index.astype(str), s100["median_s"], yerr=yerr, capsize=4, color="#4c72b0")
    ax.set_ylim(0, s100["max_s"].max() * 1.15)
    ax.set_ylabel("Время, с")
    ax.set_xlabel("Версия")
    ax.set_title("Время обработки 100 млн строк (медиана, min-max)")
    ax.bar_label(bars, fmt="%.2f с", padding=4)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "01_bar_100m.png", dpi=150)
    plt.close(fig)

    sns.set_theme(style="whitegrid")

    df10 = df[df["rows"] == 10_000_000]
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=df10, x="version", y="wall_s", ax=ax, color="white")
    sns.stripplot(data=df10, x="version", y="wall_s", ax=ax, color="black", size=5)
    ax.set(xlabel="Версия", ylabel="Время, с", title="Разброс времени запусков на 10 млн строк")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "02_dist_10m.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4.2))
    sns.lineplot(
        data=df, x="rows", y="wall_s", hue="version", marker="o",
        estimator="median", errorbar=("pi", 50), ax=ax,
    )
    handles, labels = ax.get_legend_handles_labels()
    k_map = dict(zip(scaling["version"], scaling["k"]))
    new_labels = [f"{lbl} (k={k_map[lbl]:.2f})" if lbl in k_map else lbl for lbl in labels]
    ax.legend(handles, new_labels, title="Версия")
    ax.set(xscale="log", yscale="log", xlabel="Строк в файле", ylabel="Время, с", title="Масштабирование версий (log-log)")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "03_scaling_loglog.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    sum_plot = summary.copy()
    sum_plot["size_lbl"] = sum_plot["rows"].map({1_000_000: "1M", 10_000_000: "10M", 100_000_000: "100M"})
    sns.lineplot(data=sum_plot, x="version", y="total_speedup", hue="size_lbl", marker="o", ax=ax)
    ax.axhline(1.0, ls="--", color="gray", lw=1)
    ax.set(xlabel="Шаг оптимизации", ylabel="Накопленное ускорение (раз)", title="Накопленное ускорение по шагам оптимизации")
    ax.legend(title="Размер")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "04_speedup_steps.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4.5))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, vmin=-1, vmax=1, ax=ax)
    ax.set_title("Корреляция метрик (все запуски)")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "06_heatmap_corr.png", dpi=150)
    plt.close(fig)


def analyze_variants() -> pd.DataFrame:
    df = pd.read_csv(RESULTS_DIR / "variants.csv")
    df["label"] = df["variant"] + " (" + df["param"] + ")"
    summary = (
        df.groupby(["variant", "param", "chunk_mb", "label"])
        .agg(
            median_s=("wall_s", "median"),
            min_s=("wall_s", "min"),
            iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)),
            max_rss_mb=("max_rss_mb", "max"),
        )
        .reset_index()
        .sort_values(["variant", "chunk_mb"])
    )

    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    sns.scatterplot(data=summary, x="max_rss_mb", y="median_s", hue="variant", s=90, ax=ax)
    for _, r in summary.iterrows():
        ax.annotate(r["param"], (r["max_rss_mb"], r["median_s"]), xytext=(5, 3), textcoords="offset points", fontsize=8)
    ax.set(xlabel="Пиковая память RSS, МБ", ylabel="Медианное время, с", title="Компромисс «время - память» для вариантов (10M)")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "08_variants_scatter.png", dpi=150)
    plt.close(fig)
    return summary


def analyze_phases_and_cprofile() -> tuple[pd.DataFrame, pd.DataFrame]:
    ph = pd.read_csv(RESULTS_DIR / "phases.csv")
    ph["version"] = pd.Categorical(ph["version"], categories=VERSION_ORDER, ordered=True)
    ph_med = (
        ph.groupby(["version", "rows"], observed=True)[["read_s", "parse_s", "agg_s", "output_s"]]
        .median()
        .reset_index()
    )
    ph10 = ph_med[ph_med["rows"] == 10_000_000].set_index("version").loc[VERSION_ORDER, ["read_s", "parse_s", "agg_s", "output_s"]]
    ph10_renamed = ph10.rename(columns={"read_s": "Чтение", "parse_s": "Разбор", "agg_s": "Агрегация", "output_s": "Вывод"})

    fig, ax = plt.subplots(figsize=(7, 4))
    ph10_renamed.plot(kind="bar", stacked=True, ax=ax)
    ax.set_ylim(0, ph10_renamed.sum(axis=1).max() * 1.12)
    ax.set_ylabel("Время, с")
    ax.set_xlabel("Версия")
    ax.set_title("Время по фазам программы (10 млн строк)")
    ax.tick_params(axis="x", rotation=0)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "07_phases_stacked.png", dpi=150)
    plt.close(fig)

    cp = pd.read_csv(RESULTS_DIR / "cprofile.csv")
    cp["share"] = cp["tottime"] / cp.groupby("version")["tottime"].transform("sum")
    top_funcs = cp.groupby("func")["share"].max().sort_values(ascending=False).head(10).index
    heat = cp[cp["func"].isin(top_funcs)].pivot_table(index="func", columns="version", values="share", aggfunc="sum", fill_value=0.0)
    heat = heat.reindex(columns=VERSION_ORDER)
    heat = heat.loc[heat.max(axis=1).sort_values(ascending=False).index]

    fig, ax = plt.subplots(figsize=(8, 4.8))
    sns.heatmap(heat, annot=True, fmt=".0%", cmap="rocket_r", cbar=False, ax=ax)
    ax.set(xlabel="Версия", ylabel="Функция", title="Доли функций в общем времени (cProfile, 10M)")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "05_heatmap_cprofile.png", dpi=150)
    plt.close(fig)
    return ph_med, heat


def analyze_micro() -> pd.DataFrame:
    df = pd.read_csv(RESULTS_DIR / "micro.csv")
    summary = (
        df.groupby("kind")
        .agg(median_ns=("ns_per_op", "median"), min_ns=("ns_per_op", "min"), bytes_per_obj=("bytes_per_obj", "first"))
        .reset_index()
        .sort_values("median_ns")
    )

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4))
    axes[0].bar(summary["kind"], summary["median_ns"], color="#4c72b0")
    axes[0].set(ylabel="нс / операцию", title="Время обновления (микро)")
    axes[0].tick_params(axis="x", rotation=20)
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(summary["kind"], summary["bytes_per_obj"], color="#dd8452")
    axes[1].set(ylabel="Байт / объект", title="Память на объект (tracemalloc)")
    axes[1].tick_params(axis="x", rotation=20)
    axes[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "11_micro_classes.png", dpi=150)
    plt.close(fig)
    return summary


def analyze_stations() -> pd.DataFrame:
    df = pd.read_csv(RESULTS_DIR / "stations.csv")
    summary = (
        df.groupby(["version", "n_stations"])
        .agg(median_s=("wall_s", "median"), iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)), max_rss_mb=("max_rss_mb", "max"))
        .reset_index()
    )

    g = sns.relplot(
        data=df, x="n_stations", y="wall_s", col="version", kind="line",
        marker="o", estimator="median", errorbar=("pi", 50), height=3.8, aspect=1.1,
    )
    g.set_axis_labels("Число различных станций", "Время, с")
    g.set_titles("Версия: {col_name}")
    g.fig.suptitle("Влияние числа станций (2 млн строк)", y=1.03)
    g.savefig(FIGURES_DIR / "09_stations_facet.png", dpi=150)
    plt.close(g.fig)
    return summary


def analyze_trace() -> pd.DataFrame:
    df = pd.read_csv(RESULTS_DIR / "trace.csv")
    parts = []
    for ver, sub in df.groupby("version"):
        sub = sub.sort_values("t").copy()
        dt = sub["t"].diff()
        dcpu = sub["cpu_s"].diff()
        sub["cpu_util"] = np.where(dt > 0, dcpu / dt, np.nan)
        sub["cpu_smooth"] = (100 * sub["cpu_util"]).rolling(5, min_periods=1).mean()
        parts.append(sub)
    trace = pd.concat(parts, ignore_index=True)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax1, ver in zip(axes, ["v0_lab1", "v3_chunks"]):
        sub = trace[trace["version"] == ver]
        l1 = ax1.plot(sub["t"], sub["cpu_smooth"], color="tab:blue", label="CPU %")
        ax1.set(xlabel="Время от запуска, с", ylabel="Загрузка CPU, %", title=f"Ресурсы во времени ({ver}, 10M)")
        ax1.set_ylim(0, 115)
        ax2 = ax1.twinx()
        l2 = ax2.plot(sub["t"], sub["rss_mb"], color="tab:red", label="RSS, МБ")
        ax2.set_ylabel("Память RSS, МБ")
        ax2.set_ylim(0, max(120, sub["rss_mb"].max() * 1.15))
        lines = l1 + l2
        labels = [line.get_label() for line in lines]
        ax1.legend(lines, labels, loc="lower right")

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "10_trace_resources.png", dpi=150)
    plt.close(fig)
    return trace.groupby("version").agg(peak_rss=("rss_mb", "max"), mean_cpu=("cpu_smooth", "mean")).reset_index()


def main() -> None:
    df_ver, summary, scaling, stab, corr = analyze_versions()
    plot_versions(df_ver, summary, scaling, corr)
    var_sum = analyze_variants()
    ph_med, heat = analyze_phases_and_cprofile()
    micro_sum = analyze_micro()
    st_sum = analyze_stations()
    tr_sum = analyze_trace()

    print("=== SUMMARY (versions) ===")
    print(summary.to_markdown(index=False, floatfmt=".3f"))
    print("\n=== SCALING ===")
    print(scaling.to_markdown(index=False, floatfmt=".3f"))
    print("\n=== STABILITY (crosstab) ===")
    print(stab.to_markdown())
    print("\n=== CORRELATIONS ===")
    print(corr.to_markdown(floatfmt=".2f"))
    print("\n=== VARIANTS ===")
    print(var_sum[["variant", "param", "median_s", "iqr_s", "max_rss_mb"]].to_markdown(index=False, floatfmt=".3f"))
    print("\n=== PHASES (median s) ===")
    print(ph_med.to_markdown(index=False, floatfmt=".3f"))
    print("\n=== CPROFILE HEATMAP ===")
    print((heat * 100).to_markdown(floatfmt=".1f"))
    print("\n=== MICROBENCHMARKS ===")
    print(micro_sum.to_markdown(index=False, floatfmt=".2f"))
    print("\n=== STATIONS ===")
    print(st_sum.to_markdown(index=False, floatfmt=".3f"))
    print("\n=== TRACE ===")
    print(tr_sum.to_markdown(index=False, floatfmt=".2f"))


if __name__ == "__main__":
    main()
