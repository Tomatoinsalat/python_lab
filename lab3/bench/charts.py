from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

LAB3_ROOT = Path(__file__).resolve().parent.parent
if str(LAB3_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB3_ROOT))

from bench.versions import FIGURES_DIR, RESULTS_DIR, VERSION_ORDER

FILE_ORDER = ["m1m", "m10m", "m100m"]
FILE_LABELS = {"m1m": "1M строк", "m10m": "10M строк", "m100m": "100M строк"}
VERSION_COLORS = {
    "v1-dict": "#4C72B0",
    "v2-class": "#DD8452",
    "v3-slots": "#55A868",
    "v4-tempmap": "#C44E52",
    "v5-chunks": "#8172B3",
}
PALETTE = [VERSION_COLORS[v] for v in VERSION_ORDER]


def _ensure_figures() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)


def _format_chunk_label(mb: float) -> str:
    if mb < 1.0:
        return f"{int(round(mb * 1024))} КБ"
    return f"{int(round(mb))} МБ"


def chart01_bar_error(df_summary: pd.DataFrame) -> None:
    """Pure matplotlib (no seaborn): linear Y from 0, median + [min, max] errors, absolute & % delta."""
    _ensure_figures()
    with plt.style.context("default"):
        fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2))
        colors = [VERSION_COLORS[v] for v in VERSION_ORDER]

        for ax, fname in zip(axes, FILE_ORDER):
            sub = (
                df_summary[df_summary["file"] == fname]
                .set_index("version")
                .reindex(VERSION_ORDER)
                .reset_index()
            )
            x = np.arange(len(sub))
            med = sub["median_s"].to_numpy(dtype=float)
            yerr_low = np.maximum(0.0, med - sub["min_s"].to_numpy(dtype=float))
            yerr_high = np.maximum(0.0, sub["max_s"].to_numpy(dtype=float) - med)
            base_med = med[0]

            bars = ax.bar(
                x,
                med,
                width=0.66,
                yerr=[yerr_low, yerr_high],
                capsize=4,
                color=colors,
                edgecolor="black",
                linewidth=0.6,
                error_kw={"ecolor": "#222222", "elinewidth": 1.1},
                zorder=3,
            )

            labels = []
            for i, val in enumerate(med):
                val_str = f"{val:.2f} с" if fname != "m100m" else f"{val:.1f} с"
                if i == 0:
                    labels.append(f"{val_str}\n(база)")
                else:
                    pct = (val / base_med - 1.0) * 100.0
                    labels.append(f"{val_str}\n({pct:+.1f}%)")

            ax.bar_label(
                bars,
                labels=labels,
                padding=4,
                fontsize=8.5,
                fontweight="bold",
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1.0},
            )
            ax.axhline(base_med, color="#666666", linestyle="--", linewidth=0.9, alpha=0.6, zorder=2)
            ax.set_xticks(x)
            ax.set_xticklabels(VERSION_ORDER, rotation=22, ha="right", fontsize=9)
            ax.set_ylim(0, float(np.nanmax(med + yerr_high)) * 1.28)
            ax.set_ylabel("Время, с" if fname == "m1m" else "")
            ax.set_title(FILE_LABELS[fname], fontsize=11.5, fontweight="bold")
            ax.grid(True, axis="y", alpha=0.3, zorder=0)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

        fig.suptitle(
            "Медианное время обработки (отрезки — min..max, линейная ось от нуля, Δ к v1-dict)",
            fontsize=13,
            fontweight="bold",
            y=1.01,
        )
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / "01_bar_error.png", dpi=150, bbox_inches="tight")
        plt.close(fig)


def chart02_distribution(df_bench: pd.DataFrame) -> None:
    """Relative deviation from group median (%) across all 3 sizes and 5 versions."""
    _ensure_figures()
    sns.set_theme(style="whitegrid", font_scale=1.0)
    work = df_bench.copy()
    med = work.groupby(["version", "file"])["wall_s"].transform("median")
    work["dev_pct"] = 100.0 * (work["wall_s"] / med - 1.0)

    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    hue_palette = {"m1m": "#4C72B0", "m10m": "#DD8452", "m100m": "#55A868"}
    sns.boxplot(
        data=work,
        x="version",
        y="dev_pct",
        hue="file",
        order=VERSION_ORDER,
        hue_order=FILE_ORDER,
        palette=hue_palette,
        showfliers=False,
        width=0.68,
        boxprops={"alpha": 0.72},
        ax=ax,
    )
    sns.stripplot(
        data=work,
        x="version",
        y="dev_pct",
        hue="file",
        order=VERSION_ORDER,
        hue_order=FILE_ORDER,
        dodge=True,
        palette=["#111111", "#111111", "#111111"],
        size=4.2,
        alpha=0.82,
        legend=False,
        ax=ax,
    )
    ax.axhline(0.0, color="#333333", linestyle="--", linewidth=1.0, alpha=0.7)
    ax.axhline(1.0, color="#888888", linestyle=":", linewidth=0.9, alpha=0.6)
    ax.axhline(-1.0, color="#888888", linestyle=":", linewidth=0.9, alpha=0.6)
    ax.set_xlabel("Версия решения")
    ax.set_ylabel("Отклонение от медианы конфигурации, %")
    ax.set_title("Стабильность замеров: отклонение каждого запуска от медианы (все 65 запусков)", fontsize=12.5, fontweight="bold")
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[:3], [FILE_LABELS[l] for l in labels[:3]], title="Размер файла", frameon=True, loc="upper left")
    ax.grid(True, axis="y", alpha=0.35)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "02_distribution.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart03_loglog_lines(df_summary: pd.DataFrame, df_scaling: pd.DataFrame) -> None:
    """Left: clean log-log wall_s vs rows with fitted k in legend + O(N) ref. Right: ns/row vs rows."""
    _ensure_figures()
    sns.set_theme(style="whitegrid", font_scale=1.0)
    k_map = dict(zip(df_scaling["version"], df_scaling["k"]))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    rows_ticks = [1_000_000, 10_000_000, 100_000_000]
    rows_labels = ["1M", "10M", "100M"]

    v1_10m = float(df_summary[(df_summary["version"] == "v1-dict") & (df_summary["rows"] == 10_000_000)]["median_s"].iloc[0])
    n_ref = np.array(rows_ticks, dtype=float)
    t_ref = v1_10m * (n_ref / 10_000_000.0)
    ax1.plot(n_ref, t_ref, linestyle="--", color="#333333", linewidth=1.2, alpha=0.65, label="эталон O(N)")

    for v in VERSION_ORDER:
        sub = df_summary[df_summary["version"] == v].sort_values("rows")
        k_val = k_map.get(v, float("nan"))
        ax1.plot(
            sub["rows"],
            sub["median_s"],
            marker="o",
            markersize=6.5,
            linewidth=2.0,
            color=VERSION_COLORS[v],
            label=f"{v} (k={k_val:.3f})",
        )
        ns_iqr = sub["iqr_s"] / sub["rows"] * 1e9
        ax2.errorbar(
            sub["rows"],
            sub["ns_per_row"],
            yerr=ns_iqr,
            marker="o",
            markersize=6.5,
            linewidth=2.0,
            capsize=3.5,
            color=VERSION_COLORS[v],
            label=v,
        )

    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xticks(rows_ticks)
    ax1.set_xticklabels(rows_labels)
    ax1.set_xlabel("Число строк в файле")
    ax1.set_ylabel("Медианное время, с (лог-шкала)")
    ax1.set_title("Масштабирование (лог–лог)", fontsize=11.5, fontweight="bold")
    ax1.legend(fontsize=8.5, loc="upper left", frameon=True)
    ax1.grid(True, which="both", alpha=0.3)

    ax2.set_xscale("log")
    ax2.set_xticks(rows_ticks)
    ax2.set_xticklabels(rows_labels)
    ax2.set_xlabel("Число строк в файле")
    ax2.set_ylabel("Время на строку, нс (медиана ± IQR)")
    ax2.set_title("Стоимость одной строки (амортизация запуска)", fontsize=11.5, fontweight="bold")
    ax2.set_ylim(0, float(df_summary["ns_per_row"].max()) * 1.18)
    ax2.legend(fontsize=8.5, loc="upper right", frameon=True)
    ax2.grid(True, which="both", alpha=0.3)

    fig.suptitle("Зависимость времени работы от объёма входных данных", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "03_loglog_lines.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart04_facet_grid(df_bench: pd.DataFrame) -> None:
    """FacetGrid (catplot): version x file size with independent Y axes and stripplot overlay."""
    _ensure_figures()
    sns.set_theme(style="whitegrid", font_scale=0.98)
    col_order = [f for f in FILE_ORDER if f in df_bench["file"].unique()]
    g = sns.catplot(
        data=df_bench,
        x="version",
        y="wall_s",
        hue="version",
        col="file",
        col_order=col_order,
        order=VERSION_ORDER,
        hue_order=VERSION_ORDER,
        kind="box",
        palette=VERSION_COLORS,
        height=4.0,
        aspect=1.18,
        sharey=False,
        showfliers=False,
        boxprops={"alpha": 0.72},
        legend=False,
    )
    for ax, fname in zip(g.axes.flat, col_order):
        sub = df_bench[df_bench["file"] == fname]
        sns.stripplot(
            data=sub,
            x="version",
            y="wall_s",
            order=VERSION_ORDER,
            color="#111111",
            size=4.5,
            jitter=0.14,
            alpha=0.8,
            ax=ax,
        )
        ax.set_title(FILE_LABELS.get(fname, fname), fontsize=11, fontweight="bold")
        ax.tick_params(axis="x", rotation=24)
        for lbl in ax.get_xticklabels():
            lbl.set_ha("right")
        ax.grid(True, axis="y", alpha=0.35)

    g.set_axis_labels("Версия решения", "Время, с")
    g.fig.suptitle("Фасетная сетка замеров (версия × размер файла, независимые оси Y)", fontsize=13, fontweight="bold", y=1.04)
    g.fig.tight_layout()
    g.savefig(FIGURES_DIR / "04_facet_grid.png", dpi=150, bbox_inches="tight")
    plt.close(g.fig)


def chart05_heatmap_cprofile() -> None:
    """cProfile heatmap (m10m) where EVERY column sums to exactly 100.0% (includes main + Прочие)."""
    _ensure_figures()
    cp_csv = RESULTS_DIR / "cprofile.csv"
    if not cp_csv.exists():
        return
    df = pd.read_csv(cp_csv)

    def pretty(name: str) -> str:
        if name.startswith("<method '") and "' of '" in name:
            meth = name.split("'")[1]
            cls = name.split("'")[3].split(".")[-1]
            return f"{cls}.{meth}"
        if name.startswith("<built-in method "):
            return name.replace("<built-in method ", "").rstrip(">")
        return name

    df["func_label"] = df["func"].map(pretty)
    major_funcs = sorted(
        df.groupby("func_label")["share_pct"].max().loc[lambda s: s >= 1.0].index.tolist(),
        key=lambda f: float(df[df["func_label"] == f]["share_pct"].max()),
        reverse=True,
    )
    df["row_label"] = np.where(df["func_label"].isin(major_funcs), df["func_label"], "Прочие")

    pivot = (
        df.pivot_table(index="row_label", columns="version", values="share_pct", aggfunc="sum", fill_value=0.0)
        .reindex(columns=[v for v in VERSION_ORDER if v in df["version"].unique()])
    )
    row_order = [f for f in major_funcs if f in pivot.index] + (["Прочие"] if "Прочие" in pivot.index else [])
    pivot = pivot.reindex(index=row_order)

    col_sums = pivot.sum(axis=0).to_numpy(dtype=float)
    assert np.allclose(col_sums, 100.0, atol=0.2), f"cProfile columns do not sum to 100%: {dict(zip(pivot.columns, col_sums))}"

    sns.set_theme(style="white", font_scale=0.95)
    fig_h = max(4.8, 0.48 * len(pivot) + 1.8)
    fig, ax = plt.subplots(figsize=(10.5, fig_h))
    sns.heatmap(
        pivot,
        annot=True,
        fmt=".1f",
        cmap="rocket_r",
        vmin=0,
        vmax=max(60.0, float(pivot.values.max())),
        linewidths=0.5,
        linecolor="#e0e0e0",
        cbar_kws={"label": "Доля времени профилировщика, %"},
        ax=ax,
    )
    ax.set_xlabel("Версия решения")
    ax.set_ylabel("Функция / метод")
    ax.set_title(
        "Распределение времени cProfile (m10m, сумма каждого столбца = 100%)",
        fontsize=12.5,
        fontweight="bold",
        pad=12,
    )
    ax.tick_params(axis="y", rotation=0)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "05_heatmap_cprofile.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart06_phases_stacked() -> None:
    """Cumulative-stage stacked bars side by side for 1M and 10M rows."""
    _ensure_figures()
    ph_sum_csv = RESULTS_DIR / "phases_summary.csv"
    if not ph_sum_csv.exists():
        return
    df = pd.read_csv(ph_sum_csv)

    phase_cols = ["phase_read_s", "phase_parse_s", "phase_agg_s", "phase_out_s"]
    phase_labels = ["Чтение файла", "Разбор строк", "Агрегация", "Вывод"]
    phase_colors = ["#4C72B0", "#DD8452", "#55A868", "#C44E52"]

    sns.set_theme(style="whitegrid", font_scale=1.0)
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    x = np.arange(len(VERSION_ORDER))

    for ax, fname in zip(axes, ["m1m", "m10m"]):
        sub = df[df["file"] == fname].set_index("version").reindex(VERSION_ORDER)
        bottom = np.zeros(len(VERSION_ORDER))
        totals = sub[phase_cols].clip(lower=0.0).sum(axis=1).to_numpy(dtype=float)

        for col, lbl, color in zip(phase_cols, phase_labels, phase_colors):
            vals = sub[col].clip(lower=0.0).to_numpy(dtype=float)
            ax.bar(x, vals, width=0.62, bottom=bottom, color=color, edgecolor="white", linewidth=0.6, label=lbl)
            for i in range(len(VERSION_ORDER)):
                share = (vals[i] / totals[i] * 100.0) if totals[i] > 0 else 0.0
                if share >= 9.0:
                    val_str = f"{vals[i]:.2f}" if fname == "m10m" else f"{vals[i]:.3f}"
                    ax.text(
                        x[i],
                        bottom[i] + vals[i] / 2.0,
                        f"{val_str} с\n({share:.0f}%)",
                        ha="center",
                        va="center",
                        color="white",
                        fontsize=7.8,
                        fontweight="bold",
                    )
            bottom += vals

        for i in range(len(VERSION_ORDER)):
            tot_str = f"{totals[i]:.2f} с" if fname == "m10m" else f"{totals[i]:.3f} с"
            ax.text(x[i], bottom[i] + totals.max() * 0.018, tot_str, ha="center", va="bottom", fontsize=8.5, fontweight="bold")

        ax.set_xticks(x)
        ax.set_xticklabels(VERSION_ORDER, rotation=20, ha="right")
        ax.set_ylim(0, float(totals.max()) * 1.18)
        ax.set_ylabel("Время, с (медиана)")
        ax.set_title(f"Фазы (реальные циклы): {FILE_LABELS[fname]}", fontsize=11.5, fontweight="bold")
        ax.grid(True, axis="y", alpha=0.35)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, frameon=True, bbox_to_anchor=(0.5, -0.05))
    fig.suptitle("Пофазное профилирование через кумулятивные стадии (perf_counter)", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    fig.savefig(FIGURES_DIR / "06_phases_stacked.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart07_scatter_mem_time(df_summary: pd.DataFrame) -> None:
    """Left: 5 versions on m100m (peak RSS vs median time). Right: v5-chunks 64KB..32MB sweep on m10m."""
    _ensure_figures()
    sns.set_theme(style="whitegrid", font_scale=1.0)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.3))

    sub100 = df_summary[df_summary["file"] == "m100m"].set_index("version").reindex(VERSION_ORDER).reset_index()
    offsets_v = {
        "v1-dict": (14, -18),
        "v2-class": (-12, 26),
        "v3-slots": (16, 4),
        "v4-tempmap": (14, 2),
        "v5-chunks": (-98, 22),
    }
    for _, row in sub100.iterrows():
        v = row["version"]
        x, y = float(row["peak_rss_mb"]), float(row["median_s"])
        ax1.scatter(x, y, s=150, color=VERSION_COLORS[v], edgecolor="black", linewidth=0.9, zorder=4)
        dx, dy = offsets_v.get(v, (8, 6))
        ax1.annotate(
            f"{v}\n({x:.1f} МБ, {y:.1f} с)",
            (x, y),
            textcoords="offset points",
            xytext=(dx, dy),
            fontsize=8.2,
            bbox={"boxstyle": "round,pad=0.22", "fc": "white", "ec": VERSION_COLORS[v], "alpha": 0.95},
            arrowprops={"arrowstyle": "-", "color": "#666666", "lw": 0.85},
            zorder=5,
        )
    ax1.set_xlabel("Пиковая память RSS, МБ")
    ax1.set_ylabel("Медианное время, с")
    ax1.set_title("Все версии на m100m: память vs время", fontsize=11.5, fontweight="bold")
    ax1.set_xlim(0, float(sub100["peak_rss_mb"].max()) * 1.18)
    ymin, ymax = float(sub100["median_s"].min()), float(sub100["median_s"].max())
    pad = max(1.0, (ymax - ymin) * 0.42)
    ax1.set_ylim(ymin - pad * 0.7, ymax + pad * 0.95)
    ax1.grid(True, alpha=0.35)

    oc_csv = RESULTS_DIR / "optimize_chunks.csv"
    if oc_csv.exists():
        oc = pd.read_csv(oc_csv)
        oc["rss_mb"] = oc["peak_rss_bytes"] / (1024 * 1024)
        oc_sum = (
            oc.groupby("chunk_mb", as_index=False)
            .agg(median_s=("wall_s", "median"), peak_rss_mb=("rss_mb", "max"))
            .sort_values("chunk_mb")
            .reset_index(drop=True)
        )
        ax2.plot(oc_sum["peak_rss_mb"], oc_sum["median_s"], color=VERSION_COLORS["v5-chunks"], alpha=0.55, linewidth=1.6, zorder=2)
        sc = ax2.scatter(
            oc_sum["peak_rss_mb"],
            oc_sum["median_s"],
            c=np.log2(oc_sum["chunk_mb"]),
            cmap="viridis",
            s=125,
            edgecolor="black",
            linewidth=0.85,
            zorder=4,
        )
        # Annotate thoughtfully to avoid overlapping clustered sub-1MB points
        annot_spec = {
            0.0625: (22, 8),
            0.25: (-6, -24),
            0.5: (-20, 26),
            1.0: (22, 30),
            2.0: (26, -22),
            4.0: (24, -18),
            8.0: (0, 14),
            16.0: (0, 14),
            32.0: (-8, -18),
        }
        for _, row in oc_sum.iterrows():
            mb = float(row["chunk_mb"])
            x, y = float(row["peak_rss_mb"]), float(row["median_s"])
            dx, dy = annot_spec.get(mb, (0, 12))
            ax2.annotate(
                _format_chunk_label(mb),
                (x, y),
                textcoords="offset points",
                xytext=(dx, dy),
                ha="center",
                va="center",
                fontsize=7.8,
                fontweight="bold",
                arrowprops={"arrowstyle": "-", "color": "#777777", "lw": 0.75},
            )
        cb = fig.colorbar(sc, ax=ax2)
        cb.set_ticks(np.log2(oc_sum["chunk_mb"]))
        cb.set_ticklabels([_format_chunk_label(float(m)) for m in oc_sum["chunk_mb"]])
        cb.set_label("Размер чанка")
        ax2.set_xlabel("Пиковая память RSS, МБ")
        ax2.set_ylabel("Медианное время, с")
        ax2.set_title("v5-chunks на m10m: компромисс время–память", fontsize=11.5, fontweight="bold")
        ymin2, ymax2 = float(oc_sum["median_s"].min()), float(oc_sum["median_s"].max())
        pad2 = max(0.08, (ymax2 - ymin2) * 0.35)
        ax2.set_ylim(ymin2 - pad2 * 0.85, ymax2 + pad2 * 0.85)
        ax2.set_xlim(0, float(oc_sum["peak_rss_mb"].max()) * 1.12)
        ax2.grid(True, alpha=0.35)

    fig.suptitle("Диаграммы рассеяния: пиковая память vs время выполнения", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "07_scatter_mem_time.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart08_time_series_cpu_mem() -> None:
    """Two stacked subplots (1 run per subplot) with dual Y axes: smoothed CPU % and RSS MB."""
    _ensure_figures()
    sns.set_theme(style="whitegrid", font_scale=1.0)
    versions = [("v1-dict", "v1-dict (построчное чтение, список)"), ("v5-chunks", "v5-chunks (чанки 8 МБ, бакеты)")]

    fig, axes = plt.subplots(2, 1, figsize=(11.5, 7.2), sharex=False)
    cpu_color = "#1f77b4"
    rss_color = "#d62728"

    for ax1, (vname, title) in zip(axes, versions):
        csv_path = RESULTS_DIR / f"resources_{vname}_m10m.csv"
        if not csv_path.exists():
            continue
        tr = pd.read_csv(csv_path)
        tr["cpu_util"] = 100.0 * tr["cpu_s"].diff() / tr["t_s"].diff()
        tr["cpu_smooth"] = tr["cpu_util"].rolling(5, min_periods=1).mean()
        tr["rss_mb"] = tr["rss_bytes"] / (1024 * 1024)

        l1, = ax1.plot(tr["t_s"], tr["cpu_smooth"], color=cpu_color, linewidth=1.8, label="Загрузка CPU (скольз. среднее, 5)")
        ax1.set_ylabel("Загрузка CPU, %", color=cpu_color, fontweight="bold")
        ax1.tick_params(axis="y", labelcolor=cpu_color)
        ax1.set_ylim(0, max(120.0, float(tr["cpu_smooth"].dropna().max()) * 1.12))
        ax1.set_xlabel("Время от запуска, с")
        ax1.set_title(f"{title} — файл m10m", fontsize=11.5, fontweight="bold")
        ax1.grid(True, alpha=0.3)

        ax2 = ax1.twinx()
        l2, = ax2.plot(tr["t_s"], tr["rss_mb"], color=rss_color, linewidth=2.0, linestyle="--", label="Память RSS, МБ")
        ax2.set_ylabel("Память RSS, МБ", color=rss_color, fontweight="bold")
        ax2.tick_params(axis="y", labelcolor=rss_color)
        ax2.set_ylim(0, max(25.0, float(tr["rss_mb"].max()) * 1.18))
        ax2.grid(False)

        ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="lower right", frameon=True, fontsize=8.8)

    fig.suptitle("Загрузка CPU и память во времени (1 прогон на график, без лаунчера uv)", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "08_time_series_cpu_mem.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart09_cumulative_speedup(df_summary: pd.DataFrame) -> None:
    """Cumulative speedup from summary.csv on m10m and m100m — exact match with table."""
    _ensure_figures()
    sns.set_theme(style="whitegrid", font_scale=1.0)
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))

    for ax, fname in zip(axes, ["m10m", "m100m"]):
        sub = (
            df_summary[df_summary["file"] == fname]
            .set_index("version")
            .reindex(VERSION_ORDER)
            .reset_index()
        )
        x = np.arange(len(sub))
        cum = sub["speedup_cumulative"].to_numpy(dtype=float)
        step = sub["speedup_vs_prev"].to_numpy(dtype=float)

        bars = ax.bar(x, cum, width=0.62, color=PALETTE, edgecolor="black", linewidth=0.6, zorder=3)
        ax.axhline(1.0, color="#c0392b", linestyle="--", linewidth=1.2, alpha=0.8, label="база v1-dict (1.000x)", zorder=2)

        labels = []
        for i in range(len(sub)):
            if i == 0:
                labels.append(f"{cum[i]:.3f}x")
            else:
                labels.append(f"{cum[i]:.3f}x\n(шаг {step[i]:.3f}x)")

        ax.bar_label(
            bars,
            labels=labels,
            padding=4,
            fontsize=8.5,
            fontweight="bold",
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.92, "pad": 1.2},
            zorder=5,
        )
        ax.set_xticks(x)
        ax.set_xticklabels(VERSION_ORDER, rotation=20, ha="right")
        ax.set_ylim(0, max(1.25, float(cum.max()) * 1.24))
        ax.set_ylabel("Накопленное ускорение к v1-dict (×)")
        ax.set_xlabel("Версия решения")
        ax.set_title(f"Файл {FILE_LABELS[fname]}", fontsize=11.5, fontweight="bold")
        ax.legend(loc="upper left", frameon=True, fontsize=8.8)
        ax.grid(True, axis="y", alpha=0.3, zorder=0)

    fig.suptitle("Накопленное ускорение по шагам оптимизации (строго по summary.csv)", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "09_cumulative_speedup.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart10_optimize_variants() -> None:
    """Left: extended chunk size sweep (64KB..32MB). Right: alternative variants horizontal bar chart."""
    _ensure_figures()
    oc_csv = RESULTS_DIR / "optimize_chunks.csv"
    ov_csv = RESULTS_DIR / "optimize_variants.csv"
    if not (oc_csv.exists() and ov_csv.exists()):
        return

    sns.set_theme(style="whitegrid", font_scale=0.98)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.4))

    oc = pd.read_csv(oc_csv)
    oc["chunk_label"] = oc["chunk_mb"].map(_format_chunk_label)
    order_mb = sorted(oc["chunk_mb"].unique())
    order_c = [_format_chunk_label(float(m)) for m in order_mb]
    sns.boxplot(
        data=oc,
        x="chunk_label",
        y="wall_s",
        order=order_c,
        color="#8172B3",
        boxprops={"alpha": 0.65},
        showfliers=False,
        ax=ax1,
    )
    sns.stripplot(data=oc, x="chunk_label", y="wall_s", order=order_c, color="#111111", size=4.6, jitter=0.12, ax=ax1)
    ax1.set_xlabel("Размер чанка чтения (v5-chunks)")
    ax1.set_ylabel("Время, с")
    ax1.set_title("Подбор размера чанка: 64 КБ – 32 МБ (m10m)", fontsize=11.5, fontweight="bold")
    ax1.tick_params(axis="x", rotation=28)
    for lbl in ax1.get_xticklabels():
        lbl.set_ha("right")
    ax1.grid(True, axis="y", alpha=0.35)

    ov = pd.read_csv(ov_csv)
    ov_sum = (
        ov.groupby("variant", as_index=False)
        .agg(
            median_s=("wall_s", "median"),
            min_s=("wall_s", "min"),
            max_s=("wall_s", "max"),
        )
        .sort_values("median_s", ascending=True)
    )
    base_med = float(ov_sum.loc[ov_sum["variant"] == "v5_baseline_8mb", "median_s"].iloc[0])
    y = np.arange(len(ov_sum))
    med = ov_sum["median_s"].to_numpy(dtype=float)
    err_l = np.maximum(0.0, med - ov_sum["min_s"].to_numpy(dtype=float))
    err_h = np.maximum(0.0, ov_sum["max_s"].to_numpy(dtype=float) - med)
    bar_colors = ["#55A868" if m < base_med - 0.02 else ("#C44E52" if m > base_med + 0.02 else "#4C72B0") for m in med]

    bars = ax2.barh(y, med, height=0.6, xerr=[err_l, err_h], capsize=4, color=bar_colors, edgecolor="black", linewidth=0.6, zorder=3)
    ax2.axvline(base_med, color="#333333", linestyle="--", linewidth=1.2, alpha=0.75, label=f"база v5 ({base_med:.2f} с)", zorder=2)
    labels = [f"{m:.2f} с ({(m / base_med - 1) * 100:+.1f}%)" for m in med]
    ax2.bar_label(
        bars,
        labels=labels,
        padding=4,
        fontsize=8.5,
        fontweight="bold",
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.88, "pad": 1.0},
    )
    ax2.set_yticks(y)
    ax2.set_yticklabels(ov_sum["variant"], fontsize=9.5)
    ax2.invert_yaxis()
    ax2.set_xlim(0, float((med + err_h).max()) * 1.32)
    ax2.set_xlabel("Время, с (медиана, отрезки — min..max)")
    ax2.set_title("Сравнение вариантов реализации (m10m)", fontsize=11.5, fontweight="bold")
    ax2.legend(loc="upper right", frameon=True, fontsize=8.5)
    ax2.grid(True, axis="x", alpha=0.35, zorder=0)

    fig.suptitle("Варианты улучшений и подбор параметров (v5-chunks, m10m)", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "10_optimize_variants.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart11_microbenchmark() -> None:
    """Horizontal bars for all 7 storage methods + baseline: speed (left) and memory/object (right)."""
    _ensure_figures()
    mb_csv = RESULTS_DIR / "microbenchmark.csv"
    mm_csv = RESULTS_DIR / "microbenchmark_mem.csv"
    if not (mb_csv.exists() and mm_csv.exists()):
        return

    mb = pd.read_csv(mb_csv)
    mm = pd.read_csv(mm_csv)
    method_order = mm["method"].tolist()

    mb_sum = mb.groupby(["method", "scenario"], as_index=False).agg(
        median_ns=("ns_per_op", "median"),
        iqr_ns=("ns_per_op", lambda s: s.quantile(0.75) - s.quantile(0.25)),
    )

    sns.set_theme(style="whitegrid", font_scale=0.95)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.6, 5.8), gridspec_kw={"width_ratios": [1.35, 1.0]})

    y = np.arange(len(method_order))
    height = 0.36
    for i, (scen, lbl, color) in enumerate(
        [("pure_update", "только обновление (без пустого цикла)", "#4C72B0"), ("dict_lookup_update", "dict.get + обновление (411 станций)", "#DD8452")]
    ):
        sub = mb_sum[mb_sum["scenario"] == scen].set_index("method").reindex(method_order)
        med = sub["median_ns"].to_numpy(dtype=float)
        iqr = sub["iqr_ns"].to_numpy(dtype=float)
        bars = ax1.barh(y + (i - 0.5) * height, med, height, xerr=iqr, capsize=3, color=color, edgecolor="black", linewidth=0.5, label=lbl, zorder=3)
        ax1.bar_label(bars, fmt="%.1f", padding=3, fontsize=7.8, fontweight="bold")

    # Show baseline dict.get cost as vertical dashed reference
    base_row = mb_sum[(mb_sum["scenario"] == "dict_lookup_update") & (mb_sum["method"] == "только цикл + dict.get")]
    if not base_row.empty:
        base_val = float(base_row["median_ns"].iloc[0])
        ax1.axvline(base_val, color="#666666", linestyle="--", linewidth=1.1, alpha=0.8, label=f"база dict.get ({base_val:.1f} нс)")

    ax1.set_yticks(y)
    ax1.set_yticklabels(method_order, fontsize=8.8)
    ax1.invert_yaxis()
    ax1.set_xlabel("Время на операцию, нс (медиана ± IQR)")
    ax1.set_title("Скорость обновления (1M итераций × 7)", fontsize=11.5, fontweight="bold")
    ax1.set_xlim(0, float(mb_sum["median_ns"].max()) * 1.24)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=True, fontsize=8.0)
    ax1.grid(True, axis="x", alpha=0.35, zorder=0)

    mm_ord = mm.set_index("method").reindex(method_order).reset_index()
    bars2 = ax2.barh(y, mm_ord["bytes_per_object"], height=0.58, color="#55A868", edgecolor="black", linewidth=0.5, zorder=3)
    ax2.bar_label(bars2, fmt="%.0f Б", padding=4, fontsize=8.6, fontweight="bold")
    ax2.set_yticks(y)
    ax2.set_yticklabels(["" for _ in method_order])
    ax2.invert_yaxis()
    ax2.set_xlabel("Память на объект, байт (tracemalloc)")
    ax2.set_title("Память на 1 экземпляр", fontsize=11.5, fontweight="bold")
    ax2.set_xlim(0, float(mm_ord["bytes_per_object"].max()) * 1.24)
    ax2.grid(True, axis="x", alpha=0.35, zorder=0)

    fig.suptitle("Микробенчмарк способов хранения статистики станции (Python 3.13)", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "11_microbenchmark.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart12_dict_size() -> None:
    """Line plot with IQR error bars: wall_s vs unique stations (10..411) on 10M rows."""
    _ensure_figures()
    ds_csv = RESULTS_DIR / "dict_size.csv"
    if not ds_csv.exists():
        return

    ds = pd.read_csv(ds_csv)
    rows_label = f"{int(ds['rows'].iloc[0]) // 1_000_000}M"
    ds_sum = ds.groupby(["version", "stations"], as_index=False).agg(
        median_s=("wall_s", "median"),
        iqr_s=("wall_s", lambda s: s.quantile(0.75) - s.quantile(0.25)),
    )

    sns.set_theme(style="whitegrid", font_scale=1.02)
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    for vname in ds_sum["version"].unique():
        sub = ds_sum[ds_sum["version"] == vname].sort_values("stations")
        ax.errorbar(
            sub["stations"],
            sub["median_s"],
            yerr=sub["iqr_s"],
            marker="o",
            markersize=7,
            linewidth=2.2,
            capsize=4,
            color=VERSION_COLORS.get(vname, "#333333"),
            label=vname,
        )
    ax.set_xticks(sorted(ds_sum["stations"].unique()))
    ax.set_xlabel("Число уникальных станций (размер словаря, перемешаны)")
    ax.set_ylabel(f"Время обработки {rows_label} строк, с (медиана ± IQR)")
    ax.set_title(f"Влияние размера словаря станций на время работы ({rows_label} строк)", fontsize=12.5, fontweight="bold")
    ax.set_ylim(0, float(ds_sum["median_s"].max()) * 1.2)
    ax.legend(frameon=True, fontsize=10)
    ax.grid(True, alpha=0.35)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "12_dict_size.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def chart13_correlation_heatmap() -> None:
    """Side-by-side heatmaps: within-configuration deviations (main) vs pooled (comparison)."""
    _ensure_figures()
    corr_within_csv = RESULTS_DIR / "correlation.csv"
    corr_pooled_csv = RESULTS_DIR / "correlation_pooled.csv"
    if not corr_within_csv.exists():
        return

    corr_w = pd.read_csv(corr_within_csv, index_col=0)
    has_pooled = corr_pooled_csv.exists()

    sns.set_theme(style="white", font_scale=0.98)
    if has_pooled:
        corr_p = pd.read_csv(corr_pooled_csv, index_col=0)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2))
        sns.heatmap(corr_w, annot=True, fmt=".2f", vmin=-1, vmax=1, center=0, cmap="coolwarm", linewidths=0.6, linecolor="white", cbar=False, ax=ax1)
        ax1.set_title("Отклонения внутри конфигурации\n(основная, без смешивания 15 групп)", fontsize=11, fontweight="bold")
        ax1.tick_params(axis="x", rotation=25)
        ax1.tick_params(axis="y", rotation=0)

        sns.heatmap(corr_p, annot=True, fmt=".2f", vmin=-1, vmax=1, center=0, cmap="coolwarm", linewidths=0.6, linecolor="white", cbar_kws={"label": "Коэффициент Пирсона r"}, ax=ax2)
        ax2.set_title("Все запуски вместе\n(для сравнения, смешаны версии и размеры)", fontsize=11, fontweight="bold")
        ax2.tick_params(axis="x", rotation=25)
        ax2.tick_params(axis="y", rotation=0)
        fig.suptitle("Матрицы корреляции метрик производительности", fontsize=13, fontweight="bold", y=1.03)
    else:
        fig, ax = plt.subplots(figsize=(7.2, 5.6))
        sns.heatmap(corr_w, annot=True, fmt=".2f", vmin=-1, vmax=1, center=0, cmap="coolwarm", linewidths=0.6, linecolor="white", cbar_kws={"label": "Коэффициент Пирсона r"}, ax=ax)
        ax.set_title("Матрица корреляции отклонений внутри конфигурации", fontsize=12.5, fontweight="bold", pad=12)
        ax.tick_params(axis="x", rotation=25)
        ax.tick_params(axis="y", rotation=0)

    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "13_correlation_heatmap.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    df_summary = pd.read_csv(RESULTS_DIR / "summary.csv")
    df_bench = pd.read_csv(RESULTS_DIR / "bench.csv")
    df_scaling = pd.read_csv(RESULTS_DIR / "scaling.csv")

    print("Generating 13 charts from CSV results...", flush=True)
    builders = [
        ("01_bar_error.png", lambda: chart01_bar_error(df_summary)),
        ("02_distribution.png", lambda: chart02_distribution(df_bench)),
        ("03_loglog_lines.png", lambda: chart03_loglog_lines(df_summary, df_scaling)),
        ("04_facet_grid.png", lambda: chart04_facet_grid(df_bench)),
        ("05_heatmap_cprofile.png", chart05_heatmap_cprofile),
        ("06_phases_stacked.png", chart06_phases_stacked),
        ("07_scatter_mem_time.png", lambda: chart07_scatter_mem_time(df_summary)),
        ("08_time_series_cpu_mem.png", chart08_time_series_cpu_mem),
        ("09_cumulative_speedup.png", lambda: chart09_cumulative_speedup(df_summary)),
        ("10_optimize_variants.png", chart10_optimize_variants),
        ("11_microbenchmark.png", chart11_microbenchmark),
        ("12_dict_size.png", chart12_dict_size),
        ("13_correlation_heatmap.png", chart13_correlation_heatmap),
    ]
    for filename, fn in builders:
        fn()
        print(f"  {filename}", flush=True)
    print(f"All charts saved to {FIGURES_DIR}", flush=True)


if __name__ == "__main__":
    main()
