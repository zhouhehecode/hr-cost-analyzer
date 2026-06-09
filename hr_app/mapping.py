"""列名模糊匹配引擎 — 将上传文件的列名映射到规范列名"""

import difflib
import re
from typing import Optional

from .config import CANONICAL_COLUMNS


def _normalize(name: str) -> str:
    """去除空格、下划线、特殊字符后小写，用于归一化匹配"""
    return re.sub(r"[^a-zA-Z0-9一-鿿]", "", str(name)).lower()


# ── 否定模式 ──
# 包含这些关键词的列名不应匹配到薪酬/社保核心字段
_NEGATIVE_PATTERNS = {
    "业绩提成": ["调整", "退费", "扣款", "垫付", "补缴"],
    "应发收入合计": ["调整", "退费", "扣款", "垫付"],
    "企业五险一金": ["调整", "退费", "扣款", "垫付", "补缴"],
    "人力成本总额": ["调整", "退费", "扣款", "垫付"],
    "基本工资": ["调整", "退费", "垫付", "补缴"],
    "绩效工资": ["调整", "退费", "垫付", "补缴"],
    "年度奖金": ["调整", "退费", "垫付"],
    "实发收入合计": ["调整", "扣款"],
    "个税": ["调整"],
}

# ── 精确匹配优先列表 ──
# 当多个列映射到同一规范名时，优先选择这些精确别名
_PREFERRED_EXACT = [
    "月份", "员工ID", "应发收入合计", "人力成本总额",
    "业绩提成", "五险一金单位合计", "基本工资", "绩效工资",
    "标签", "部门描述", "职级", "职务序列",
]


def detect_mappings(raw_columns: list[str]) -> dict[str, Optional[str]]:
    """将文件原始列名映射到规范列名。

    三级匹配策略：
    1. 精确匹配：原始列名 == 别名 (忽略首尾空格)
    2. 归一化匹配：去特殊字符后小写比较
    3. 模糊匹配：difflib 相似度 > 0.8

    匹配后处理：去除否定模式匹配、去重冲突解决。

    Returns:
        {原始列名: 规范列名 或 None(未匹配)}
    """
    mappings: dict[str, Optional[str]] = {}
    match_method: dict[str, str] = {}  # track how each was matched

    for raw_col in raw_columns:
        raw_stripped = str(raw_col).strip()
        if not raw_stripped:
            mappings[raw_col] = None
            continue

        # 尝试精确匹配
        matched = _exact_match(raw_stripped)
        if matched and _is_valid_match(raw_stripped, matched):
            mappings[raw_col] = matched
            match_method[raw_col] = "exact"
            continue

        # 尝试归一化匹配
        matched = _normalized_match(raw_stripped)
        if matched and _is_valid_match(raw_stripped, matched):
            mappings[raw_col] = matched
            match_method[raw_col] = "normalized"
            continue

        # 尝试模糊匹配
        matched = _fuzzy_match(raw_stripped)
        if matched and _is_valid_match(raw_stripped, matched):
            mappings[raw_col] = matched
            match_method[raw_col] = "fuzzy"
            continue

        mappings[raw_col] = None  # 未匹配

    # ── 冲突解决：同一规范名被多个列匹配 ──
    _resolve_conflicts(mappings, match_method)

    return mappings


def _is_valid_match(col_name: str, canonical_key: str) -> bool:
    """检查匹配是否有效 — 排除否定模式"""
    if canonical_key not in _NEGATIVE_PATTERNS:
        return True
    for pattern in _NEGATIVE_PATTERNS[canonical_key]:
        if pattern in col_name:
            return False
    return True


def _resolve_conflicts(mappings: dict[str, Optional[str]],
                       match_method: dict[str, str]) -> None:
    """解决同一规范名被多个原始列匹配的冲突。

    规则：
    1. 精确匹配优先于归一化匹配，归一化优先于模糊匹配
    2. 同级别下，选择性别名优先
    3. 较短的列名优先（更可能是正确匹配）
    """
    # 构建 {canonical_key: [original_col, ...]}
    canon_to_origins: dict[str, list[str]] = {}
    for orig, canon in mappings.items():
        if canon:
            canon_to_origins.setdefault(canon, []).append(orig)

    for canon, origins in canon_to_origins.items():
        if len(origins) <= 1:
            continue

        # 排序：最佳匹配排第一
        def sort_key(orig: str) -> tuple:
            method_order = {"exact": 0, "normalized": 1, "fuzzy": 2}
            m = match_method.get(orig, "fuzzy")
            pref = 0 if orig in _PREFERRED_EXACT else 1
            length = len(orig)
            return (method_order.get(m, 99), pref, length)

        origins.sort(key=sort_key)
        winner = origins[0]
        # 将其他冲突列设为 None
        for orig in origins[1:]:
            mappings[orig] = None


def _exact_match(col_name: str) -> Optional[str]:
    """精确匹配：列名完全等于别名"""
    for schema in CANONICAL_COLUMNS:
        for alias in schema["aliases"]:
            if col_name == alias:
                return schema["key"]
    return None


def _normalized_match(col_name: str) -> Optional[str]:
    """归一化匹配：去特殊字符后小写比较"""
    norm_col = _normalize(col_name)
    if not norm_col:
        return None

    for schema in CANONICAL_COLUMNS:
        for alias in schema["aliases"]:
            if _normalize(alias) == norm_col:
                return schema["key"]
    return None


def _fuzzy_match(col_name: str, cutoff: float = 0.8) -> Optional[str]:
    """模糊匹配：difflib 相似度。对所有别名计算相似度，取最高的且 > cutoff 的。"""
    all_aliases: list[tuple[str, str]] = []  # [(alias, canonical_key), ...]
    for schema in CANONICAL_COLUMNS:
        for alias in schema["aliases"]:
            all_aliases.append((alias, schema["key"]))

    # 收集所有别名，一次性模糊匹配
    alias_texts = [a for a, _ in all_aliases]
    matches = difflib.get_close_matches(col_name, alias_texts, n=1, cutoff=cutoff)

    if matches:
        best_alias = matches[0]
        # 找到对应的 canonical key
        for alias, key in all_aliases:
            if alias == best_alias:
                return key
    return None


def validate_mappings(mappings: dict[str, Optional[str]]) -> dict:
    """校验映射结果，返回缺失的必填字段和统计信息。

    Returns:
        {
            "matched": {规范列名: 原始列名, ...},
            "unmatched": [原始列名, ...],
            "missing_required": [规范列名, ...],
            "canonical_to_original": {规范列名: 原始列名, ...},
        }
    """
    matched = {}
    canonical_to_original = {}
    unmatched = []

    for original, canonical in mappings.items():
        if canonical:
            matched[canonical] = original
            canonical_to_original[canonical] = original
        else:
            unmatched.append(original)

    # 检查必填字段
    required_keys = [s["key"] for s in CANONICAL_COLUMNS if s["required"]]
    missing_required = [k for k in required_keys if k not in matched]

    return {
        "matched": matched,
        "unmatched": unmatched,
        "missing_required": missing_required,
        "canonical_to_original": canonical_to_original,
    }


def get_required_columns() -> list[str]:
    """返回所有必填字段的 key 列表"""
    return [s["key"] for s in CANONICAL_COLUMNS if s["required"]]


def get_all_canonical_keys() -> list[str]:
    """返回所有规范列名"""
    return [s["key"] for s in CANONICAL_COLUMNS]


def get_aliases_for_key(key: str) -> list[str]:
    """获取某规范列名的所有别名"""
    for schema in CANONICAL_COLUMNS:
        if schema["key"] == key:
            return schema["aliases"]
    return []
