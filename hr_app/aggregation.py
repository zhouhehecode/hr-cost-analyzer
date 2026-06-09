"""聚合映射模块 — 解析矩阵 Excel，实现 N:1 字段聚合

矩阵格式：
  第一行 B列起 = 汇总项名称
  第一列 第2行起 = 原始字段名称
  交叉格 = "+" (加总) / "-" (扣减) / 空 (忽略)

示例：基本 = 基本工资 + 实习生基本工资 + 职级津贴 - 基本工资调整
"""

import io
import json
import re
from pathlib import Path
from typing import Optional

import pandas as pd

# 聚合映射存储路径
_AGGREGATION_PATH = Path(__file__).parent / "aggregation_mappings.json"

# ── 矩阵表头 → 规范列名映射 ──
# 矩阵中的汇总项名称可能和系统规范列名不同，此处定义对应关系。
# 聚合时会同时用原名和规范名生成列。
_HEADER_TO_CANONICAL = {
    "基本": "基本工资",
    "绩效": "绩效工资",
    "提成": "业绩提成",
    "应发": "应发收入合计",
    "社保-应缴": "企业五险一金",
    "人力成本": "人力成本（无年终奖）",   # 矩阵中此列 = 不含离补+年终奖
    "离补": "离职补偿金",
    "年终奖": "年度奖金",
}

# 特殊符号含义
_SYMBOL_ADD = {"+", "＋"}
_SYMBOL_SUB = {"-", "－"}
_SYMBOL_REF = {"/", "／"}  # 直接引用该字段值（不参与加减）


def _normalize(name: str) -> str:
    """去除空格、下划线、特殊字符后小写"""
    return re.sub(r"[^a-zA-Z0-9一-鿿]", "", str(name)).lower()


def parse_matrix_excel(file_bytes: bytes) -> dict[str, dict[str, str]]:
    """解析用户上传的映射矩阵 Excel。

    格式：
    - 第一行（B列起）= 汇总项名称
    - 第一列（第2行起）= 原始字段名称
    - 交叉格 = "+" (加总) / "-" (扣减) / "/" (直接引用) / 空 (忽略)
    - 单个单元格可含多行（\\n分隔），每行视为一个独立汇总项

    Returns:
        {汇总项名称: {原始字段名: 运算符}, ...}
    """
    xls = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
    sheet_name = xls.sheet_names[0]
    df_raw = pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet_name, header=None, engine="openpyxl")

    result: dict[str, dict[str, str]] = {}

    # ── 解析表头（第一行，B列起）──
    # 多行标签（\\n）的单元格视为一个汇总项，用第一行作为名称
    # 同名列用 _2, _3 后缀区分
    col_headers: list[tuple[int, str]] = []  # [(col_index, header_name), ...]
    name_counts: dict[str, int] = {}  # 处理同名列

    for j in range(1, df_raw.shape[1]):
        val = df_raw.iloc[0, j]
        if pd.isna(val) or not str(val).strip():
            continue
        # 按换行拆，取第一行作为汇总项名称（"固定\n应发-提成" → "固定"）
        raw_name = str(val).strip().split("\n")[0].strip()
        if not raw_name:
            continue
        # 处理同名列：第1次用原名，第2次起加后缀 _2, _3...
        if raw_name in name_counts:
            name_counts[raw_name] += 1
            display_name = f"{raw_name}_{name_counts[raw_name]}"
        else:
            name_counts[raw_name] = 1
            display_name = raw_name
        col_headers.append((j, display_name))

    # ── 解析源字段名（第一列，第2行起）──
    source_rows: list[tuple[int, str]] = []  # [(row_index, field_name), ...]
    for i in range(1, df_raw.shape[0]):
        val = df_raw.iloc[i, 0]
        if pd.isna(val) or not str(val).strip():
            continue
        source_rows.append((i, str(val).strip()))

    # ── 解析交叉格 ──
    for col_j, header_name in col_headers:
        if header_name not in result:
            result[header_name] = {}

        for row_i, src_name in source_rows:
            if row_i >= df_raw.shape[0] or col_j >= df_raw.shape[1]:
                continue

            cell_val = df_raw.iloc[row_i, col_j]
            symbol = str(cell_val).strip() if pd.notna(cell_val) else ""

            if symbol in _SYMBOL_ADD:
                result[header_name][src_name] = "+"
            elif symbol in _SYMBOL_SUB:
                result[header_name][src_name] = "-"
            elif symbol in _SYMBOL_REF:
                result[header_name][src_name] = "/"
            # else: 空或非有效符号 → 忽略

    # ── 移除空汇总项 ──
    result = {k: v for k, v in result.items() if v}

    return result


def _resolve_canonical(agg_name: str) -> Optional[str]:
    """将矩阵汇总项名称映射到系统规范列名。无匹配则返回 None。"""
    # 精确匹配映射表
    if agg_name in _HEADER_TO_CANONICAL:
        return _HEADER_TO_CANONICAL[agg_name]

    # 归一化匹配
    norm_agg = _normalize(agg_name)
    for header, canonical in _HEADER_TO_CANONICAL.items():
        if _normalize(header) == norm_agg:
            return canonical

    # 检查是否本身就是规范列名
    from .config import CANONICAL_COLUMNS
    for schema in CANONICAL_COLUMNS:
        if schema["key"] == agg_name or _normalize(schema["key"]) == norm_agg:
            return agg_name
        for alias in schema["aliases"]:
            if _normalize(alias) == norm_agg:
                return schema["key"]

    return None  # 未匹配 — 作为自定义列保留原名


def load_aggregation_mappings() -> dict[str, dict[str, str]]:
    """加载已保存的聚合映射。返回 {规范列名: {原始字段: +/-}}"""
    if _AGGREGATION_PATH.exists():
        try:
            with open(_AGGREGATION_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            return {k: v for k, v in data.items() if not k.startswith("_")}
        except Exception:
            return {}
    return {}


def save_aggregation_mappings(mappings: dict[str, dict[str, str]]) -> None:
    """保存聚合映射到 JSON 文件"""
    data = {
        "_comment": "聚合映射关系: {汇总项规范名: {原始字段名: +|-}}。+ 求和，- 扣减。",
    }
    data.update(mappings)
    with open(_AGGREGATION_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def apply_aggregations(
    df: pd.DataFrame,
    agg_mappings: dict[str, dict[str, str]],
    existing_mappings: dict[str, Optional[str]],
) -> tuple[pd.DataFrame, dict[str, Optional[str]], list[str]]:
    """在 DataFrame 上应用聚合映射。

    对于每个汇总项，在 df 中查找匹配的原始列（模糊匹配）：
    - "+" → 加总
    - "-" → 扣减
    - "/" → 直接引用该列值（不做加减）
    结果同时写入原名列和规范名列（如果有映射）。

    Args:
        df: 原始 DataFrame（列名尚未重命名）
        agg_mappings: {汇总项原名: {矩阵源字段名: +|-|/}}
        existing_mappings: 当前的 {原始列名: 规范列名} 映射

    Returns:
        (df_updated, mappings_updated, audit_log)
    """
    import difflib

    df = df.copy()
    audit: list[str] = []
    raw_cols = [str(c) for c in df.columns]

    # ── 第一阶段：为每个聚合目标找匹配列 ──
    agg_plan: dict[str, dict] = {}  # {target: {"add": [...], "sub": [...], "ref": [...]}}
    target_canonical_map: dict[str, Optional[str]] = {}  # {原名: 规范名}

    for target_name, sources in agg_mappings.items():
        add_cols: list[str] = []
        sub_cols: list[str] = []
        ref_cols: list[str] = []

        for src_name, operator in sources.items():
            matched_col = _find_column(raw_cols, src_name)
            if not matched_col:
                continue

            if operator == "+":
                add_cols.append(matched_col)
            elif operator == "-":
                sub_cols.append(matched_col)
            elif operator == "/":
                ref_cols.append(matched_col)

        if add_cols or sub_cols or ref_cols:
            agg_plan[target_name] = {"add": add_cols, "sub": sub_cols, "ref": ref_cols}
            target_canonical_map[target_name] = _resolve_canonical(target_name)

    if not agg_plan:
        return df, existing_mappings, ["聚合: 未找到可匹配的列（请检查映射矩阵中的源字段名是否与数据列名一致）"]

    # ── 第二阶段：执行计算 ──
    for target_name, plan in agg_plan.items():
        add_cols = plan["add"]
        sub_cols = plan["sub"]
        ref_cols = plan["ref"]
        all_cols = add_cols + sub_cols + ref_cols
        canonical = target_canonical_map[target_name]

        if not all_cols:
            continue

        # 确保所有涉及列是数值
        for col in all_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

        # 计算聚合值
        result_series = pd.Series(0.0, index=df.index)

        # 策略：如果有 ref 引用列存在 → 直接使用引用列的值（+/- 列为构成明细，不参与计算）
        #       如果没有 ref 引用列 → 求和(+) - 扣减(-)
        if ref_cols:
            # 直接引用
            result_series = df[ref_cols[0]].copy()
        else:
            # 加减计算
            for col in add_cols:
                if col in df.columns:
                    result_series += df[col]
            for col in sub_cols:
                if col in df.columns:
                    result_series -= df[col]

        # ── 写入原名列 ──
        df[target_name] = result_series
        existing_mappings[target_name] = target_name

        # ── 写入规范名列 ──
        if canonical and canonical != target_name:
            df[canonical] = result_series
            existing_mappings[canonical] = canonical

        # ── 审计 ──
        label = target_name
        if canonical and canonical != target_name:
            label = f"{target_name} → {canonical}"

        if ref_cols:
            audit.append(f"聚合 {label} = 直接引用 {ref_cols[0]}")
        else:
            formula = " + ".join(add_cols) if add_cols else "0"
            if sub_cols:
                formula += " - (" + " + ".join(sub_cols) + ")"
            audit.append(f"聚合 {label} = {formula}")

    return df, existing_mappings, audit


def _find_column(raw_cols: list[str], source_name: str) -> Optional[str]:
    """在原始列名列表中查找与矩阵源字段匹配的列。三级匹配。"""
    import difflib

    # 1. 精确匹配
    for col in raw_cols:
        if str(col).strip() == source_name:
            return col

    # 2. 归一化匹配
    norm_src = _normalize(source_name)
    for col in raw_cols:
        if _normalize(str(col)) == norm_src:
            return col

    # 3. 模糊匹配
    matches = difflib.get_close_matches(source_name, [str(c) for c in raw_cols], n=1, cutoff=0.85)
    if matches:
        return matches[0]

    # 4. 模糊匹配（归一化，更宽松）
    raw_norms = [(_normalize(str(c)), c) for c in raw_cols]
    norm_texts = [n for n, _ in raw_norms]
    norm_matches = difflib.get_close_matches(norm_src, norm_texts, n=1, cutoff=0.85)
    if norm_matches:
        for n, c in raw_norms:
            if n == norm_matches[0]:
                return c

    return None


def preview_aggregation(
    raw_cols: list[str], agg_mappings: dict[str, dict[str, str]]
) -> dict[str, dict]:
    """预览聚合计划 — 展示每条规则匹配到的实际列名。

    Returns:
        {target: {"add": [...], "sub": [...], "unmatched": [...]}}
    """
    preview: dict[str, dict] = {}

    for target, sources in agg_mappings.items():
        entry: dict[str, list] = {"add": [], "sub": [], "unmatched": []}
        for src_name, operator in sources.items():
            matched = _find_column(raw_cols, src_name)
            if matched:
                entry["add" if operator == "+" else "sub"].append(matched)
            else:
                entry["unmatched"].append(src_name)
        if entry["add"] or entry["sub"]:
            preview[target] = entry

    return preview


def clear_aggregation_mappings() -> None:
    """清除聚合映射"""
    if _AGGREGATION_PATH.exists():
        _AGGREGATION_PATH.unlink()
