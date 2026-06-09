"""Page 5: 人员分类对比 — 按标签/部门分组的月度成本"""

import streamlit as st
import pandas as pd
from hr_app.decomposition import decompose_by_group
from hr_app.charts import tag_grouped_bar, mom_trend_chart
from hr_app.config import GROUP_DIMENSIONS
from hr_app.utils import fmt_yuan, fmt_pct, color_change


st.title("👥 人员分类对比")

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
    st.warning("未找到可用的分组维度（标签/部门/职级等）")
    st.stop()

selected_label = st.selectbox("选择分组维度", list(available_dims.keys()), index=0)
group_col = available_dims[selected_label]

# ── 计算 ──
tag_monthly = decompose_by_group(df, group_col, month_col=month_col)

if not tag_monthly:
    st.warning(f"按「{selected_label}」分组无数据")
    st.stop()

months = sorted(df[month_col].dropna().unique())

# ── 分组柱状图 ──
st.subheader(f"按「{selected_label}」分组的月度成本对比")
fig = tag_grouped_bar(tag_monthly, months, title=f"{selected_label} 月度人力成本对比")
st.pyplot(fig, use_container_width=True)

# ── 环比趋势 ──
st.subheader("环比变化趋势")
fig2 = mom_trend_chart(tag_monthly, months, title=f"{selected_label} 成本环比趋势")
st.pyplot(fig2, use_container_width=True)

# ── 明细表 ──
st.subheader("分类明细")
rows = []
for tag in tag_monthly:
    row = {"分组": str(tag)}
    prev_total = None
    for m in months:
        d = tag_monthly[tag].get(m, {"total": 0, "n": 0})
        row[f"{m}_成本"] = fmt_yuan(d["total"])
        row[f"{m}_人数"] = d["n"]
        if prev_total and prev_total > 0:
            chg = (d["total"] - prev_total) / prev_total * 100
            row[f"{m}_环比"] = f"{chg:+.1f}%"
        else:
            row[f"{m}_环比"] = "-"
        prev_total = d["total"]
    rows.append(row)

st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
