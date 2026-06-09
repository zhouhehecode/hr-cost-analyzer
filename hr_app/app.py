"""HR人力成本分析系统 — Streamlit 入口"""

import streamlit as st

st.set_page_config(
    page_title="HR人力成本分析",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 会话状态初始化 ────────────────────────────────
if "df" not in st.session_state:
    st.session_state["df"] = None
if "pipeline_result" not in st.session_state:
    st.session_state["pipeline_result"] = None
if "mapping_overrides" not in st.session_state:
    st.session_state["mapping_overrides"] = {}
if "raw_file_bytes" not in st.session_state:
    st.session_state["raw_file_bytes"] = None
if "file_name" not in st.session_state:
    st.session_state["file_name"] = ""
if "data_loaded" not in st.session_state:
    st.session_state["data_loaded"] = False
if "history_loaded" not in st.session_state:
    st.session_state["history_loaded"] = False
if "history_id" not in st.session_state:
    st.session_state["history_id"] = None


# ── 页面路由 ──────────────────────────────────────
pages = {
    "文件上传": [
        st.Page("pages/01_数据上传.py", title="📤 数据上传", default=True),
        st.Page("pages/02_数据预览.py", title="📋 数据预览"),
    ],
    "成本分析": [
        st.Page("pages/03_月度总览.py", title="📅 月度总览"),
        st.Page("pages/04_成本构成.py", title="🧩 成本构成"),
        st.Page("pages/05_人员分类分析.py", title="👥 人员分类对比"),
        st.Page("pages/06_人均成本.py", title="💰 人均成本"),
    ],
    "深入分析": [
        st.Page("pages/07_薪酬结构.py", title="📊 薪酬结构"),
        st.Page("pages/08_业务关联分析.py", title="🔗 业务关联"),
    ],
    "报告": [
        st.Page("pages/09_导出报告.py", title="📝 导出报告"),
        st.Page("pages/10_历史记录.py", title="📂 历史记录"),
    ],
}

pg = st.navigation(pages)
pg.run()
