"""工具函数 — 格式化、导出"""

import base64
import io
from typing import Optional

import pandas as pd


def fmt_yuan(val: float, precision: int = 1) -> str:
    """格式化金额为万元"""
    if pd.isna(val) or val == 0:
        return "-"
    return f"{val/10000:,.{precision}f}万"


def fmt_pct(val: float, precision: int = 1) -> str:
    """格式化百分比"""
    if pd.isna(val):
        return "-"
    return f"{val:+.{precision}f}%" if val != 0 else "0%"


def fmt_num(val, precision: int = 0) -> str:
    """格式化数字"""
    if pd.isna(val):
        return "-"
    return f"{val:,.{precision}f}"


def color_change(val: float) -> str:
    """根据正负返回颜色标记"""
    if val > 0:
        return "red"
    elif val < 0:
        return "green"
    return "gray"


# ── 导出 ──────────────────────────────────────────

def generate_html_report(
    charts: dict[str, str],
    tables: dict[str, str],
    title: str = "人力成本分析报告",
    data_source: str = "",
) -> str:
    """生成自包含的 HTML 报告"""
    chart_blocks = ""
    for name, b64 in charts.items():
        chart_blocks += f"""
        <div class="chart">
          <h3>{name}</h3>
          <img src="data:image/png;base64,{b64}" alt="{name}">
        </div>"""

    table_blocks = ""
    for name, html_table in tables.items():
        table_blocks += f"""
        <div class="table-block">
          <h3>{name}</h3>
          {html_table}
        </div>"""

    source_line = f'<div class="sub">数据来源: {data_source}</div>' if data_source else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: #f5f7fa; color: #2d3748; line-height: 1.6; }}
  .navbar {{ background: linear-gradient(135deg, #1a365d, #2b6cb0); color: #fff; padding: 1.5rem 2rem; }}
  .navbar h1 {{ font-size: 1.4rem; }}
  .navbar .sub {{ font-size: 0.8rem; opacity: 0.8; margin-top: 0.25rem; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 1.5rem 2rem; }}
  .section {{ background: #fff; border-radius: 10px; padding: 1.5rem; margin-bottom: 1.5rem; box-shadow: 0 1px 4px rgba(0,0,0,0.06); }}
  .section h2 {{ font-size: 1.15rem; margin-bottom: 1rem; padding-bottom: 0.5rem; border-bottom: 2px solid #edf2f7; }}
  .chart {{ margin-bottom: 1.5rem; }}
  .chart img {{ max-width: 100%; border-radius: 6px; }}
  .chart h3 {{ font-size: 0.95rem; color: #4a5568; margin-bottom: 0.5rem; }}
  .table-block {{ margin-bottom: 1.5rem; }}
  .table-block h3 {{ font-size: 0.95rem; color: #4a5568; margin-bottom: 0.5rem; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
  th, td {{ padding: 0.5rem 0.7rem; text-align: left; border-bottom: 1px solid #e2e8f0; }}
  th {{ background: #edf2f7; font-weight: 600; color: #4a5568; }}
  tr:hover td {{ background: #f7fafc; }}
  .footer {{ text-align: center; padding: 1.5rem; color: #a0aec0; font-size: 0.8rem; }}
</style>
</head>
<body>
<div class="navbar">
  <h1>{title}</h1>
  {source_line}
</div>
<div class="container">
  {table_blocks}
  {chart_blocks}
</div>
<div class="footer">人力成本分析报告 | 自动生成</div>
</body>
</html>"""


def export_to_excel_bytes(df: pd.DataFrame,
                          monthly_data: Optional[dict] = None,
                          tag_data: Optional[dict] = None) -> bytes:
    """导出为 Excel 文件（多个 sheet）"""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        # 原始数据（前1000行）
        df.head(1000).to_excel(writer, sheet_name="数据", index=False)

        # 月度汇总
        if monthly_data:
            rows = []
            for m, data in monthly_data.items():
                row = {"月份": m, "人力成本总额": data["total"], "人次": data["n"]}
                for k, v in data.get("parts", {}).items():
                    row[k] = v
                for k, v in data.get("pcts", {}).items():
                    row[f"{k}_占比"] = f"{v:.1f}%"
                rows.append(row)
            pd.DataFrame(rows).to_excel(writer, sheet_name="月度汇总", index=False)

        # 标签汇总
        if tag_data:
            rows2 = []
            for tag, months in tag_data.items():
                row = {"标签": tag}
                for m, data in months.items():
                    row[f"{m}_成本"] = data["total"]
                    row[f"{m}_人数"] = data["n"]
                rows2.append(row)
            pd.DataFrame(rows2).to_excel(writer, sheet_name="标签汇总", index=False)

    return output.getvalue()
