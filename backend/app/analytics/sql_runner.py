"""
SQL Analytics Runner.

Loads documented analytical queries from sql/*.sql, executes them safely via
SQLAlchemy, and returns structured records with execution timing.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import time
from typing import Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.config.logging_config import get_logger
from app.config.settings import PROJECT_ROOT

logger = get_logger("sql_runner")

SQL_DIR = PROJECT_ROOT / "sql"
QUERY_HEADER_PATTERN = re.compile(r"^--\s*(Q\d+)\.\s*(.+)$", re.MULTILINE)


@dataclass
class AnalyticalQuerySpec:
    """Metadata and SQL text for one named query in sql/*.sql."""

    query_id: str
    title: str
    business_question: str
    source_file: str
    sql: str


def load_sql_catalog(sql_dir: Optional[Path] = None) -> Dict[str, AnalyticalQuerySpec]:
    """Parse all .sql files in `sql_dir` into a dictionary keyed by query_id (e.g., 'Q1')."""
    target_dir = sql_dir or SQL_DIR
    catalog: Dict[str, AnalyticalQuerySpec] = {}

    for sql_file in sorted(target_dir.glob("*.sql")):
        content = sql_file.read_text(encoding="utf-8")
        matches = list(QUERY_HEADER_PATTERN.finditer(content))
        for idx, match in enumerate(matches):
            qid = match.group(1).strip()
            title = match.group(2).strip()
            start = match.start()
            end = matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
            block = content[start:end].strip()

            # Extract business question comment if present
            bq_lines: List[str] = []
            capture = False
            sql_lines: List[str] = []
            for line in block.splitlines():
                stripped = line.strip()
                if stripped.startswith("-- Business Question:"):
                    capture = True
                    bq_lines.append(stripped.replace("-- Business Question:", "").strip())
                elif capture and stripped.startswith("--") and not stripped.startswith("-- ---"):
                    bq_lines.append(stripped.lstrip("- ").strip())
                elif not stripped.startswith("--"):
                    capture = False
                    sql_lines.append(line)
                else:
                    if not stripped.startswith("-- ---"):
                        capture = False

            sql_body = "\n".join(sql_lines).strip()
            catalog[qid] = AnalyticalQuerySpec(
                query_id=qid,
                title=title,
                business_question=" ".join(bq_lines).strip(),
                source_file=sql_file.name,
                sql=sql_body,
            )

    return catalog


def execute_named_query(engine: Engine, query_id: str, sql_dir: Optional[Path] = None) -> dict:
    """Execute a named analytical query from the SQL catalog and return rows + timing."""
    catalog = load_sql_catalog(sql_dir)
    if query_id not in catalog:
        raise KeyError(f"Unknown analytical query ID: {query_id}")

    spec = catalog[query_id]
    t0 = time.perf_counter()
    with engine.connect() as conn:
        result = conn.execute(text(spec.sql))
        columns = list(result.keys())
        rows = [dict(zip(columns, row)) for row in result.fetchall()]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    logger.info("Executed %s (%s) in %.2f ms (%d rows)", query_id, spec.title, elapsed_ms, len(rows))
    return {
        "query_id": spec.query_id,
        "title": spec.title,
        "business_question": spec.business_question,
        "source_file": spec.source_file,
        "execution_time_ms": elapsed_ms,
        "row_count": len(rows),
        "rows": rows,
    }
