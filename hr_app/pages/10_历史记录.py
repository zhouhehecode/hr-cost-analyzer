"""Page 10: 历史记录 — 浏览/打开/删除历史分析"""

import streamlit as st
import pandas as pd
from hr_app.history import (
    list_history,
    load_history,
    delete_history,
    delete_all_history,
    load_raw_file,
)


st.title("📂 历史记录")
st.markdown("浏览并重新打开之前保存的分析结果。")

# ── 刷新列表 ──
records = list_history()

if not records:
    st.info("📭 暂无历史记录。在「数据上传」页面处理数据后，点击「保存到历史记录」即可保存。")
    st.stop()

# ── 统计 ──
c1, c2, c3 = st.columns(3)
with c1:
    st.metric("历史记录", f"{len(records)} 条")
with c2:
    total_rows = sum(r.get("row_count", 0) for r in records)
    st.metric("累计数据行", f"{total_rows:,}")
with c3:
    latest = records[0] if records else None
    st.metric("最近保存", latest["created_at"][:10] if latest else "-")

st.markdown("---")

# ── 当前加载状态 ──
if st.session_state.get("data_loaded"):
    current_file = st.session_state.get("file_name", "")
    current_rows = len(st.session_state.get("df", pd.DataFrame()))
    st.success(f"📁 当前已加载: **{current_file}** ({current_rows:,} 行)")

st.markdown("---")

# ── 删除全部 ──
col_del_all, _ = st.columns([1, 3])
with col_del_all:
    if st.button("🗑 删除所有历史记录", type="secondary", use_container_width=True):
        count = delete_all_history()
        st.success(f"已删除 {count} 条记录")
        st.rerun()

st.markdown("---")

# ── 历史记录列表 ──
st.subheader("📋 历史记录列表")

for i, rec in enumerate(records):
    record_id = rec.get("id", f"unknown_{i}")
    file_name = rec.get("file_name", "未知文件")
    created_at = rec.get("created_at", "")[:19].replace("T", " ")
    row_count = rec.get("row_count", 0)
    col_count = rec.get("col_count", 0)
    audit_log = rec.get("audit_log", [])
    missing = rec.get("missing_required", [])
    unmapped = rec.get("unmapped_columns", [])
    columns = rec.get("columns", [])
    has_raw = load_raw_file(record_id)[0] is not None

    # ── 卡片 ──
    with st.container():
        col_main, col_actions = st.columns([4, 1])

        with col_main:
            expander_label = f"📊 {created_at} — **{file_name}** ({row_count:,} 行 × {col_count} 列)"
            with st.expander(expander_label, expanded=(i == 0)):
                # 详情
                dc1, dc2, dc3, dc4 = st.columns(4)
                with dc1:
                    st.metric("数据行数", f"{row_count:,}")
                with dc2:
                    st.metric("列数", col_count)
                with dc3:
                    st.metric("原始文件", "✅ 已保存" if has_raw else "❌ 未保存")
                with dc4:
                    st.metric("保存时间", created_at)

                if columns:
                    st.caption(f"数据列: {', '.join(columns[:20])}")
                    if len(columns) > 20:
                        st.caption(f"... 共 {len(columns)} 列")

                if missing:
                    st.warning(f"⚠️ 缺失必填字段: {', '.join(missing)}")
                if unmapped:
                    st.info(f"未匹配列 ({len(unmapped)}): {', '.join(unmapped[:10])}")

                if audit_log:
                    with st.expander("处理日志", expanded=False):
                        for line in audit_log:
                            st.caption(f"• {line}")

        with col_actions:
            st.markdown("<br>", unsafe_allow_html=True)  # 对齐
            if st.button("📂 打开", key=f"open_{record_id}", use_container_width=True):
                with st.spinner("正在加载历史记录..."):
                    df, result = load_history(record_id)
                    if df is not None and result is not None:
                        st.session_state["df"] = df
                        st.session_state["pipeline_result"] = result
                        st.session_state["data_loaded"] = True
                        st.session_state["file_name"] = file_name
                        st.session_state["history_loaded"] = True
                        st.session_state["history_id"] = record_id

                        # 如果有原始文件也加载进来，支持重新处理
                        raw_bytes, _ = load_raw_file(record_id)
                        if raw_bytes:
                            st.session_state["raw_file_bytes"] = raw_bytes

                        st.success(f"✅ 已加载: {file_name}")
                        st.rerun()
                    else:
                        st.error("加载失败，记录可能已损坏")

            if st.button("🗑 删除", key=f"del_{record_id}", use_container_width=True):
                if delete_history(record_id):
                    # 如果删除的是当前加载的记录，清除状态
                    if st.session_state.get("history_id") == record_id:
                        st.session_state["data_loaded"] = False
                        st.session_state["df"] = None
                        st.session_state["pipeline_result"] = None
                        st.session_state["history_loaded"] = False
                        st.session_state["history_id"] = None
                    st.success("已删除")
                    st.rerun()
                else:
                    st.error("删除失败")

    # 记录之间加分隔
    if i < len(records) - 1:
        st.markdown("---")
