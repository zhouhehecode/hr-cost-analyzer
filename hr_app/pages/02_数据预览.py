"""Page 2: 数据预览 — 映射确认 + 数据浏览"""

import streamlit as st
import pandas as pd
from hr_app.mapping import CANONICAL_COLUMNS


st.title("📋 数据预览")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

result = st.session_state["pipeline_result"]
df = st.session_state["df"]

# ── 列名映射对照表 ──
st.subheader("🔧 列名映射")

with st.expander("查看/修正列名映射", expanded=True):
    cols = st.columns(3)
    with cols[0]:
        st.markdown("**原始列名**")
    with cols[1]:
        st.markdown("**识别为**")
    with cols[2]:
        st.markdown("**修正**")

    all_canonical_options = ["(未匹配)"] + [s["key"] for s in CANONICAL_COLUMNS]

    overrides = {}
    for orig_col, canon in result.mapped_columns.items():
        cols = st.columns(3)
        with cols[0]:
            st.text(orig_col)
        with cols[1]:
            if canon:
                st.success(f"✅ {canon}")
            else:
                st.error("❌ 未匹配")
        with cols[2]:
            current_idx = all_canonical_options.index(canon) if canon else 0
            new_mapping = st.selectbox(
                f"修正 {orig_col}",
                all_canonical_options,
                index=current_idx,
                key=f"map_{orig_col}",
                label_visibility="collapsed",
            )
            if new_mapping == "(未匹配)":
                overrides[orig_col] = None
            elif new_mapping != canon:
                overrides[orig_col] = new_mapping

    if st.button("🔄 应用修正并重新处理", type="secondary"):
        st.session_state["mapping_overrides"] = overrides
        if st.session_state.get("raw_file_bytes"):
            from hr_app.pipeline import run_pipeline
            result = run_pipeline(
                file_bytes=st.session_state["raw_file_bytes"],
                file_name=st.session_state["file_name"],
                mapping_overrides=overrides,
            )
            st.session_state["pipeline_result"] = result
            st.session_state["df"] = result.df
            st.rerun()

# ── 数据总览 ──
st.subheader("📊 数据总览")
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("总行数", f"{len(df):,}")
with c2:
    st.metric("总列数", len(df.columns))
with c3:
    month_col = next((orig for orig, can in result.mapped_columns.items() if can == "月份"), None)
    if month_col and month_col in df.columns:
        months = sorted(df[month_col].dropna().unique())
        st.metric("月份数", len(months))
    else:
        st.metric("月份数", "-")
with c4:
    eid_col = next((orig for orig, can in result.mapped_columns.items() if can == "员工ID"), None)
    if eid_col and eid_col in df.columns:
        st.metric("员工数", df[eid_col].nunique())
    else:
        st.metric("员工数", "-")

# ── 固定映射管理 ──
st.subheader("💾 固定映射")

from hr_app.pipeline import load_fixed_mappings, save_fixed_mappings

fixed_current = load_fixed_mappings()
if fixed_current:
    with st.expander(f"当前固定映射 ({len(fixed_current)} 条)", expanded=False):
        fmap_df = pd.DataFrame(
            [{"规范列名": k, "上传文件列名": v} for k, v in fixed_current.items()]
        )
        st.dataframe(fmap_df, use_container_width=True, hide_index=True)

col_a, col_b = st.columns(2)
with col_a:
    if st.button("📌 保存当前映射为固定映射", use_container_width=True, type="secondary"):
        # 从当前 pipeline 结果中提取匹配到的映射
        current_mappings = {}
        for orig, canon in result.mapped_columns.items():
            if canon:  # 只保留匹配成功的
                current_mappings[canon] = orig
        if current_mappings:
            save_fixed_mappings(current_mappings)
            st.success(f"✅ 已保存 {len(current_mappings)} 条固定映射")
            st.rerun()
        else:
            st.warning("当前没有可保存的映射")
with col_b:
    if st.button("🗑 清除所有固定映射", use_container_width=True, type="secondary"):
        save_fixed_mappings({})
        st.success("已清除固定映射")
        st.rerun()

# ── 数据表 ──
st.subheader("📝 数据预览")
st.dataframe(df.head(100), use_container_width=True, height=400)
