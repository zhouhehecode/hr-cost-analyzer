"""Page 1: 数据上传"""

import streamlit as st
from hr_app.pipeline import run_pipeline
from hr_app.history import save_to_history, list_history
from hr_app.aggregation import (
    parse_matrix_excel,
    load_aggregation_mappings,
    save_aggregation_mappings,
    clear_aggregation_mappings,
    preview_aggregation,
)


st.title("📤 数据上传")
st.markdown("上传薪酬 Excel 文件，系统自动识别列名并完成数据加工。")

# ── 映射矩阵上传 ──
with st.expander("📐 字段映射矩阵（可选的 N:1 聚合规则）", expanded=False):
    st.markdown("""
    上传一个映射矩阵 Excel，定义多个原始字段如何聚合为一个汇总项：
    - **第一列**：原始字段名称（来自 HR 系统导出）
    - **第一行**（B列起）：汇总项名称
    - **交叉格**：`+` 表示加总，`-` 表示扣减，空表示忽略
    """)

    # 显示当前已加载的映射
    current_agg = load_aggregation_mappings()
    if current_agg:
        st.success(f"📐 当前已加载 {len(current_agg)} 条聚合规则")
        with st.expander("查看当前规则", expanded=False):
            for target, sources in current_agg.items():
                add_items = [k for k, v in sources.items() if v == "+"]
                sub_items = [k for k, v in sources.items() if v == "-"]
                formula = " + ".join(add_items)
                if sub_items:
                    formula += " - " + " - ".join(sub_items)
                st.caption(f"**{target}** = {formula}")

    matrix_file = st.file_uploader(
        "上传映射矩阵 Excel",
        type=["xlsx", "xls"],
        key="matrix_uploader",
    )

    if matrix_file is not None:
        matrix_bytes = matrix_file.read()
        try:
            parsed = parse_matrix_excel(matrix_bytes)
            if parsed:
                st.success(f"解析成功: {len(parsed)} 条聚合规则")
                for target, sources in parsed.items():
                    add_items = [k for k, v in sources.items() if v == "+"]
                    sub_items = [k for k, v in sources.items() if v == "-"]
                    formula = " + ".join(add_items) if add_items else "0"
                    if sub_items:
                        formula += " - " + " - ".join(sub_items)
                    st.caption(f"• **{target}** = {formula}")

                col_save, col_clear = st.columns(2)
                with col_save:
                    if st.button("💾 保存聚合规则", use_container_width=True, type="primary"):
                        save_aggregation_mappings(parsed)
                        st.success(f"✅ 已保存 {len(parsed)} 条聚合规则")
                        st.rerun()
                with col_clear:
                    if st.button("🗑 清除聚合规则", use_container_width=True):
                        clear_aggregation_mappings()
                        st.success("已清除")
                        st.rerun()
            else:
                st.warning("未解析到有效的聚合规则，请检查矩阵格式")
        except Exception as e:
            st.error(f"解析失败: {e}")

# ── 文件上传 ──
uploaded = st.file_uploader(
    "拖拽或点击上传薪酬数据 Excel / CSV 文件",
    type=["xlsx", "xls", "csv"],
    key="file_uploader",
)

if uploaded is not None:
    # 保存原始字节
    file_bytes = uploaded.read()
    st.session_state["raw_file_bytes"] = file_bytes
    st.session_state["file_name"] = uploaded.name

    # 如果文件没有变化，直接用缓存数据
    if st.session_state["data_loaded"] and st.session_state["df"] is not None:
        st.success(f"✅ 数据已加载: {st.session_state['file_name']}")
        st.info("如需重新处理，请点击下方按钮。")

    if st.button("🚀 处理数据", type="primary", use_container_width=True):
        with st.spinner("正在处理数据..."):
            result = run_pipeline(
                file_bytes=file_bytes,
                file_name=uploaded.name,
                mapping_overrides=st.session_state.get("mapping_overrides"),
            )
            st.session_state["pipeline_result"] = result
            st.session_state["df"] = result.df
            st.session_state["data_loaded"] = True

        st.success("✅ 数据处理完成！")
        st.rerun()

    # ── 如果已有处理结果，显示审计日志 ──
    if st.session_state.get("pipeline_result"):
        result = st.session_state["pipeline_result"]

        with st.expander("📋 处理日志", expanded=False):
            for line in result.audit_log:
                st.write(f"• {line}")

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("原始列数", result.raw_column_count)
            with col2:
                mapped = sum(1 for v in result.mapped_columns.values() if v)
                st.metric("匹配列数", f"{mapped}/{result.raw_column_count}")
            with col3:
                st.metric("处理后行数", f"{result.row_count_after:,}")

            if result.missing_required:
                st.warning(f"⚠️ 缺少必填字段: {', '.join(result.missing_required)}")

            if result.unmapped_columns:
                st.info(f"未匹配的列 ({len(result.unmapped_columns)}): {', '.join(result.unmapped_columns[:15])}")

        # ── 保存到历史记录 ──
        st.markdown("---")
        st.subheader("💾 保存记录")

        # 检查是否已保存过
        already_saved = False
        existing_records = list_history()
        for rec in existing_records:
            if rec.get("file_name") == st.session_state["file_name"] and \
               rec.get("row_count") == len(result.df):
                already_saved = True
                break

        if already_saved:
            st.info("📌 当前数据与已有历史记录匹配，可能已保存过。")
            if st.button("💾 仍然保存到历史记录", use_container_width=True, type="secondary"):
                record_id = save_to_history(
                    df=st.session_state["df"],
                    pipeline_result=result,
                    file_name=st.session_state["file_name"],
                    raw_file_bytes=st.session_state.get("raw_file_bytes"),
                )
                st.session_state["history_id"] = record_id
                st.success(f"✅ 已保存历史记录: {record_id[:20]}...")
                st.rerun()
        else:
            save_col1, save_col2 = st.columns(2)
            with save_col1:
                if st.button("💾 保存到历史记录", use_container_width=True, type="secondary"):
                    record_id = save_to_history(
                        df=st.session_state["df"],
                        pipeline_result=result,
                        file_name=st.session_state["file_name"],
                        raw_file_bytes=st.session_state.get("raw_file_bytes"),
                    )
                    st.session_state["history_id"] = record_id
                    st.success(f"✅ 已保存历史记录 ({record_id})")
                    st.rerun()
            with save_col2:
                st.caption(f"已有 {len(existing_records)} 条历史记录")
else:
    st.info("👆 请上传薪酬数据文件（.xlsx / .xls / .csv）")
    with st.expander("📌 支持的数据字段", expanded=False):
        st.markdown("""
        系统会自动识别以下常见列名（支持模糊匹配）：
        - **必填**: 月份、员工ID、应发收入合计、人力成本总额
        - **选填**: 部门(1-7级)、标签、职务、职级、基本工资、绩效工资、
          提成、企业五险一金、年度奖金、入职/离职日期、实发工资等
        """)

# ── 侧边栏状态 ──
with st.sidebar:
    st.markdown("---")
    if st.session_state["data_loaded"]:
        st.success(f"📁 {st.session_state['file_name']}")
        df = st.session_state["df"]
        st.caption(f"数据: {len(df):,} 行")
        if st.session_state.get("history_id"):
            st.caption(f"📂 历史ID: {st.session_state['history_id'][:20]}...")
    else:
        st.caption("⏳ 等待上传")
