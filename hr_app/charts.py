"""图表基础 — Claude 暖色风格、中文字体、通用渲染函数"""

import base64
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns

from .config import CHART_COLORS, COST_COMPONENTS

# ── Claude 暖色风格 ────────────────────────────────
# 背景 + 画布
plt.rcParams["figure.facecolor"] = "#FAFAF5"
plt.rcParams["axes.facecolor"] = "#FAFAF5"
plt.rcParams["axes.edgecolor"] = "#D4C5B2"
plt.rcParams["axes.linewidth"] = 0.8

# 网格（暖色浅灰，不刺眼）
plt.rcParams["axes.grid"] = True
plt.rcParams["grid.color"] = "#E8E0D5"
plt.rcParams["grid.alpha"] = 0.6
plt.rcParams["grid.linewidth"] = 0.5

# 文字
plt.rcParams["text.color"] = "#1F1F1A"
plt.rcParams["axes.labelcolor"] = "#1F1F1A"
plt.rcParams["xtick.color"] = "#5C5548"
plt.rcParams["ytick.color"] = "#5C5548"
plt.rcParams["axes.titleweight"] = "600"

# 中文字体
plt.rcParams["font.sans-serif"] = ["STHeiti", "Heiti TC", "PingFang HK", "Songti SC", "DejaVu Sans"]
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["axes.unicode_minus"] = False

# 分辨率
plt.rcParams["figure.dpi"] = 100
plt.rcParams["savefig.dpi"] = 100
plt.rcParams["savefig.bbox"] = "tight"
plt.rcParams["savefig.facecolor"] = "#FAFAF5"

# 将 seaborn 调色板也设为 Claude 暖色
sns.set_palette(sns.color_palette(CHART_COLORS))


def fig_to_b64(fig: plt.Figure) -> str:
    """将 matplotlib figure 转为 base64 PNG 字符串"""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


def yuan_formatter(x, pos=None):
    """金额格式化：万元"""
    return f"{x/10000:.0f}万"


def apply_yuan_axis(ax, axis="y"):
    """给坐标轴应用万元格式"""
    if axis == "y":
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(yuan_formatter))
    else:
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(yuan_formatter))


def get_cost_component_colors():
    """返回成本组件的颜色映射"""
    return {
        "基本工资": COST_COMPONENTS["基本工资"]["color"],
        "提成": COST_COMPONENTS["提成"]["color"],
        "企业五险一金": COST_COMPONENTS["企业五险一金"]["color"],
        "其他成本": COST_COMPONENTS["其他成本"]["color"],
    }


# ── 通用图表函数 ──────────────────────────────────

def monthly_total_bar(monthly_data: dict, title: str = "各月份人力成本总额") -> plt.Figure:
    """月度总成本柱状图 + 环比变化率"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    months = list(monthly_data.keys())
    month_labels = [str(m) for m in months]
    totals = [monthly_data[m]["total"] for m in months]

    # 左：总额
    colors = CHART_COLORS[:len(months)]
    bars = ax1.bar(month_labels, totals, color=colors, width=0.5, edgecolor="#FAFAF5", linewidth=0.8)
    for bar, val in zip(bars, totals):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(totals) * 0.02,
                 f"{val/10000:.1f}万", ha="center", fontsize=10, fontweight="bold")
    ax1.set_title(title, fontsize=14, fontweight="bold")
    apply_yuan_axis(ax1)

    # 右：环比
    changes = [0]
    for i in range(1, len(months)):
        prev = monthly_data[months[i-1]]["total"]
        curr = monthly_data[months[i]]["total"]
        changes.append(((curr - prev) / prev * 100) if prev > 0 else 0)

    change_colors = ["#C4B998"] + [("#C44E52" if c < 0 else "#55A868") for c in changes[1:]]
    ax2.bar(month_labels, changes, color=change_colors, width=0.5, edgecolor="#FAFAF5", linewidth=0.8)
    for i, (bar_val, color) in enumerate(zip(changes, change_colors)):
        label = "基准" if (i == 0 and bar_val == 0) else f"{bar_val:+.1f}%"
        y_pos = bar_val + (1.5 if bar_val >= 0 else -4)
        ax2.text(i, y_pos, label, ha="center", fontsize=9, fontweight="bold")
    ax2.set_title("环比变化率", fontsize=14, fontweight="bold")
    ax2.set_ylabel("变化率 (%)")
    ax2.axhline(y=0, color="#D4C5B2", linewidth=0.8)

    plt.tight_layout()
    return fig


def cost_composition_stack(monthly_data: dict, title: str = "各月成本构成") -> plt.Figure:
    """成本构成堆叠图（绝对值 + 占比）"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    months = list(monthly_data.keys())
    month_labels = [str(m) for m in months]
    comp_colors = get_cost_component_colors()
    comp_labels = list(comp_colors.keys())

    totals = [monthly_data[m]["total"] for m in months]

    # 绝对值堆叠
    bottom = np.zeros(len(months))
    for label in comp_labels:
        values = [monthly_data[m].get("parts", {}).get(label, 0) for m in months]
        ax1.bar(month_labels, values, bottom=bottom, label=label,
                color=comp_colors[label], width=0.5, edgecolor="#FAFAF5", linewidth=0.8)
        for i, (v, b) in enumerate(zip(values, bottom)):
            if v > max(totals) * 0.04:
                ax1.text(i, b + v / 2, f"{v/10000:.1f}万", ha="center", va="center",
                         fontsize=7, fontweight="bold", color="white")
        bottom += np.array(values)

    for i, t in enumerate(totals):
        ax1.text(i, t + max(totals) * 0.02, f"合计\n{t/10000:.1f}万",
                 ha="center", fontsize=8, fontweight="bold")
    ax1.set_title(f"{title}（绝对值）", fontsize=14, fontweight="bold")
    apply_yuan_axis(ax1)
    ax1.legend(loc="upper right", fontsize=8)

    # 占比堆叠
    bottom = np.zeros(len(months))
    for label in comp_labels:
        values = [monthly_data[m].get("pcts", {}).get(label, 0) for m in months]
        ax2.bar(month_labels, values, bottom=bottom, label=label,
                color=comp_colors[label], width=0.5, edgecolor="#FAFAF5", linewidth=0.8)
        for i, (v, b) in enumerate(zip(values, bottom)):
            if v > 5:
                ax2.text(i, b + v / 2, f"{v:.1f}%", ha="center", va="center",
                         fontsize=7, fontweight="bold", color="white")
        bottom += np.array(values)
    ax2.set_title(f"{title}（占比）", fontsize=14, fontweight="bold")
    ax2.set_ylabel("占比 (%)")
    ax2.legend(loc="upper right", fontsize=8)
    ax2.set_ylim(0, 105)

    plt.tight_layout()
    return fig


def tag_grouped_bar(tag_monthly: dict, months: list, title: str = "各标签月度成本对比") -> plt.Figure:
    """按标签的分组柱状图"""
    fig, ax = plt.subplots(figsize=(14, 6))

    month_labels = [str(m) for m in months]
    tags = list(tag_monthly.keys())
    x = np.arange(len(tags))
    bar_width = 0.8 / len(months)

    for i, (m, ml) in enumerate(zip(months, month_labels)):
        values = [tag_monthly[t][m]["total"] / 10000 for t in tags]
        offset = (i - (len(months) - 1) / 2) * bar_width
        ax.bar(x + offset, values, bar_width, label=ml, color=CHART_COLORS[i], edgecolor="#FAFAF5", linewidth=0.8)

    ax.set_xticks(x)
    ax.set_xticklabels(tags, fontsize=9)
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_ylabel("人力成本总额（万元）")
    ax.legend(fontsize=9)

    plt.tight_layout()
    return fig


def per_capita_and_headcount(tag_monthly: dict, months: list) -> plt.Figure:
    """人均成本柱状图 + 人数热力图"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    month_labels = [str(m) for m in months]
    tags = list(tag_monthly.keys())
    x = np.arange(len(tags))
    bar_width = 0.8 / len(months)

    for i, m in enumerate(months):
        values = []
        for t in tags:
            total = tag_monthly[t][m]["total"]
            n = tag_monthly[t][m]["n"]
            values.append(total / n / 10000 if n > 0 else 0)
        offset = (i - (len(months) - 1) / 2) * bar_width
        ax1.bar(x + offset, values, bar_width, label=month_labels[i],
                color=CHART_COLORS[i], edgecolor="#FAFAF5", linewidth=0.8)

    ax1.set_xticks(x)
    ax1.set_xticklabels(tags, fontsize=9)
    ax1.set_title("各标签人均月度成本", fontsize=14, fontweight="bold")
    ax1.set_ylabel("人均成本（万元）")
    ax1.legend(fontsize=9)

    # 人数热力图
    headcount = np.zeros((len(months), len(tags)))
    for i, m in enumerate(months):
        for j, t in enumerate(tags):
            headcount[i, j] = tag_monthly[t][m]["n"]

    sns.heatmap(headcount, annot=True, fmt=".0f", xticklabels=tags, yticklabels=month_labels,
                cmap="YlOrBr", ax=ax2, linewidths=0.5, linecolor="#FAFAF5",
                cbar_kws={"label": "人数", "shrink": 0.8})
    ax2.set_title("各标签人员数量", fontsize=14, fontweight="bold")

    plt.tight_layout()
    return fig


def mom_trend_chart(tag_monthly: dict, months: list, title: str = "各标签成本环比变化趋势") -> plt.Figure:
    """环比变化折线图"""
    fig, ax = plt.subplots(figsize=(14, 5.5))
    month_labels = [str(m) for m in months]

    for tag in tag_monthly:
        changes = [0]
        for i in range(1, len(months)):
            prev = tag_monthly[tag][months[i-1]]["total"]
            curr = tag_monthly[tag][months[i]]["total"]
            changes.append(((curr - prev) / prev * 100) if prev > 0 else 0)
        ax.plot(month_labels, changes, marker="o", label=tag, linewidth=2, markersize=5)

    ax.axhline(y=0, color="#D4C5B2", linewidth=0.8, linestyle="--")
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_ylabel("环比变化率 (%)")
    ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8)

    plt.tight_layout()
    return fig


def compensation_distribution(df: pd.DataFrame, components: dict) -> plt.Figure:
    """薪酬组成分布直方图"""
    n = len(components)
    fig, axes = plt.subplots(1, n, figsize=(5 * n, 4))
    if n == 1:
        axes = [axes]

    for ax, (col, label) in zip(axes, components.items()):
        data = df[col].dropna()
        data = data[data > 0]
        if len(data) == 0:
            ax.text(0.5, 0.5, "无数据", ha="center", va="center")
            continue
        ax.hist(data, bins=30, color=CHART_COLORS[0], alpha=0.75, edgecolor="#FAFAF5", linewidth=0.8)
        ax.axvline(data.median(), color="#CC6C1E", linestyle="--", linewidth=1.5, label=f"中位数={data.median():.0f}")
        ax.axvline(data.mean(), color="#C44E52", linestyle="--", linewidth=1.5, label=f"均值={data.mean():.0f}")
        ax.set_title(f"{label} 分布", fontsize=12)
        ax.legend(fontsize=7)

    plt.tight_layout()
    return fig


def correlation_scatter(x: np.ndarray, y: np.ndarray, xlabel: str, ylabel: str,
                        r_value: float, p_value: float) -> plt.Figure:
    """相关性散点图 + 回归线"""
    from numpy.polynomial.polynomial import polyfit

    fig, ax = plt.subplots(figsize=(7, 5))

    # 过滤极端值
    mask = (np.isfinite(x)) & (np.isfinite(y))
    x_clean, y_clean = x[mask], y[mask]

    ax.scatter(x_clean, y_clean, alpha=0.5, s=30, color=CHART_COLORS[0], edgecolors="none")

    try:
        coefs = polyfit(x_clean, y_clean, 1)
        x_line = np.linspace(x_clean.min(), x_clean.max(), 100)
        y_line = coefs[0] + coefs[1] * x_line
        ax.plot(x_line, y_line, color="#CC6C1E", linewidth=1.8, label=f"y={coefs[0]:.2f}+{coefs[1]:.4f}x")
    except Exception:
        pass

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(f"{xlabel} vs {ylabel}", fontsize=13)
    ax.legend(fontsize=8)

    stats_text = f"Pearson r = {r_value:.3f}\np = {p_value:.4f}"
    ax.text(0.95, 0.05, stats_text, transform=ax.transAxes, fontsize=9,
            verticalalignment="bottom", horizontalalignment="right",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#F5F0E8", edgecolor="#D4C5B2", alpha=0.9))

    plt.tight_layout()
    return fig


def dual_axis_time_series(df: pd.DataFrame, kpi_col: str, cost_col: str,
                          month_col: str, kpi_label: str, cost_label: str) -> plt.Figure:
    """双轴时间序列图：业务KPI vs 人力成本"""
    fig, ax1 = plt.subplots(figsize=(12, 5))

    months = sorted(df[month_col].unique())
    monthly_kpi = df.groupby(month_col)[kpi_col].sum()
    monthly_cost = df.groupby(month_col)[cost_col].sum()

    color1, color2 = CHART_COLORS[0], CHART_COLORS[2]

    ax1.set_xlabel("月份")
    ax1.set_ylabel(kpi_label, color=color1)
    ax1.plot(months, [monthly_kpi.get(m, 0) for m in months], marker="o",
             color=color1, linewidth=2, label=kpi_label)
    ax1.tick_params(axis="y", labelcolor=color1)

    ax2 = ax1.twinx()
    ax2.set_ylabel(cost_label, color=color2)
    ax2.plot(months, [monthly_cost.get(m, 0) for m in months], marker="s",
             color=color2, linewidth=2, label=cost_label)
    ax2.tick_params(axis="y", labelcolor=color2)
    apply_yuan_axis(ax2)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", framealpha=0.8,
               facecolor="#FAFAF5", edgecolor="#D4C5B2")

    ax1.set_title(f"{kpi_label} 与 {cost_label} 月度趋势对比", fontsize=14, fontweight="bold")
    ax1.set_xticks(months)
    ax1.set_xticklabels([str(m) for m in months])

    plt.tight_layout()
    return fig
