"""Load and validate the four input CSVs used by the opportunity engine."""
from __future__ import annotations
import csv
from pathlib import Path
from typing import Any

REQUIRED = {"customers": "customer_id", "products": "product_id",
            "entitlements": "customer_id", "transactions": "customer_id"}

def _read(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Required dataset not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        return [{k: (v.strip() if isinstance(v, str) else v) for k, v in row.items()} for row in csv.DictReader(f)]

def load_datasets(data_dir: str | Path = "data") -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    root = Path(data_dir)
    datasets = {name: _read(root / f"{name}.csv") for name in REQUIRED}
    report: dict[str, Any] = {"data_dir": str(root), "tables": {}, "errors": [], "warnings": []}
    for name, rows in datasets.items():
        columns = list(rows[0]) if rows else []
        missing_counts = {c: sum(not (r.get(c) or "").strip() for r in rows) for c in columns}
        keys = [tuple(sorted(r.items())) for r in rows]
        report["tables"][name] = {"rows": len(rows), "columns": columns,
            "missing_values": {k: v for k, v in missing_counts.items() if v},
            "duplicate_records": len(keys) - len(set(keys))}
        if REQUIRED[name] not in columns:
            report["errors"].append(f"{name}.csv is missing required column {REQUIRED[name]}")
    if report["errors"]:
        raise ValueError("Dataset validation failed: " + "; ".join(report["errors"]))
    customer_ids = {r["customer_id"] for r in datasets["customers"] if r.get("customer_id")}
    product_ids = {r["product_id"] for r in datasets["products"] if r.get("product_id")}
    for table in ("entitlements", "transactions"):
        unknown = sorted({r.get("customer_id", "") for r in datasets[table]} - customer_ids - {""})
        if unknown: report["warnings"].append(f"{table}: {len(unknown)} unknown customer IDs")
    for table in ("entitlements", "transactions"):
        unknown = sorted({r.get("product_id", "") for r in datasets[table]} - product_ids - {""})
        if unknown: report["warnings"].append(f"{table}: {len(unknown)} unknown product IDs")
    return datasets, report
