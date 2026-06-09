"""Page 8: 业务关联 — 业务KPI vs 人力成本相关性"""

import streamlit as st
import pandas as pd
import numpy as np
from scipy import stats
from hr_app.charts import correlation_scatter, dual_axis_time_series, CHART_COLORS
import matplotlib.pyplot as plt
import seaborn as sns


st.title("🔗 业务关联分析")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

df = st.session_state["df"]
result = st.session_state["pipeline_result"]

total_col = next((orig for orig, can in result.mapped_columns.items() if can == "人力成本总额"), None)
if not total_col:
    st.error("未找到人力成本列")
    st.stop()

# ── 检测业务KPI ──
kpi_candidates = result.business_kpi_columns
if not kpi_candidates:
    st.info("未检测到业务KPI列。系统会自动识别非薪酬的数值列作为潜在KPI。")
    st.info(f"当前数值列: {', '.join([c for c in df.columns if df[c].dtype in ('int64','float64')][:10])}")
    st.stop()

st.subheader("业务KPI与人力成本关系")

# ── KPI选择 ──
selected_kpi = st.selectbox("选择业务KPI", kpi_candidates)
month_col = next((orig for orig, can in result.mapped_columns.items() if can == "月份"), "月份")

with st.expander("📐 分析方法说明", expanded=False):
    st.markdown("""
    - **Pearson r**: 线性相关程度，范围 [-1, 1]，绝对值越大越相关
    - **Spearman rho**: 秩相关系数，对异常值不敏感
    - **p 值**: < 0.05 表示统计显著（用 \* 标注），< 0.01 高度显著（\*\*），< 0.001 极其显著（\*\*\*）
    """)

# ── 相关性计算 ──
x = df[selected_kpi].fillna(0).values
y = df[total_col].fillna(0).values
mask = (np.isfinite(x)) & (np.isfinite(y)) & (x > 0) & (y > 0)
x_clean, y_clean = x[mask], y[mask]

if len(x_clean) < 5:
    st.warning("有效数据点不足（< 5），无法计算相关")
    st.stop()

pearson_r, pearson_p = stats.pearsonr(x_clean, y_clean)
spearman_r, spearman_p = stats.spearmanr(x_clean, y_clean)

# ── 相关性卡片 ──
c1, c2, c3, c4 = st.columns(4)
with c1:
    sig = "***" if pearson_p < 0.001 else ("**" if pearson_p < 0.01 else ("*" if pearson_p < 0.05 else "ns"))
    st.metric("Pearson r", f"{pearson_r:.3f} {sig}")
with c2:
    st.metric("p 值", f"{pearson_p:.4f}")
with c3:
    sig2 = "***" if spearman_p < 0.001 else ("**" if spearman_p < 0.01 else ("*" if spearman_p < 0.05 else "ns"))
    st.metric("Spearman rho", f"{spearman_r:.3f} {sig2}")
with c4:
    st.metric("数据点数", f"{len(x_clean):,}")

# ── 散点图 ──
st.subheader("相关性散点图")
fig = correlation_scatter(x_clean, y_clean, selected_kpi, "人力成本总额", pearson_r, pearson_p)
st.pyplot(fig, use_container_width=True)

# ── 双轴时间序列 ──
st.subheader("时间趋势对比")
if month_col and month_col in df.columns:
    fig2 = dual_axis_time_series(df, selected_kpi, total_col, month_col,
                                 selected_kpi, "人力成本总额")
    st.pyplot(fig2, use_container_width=True)

# ── 所有KPI相关矩阵 ──
st.subheader("全量KPI相关性热力图")
all_kpi_cols = [c for c in kpi_candidates if c != selected_kpi]
if all_kpi_cols:
    cost_cols = [total_col]
    # add other cost-related columns
    _perf = next((orig for orig, can in result.mapped_columns.items() if can == "绩效工资"), None)
    _comm = next((orig for orig, can in result.mapped_columns.items() if can == "业绩提成"), None)
    if _perf:
        cost_cols.append(_perf)
    if _comm:
        cost_cols.append(_comm)

    analyze_kpis = all_kpi_cols[:10]  # limit to 10

    # Build correlation matrix
    cols_to_use = analyze_kpis + [c for c in cost_cols if c in df.columns]
    corr_data = df[cols_to_use].apply(lambda c: pd.to_numeric(c, errors="coerce")).fillna(0)
    corr_matrix = corr_data.corr()

    # Extract the relevant portion
    kpi_labels = analyze_kpis[:8]
    cost_labels = [c for c in cost_cols if c in df.columns]

    if len(kpi_labels) > 0 and len(cost_labels) > 0:
        sub_matrix = corr_matrix.loc[cost_labels, kpi_labels]

        fig3, ax = plt.subplots(figsize=(max(8, len(kpi_labels) * 1.2), max(3, len(cost_labels) * 0.8)))
        fig3.patch.set_facecolor("#FAFAF5")
        ax.set_facecolor("#FAFAF5")
        sns.heatmap(sub_matrix, annot=True, fmt=".3f", cmap="YlOrBr", vmin=-1, vmax=1,
                    ax=ax, linewidths=0.5, linecolor="#FAFAF5",
                    cbar_kws={"shrink": 0.8})
        ax.set_title("KPI vs 成本相关矩阵", fontsize=13, fontweight="bold")
        st.pyplot(fig3, use_container_width=True)
