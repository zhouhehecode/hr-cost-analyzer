"""Page 9: 导出报告 — HTML / Excel"""

import streamlit as st
from hr_app.decomposition import decompose_monthly, decompose_by_group
from hr_app.charts import (
    monthly_total_bar, cost_composition_stack, tag_grouped_bar,
    per_capita_and_headcount, mom_trend_chart,
)
from hr_app.utils import generate_html_report, export_to_excel_bytes
from hr_app.config import GROUP_DIMENSIONS


st.title("📝 导出报告")

if not st.session_state.get("data_loaded"):
    st.warning("请先上传并处理数据")
    st.stop()

df = st.session_state["df"]
result = st.session_state["pipeline_result"]

month_col = next((orig for orig, can in result.mapped_columns.items() if can == "月份"), "月份")

# ── 选择导出模块 ──
st.subheader("选择报告内容")
sections = {
    "monthly_overview": "月度总览",
    "cost_composition": "成本构成",
    "tag_comparison": "人员分类对比",
    "per_capita": "人均成本",
    "trend": "环比趋势",
}
selected_sections = {}
cols = st.columns(3)
for i, (key, label) in enumerate(sections.items()):
    with cols[i % 3]:
        selected_sections[key] = st.checkbox(label, value=True, key=f"exp_{key}")

title = st.text_input("报告标题", value="人力成本月度分析报告")

# ── 生成报告 ──
if st.button("📄 生成 HTML 报告", type="primary", use_container_width=True):
    with st.spinner("正在生成报告..."):
        charts = {}
        tables = {}

        monthly = decompose_monthly(df, month_col=month_col)
        months_list = sorted(monthly.keys())

        if selected_sections["monthly_overview"]:
            charts["月度总览"] = "data:image/png;base64," + _fig_to_b64(
                monthly_total_bar(monthly))
            tables["月度汇总"] = _monthly_table_html(monthly, months_list)

        if selected_sections["cost_composition"]:
            charts["成本构成"] = "data:image/png;base64," + _fig_to_b64(
                cost_composition_stack(monthly))

        if selected_sections["tag_comparison"] or selected_sections["per_capita"] or selected_sections["trend"]:
            # Find a tag/department dimension
            tag_col = None
            tag_label = "标签"
            for label, key in GROUP_DIMENSIONS.items():
                col = next((orig for orig, can in result.mapped_columns.items()
                            if can == key), None)
                if col and col in df.columns:
                    tag_col = col
                    tag_label = label
                    break

            if tag_col:
                tag_monthly = decompose_by_group(df, tag_col, month_col=month_col)

                if selected_sections["tag_comparison"]:
                    charts["人员分类对比"] = "data:image/png;base64," + _fig_to_b64(
                        tag_grouped_bar(tag_monthly, months_list, title=f"{tag_label} 月度成本对比"))
                    tables["分类明细"] = _tag_table_html(tag_monthly, months_list)

                if selected_sections["per_capita"]:
                    charts["人均成本"] = "data:image/png;base64," + _fig_to_b64(
                        per_capita_and_headcount(tag_monthly, months_list))

                if selected_sections["trend"]:
                    charts["环比趋势"] = "data:image/png;base64," + _fig_to_b64(
                        mom_trend_chart(tag_monthly, months_list))

        html = generate_html_report(
            charts=charts,
            tables=tables,
            title=title,
            data_source=st.session_state["file_name"],
        )

        st.download_button(
            label="⬇️ 下载 HTML 报告",
            data=html,
            file_name="人力成本分析报告.html",
            mime="text/html",
            use_container_width=True,
        )

        st.success(f"✅ 报告已生成 ({len(html)/1024:.0f} KB)")

# ── Excel 导出 ──
st.subheader("📊 导出 Excel")
if st.button("⬇️ 导出 Excel", use_container_width=True):
    with st.spinner("正在生成 Excel..."):
        monthly = decompose_monthly(df, month_col=month_col)

        tag_monthly = None
        for label, key in GROUP_DIMENSIONS.items():
            col = next((orig for orig, can in result.mapped_columns.items()
                        if can == key), None)
            if col and col in df.columns:
                tag_monthly = decompose_by_group(df, col, month_col=month_col)
                break

        excel_bytes = export_to_excel_bytes(
            df, monthly_data=monthly, tag_data=tag_monthly,
        )

        st.download_button(
            label="⬇️ 下载 Excel 文件",
            data=excel_bytes,
            file_name="人力成本分析.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )


# ── 辅助函数 ──
def _fig_to_b64(fig):
    import base64, io
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight")
    import matplotlib.pyplot as plt
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode()


def _monthly_table_html(monthly, months):
    rows = ""
    for m in months:
        d = monthly[m]
        rows += f"<tr><td>{m}</td><td>{d['total']/10000:.1f}万</td><td>{d['n']}</td></tr>"
    return f"<table><tr><th>月份</th><th>总额</th><th>人次</th></tr>{rows}</table>"


def _tag_table_html(tag_monthly, months):
    rows = ""
    for tag in tag_monthly:
        cells = f"<td>{tag}</td>"
        for m in months:
            d = tag_monthly[tag].get(m, {"total": 0, "n": 0})
            cells += f"<td>{d['total']/10000:.1f}万 ({d['n']}人)</td>"
        rows += f"<tr>{cells}</tr>"
    header = "<tr><th>分组</th>" + "".join(f"<th>{m}</th>" for m in months) + "</tr>"
    return f"<table>{header}{rows}</table>"
