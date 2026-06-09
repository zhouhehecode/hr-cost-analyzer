"""Page 3: 月度总览 — 各月成本总额 + 环比"""

import streamlit as st
from hr_app.decomposition import decompose_monthly
from hr_app.charts import monthly_total_bar
from hr_app.utils import fmt_yuan, fmt_pct


st.title("📅 月度总览")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

df = st.session_state["df"]
result = st.session_state["pipeline_result"]

# 获取 month 列（可能是原始列名）
month_col = next((orig for orig, can in result.mapped_columns.items() if can == "月份"), "月份")
if month_col not in df.columns:
    st.error("未找到月份列，请检查列名映射")
    st.stop()

# ── 计算 ──
monthly = decompose_monthly(df, month_col=month_col)
months = sorted(monthly.keys())

if not months:
    st.warning("没有可分析的月度数据")
    st.stop()

# ── 卡片 ──
st.subheader("各月人力成本")
card_cols = st.columns(len(months))
for i, (m, col) in enumerate(zip(months, card_cols)):
    data = monthly[m]
    with col:
        st.metric(
            label=f"{m} ({data['n']}人次)",
            value=fmt_yuan(data["total"]),
            delta=fmt_pct(
                (data["total"] - monthly[months[i - 1]]["total"])
                / monthly[months[i - 1]]["total"] * 100
            ) if i > 0 else None,
        )

# ── 图表 ──
st.subheader("成本总额对比")
fig = monthly_total_bar(monthly)
st.pyplot(fig, use_container_width=True)

# ── 明细表 ──
st.subheader("月度明细")
import pandas as pd
rows = []
prev_total = None
for m in months:
    d = monthly[m]
    row = {"月份": str(m), "人力成本总额": d["total"], "人次": d["n"]}
    if prev_total:
        row["环比"] = f"{(d['total'] - prev_total) / prev_total * 100:+.1f}%"
    else:
        row["环比"] = "-"
    prev_total = d["total"]
    rows.append(row)

st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
