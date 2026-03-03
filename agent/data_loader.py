"""
data_loader.py
--------------
Handles loading tabular data from various file formats (CSV, TXT, Excel).
Supports filtering by factory code (e.g. TY, GL).

Config file format (config/db_config.txt):
    Each line: <FACTORY_CODE> <FILE_PATH>
    Example:
        TY  data/TY_production.csv
        GL  data/GL_production.xlsx
"""

import os
import pandas as pd
from pathlib import Path
from typing import Optional

CONFIG_PATH = Path(__file__).parent.parent / "config" / "db_config.txt"


def load_factory_map(config_path: Path = CONFIG_PATH) -> dict[str, str]:
    """Parse config file and return {factory_code: file_path} mapping."""
    factory_map: dict[str, str] = {}
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) == 2:
                factory_map[parts[0].upper()] = parts[1].strip()
    return factory_map


def load_data(factory_code: str, config_path: Path = CONFIG_PATH) -> pd.DataFrame:
    """
    Load data for a given factory code.

    Args:
        factory_code: e.g. "TY", "GL"
        config_path: path to config file

    Returns:
        pandas DataFrame with the factory data
    """
    factory_map = load_factory_map(config_path)
    code = factory_code.upper()

    if code not in factory_map:
        available = ", ".join(sorted(factory_map.keys()))
        raise ValueError(
            f"Factory '{code}' not found in config. Available: {available}"
        )

    file_path = Path(factory_map[code])
    # Resolve relative paths from project root
    if not file_path.is_absolute():
        file_path = config_path.parent.parent / file_path

    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(file_path, encoding="utf-8-sig")
    elif suffix == ".txt":
        # Try common delimiters: tab, comma, semicolon
        df = pd.read_csv(file_path, sep=None, engine="python", encoding="utf-8-sig")
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    else:
        raise ValueError(f"Unsupported file format: {suffix}")

    return df


def describe_columns(df: pd.DataFrame) -> str:
    """Return a human-readable column summary."""
    lines = [f"Total rows: {len(df)}", f"Total columns: {len(df.columns)}", ""]
    lines.append("Columns:")
    for col in df.columns:
        dtype = str(df[col].dtype)
        n_null = df[col].isna().sum()
        if pd.api.types.is_numeric_dtype(df[col]):
            lines.append(
                f"  [{dtype}] {col} — "
                f"min={df[col].min():.3g}, max={df[col].max():.3g}, "
                f"mean={df[col].mean():.3g}, nulls={n_null}"
            )
        else:
            n_unique = df[col].nunique()
            lines.append(
                f"  [{dtype}] {col} — unique={n_unique}, nulls={n_null}"
            )
    return "\n".join(lines)
