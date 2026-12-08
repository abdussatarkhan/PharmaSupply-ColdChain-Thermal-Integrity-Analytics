"""Integration, edge-case, and packaging tests for analytics engine and SQL assets."""

import csv
import glob
import os
import re
import tomllib
from src.analytics_engine import AnalyticsEngine
from src.data_generator import generate_telemetry_dataset

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_empty_dataset_returns_empty_summary(tmp_path):
    csv_path = tmp_path / "empty.csv"
    # Extract exact headers by generating 1 record first, then keeping header only
    seed_csv = tmp_path / "seed.csv"
    generate_telemetry_dataset(str(seed_csv), num_records=1, seed=1)
    with open(seed_csv, encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(header)

    engine = AnalyticsEngine(str(csv_path))
    assert engine.records == []
    assert engine.compute_summary_statistics() == {}


def test_deterministic_generation_and_grouping(tmp_path):
    p1 = tmp_path / "run1.csv"
    p2 = tmp_path / "run2.csv"
    generate_telemetry_dataset(str(p1), num_records=60, seed=99)
    generate_telemetry_dataset(str(p2), num_records=60, seed=99)
    assert p1.read_text(encoding="utf-8") == p2.read_text(encoding="utf-8")

    engine = AnalyticsEngine(str(p1))
    stats = engine.compute_summary_statistics()
    assert stats["record_count"] == 60
    assert stats["min"] <= stats["median"] <= stats["p95"] <= stats["p99"] <= stats["max"]
    assert engine.detect_statistical_anomalies(z_threshold=100.0) == []
    grouped = engine.group_by_entity()
    assert sum(v["count"] for v in grouped.values()) == 60


def test_sql_and_packaging_assets():
    sql_files = sorted(glob.glob(os.path.join(REPO_ROOT, "sql", "*.sql")))
    assert sql_files
    for sql_file in sql_files:
        content = open(sql_file, encoding="utf-8", errors="replace").read().strip()
        assert content.count("(") == content.count(")"), f"Unbalanced parens in {sql_file}"
        upper = content.upper()
        assert re.search(r"\b(CREATE|SELECT|WITH)\b", upper)

    pyproject = os.path.join(REPO_ROOT, "pyproject.toml")
    with open(pyproject, "rb") as f:
        parsed = tomllib.load(f)
    assert "project" in parsed

    dashboard = os.path.join(REPO_ROOT, "dashboard.html")
    if os.path.isfile(dashboard):
        html = open(dashboard, encoding="utf-8", errors="replace").read().lower()
        assert "<html" in html and "</html>" in html
