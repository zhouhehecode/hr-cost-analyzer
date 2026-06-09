"""成本分解计算 — 将人力成本拆分为四个组件"""

import pandas as pd


def decompose_monthly(df: pd.DataFrame, month_col: str = "月份") -> dict:
    """按月度分解人力成本，返回每月各组件金额和占比。

    计算逻辑:
        基本工资    = 应发收入合计 - 提成
        提成        = 业绩提成（直取 _提成 列）
        企业五险一金 = 企业五险一金合计（直取 _企业五险一金 列）
        其他成本    = 人力成本总额 - 应发收入合计 - 企业五险一金（直取 _其他成本 列）

    Returns:
        {month_value: {
            "total": float,
            "parts": {"基本工资": float, "提成": float, "企业五险一金": float, "其他成本": float},
            "pcts": {...},
            "n": int,
        }}
    """
    monthly = {}

    # 直接用规范列名（pipeline 已重命名）
    has = lambda k: k in df.columns

    total_col = "人力成本总额" if has("人力成本总额") else None
    base_col = "_基本工资" if has("_基本工资") else None
    comm_col = "_提成" if has("_提成") else None
    si_col = "_企业五险一金" if has("_企业五险一金") else None
    other_col = "_其他成本" if has("_其他成本") else None

    # 如果 enrich 未执行，回退计算
    if base_col is None and has("应发收入合计"):
        gross = df["应发收入合计"]
        comm = df["_提成"] if comm_col else (df["业绩提成"] if has("业绩提成") else 0)
        df["_基本工资"] = gross - comm
        base_col = "_基本工资"

    if other_col is None and has("人力成本总额"):
        gross = df.get("应发收入合计", 0)
        si = df.get("_企业五险一金", df.get("企业五险一金", 0))
        total = df["人力成本总额"]
        df["_其他成本"] = total - gross - si
        other_col = "_其他成本"

    months = sorted(df[month_col].dropna().unique())
    for m in months:
        sub = df[df[month_col] == m]

        total_val = sub["人力成本总额"].sum() if has("人力成本总额") else 0

        parts = {
            "基本工资": sub[base_col].sum() if base_col and base_col in sub.columns else 0,
            "提成": sub[comm_col].sum() if comm_col and comm_col in sub.columns else 0,
            "企业五险一金": sub[si_col].sum() if si_col and si_col in sub.columns else 0,
            "其他成本": sub[other_col].sum() if other_col and other_col in sub.columns else 0,
        }

        pcts = {}
        if total_val > 0:
            pcts = {k: (v / total_val * 100) for k, v in parts.items()}
        else:
            pcts = {k: 0 for k in parts}

        monthly[m] = {
            "total": total_val,
            "parts": parts,
            "pcts": pcts,
            "n": len(sub),
        }

    return monthly


def decompose_by_group(df: pd.DataFrame, group_col: str,
                       month_col: str = "月份") -> dict:
    """按分组+月度分解人力成本。

    Returns:
        {group_value: {month_value: {"total": float, "n": int}}}
    """
    result = {}
    if group_col not in df.columns:
        return result

    groups = df[group_col].dropna().unique()
    months = sorted(df[month_col].dropna().unique())

    for g in groups:
        result[g] = {}
        g_mask = df[group_col] == g
        for m in months:
            sub = df[g_mask & (df[month_col] == m)]
            result[g][m] = {
                "total": sub["人力成本总额"].sum() if "人力成本总额" in sub.columns else 0,
                "n": len(sub),
            }

    return result
