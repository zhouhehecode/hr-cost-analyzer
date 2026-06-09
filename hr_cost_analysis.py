"""HR人力成本月度对比分析"""
import base64
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns

# ── 设置 ──────────────────────────────────────────
FILE = "/Users/hehe/Desktop/测试数据.xlsx"
OUTPUT = "/Users/hehe/Desktop/人力成本月度分析报告.html"

plt.rcParams["font.sans-serif"] = ["STHeiti", "Heiti TC", "PingFang HK", "Songti SC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
sns.set_theme(style="whitegrid", palette="muted")
# Re-apply after seaborn overrides
plt.rcParams["font.sans-serif"] = ["STHeiti", "Heiti TC", "PingFang HK", "Songti SC", "DejaVu Sans"]
plt.rcParams["font.family"] = "sans-serif"

MONTHS = [202601, 202602, 202603, 202604]
MONTH_LABELS = ["1月", "2月", "3月", "4月"]
MONTH_COLORS = ["#4C72B0", "#55A868", "#C44E52", "#8172B2"]


def fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


# ── 数据准备 ──────────────────────────────────────
df = pd.read_excel(FILE)

# 按用户定义的计算逻辑:
#   提成         = 业绩提成
#   基本工资     = 应发收入合计 - 业绩提成
#   企业五险一金 = 五险一金单位合计
#   其他         = 人力成本总额 - 应发收入合计 - 五险一金单位合计
df["_基本工资"] = df["应发收入合计"] - df["业绩提成"]
df["_提成"] = df["业绩提成"]
df["_企业五险一金"] = df["五险一金单位合计"]
df["_其他"] = df["人力成本总额"] - df["应发收入合计"] - df["五险一金单位合计"]

COMPONENTS = ["_基本工资", "_提成", "_企业五险一金", "_其他"]
COMP_LABELS = ["基本工资", "提成", "企业五险一金", "其他"]
COMP_COLORS = ["#4C72B0", "#E67E22", "#2ECC71", "#95A5A6"]

# ── 1. 各月份人力成本总额及构成 ──────────────────
monthly = {}
for m in MONTHS:
    mask = df["月份"] == m
    sub = df[mask]
    total = sub["人力成本总额"].sum()
    parts = {label: sub[comp].sum() for comp, label in zip(COMPONENTS, COMP_LABELS)}
    pcts = {label: (val / total * 100) if total else 0 for label, val in parts.items()}
    monthly[m] = {"total": total, "parts": parts, "pcts": pcts, "n": mask.sum()}

# ── 2. 按标签分类的成本 ───────────────────────────
tags = sorted(df["标签"].dropna().unique())
tag_monthly = {}
for tag in tags:
    tag_monthly[tag] = {}
    tag_mask = df["标签"] == tag
    for m in MONTHS:
        sub = df[tag_mask & (df["月份"] == m)]
        tag_monthly[tag][m] = {
            "total": sub["人力成本总额"].sum(),
            "n": len(sub),
        }

# ══════════════════════════════════════════════════
#           图表 1: 各月人力成本总额对比
# ══════════════════════════════════════════════════
fig1, (ax1a, ax1b) = plt.subplots(1, 2, figsize=(14, 5.5))

# 左: 总额柱状图
totals = [monthly[m]["total"] for m in MONTHS]
bars = ax1a.bar(MONTH_LABELS, totals, color=MONTH_COLORS, width=0.5, edgecolor="white")
for bar, val in zip(bars, totals):
    ax1a.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(totals) * 0.02,
              f"{val/10000:.1f}万", ha="center", fontsize=11, fontweight="bold")
ax1a.set_title("各月份人力成本总额", fontsize=15, fontweight="bold")
ax1a.set_ylabel("人力成本总额（元）")
ax1a.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/10000:.0f}万"))

# 右: 环比变化率
changes = []
for i, m in enumerate(MONTHS):
    if i == 0:
        changes.append(0)
    else:
        prev = monthly[MONTHS[i - 1]]["total"]
        if prev > 0:
            changes.append((monthly[m]["total"] - prev) / prev * 100)
        else:
            changes.append(0)
change_colors = ["#95A5A6"] + [("#C44E52" if c < 0 else "#55A868") for c in changes[1:]]
bars2 = ax1b.bar(MONTH_LABELS, changes, color=change_colors, width=0.5, edgecolor="white")
for bar, val in zip(bars2, changes):
    label = "基准" if val == 0 and bar is bars2[0] else f"{val:+.1f}%"
    y_pos = bar.get_height() + (1 if bar.get_height() >= 0 else -3)
    ax1b.text(bar.get_x() + bar.get_width() / 2, y_pos, label, ha="center", fontsize=10, fontweight="bold")
ax1b.set_title("环比变化率", fontsize=15, fontweight="bold")
ax1b.set_ylabel("变化率 (%)")
ax1b.axhline(y=0, color="black", linewidth=0.5)
chart1 = fig_to_b64(fig1)

# ══════════════════════════════════════════════════
#     图表 2: 各月人力成本构成(堆叠柱状图)
# ══════════════════════════════════════════════════
fig2, (ax2a, ax2b) = plt.subplots(1, 2, figsize=(14, 5.5))

# 左: 堆叠绝对值
bottom = np.zeros(len(MONTHS))
for comp, label, color in zip(COMPONENTS, COMP_LABELS, COMP_COLORS):
    values = [monthly[m]["parts"][label] for m in MONTHS]
    ax2a.bar(MONTH_LABELS, values, bottom=bottom, label=label, color=color, width=0.5, edgecolor="white")
    # 在每段中间标注
    for i, (v, b) in enumerate(zip(values, bottom)):
        if v > max(totals) * 0.04:
            ax2a.text(i, b + v / 2, f"{v/10000:.1f}万", ha="center", va="center", fontsize=8, fontweight="bold", color="white")
    bottom += np.array(values)
for i, t in enumerate(totals):
    ax2a.text(i, t + max(totals) * 0.02, f"合计\n{t/10000:.1f}万", ha="center", fontsize=9, fontweight="bold")
ax2a.set_title("各月成本构成（绝对值）", fontsize=15, fontweight="bold")
ax2a.set_ylabel("金额（元）")
ax2a.legend(loc="upper right", fontsize=8)
ax2a.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x/10000:.0f}万"))

# 右: 100% 堆叠百分比
bottom = np.zeros(len(MONTHS))
for comp, label, color in zip(COMPONENTS, COMP_LABELS, COMP_COLORS):
    values = [monthly[m]["pcts"][label] for m in MONTHS]
    ax2b.bar(MONTH_LABELS, values, bottom=bottom, label=label, color=color, width=0.5, edgecolor="white")
    for i, (v, b) in enumerate(zip(values, bottom)):
        if v > 5:
            ax2b.text(i, b + v / 2, f"{v:.1f}%", ha="center", va="center", fontsize=8, fontweight="bold", color="white")
    bottom += np.array(values)
ax2b.set_title("各月成本构成（占比）", fontsize=15, fontweight="bold")
ax2b.set_ylabel("占比 (%)")
ax2b.legend(loc="upper right", fontsize=8)
ax2b.set_ylim(0, 105)
chart2 = fig_to_b64(fig2)

# ══════════════════════════════════════════════════
#     图表 3: 各标签月度人力成本对比
# ══════════════════════════════════════════════════
# 按总成本排序标签（用于展示顺序）
tag_order = sorted(tags, key=lambda t: sum(tag_monthly[t][m]["total"] for m in MONTHS), reverse=True)

fig3, ax3 = plt.subplots(figsize=(14, 6.5))
x = np.arange(len(tag_order))
bar_width = 0.2
for i, (m, ml, mc) in enumerate(zip(MONTHS, MONTH_LABELS, MONTH_COLORS)):
    values = [tag_monthly[t][m]["total"] / 10000 for t in tag_order]
    offset = (i - 1.5) * bar_width
    ax3.bar(x + offset, values, bar_width, label=ml, color=mc, edgecolor="white")

ax3.set_xticks(x)
ax3.set_xticklabels(tag_order, fontsize=10)
ax3.set_title("各标签人员 月度人力成本对比", fontsize=15, fontweight="bold")
ax3.set_ylabel("人力成本总额（万元）")
ax3.legend(fontsize=10)
ax3.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.0f}万"))
chart3 = fig_to_b64(fig3)

# ══════════════════════════════════════════════════
#   图表 4: 人均成本 + 人数热力图
# ══════════════════════════════════════════════════
fig4, (ax4a, ax4b) = plt.subplots(1, 2, figsize=(14, 5.5))

# 左: 人均成本 grouped bar
for i, (m, ml, mc) in enumerate(zip(MONTHS, MONTH_LABELS, MONTH_COLORS)):
    values = []
    for t in tag_order:
        total = tag_monthly[t][m]["total"]
        n = tag_monthly[t][m]["n"]
        values.append(total / n / 10000 if n > 0 else 0)
    offset = (i - 1.5) * bar_width
    ax4a.bar(x + offset, values, bar_width, label=ml, color=mc, edgecolor="white")

ax4a.set_xticks(x)
ax4a.set_xticklabels(tag_order, fontsize=10)
ax4a.set_title("各标签人均月度成本对比", fontsize=15, fontweight="bold")
ax4a.set_ylabel("人均成本（万元）")
ax4a.legend(fontsize=10)

# 右: 人数热力图
headcount_data = np.zeros((len(MONTHS), len(tag_order)))
for i, m in enumerate(MONTHS):
    for j, t in enumerate(tag_order):
        headcount_data[i, j] = tag_monthly[t][m]["n"]

sns.heatmap(headcount_data, annot=True, fmt=".0f", xticklabels=tag_order, yticklabels=MONTH_LABELS,
            cmap="YlOrRd", ax=ax4b, linewidths=0.5, cbar_kws={"label": "人数"})
ax4b.set_title("各标签人员数量热力图", fontsize=15, fontweight="bold")
chart4 = fig_to_b64(fig4)

# ══════════════════════════════════════════════════
#     图表 5: 各标签成本环比变化
# ══════════════════════════════════════════════════
fig5, ax5 = plt.subplots(figsize=(14, 6))
for tag in tag_order:
    changes_pct = []
    for i, m in enumerate(MONTHS):
        if i == 0:
            changes_pct.append(0)
        else:
            prev = tag_monthly[tag][MONTHS[i - 1]]["total"]
            curr = tag_monthly[tag][m]["total"]
            changes_pct.append(((curr - prev) / prev * 100) if prev > 0 else 0)
    ax5.plot(MONTH_LABELS, changes_pct, marker="o", label=tag, linewidth=2, markersize=6)

ax5.axhline(y=0, color="black", linewidth=0.5, linestyle="--")
ax5.set_title("各标签人力成本环比变化率", fontsize=15, fontweight="bold")
ax5.set_ylabel("环比变化率 (%)")
ax5.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=9)
chart5 = fig_to_b64(fig5)

# ── 生成各标签月度成本表格 ────────────────────────
tag_table_rows = ""
for tag in tag_order:
    row_cells = f"<td><strong>{tag}</strong></td>"
    for m in MONTHS:
        total = tag_monthly[tag][m]["total"]
        n = tag_monthly[tag][m]["n"]
        avg = total / n / 10000 if n > 0 else 0
        row_cells += f"<td>{total/10000:.1f}万<br><span style='font-size:0.75rem;color:#888;'>人均{avg:.2f}万 (n={n})</span></td>"
    # 环比
    prev_total = None
    for i, m in enumerate(MONTHS):
        if i > 0:
            prev_total = tag_monthly[tag][MONTHS[i - 1]]["total"]
            curr = tag_monthly[tag][m]["total"]
            chg = (curr - prev_total) / prev_total * 100 if prev_total > 0 else 0
            color = "#e53e3e" if chg > 0 else "#38a169"
            arrow = "↑" if chg > 0 else "↓"
            row_cells += f"<td style='color:{color};'>{arrow}{abs(chg):.1f}%</td>"
        else:
            row_cells += "<td>-</td>"
    tag_table_rows += f"<tr>{row_cells}</tr>"

# ── 月度构成表格 ──────────────────────────────────
month_table_rows = ""
for m, ml in zip(MONTHS, MONTH_LABELS):
    data = monthly[m]
    row = f"<td><strong>{ml}</strong></td>"
    row += f"<td>{data['total']/10000:.1f}万</td>"
    for label in COMP_LABELS:
        val = data["parts"][label]
        pct = data["pcts"][label]
        row += f"<td>{val/10000:.1f}万 ({pct:.1f}%)</td>"
    row += f"<td>{data['n']}</td>"
    month_table_rows += f"<tr>{row}</tr>"

# ══════════════════════════════════════════════════
#               HTML 报告
# ══════════════════════════════════════════════════
html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>人力成本月度分析报告</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: #f5f7fa; color: #2d3748; line-height: 1.6; }}
  .navbar {{ background: linear-gradient(135deg, #1a365d, #2b6cb0); color: #fff; padding: 1.5rem 2rem; }}
  .navbar h1 {{ font-size: 1.4rem; }}
  .navbar .sub {{ font-size: 0.8rem; opacity: 0.8; margin-top: 0.25rem; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 1.5rem 2rem; }}
  .section {{ background: #fff; border-radius: 10px; padding: 1.5rem; margin-bottom: 1.5rem; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }}
  .section h2 {{ font-size: 1.15rem; margin-bottom: 1rem; padding-bottom: 0.5rem; border-bottom: 2px solid #edf2f7; }}
  .section img {{ max-width: 100%; border-radius: 6px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ padding: 0.6rem 0.75rem; text-align: left; border-bottom: 1px solid #e2e8f0; }}
  th {{ background: #edf2f7; font-weight: 600; color: #4a5568; white-space: nowrap; }}
  tr:hover td {{ background: #f7fafc; }}
  .highlight-red {{ color: #e53e3e; font-weight: 600; }}
  .highlight-green {{ color: #38a169; font-weight: 600; }}
  .card-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 1rem; }}
  .card {{ background: #f7fafc; border-radius: 8px; padding: 1rem; text-align: center; border-left: 4px solid #2b6cb0; }}
  .card .val {{ font-size: 1.4rem; font-weight: 700; }}
  .card .lbl {{ font-size: 0.75rem; color: #718096; }}
  .footer {{ text-align: center; padding: 1.5rem; color: #a0aec0; font-size: 0.8rem; }}
  @media (max-width: 768px) {{ .card-row {{ grid-template-columns: repeat(2, 1fr); }} }}
</style>
</head>
<body>
<div class="navbar">
  <h1>人力成本月度分析报告</h1>
  <div class="sub">2026年1月-4月 | 数据来源: 测试数据.xlsx | 计算逻辑: 人力成本总额 = 基本工资(应发-提成) + 提成 + 企业五险一金 + 其他</div>
</div>

<div class="container">

<!-- ===== 月度总览卡片 ===== -->
<div class="section">
  <h2>一、各月份人力成本总览</h2>
  <div class="card-row">
    {''.join(f'''<div class="card">
      <div class="val">{monthly[m]['total']/10000:.1f}万</div>
      <div class="lbl">{ml} ({monthly[m]['n']}人次)</div>
    </div>''' for m, ml in zip(MONTHS, MONTH_LABELS))}
  </div>
  <img src="data:image/png;base64,{chart1}" alt="月度成本对比">
</div>

<!-- ===== 成本构成 ===== -->
<div class="section">
  <h2>二、人力成本构成（按用户指定逻辑）</h2>
  <p style="font-size:0.85rem;color:#718096;margin-bottom:1rem;">
    <strong>计算公式:</strong> 提成 = 业绩提成 | 基本工资 = 应发收入合计 − 提成 | 企业五险一金 = 五险一金单位合计 | 其他 = 人力成本总额 − 应发收入合计 − 企业五险一金合计
  </p>
  <table>
    <tr><th>月份</th><th>人力成本总额</th>{"".join(f"<th>{l}</th>" for l in COMP_LABELS)}<th>人次</th></tr>
    {month_table_rows}
  </table>
  <br>
  <img src="data:image/png;base64,{chart2}" alt="成本构成">
</div>

<!-- ===== 各标签对比 ===== -->
<div class="section">
  <h2>三、各标签人员月度成本对比</h2>
  <p style="font-size:0.85rem;color:#718096;margin-bottom:1rem;">
    人员分类依据: <strong>标签</strong> 字段。使用分组柱状图对比各月份同标签成本，可直观看出各月差异。
  </p>
  <img src="data:image/png;base64,{chart3}" alt="标签月度对比">
  <br><br>
  <table>
    <tr><th>标签</th>{"".join(f"<th>{ml}<br>人力成本</th>" for ml in MONTH_LABELS)}{"".join(f"<th>{ml}<br>环比</th>" for ml in MONTH_LABELS)}</tr>
    {tag_table_rows}
  </table>
</div>

<!-- ===== 人均成本 + 人数 ===== -->
<div class="section">
  <h2>四、人均成本 & 人员数量</h2>
  <img src="data:image/png;base64,{chart4}" alt="人均成本和人数">
</div>

<!-- ===== 环比趋势 ===== -->
<div class="section">
  <h2>五、各标签成本环比变化趋势</h2>
  <p style="font-size:0.85rem;color:#718096;margin-bottom:1rem;">折线从1月到4月的变化轨迹，向上=成本增加，向下=成本降低。</p>
  <img src="data:image/png;base64,{chart5}" alt="环比趋势">
</div>

<div class="footer">数据来源: 测试数据.xlsx | 人力成本分析报告</div>
</div>
</body>
</html>"""

with open(OUTPUT, "w", encoding="utf-8") as f:
    f.write(html)

print(f"报告已生成: {OUTPUT}")
print(f"文件大小: {len(html)/1024:.0f} KB")

# 终端摘要
print("\n" + "=" * 60)
print("各月人力成本总额")
print("=" * 60)
for m, ml in zip(MONTHS, MONTH_LABELS):
    d = monthly[m]
    print(f"\n{ml}: ¥{d['total']:,.0f} ({d['n']}人次)")
    for label in COMP_LABELS:
        print(f"  {label}: ¥{d['parts'][label]:,.0f} ({d['pcts'][label]:.1f}%)")
    # 环比
    idx = MONTHS.index(m)
    if idx > 0:
        prev = monthly[MONTHS[idx - 1]]["total"]
        chg = (d["total"] - prev) / prev * 100
        print(f"  环比: {chg:+.1f}%")

print("\n" + "=" * 60)
print("各标签月度成本 (万元)")
print("=" * 60)
header = f"{'标签':<10}" + "".join(f"{ml:>12}" for ml in MONTH_LABELS)
print(header)
print("-" * len(header))
for tag in tag_order:
    vals = "".join(f"{tag_monthly[tag][m]['total']/10000:>10.1f}万 " for m in MONTHS)
    print(f"{tag:<10}{vals}")
