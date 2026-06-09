"""Page 6: 人均成本 — 人均柱状图 + 人数热力图"""

import streamlit as st
from hr_app.decomposition import decompose_by_group
from hr_app.charts import per_capita_and_headcount
from hr_app.config import GROUP_DIMENSIONS
from hr_app.utils import fmt_yuan


st.title("💰 人均成本")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

df = st.session_state["df"]
result = st.session_state["pipeline_result"]

month_col = next((orig for orig, can in result.mapped_columns.items() if can == "月份"), "月份")

# ── 维度选择 ──
available_dims = {}
for label, key in GROUP_DIMENSIONS.items():
    col_in_df = next((orig for orig, can in result.mapped_columns.items() if can == key), None)
    if col_in_df and col_in_df in df.columns:
        available_dims[label] = col_in_df

if not available_dims:
    st.warning("未找到分组维度")
    st.stop()

selected_label = st.selectbox("选择分组维度", list(available_dims.keys()), index=0)
group_col = available_dims[selected_label]

# ── 计算 ──
tag_monthly = decompose_by_group(df, group_col, month_col=month_col)
months = sorted(df[month_col].dropna().unique())

if not tag_monthly:
    st.warning("无数据")
    st.stop()

# ── 图表 ──
st.subheader(f"按「{selected_label}」的人均成本 + 人数")
fig = per_capita_and_headcount(tag_monthly, months)
st.pyplot(fig, use_container_width=True)

# ── 人均成本表 ──
st.subheader("人均成本明细")
import pandas as pd

rows = []
for tag in tag_monthly:
    row = {"分组": str(tag)}
    for m in months:
        d = tag_monthly[tag].get(m, {"total": 0, "n": 0})
        avg = d["total"] / d["n"] if d["n"] > 0 else 0
        row[f"{m}人均"] = fmt_yuan(avg)
        row[f"{m}人数"] = d["n"]
    rows.append(row)

st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ── 整体人均趋势 ──
st.subheader("整体人均成本趋势")
import matplotlib.pyplot as plt
from hr_app.charts import CHART_COLORS

total_col = next((orig for orig, can in result.mapped_columns.items() if can == "人力成本总额"), None)
if total_col:
    monthly_avg = []
    for m in months:
        sub = df[df[month_col] == m]
        monthly_avg.append({
            "月份": str(m),
            "avg": sub[total_col].sum() / len(sub) if len(sub) > 0 else 0,
            "n": len(sub),
        })

    fig2, ax = plt.subplots(figsize=(10, 4))
    ax.bar([d["月份"] for d in monthly_avg], [d["avg"] for d in monthly_avg],
           color=CHART_COLORS[0], width=0.4)
    for d in monthly_avg:
        ax.text(d["月份"], d["avg"] + max(x["avg"] for x in monthly_avg) * 0.02,
                f"{d['avg']/10000:.1f}万\n({d['n']}人)", ha="center", fontsize=9)
    ax.set_title("整体人均月度人力成本", fontsize=14, fontweight="bold")
    from hr_app.charts import apply_yuan_axis
    apply_yuan_axis(ax)
    st.pyplot(fig2, use_container_width=True)
