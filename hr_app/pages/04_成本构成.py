"""Page 4: 成本构成 — 堆叠图 + 组件趋势"""

import streamlit as st
import pandas as pd
from hr_app.decomposition import decompose_monthly
from hr_app.charts import cost_composition_stack
from hr_app.utils import fmt_yuan


st.title("🧩 成本构成")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

df = st.session_state["df"]
result = st.session_state["pipeline_result"]

month_col = next((orig for orig, can in result.mapped_columns.items() if can == "月份"), "月份")

monthly = decompose_monthly(df, month_col=month_col)
months = sorted(monthly.keys())

if not months:
    st.warning("没有数据")
    st.stop()

# ── 计算逻辑说明 ──
with st.expander("📐 计算逻辑", expanded=False):
    st.markdown("""
    - **基本工资** = 应发收入合计 − 提成
    - **提成** = 业绩提成
    - **企业五险一金** = 五险一金单位合计
    - **其他成本** = 人力成本总额 − 应发收入合计 − 企业五险一金
    """)

# ── 堆叠图 ──
st.subheader("成本构成堆叠图")
fig = cost_composition_stack(monthly)
st.pyplot(fig, use_container_width=True)

# ── 组件趋势 ──
st.subheader("各组件月度趋势")
comp_labels = ["基本工资", "提成", "企业五险一金", "其他成本"]

tabs = st.tabs(comp_labels)
for tab, label in zip(tabs, comp_labels):
    with tab:
        values = [monthly[m]["parts"][label] for m in months]
        pcts = [monthly[m]["pcts"][label] for m in months]
        trend_df = pd.DataFrame({
            "月份": [str(m) for m in months],
            "金额": values,
            "占比": [f"{p:.1f}%" for p in pcts],
        })
        col1, col2 = st.columns(2)
        with col1:
            st.metric(f"{label} 均值", fmt_yuan(sum(values) / len(values)))
        with col2:
            st.metric(f"{label} 占比均值", f"{sum(pcts) / len(pcts):.1f}%")
        st.dataframe(trend_df, use_container_width=True, hide_index=True)

# ── 明细表 ──
st.subheader("月度构成明细")
rows = []
for m in months:
    d = monthly[m]
    row = {"月份": str(m), "人力成本总额": fmt_yuan(d["total"]), "人次": d["n"]}
    for label in comp_labels:
        row[f"{label}"] = fmt_yuan(d["parts"][label])
        row[f"{label}占比"] = f"{d['pcts'][label]:.1f}%"
    rows.append(row)
st.dataframe(pd.DataFrame(rows), use_container_width=True)
