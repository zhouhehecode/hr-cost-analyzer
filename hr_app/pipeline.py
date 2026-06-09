"""数据处理管线 — 加载→映射→清洗→富化→校验"""

import io
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd

from .config import COST_COMPONENTS, NON_KPI_KEYS
from .mapping import detect_mappings
from .aggregation import load_aggregation_mappings, apply_aggregations

# 固定映射文件路径
_FIXED_MAPPINGS_PATH = Path(__file__).parent / "fixed_mappings.json"


def load_fixed_mappings() -> dict[str, str]:
    """加载固定映射关系。返回 {规范列名: 上传文件列名}"""
    if _FIXED_MAPPINGS_PATH.exists():
        try:
            with open(_FIXED_MAPPINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # 过滤掉 _comment
            return {k: v for k, v in data.items() if not k.startswith("_")}
        except Exception:
            return {}
    return {}


def save_fixed_mappings(mappings: dict[str, str]) -> None:
    """保存固定映射关系。mappings: {规范列名: 上传文件列名}"""
    data = {
        "_comment": "固定字段映射关系: {规范列名: 上传文件列名}。此文件优先于自动检测。",
    }
    data.update(mappings)
    with open(_FIXED_MAPPINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@dataclass
class PipelineResult:
    """管线处理结果"""
    df: pd.DataFrame                          # 清洗/富化后的数据
    raw_column_count: int                     # 原始列数
    mapped_columns: dict[str, Optional[str]]   # {原始列名: 规范列名}
    canonical_to_original: dict[str, str]      # {规范列名: 原始列名}
    unmapped_columns: list[str]                # 未匹配的原始列名
    missing_required: list[str]                # 缺失的必填规范列
    audit_log: list[str] = field(default_factory=list)
    business_kpi_columns: list[str] = field(default_factory=list)
    row_count_before: int = 0
    row_count_after: int = 0


def run_pipeline(
    file_bytes: bytes,
    file_name: str,
    sheet_name: Optional[str] = None,
    mapping_overrides: Optional[dict[str, str]] = None,
    sample: Optional[int] = None,
) -> PipelineResult:
    """执行完整数据处理管线。

    Args:
        file_bytes: 上传文件的原始字节
        file_name: 文件名（判断格式）
        sheet_name: Excel sheet 名（None=第一个）
        mapping_overrides: 用户手动修正的映射 {原始列名: 规范列名}
        sample: 随机采样行数（None=全部）

    Returns:
        PipelineResult with processed df and audit info
    """
    audit: list[str] = []
    audit.append(f"开始处理: {file_name}")

    # ── 阶段 1: 加载 ──
    df, load_info = _load_file(file_bytes, file_name, sheet_name)
    audit.append(f"加载完成: {load_info['rows']} 行 × {load_info['columns']} 列")
    result = PipelineResult(
        df=df,
        raw_column_count=load_info["columns"],
        mapped_columns={},
        canonical_to_original={},
        unmapped_columns=[],
        missing_required=[],
        row_count_before=load_info["rows"],
        row_count_after=load_info["rows"],
    )

    # ── 阶段 2: 映射 ──
    raw_cols = list(df.columns)
    mappings = detect_mappings(raw_cols)

    # 应用固定映射（最高优先级，覆盖自动检测）
    fixed = load_fixed_mappings()
    fixed_applied = 0
    if fixed:
        # fixed 格式: {规范列名: 上传文件列名}，翻转后用原始列名覆盖自动结果
        for canon_name, orig_name in fixed.items():
            if orig_name in mappings:
                if mappings[orig_name] != canon_name:
                    mappings[orig_name] = canon_name
                    fixed_applied += 1
            else:
                # 原始列名不在当前文件中，跳过
                pass
        if fixed_applied:
            audit.append(f"固定映射: {fixed_applied} 列已用固定映射覆盖")

    # 应用用户手动修正
    if mapping_overrides:
        for orig, canonical in mapping_overrides.items():
            if orig in mappings:
                mappings[orig] = canonical

    result.mapped_columns = mappings

    # ── 收集映射信息 ──
    matched_count = 0
    for orig, canon in mappings.items():
        if canon:
            result.canonical_to_original[canon] = orig
            matched_count += 1
        else:
            result.unmapped_columns.append(orig)

    # 检查必填字段
    from .mapping import validate_mappings
    validation = validate_mappings(mappings)
    result.missing_required = validation["missing_required"]

    # ── 阶段 2.5: 聚合映射（N:1） ──
    agg_mappings = load_aggregation_mappings()
    if agg_mappings:
        df, mappings, agg_audit = apply_aggregations(df, agg_mappings, mappings)
        audit.extend(agg_audit)
        # 重新收集映射信息（聚合可能新增了列）
        result.mapped_columns = mappings
        result.unmapped_columns = []
        matched_count = 0
        result.canonical_to_original = {}
        for orig, canon in mappings.items():
            if canon:
                result.canonical_to_original[canon] = orig
                matched_count += 1
            else:
                result.unmapped_columns.append(orig)

    # ── 将 df 列重命名为规范名 ──
    rename_map = {orig: canon for orig, canon in mappings.items() if canon}
    # 防止因重命名导致重复列：如果目标列名已存在，跳过该重命名
    safe_rename = {}
    for orig, canon in rename_map.items():
        if orig != canon and canon in df.columns:
            # 目标列名已存在，保留原始列不变
            mappings[orig] = None
            continue
        safe_rename[orig] = canon
    df = df.rename(columns=safe_rename)
    # 更新 mappings 以反映新列名（规范名 -> 规范名）
    mappings = {canon: canon for canon in rename_map.values()}
    # 兼容未映射的列
    for col in df.columns:
        if col not in mappings:
            mappings[col] = None

    result.mapped_columns = mappings
    result.canonical_to_original = {v: v for v in rename_map.values()}

    audit.append(f"列名映射: {matched_count}/{len(raw_cols)} 列匹配成功, 已重命名为规范列名")
    if result.unmapped_columns:
        limit = min(10, len(result.unmapped_columns))
        audit.append(f"未匹配列 ({len(result.unmapped_columns)}): {result.unmapped_columns[:limit]}...")

    # ── 阶段 3: 类型转换 + 清洗 ──
    df = _clean_dataframe(df, mappings)
    result.row_count_after = len(df)
    if result.row_count_before != result.row_count_after:
        audit.append(f"清洗: {result.row_count_before} → {result.row_count_after} 行")

    # ── 阶段 4: 富化 ──
    df, enrichment_log = _enrich_dataframe(df, mappings)
    audit.extend(enrichment_log)

    # ── 阶段 5: 检测业务KPI列 ──
    result.business_kpi_columns = _detect_business_kpis(df, mappings)

    result.df = df
    result.audit_log = audit

    return result


def _load_file(file_bytes: bytes, file_name: str, sheet_name: Optional[str] = None):
    """加载文件，复用 data_analyzer.reader 的逻辑"""
    from data_analyzer.reader import read_csv_safe, read_excel_safe

    ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else ""

    info = {"rows": 0, "columns": 0}

    if ext == "csv":
        # 尝试不同编码
        for encoding in ["utf-8", "gbk", "gb2312", "latin-1", "cp1252"]:
            try:
                df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
                info["rows"] = len(df)
                info["columns"] = len(df.columns)
                return df, info
            except (UnicodeDecodeError, UnicodeError):
                continue
        raise ValueError("无法解析CSV文件，已尝试常见编码")

    else:
        # Excel
        try:
            xls = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
        except Exception:
            xls = pd.ExcelFile(io.BytesIO(file_bytes))

        sheet_names = xls.sheet_names
        if sheet_name and sheet_name in sheet_names:
            target_sheet = sheet_name
        else:
            target_sheet = sheet_names[0]

        df = pd.read_excel(io.BytesIO(file_bytes), sheet_name=target_sheet, engine="openpyxl")
        info["rows"] = len(df)
        info["columns"] = len(df.columns)
        return df, info


def _clean_dataframe(df: pd.DataFrame, mappings: dict[str, Optional[str]]) -> pd.DataFrame:
    """类型转换和基本清洗（列名已是中文规范名，直接引用 df.columns）"""

    df = df.copy()

    # ── 类型转换 ──
    if "月份" in df.columns:
        df["月份"] = pd.to_numeric(df["月份"], errors="coerce")
        df = df.dropna(subset=["月份"])

    if "员工ID" in df.columns:
        df["员工ID"] = df["员工ID"].astype(str).str.strip()
        df = df.dropna(subset=["员工ID"])

    for key in ["入职日期", "离职日期"]:
        if key in df.columns:
            df[key] = pd.to_datetime(df[key], errors="coerce")

    # 金额列 -> float
    money_keys = [
        "基本工资", "绩效工资", "业绩提成", "应发收入合计",
        "年度奖金", "人力成本总额", "人力成本（无年终奖）",
        "企业五险一金", "企业养老保险", "企业医疗保险",
        "企业失业保险", "企业生育保险", "企业工伤保险",
        "企业住房公积金", "个人五险一金", "实发收入合计", "个税",
    ]
    for key in money_keys:
        if key in df.columns:
            df[key] = pd.to_numeric(df[key], errors="coerce").fillna(0.0)

    # ── 清洗 ──
    if "人力成本总额" in df.columns:
        df = df.dropna(subset=["人力成本总额"])

    # 去重 (员工ID + 月份)
    if "员工ID" in df.columns and "月份" in df.columns:
        df = df.drop_duplicates(subset=["员工ID", "月份"], keep="last")

    return df


def _enrich_dataframe(df: pd.DataFrame, mappings: dict[str, Optional[str]]) -> tuple[pd.DataFrame, list[str]]:
    """添加派生列 — 成本分解等（列名已是中文规范名）"""
    log: list[str] = []

    df = df.copy()

    has = lambda k: k in df.columns

    gross_ok = has("应发收入合计")
    comm_ok = has("业绩提成")
    si_ok = has("企业五险一金")
    total_ok = has("人力成本总额")

    # 成本分解（沿用 hr_cost_analysis.py 的计算逻辑）
    if gross_ok and comm_ok:
        df["_提成"] = df["业绩提成"]
        df["_基本工资"] = df["应发收入合计"] - df["业绩提成"]
        log.append("富化: _基本工资 = 应发收入合计 - 业绩提成")
    elif gross_ok:
        df["_基本工资"] = df["应发收入合计"]
        df["_提成"] = 0.0
        log.append("富化: _基本工资 = 应发收入合计 (无提成列)")

    if si_ok:
        df["_企业五险一金"] = df["企业五险一金"]
        log.append("富化: _企业五险一金 = 企业五险一金")
    else:
        df["_企业五险一金"] = 0.0

    if gross_ok and si_ok and total_ok:
        df["_其他成本"] = df["人力成本总额"] - df["应发收入合计"] - df["企业五险一金"]
        log.append("富化: _其他成本 = 人力成本总额 - 应发收入合计 - 企业五险一金")
    else:
        df["_其他成本"] = 0.0

    # 绩效占比
    if has("绩效工资") and gross_ok:
        df["_绩效占比"] = df.apply(
            lambda r: r["绩效工资"] / r["应发收入合计"] if r["应发收入合计"] > 0 else 0, axis=1
        )

    return df, log


def _detect_business_kpis(df: pd.DataFrame, mappings: dict[str, Optional[str]]) -> list[str]:
    """检测可能的业务KPI列（非薪酬的数值列）"""
    kpi_cols = []

    for col in df.columns:
        # 跳过已映射到规范名的列
        if col in mappings and mappings.get(col):
            continue
        # 跳过中文规范名列（已在黑名单或映射中）
        if col in NON_KPI_KEYS:
            continue

        if df[col].dtype in ("int64", "float64", "int32", "float32"):
            if df[col].dropna().nunique() <= 1:
                continue
            kpi_cols.append(col)

    return kpi_cols


def get_df_column(df: pd.DataFrame, canonical_key: str,
                  mappings: dict[str, Optional[str]]) -> Optional[str]:
    """获取规范列名对应的 DataFrame 列名"""
    # 富化列
    enriched = {"_基本工资", "_提成", "_企业五险一金", "_其他成本", "_绩效占比", "_人均成本"}
    if canonical_key in enriched:
        if canonical_key in df.columns:
            return canonical_key

    # 映射列
    if canonical_key in df.columns:
        return canonical_key

    return None
