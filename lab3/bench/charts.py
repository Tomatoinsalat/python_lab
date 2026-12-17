import os
import pstats
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
import seaborn as sns

LAB3_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if LAB3_ROOT not in sys.path:
    sys.path.insert(0, LAB3_ROOT)

RESULTS_DIR = os.path.join(LAB3_ROOT, "bench", "results")
FIGURES_DIR = os.path.join(LAB3_ROOT, "bench", "figures")

sns.set_theme(style="whitegrid", font_scale=1.1)
PALETTE = sns.color_palette("husl", 4)
VERSION_ORDER = ["v1-dict", "v2-class", "v3-slots", "v4-chunks"]
FILE_ORDER = [1_000_000, 10_000_000, 100_000_000]


def load_summary() -> pd.DataFrame:
    return pd.read_csv(os.path.join(RESULTS_DIR, "summary.csv"))


def load_bench() -> pd.DataFrame:
    return pd.read_csv(os.path.join(RESULTS_DIR, "bench.csv"))


def load_resources(version: str, filetag: str = "m10m") -> pd.DataFrame | None:
    path = os.path.join(RESULTS_DIR, f"resources_{version}_{filetag}.csv")
    if os.path.exists(path):
        return pd.read_csv(path)
    return None


def ensure_figures() -> None:
    os.makedirs(FIGURES_DIR, exist_ok=True)


def chart1_bar_with_error(df_summary: pd.DataFrame) -> None:
    ensure_figures()
    fig, ax = plt.subplots(figsize=(10, 6))

    versions = VERSION_ORDER
    x = np.arange(len(versions))
    width = 0.25

    sizes = sorted(df_summary["rows"].unique(), reverse=True)
    for i, rows in enumerate(sizes):
        sub = (
            df_summary[df_summary["rows"] == rows]
            .set_index("version")
            .loc[versions]
            .reset_index()
        )
        offset = (i - len(sizes) / 2) * width + width / 2
        ax.bar(
            x + offset,
            sub["median_s"],
            width,
            yerr=sub["iqr_s"],
            capsize=4,
            label=f"{rows // 1_000_000}M строк",
            color=PALETTE[i],
            edgecolor="black",
            linewidth=0.5,
        )

    ax.set_yscale("log")
    ax.set_ylim(0.4, df_summary["median_s"].max() * 1.35)
    ax.set_xticks(x)
    ax.set_xticklabels(versions)
    ax.set_ylabel("Время, секунд (медиана ± IQR, лог-шкала)")
    ax.set_xlabel("Версия решения")
    ax.set_title("Время обработки по версиям и размерам файла (секунды, лог-шкала)")
    ax.legend(title="Размер файла", loc="upper left", bbox_to_anchor=(1.02, 1.0), borderaxespad=0.0)
    ax.grid(True, axis="y", alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "01_bar_error.png"), dpi=150)
    plt.close(fig)


def chart2_distribution(df_bench: pd.DataFrame) -> None:
    ensure_figures()
    fig, ax = plt.subplots(figsize=(10, 6))

    file_order = ["m100m", "m10m", "m1m"]
    file_order = [f for f in file_order if f in df_bench["file"].unique()]
    n_files = len(file_order)
    file_palette = PALETTE[:n_files]

    sns.boxplot(
        data=df_bench,
        x="version",
        y="wall_s",
        hue="file",
        ax=ax,
        palette=file_palette,
        showfliers=False,
        order=VERSION_ORDER,
        hue_order=file_order,
    )
    sns.stripplot(
        data=df_bench,
        x="version",
        y="wall_s",
        hue="file",
        ax=ax,
        palette=file_palette,
        dodge=True,
        size=4,
        alpha=0.65,
        linewidth=0.4,
        order=VERSION_ORDER,
        hue_order=file_order,
    )

    handles, labels = ax.get_legend_handles_labels()
    ax.legend(
        handles[:n_files],
        labels[:n_files],
        title="Файл",
        loc="upper left",
        bbox_to_anchor=(1.02, 1.0),
        borderaxespad=0.0,
    )

    ax.set_yscale("log")
    ax.set_ylabel("Время, секунд (лог-шкала)")
    ax.set_xlabel("Версия решения")
    ax.set_title("Распределение замеров времени по версиям (лог-шкала)")
    ax.grid(True, axis="y", alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "02_distribution.png"), dpi=150)
    plt.close(fig)


def chart3_loglog_lines(df_summary: pd.DataFrame) -> None:
    ensure_figures()
    fig, ax = plt.subplots(figsize=(9, 6))

    for i, version in enumerate(VERSION_ORDER):
        sub = df_summary[df_summary["version"] == version].sort_values("rows")
        ax.plot(
            sub["rows"],
            sub["median_s"],
            marker="o",
            markersize=8,
            linewidth=2.5,
            label=version,
            color=PALETTE[i],
        )
        offsets = [(-44, 24), (44, 30), (-44, -32), (44, -26)]
        dx, dy = offsets[i]
        for _, row in sub.iterrows():
            ax.annotate(
                f"{row['median_s']:.2f}",
                (row["rows"], row["median_s"]),
                textcoords="offset points",
                xytext=(dx, dy),
                ha="center",
                va="center",
                fontsize=7.5,
                color=PALETTE[i],
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=PALETTE[i], alpha=0.9, lw=0.6),
                arrowprops=dict(arrowstyle="-", color=PALETTE[i], lw=0.8, alpha=0.75),
            )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(3e5, 4e8)
    ax.set_ylim(0.35, 160)
    ax.set_xticks(FILE_ORDER)
    ax.set_xticklabels(["1M", "10M", "100M"])
    ax.set_xlabel("Строк в файле")
    ax.set_ylabel("Время, секунд (медиана, лог-шкала)")
    ax.set_title("Масштабирование времени от размера файла (лог-лог)")
    ax.legend(title="Версия", loc="upper left")
    ax.grid(True, alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "03_loglog_lines.png"), dpi=150)
    plt.close(fig)


def chart4_facet_grid(df_bench: pd.DataFrame) -> None:
    ensure_figures()
    col_order = [f for f in ["m1m", "m10m", "m100m"] if f in df_bench["file"].unique()]
    g = sns.catplot(
        data=df_bench,
        x="version",
        y="wall_s",
        hue="version",
        col="file",
        col_order=col_order,
        kind="box",
        palette=PALETTE,
        height=4,
        aspect=1.1,
        sharey=False,
        order=VERSION_ORDER,
        hue_order=VERSION_ORDER,
        legend=False,
    )
    g.set_axis_labels("Версия", "Время, секунд")
    g.set_titles("Файл: {col_name}")
    g.fig.suptitle("Распределение времени по версиям и размерам файла", y=1.02)
    g.fig.tight_layout()
    g.savefig(os.path.join(FIGURES_DIR, "04_facet_grid.png"), dpi=150)
    plt.close(g.fig)


def chart5_heatmap() -> None:
    ensure_figures()

    BLOCK_MAP = {
        "<method 'readlines' of '_io._IOBase' objects>": "Чтение файла",
        "<method 'read' of '_io.BufferedReader' objects>": "Чтение файла",
        "<built-in method _io.open>": "Чтение файла",
        "<method 'split' of 'bytes' objects>": "Разбор строк",
        "<method 'split' of 'str' objects>": "Разбор строк",
        "<method 'strip' of 'str' objects>": "Разбор строк",
        "<method 'find' of 'bytes' objects>": "Разбор строк",
        "build_temp_map": "Разбор строк",
        "<method 'get' of 'dict' objects>": "Агрегация статистики",
        "update": "Агрегация статистики",
        "<method 'append' of 'list' objects>": "Агрегация статистики",
        "from_values": "Агрегация статистики",
        "merge": "Агрегация статистики",
        "__init__": "Агрегация статистики",
        "<built-in method builtins.min>": "Агрегация статистики",
        "<built-in method builtins.max>": "Агрегация статистики",
        "<built-in method builtins.sum>": "Агрегация статистики",
        "<built-in method builtins.len>": "Агрегация статистики",
        "<method 'clear' of 'list' objects>": "Агрегация статистики",
        "<built-in method builtins.sorted>": "Агрегация статистики",
        "<method 'write' of '_io.TextIOWrapper' objects>": "Вывод результатов",
        "<built-in method builtins.print>": "Вывод результатов",
        "<method 'decode' of 'bytes' objects>": "Вывод результатов",
        "__repr__": "Вывод результатов",
        "mean": "Вывод результатов",
    }

    EXCLUDE = {
        "main",
        "<built-in method time.perf_counter>",
        "<module>",
        "<method 'disable' of '_lsprof.Profiler' objects>",
        "<method '__exit__' of '_io._IOBase' objects>",
        "<built-in method builtins.exec>",
    }

    records = []
    for version in VERSION_ORDER:
        prof_path = os.path.join(RESULTS_DIR, f"{version}.prof")
        if not os.path.exists(prof_path):
            continue
        stats = pstats.Stats(prof_path)
        version_total = sum(st[2] for st in stats.stats.values())
        block_time: dict[str, float] = {}
        for (_file, _line, func), (
            _cc,
            _ncalls,
            tottime,
            _cumtime,
            _callers,
        ) in stats.stats.items():
            fname = str(func)
            if fname in EXCLUDE:
                continue
            block = BLOCK_MAP.get(fname)
            if block is None:
                continue
            block_time[block] = block_time.get(block, 0.0) + tottime
        for block, t in block_time.items():
            records.append(
                {
                    "version": version,
                    "block": block,
                    "tottime": t,
                    "share_pct": 100 * t / version_total if version_total > 0 else 0.0,
                }
            )

    prof_df = pd.DataFrame(records)
    if prof_df.empty:
        return

    block_order = [
        "Чтение файла",
        "Разбор строк",
        "Агрегация статистики",
        "Вывод результатов",
    ]
    blocks = [b for b in block_order if b in prof_df["block"].values]

    pivot = (
        prof_df[prof_df["block"].isin(blocks)]
        .pivot_table(
            index="block",
            columns="version",
            values="share_pct",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reindex(index=blocks)
    )
    pivot = pivot.reindex(columns=[v for v in VERSION_ORDER if v in pivot.columns])

    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".1f",
        cmap="YlOrRd",
        ax=ax,
        cbar_kws={"label": "Доля времени, %"},
        linewidths=0.5,
        linecolor="gray",
    )
    ax.set_xlabel("Версия решения")
    ax.set_ylabel("Логический блок")
    ax.set_title("Доля времени профилировщика по логическим блокам (блок × версия)")
    ax.tick_params(axis="y", rotation=0)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "05_heatmap_time.png"), dpi=150)
    plt.close(fig)


def chart6_scatter(df_summary: pd.DataFrame) -> None:
    ensure_figures()
    fig, ax = plt.subplots(figsize=(10, 6))

    markers = {1_000_000: "o", 10_000_000: "s", 100_000_000: "^"}
    size_labels = {1_000_000: "1M", 10_000_000: "10M", 100_000_000: "100M"}
    x_jitter = {"v1-dict": -1.8, "v2-class": 1.8, "v3-slots": 0.0, "v4-chunks": 0.0}

    for i, version in enumerate(VERSION_ORDER):
        sub = df_summary[df_summary["version"] == version].sort_values("rows")
        xs = []
        ys = []
        for _, row in sub.iterrows():
            rows = int(row["rows"])
            x = row["peak_rss_mb"] + x_jitter[version]
            y = row["median_s"]
            xs.append(x)
            ys.append(y)
            ax.scatter(
                x,
                y,
                s=130,
                color=PALETTE[i],
                marker=markers[rows],
                alpha=0.85,
                edgecolors="black",
                linewidth=1.0,
                zorder=3,
            )
            if version == "v4-chunks" or rows == 100_000_000:
                annot_offsets = {
                    ("v1-dict", 100_000_000): (28, -22),
                    ("v2-class", 100_000_000): (0, 18),
                    ("v3-slots", 100_000_000): (24, 4),
                    ("v4-chunks", 100_000_000): (-58, 4),
                    ("v4-chunks", 10_000_000): (-58, 8),
                    ("v4-chunks", 1_000_000): (12, 4),
                }
                dx, dy = annot_offsets.get((version, rows), (6, 4))
                ax.annotate(
                    f"{version}\n{size_labels[rows]}",
                    (x, y),
                    textcoords="offset points",
                    xytext=(dx, dy),
                    ha="left",
                    va="center",
                    fontsize=7.5,
                    alpha=0.95,
                    arrowprops=dict(arrowstyle="-", color="gray", lw=0.7, alpha=0.75),
                )
        ax.plot(xs, ys, color=PALETTE[i], alpha=0.35, linewidth=1.2, zorder=2)

    ax.set_yscale("log")
    ax.set_xlim(0, 182)
    ax.set_ylim(0.55, 115)
    ax.set_xlabel("Пиковая память, МБ")
    ax.set_ylabel("Время, секунд (медиана, лог-шкала)")
    ax.set_title("Память vs время (цвет = версия, маркер = размер файла)")
    ax.grid(True, alpha=0.3, which="both")

    color_handles = [
        Line2D(
            [0],
            [0],
            marker="o",
            color="w",
            label=v,
            markerfacecolor=PALETTE[i],
            markersize=10,
            markeredgecolor="black",
        )
        for i, v in enumerate(VERSION_ORDER)
    ]
    marker_handles = [
        Line2D(
            [0],
            [0],
            marker=m,
            color="w",
            label=f"{size_labels[r]} строк",
            markerfacecolor="gray",
            markersize=10,
            markeredgecolor="black",
        )
        for r, m in markers.items()
    ]
    leg1 = ax.legend(
        handles=color_handles,
        title="Версия",
        loc="upper left",
        bbox_to_anchor=(1.02, 1.0),
        borderaxespad=0.0,
    )
    ax.add_artist(leg1)
    ax.legend(
        handles=marker_handles,
        title="Размер файла",
        loc="lower left",
        bbox_to_anchor=(1.02, 0.0),
        borderaxespad=0.0,
    )

    fig.subplots_adjust(right=0.76)
    fig.savefig(os.path.join(FIGURES_DIR, "06_scatter_mem_time.png"), dpi=150)
    plt.close(fig)


def chart7_time_series() -> None:
    ensure_figures()
    fig, ax1 = plt.subplots(figsize=(10, 5))

    versions = ["v1_dict", "v4_chunks"]
    colors = {"v1_dict": "#1f77b4", "v4_chunks": "#d62728"}
    version_labels = {"v1_dict": "v1-dict", "v4_chunks": "v4-chunks"}

    for version in versions:
        df = load_resources(version, "m10m")
        if df is None or df.empty:
            continue

        ax1.plot(
            df["t_s"],
            df["cpu_percent"],
            label=f"CPU {version_labels[version]}",
            color=colors[version],
            alpha=0.7,
            linewidth=1.5,
        )

    ax1.set_xlabel("Время, секунды")
    ax1.set_ylabel("Загрузка CPU, %")
    ax1.set_ylim(0, 115)
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    for version in versions:
        df = load_resources(version, "m10m")
        if df is None or df.empty:
            continue
        rss_mb = df["rss_bytes"] / (1024 * 1024)
        ax2.plot(
            df["t_s"],
            rss_mb,
            label=f"RSS {version_labels[version]}",
            color=colors[version],
            alpha=0.9,
            linewidth=2,
            linestyle="--",
        )

    ax2.set_ylabel("Память RSS, МБ")
    ax2.set_ylim(0, None)
    ax2.grid(False)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(
        lines1 + lines2,
        labels1 + labels2,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.14),
        ncol=4,
        frameon=True,
        fontsize=9,
    )

    ax1.set_title("Загрузка CPU и память во времени (файл m10m)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "07_time_series_cpu_mem.png"), dpi=150)
    plt.close(fig)


def chart8_cumulative_speedup(df_summary: pd.DataFrame) -> None:
    ensure_figures()
    fig, ax = plt.subplots(figsize=(9, 5))

    sub = df_summary[df_summary["rows"] == 10_000_000].copy()
    sub = sub.set_index("version").reindex(VERSION_ORDER).reset_index()

    x = np.arange(len(sub))
    ax.bar(
        x,
        sub["speedup_cumulative"],
        width=0.6,
        color=PALETTE,
        edgecolor="black",
        linewidth=0.5,
    )

    for i, (_, row) in enumerate(sub.iterrows()):
        ax.text(
            i,
            row["speedup_cumulative"] + 0.02,
            f"{row['speedup_cumulative']:.2f}x",
            ha="center",
            va="bottom",
            fontsize=11,
            fontweight="bold",
        )

    ax.set_xticks(x)
    ax.set_xticklabels(sub["version"])
    ax.set_ylabel("Накопленное ускорение (кратно)")
    ax.set_xlabel("Версия решения")
    ax.set_title("Накопленное ускорение по шагам оптимизации (m10m)")
    ax.axhline(1.0, color="red", linestyle="--", alpha=0.5, label="базовая версия")
    ax.set_ylim(0, max(sub["speedup_cumulative"]) * 1.2)
    ax.legend()
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGURES_DIR, "08_cumulative_speedup.png"), dpi=150)
    plt.close(fig)


def main() -> None:
    df_summary = load_summary()
    df_bench = load_bench()

    print("Generating charts...")
    chart1_bar_with_error(df_summary)
    print("  01_bar_error.png")
    chart2_distribution(df_bench)
    print("  02_distribution.png")
    chart3_loglog_lines(df_summary)
    print("  03_loglog_lines.png")
    chart4_facet_grid(df_bench)
    print("  04_facet_grid.png")
    chart5_heatmap()
    print("  05_heatmap_time.png")
    chart6_scatter(df_summary)
    print("  06_scatter_mem_time.png")
    chart7_time_series()
    print("  07_time_series_cpu_mem.png")
    chart8_cumulative_speedup(df_summary)
    print("  08_cumulative_speedup.png")

    print(f"\nAll charts saved to {FIGURES_DIR}")


if __name__ == "__main__":
    main()
