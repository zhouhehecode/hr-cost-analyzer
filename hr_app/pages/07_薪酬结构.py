"""Page 7: 薪酬结构 — 工资组成分布 + 异常检测"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from hr_app.charts import CHART_COLORS


st.title("📊 薪酬结构")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

df = st.session_state["df"]
result = st.session_state["pipeline_result"]

# ── 可用薪酬列 ──
comp_map = {}
for key, label in [
    ("基本工资", "基本工资"), ("_基本工资", "基本工资(计算)"),
    ("绩效工资", "绩效工资"), ("业绩提成", "提成"),
    ("年度奖金", "年度奖金"), ("企业五险一金", "企业五险一金"),
    ("实发收入合计", "实发工资"), ("人力成本总额", "人力成本总额"),
]:
    col = next((orig for orig, can in result.mapped_columns.items() if can == key), None)
    if col and col in df.columns:
        comp_map[label] = col

if not comp_map:
    st.warning("未找到薪酬列")
    st.stop()

# ── 选择列 ──
selected = st.selectbox("选择分析字段", list(comp_map.keys()))
selected_col = comp_map[selected]

# ── 分布直方图 ──
st.subheader(f"「{selected}」分布")
data = df[selected_col].dropna()
data = data[data > 0]

if len(data) > 0:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # 直方图
    ax1.hist(data, bins=40, color="#D97706", alpha=0.75, edgecolor="#FAFAF5", linewidth=0.8)
    ax1.axvline(data.median(), color="#CC6C1E", linestyle="--", linewidth=2,
                label=f"中位数: {data.median():,.0f}")
    ax1.axvline(data.mean(), color="#C44E52", linestyle="--", linewidth=2,
                label=f"均值: {data.mean():,.0f}")
    ax1.set_title(f"{selected} 分布直方图", fontsize=13)
    ax1.legend(fontsize=9)

    # 箱线图
    ax2.boxplot(data, vert=True, patch_artist=True,
                boxprops=dict(facecolor="#D97706", alpha=0.6, edgecolor="#B8956A", linewidth=1.2),
                whiskerprops=dict(color="#B8956A", linewidth=1),
                capprops=dict(color="#B8956A", linewidth=1),
                medianprops=dict(color="#8B4513", linewidth=1.5),
                flierprops=dict(markerfacecolor="#CC6C1E", marker="o", markersize=4, alpha=0.5))
    ax2.set_title(f"{selected} 箱线图", fontsize=13)
    ax2.set_ylabel("金额（元）")

    st.pyplot(fig, use_container_width=True)

    # 统计量
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric("均值", f"{data.mean():,.0f}")
    with c2:
        st.metric("中位数", f"{data.median():,.0f}")
    with c3:
        st.metric("标准差", f"{data.std():,.0f}")
    with c4:
        st.metric("P25", f"{data.quantile(0.25):,.0f}")
    with c5:
        st.metric("P75", f"{data.quantile(0.75):,.0f}")
else:
    st.info("该字段无有效数据")

# ── 按标签的薪酬对比 ──
st.subheader("按分类对比")
tag_col = next((orig for orig, can in result.mapped_columns.items() if can == "标签"), None)
if tag_col and tag_col in df.columns:
    tags = df[tag_col].dropna().unique()
    tag_data = []
    for t in tags:
        sub = df[df[tag_col] == t][selected_col].dropna()
        sub = sub[sub > 0]
        if len(sub) > 0:
            tag_data.append({
                "分类": str(t),
                "均值": sub.mean(),
                "中位数": sub.median(),
                "P25": sub.quantile(0.25),
                "P75": sub.quantile(0.75),
                "人数": len(sub),
            })
    if tag_data:
        tag_df = pd.DataFrame(tag_data).sort_values("均值", ascending=False)
        st.dataframe(tag_df, use_container_width=True, hide_index=True,
                     column_config={"均值": st.column_config.NumberColumn(format="%.0f")})

# ── 异常值检测 ──
st.subheader("🔍 异常值检测")
outlier_cols = []
for label, col in comp_map.items():
    if col in df.columns:
        outlier_cols.append(label)

if len(outlier_cols) >= 2:
    sel1 = st.selectbox("X 轴", outlier_cols, index=0, key="outlier_x")
    sel2 = st.selectbox("Y 轴", outlier_cols, index=min(1, len(outlier_cols) - 1), key="outlier_y")

    x_data = df[comp_map[sel1]].fillna(0)
    y_data = df[comp_map[sel2]].fillna(0)

    fig3, ax = plt.subplots(figsize=(8, 6))
    ax.scatter(x_data, y_data, alpha=0.5, s=20, color="#D97706", edgecolors="none")
    ax.set_facecolor("#FAFAF5")
    fig3.patch.set_facecolor("#FAFAF5")
    ax.set_xlabel(sel1)
    ax.set_ylabel(sel2)
    ax.set_title(f"{sel1} vs {sel2}", fontsize=13)
    st.pyplot(fig3, use_container_width=True)
