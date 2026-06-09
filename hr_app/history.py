"""历史记录管理 — 保存/加载/删除分析记录"""

import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from .pipeline import PipelineResult

# 历史记录存储目录
HISTORY_DIR = Path(__file__).parent / "history"


def _ensure_dir() -> None:
    """确保历史目录存在"""
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def save_to_history(
    df: pd.DataFrame,
    pipeline_result: PipelineResult,
    file_name: str,
    raw_file_bytes: Optional[bytes] = None,
) -> str:
    """保存当前分析结果到历史记录。

    Args:
        df: 处理后的 DataFrame
        pipeline_result: 管线处理结果
        file_name: 原始上传文件名
        raw_file_bytes: 原始文件字节（可选，保存后可支持重新处理）

    Returns:
        record_id: 历史记录 ID
    """
    _ensure_dir()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = file_name.rsplit(".", 1)[0].replace(" ", "_")[:50]
    record_id = f"{ts}_{safe_name}"
    record_dir = HISTORY_DIR / record_id
    record_dir.mkdir(parents=True, exist_ok=True)

    # ── 保存 DataFrame ──
    try:
        df.to_parquet(record_dir / "data.parquet", index=False)
    except Exception:
        # parquet 可能因列名特殊字符失败，兜底用 pickle
        df.to_pickle(record_dir / "data.pkl")

    # ── 保存元数据 ──
    # 将 mapped_columns 中的 None 转为 "_UNMAPPED_" 以便 JSON 序列化
    clean_mappings = {}
    for k, v in pipeline_result.mapped_columns.items():
        clean_mappings[str(k)] = v if v is not None else "_UNMAPPED_"

    metadata = {
        "id": record_id,
        "file_name": file_name,
        "created_at": datetime.now().isoformat(),
        "row_count": len(df),
        "col_count": len(df.columns),
        "columns": list(df.columns),
        "raw_column_count": pipeline_result.raw_column_count,
        "mapped_columns": clean_mappings,
        "canonical_to_original": {
            str(k): str(v)
            for k, v in pipeline_result.canonical_to_original.items()
        },
        "unmapped_columns": [str(c) for c in pipeline_result.unmapped_columns],
        "missing_required": pipeline_result.missing_required,
        "audit_log": pipeline_result.audit_log,
        "business_kpi_columns": pipeline_result.business_kpi_columns,
        "row_count_before": pipeline_result.row_count_before,
        "row_count_after": pipeline_result.row_count_after,
    }
    with open(record_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    # ── 保存原始文件（可选） ──
    if raw_file_bytes:
        ext = file_name.rsplit(".", 1)[-1].lower() if "." in file_name else "xlsx"
        (record_dir / f"raw_upload.{ext}").write_bytes(raw_file_bytes)

    return record_id


def list_history() -> list[dict]:
    """列出所有历史记录，按时间倒序。

    Returns:
        [{id, file_name, created_at, row_count, col_count, columns, audit_log, ...}]
    """
    _ensure_dir()
    records = []

    for record_dir in sorted(HISTORY_DIR.iterdir(), reverse=True):
        if not record_dir.is_dir():
            continue
        meta_path = record_dir / "metadata.json"
        if not meta_path.exists():
            continue
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            meta["id"] = record_dir.name  # 确保 id 正确
            records.append(meta)
        except Exception:
            continue

    return records


def load_history(record_id: str) -> tuple[Optional[pd.DataFrame], Optional[PipelineResult]]:
    """加载历史记录。

    Args:
        record_id: 历史记录 ID

    Returns:
        (df, pipeline_result) 或 (None, None) 如果加载失败
    """
    record_dir = HISTORY_DIR / record_id
    if not record_dir.exists():
        return None, None

    # ── 加载 DataFrame ──
    df = None
    for fname in ["data.parquet", "data.pkl"]:
        fp = record_dir / fname
        if fp.exists():
            try:
                if fname.endswith(".parquet"):
                    df = pd.read_parquet(fp)
                else:
                    df = pd.read_pickle(fp)
                break
            except Exception:
                continue

    if df is None:
        return None, None

    # ── 加载元数据 ──
    meta_path = record_dir / "metadata.json"
    if not meta_path.exists():
        return df, None

    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    # ── 重建 PipelineResult ──
    clean_mappings = meta.get("mapped_columns", {})
    # 还原 "_UNMAPPED_" → None
    mapped_columns = {
        k: (v if v != "_UNMAPPED_" else None) for k, v in clean_mappings.items()
    }

    result = PipelineResult(
        df=df,
        raw_column_count=meta.get("raw_column_count", len(df.columns)),
        mapped_columns=mapped_columns,
        canonical_to_original=meta.get("canonical_to_original", {}),
        unmapped_columns=meta.get("unmapped_columns", []),
        missing_required=meta.get("missing_required", []),
        audit_log=meta.get("audit_log", []),
        business_kpi_columns=meta.get("business_kpi_columns", []),
        row_count_before=meta.get("row_count_before", len(df)),
        row_count_after=meta.get("row_count_after", len(df)),
    )

    return df, result


def load_raw_file(record_id: str) -> tuple[Optional[bytes], Optional[str]]:
    """加载历史记录中的原始上传文件。

    Returns:
        (file_bytes, file_name) 或 (None, None)
    """
    record_dir = HISTORY_DIR / record_id
    if not record_dir.exists():
        return None, None

    # 查找 raw_upload.* 文件
    for fp in record_dir.glob("raw_upload.*"):
        try:
            return fp.read_bytes(), fp.name
        except Exception:
            return None, None

    return None, None


def get_history_dir(record_id: str) -> Optional[Path]:
    """获取历史记录的目录路径，用于直接读写文件。"""
    p = HISTORY_DIR / record_id
    return p if p.exists() else None


def delete_history(record_id: str) -> bool:
    """删除一条历史记录。

    Returns:
        True 如果删除成功
    """
    record_dir = HISTORY_DIR / record_id
    if record_dir.exists():
        shutil.rmtree(record_dir)
        return True
    return False


def delete_all_history() -> int:
    """删除所有历史记录，返回删除条数。"""
    _ensure_dir()
    count = 0
    for d in HISTORY_DIR.iterdir():
        if d.is_dir():
            shutil.rmtree(d)
            count += 1
    return count
