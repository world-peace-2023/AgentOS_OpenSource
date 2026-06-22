"""Conservative SQL guard for Text2SQL.

This module intentionally avoids optional parser dependencies. It is not a
replacement for read-only database accounts, but it gives the application a
strong engineering-level safety gate before any SQL is executed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class SQLGuardResult:
    allowed: bool
    normalized_sql: str
    reasons: List[str] = field(default_factory=list)
    risk_level: str = "low"


class SQLGuard:
    WRITE_KEYWORDS = {
        "insert", "update", "delete", "drop", "truncate", "create", "alter",
        "grant", "revoke", "merge", "replace", "upsert", "call", "exec",
        "execute", "comment", "rename", "vacuum", "analyze", "copy",
        "attach", "detach",
    }
    DANGEROUS_PHRASES = {
        "into outfile", "into dumpfile", "load data", "load_file", "xp_cmdshell",
        "sp_executesql", "pg_sleep", "benchmark", "sleep(", "shutdown",
        "lock table", "unlock tables", "for update", "set global",
        "set session", "information_schema.processlist",
    }
    SYSTEM_SCHEMAS = {
        "information_schema", "mysql", "performance_schema", "sys",
        "pg_catalog", "pg_toast",
    }

    @classmethod
    def validate(cls, sql: str) -> SQLGuardResult:
        stripped = cls.strip_comments(sql or "")
        normalized = cls.normalize(stripped)
        reasons: List[str] = []

        if not normalized:
            reasons.append("SQL 为空")
        if cls.has_stacked_statements(normalized):
            reasons.append("禁止多语句或堆叠 SQL")
        if not cls.starts_with_readonly(normalized):
            reasons.append("仅允许 SELECT 或只读 WITH 查询")

        lowered = normalized.lower()
        scan_sql = cls.blank_string_literals(lowered)
        for keyword in sorted(cls.WRITE_KEYWORDS):
            if re.search(rf"\b{re.escape(keyword)}\b", scan_sql):
                reasons.append(f"禁止关键字: {keyword}")

        for phrase in sorted(cls.DANGEROUS_PHRASES):
            if phrase in scan_sql:
                reasons.append(f"禁止危险表达式: {phrase}")

        for schema in sorted(cls.SYSTEM_SCHEMAS):
            if re.search(rf"\b{re.escape(schema)}\s*\.", scan_sql):
                reasons.append(f"禁止访问系统 schema: {schema}")

        if lowered.startswith("with") and cls._cte_contains_write_keyword(scan_sql):
            reasons.append("WITH 查询中包含写操作关键字")

        allowed = not reasons
        return SQLGuardResult(
            allowed=allowed,
            normalized_sql=normalized.rstrip("; \t\r\n"),
            reasons=reasons,
            risk_level="low" if allowed else "high",
        )

    @staticmethod
    def strip_comments(sql: str) -> str:
        sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
        sql = re.sub(r"--.*?$", " ", sql, flags=re.M)
        return sql.strip()

    @staticmethod
    def normalize(sql: str) -> str:
        return re.sub(r"\s+", " ", sql or "").strip()

    @staticmethod
    def blank_string_literals(sql: str) -> str:
        chars = []
        in_single = False
        in_double = False
        escaped = False
        for char in sql:
            if escaped:
                chars.append(" " if (in_single or in_double) else char)
                escaped = False
                continue
            if char == "\\":
                chars.append(" " if (in_single or in_double) else char)
                escaped = True
                continue
            if char == "'" and not in_double:
                in_single = not in_single
                chars.append(" ")
                continue
            if char == '"' and not in_single:
                in_double = not in_double
                chars.append(" ")
                continue
            chars.append(" " if (in_single or in_double) else char)
        return "".join(chars)

    @staticmethod
    def starts_with_readonly(sql: str) -> bool:
        lowered = sql.lower().lstrip()
        return lowered.startswith("select ") or lowered == "select" or lowered.startswith("with ")

    @staticmethod
    def has_stacked_statements(sql: str) -> bool:
        in_single = False
        in_double = False
        escaped = False
        semicolon_count = 0
        for char in sql:
            if escaped:
                escaped = False
                continue
            if char == "\\":
                escaped = True
                continue
            if char == "'" and not in_double:
                in_single = not in_single
                continue
            if char == '"' and not in_single:
                in_double = not in_double
                continue
            if char == ";" and not in_single and not in_double:
                semicolon_count += 1
        if semicolon_count == 0:
            return False
        return not sql.rstrip().endswith(";") or semicolon_count > 1

    @classmethod
    def _cte_contains_write_keyword(cls, lowered_sql: str) -> bool:
        # A conservative scan is fine here: Text2SQL should not need writable CTEs.
        return any(re.search(rf"\b{re.escape(keyword)}\b", lowered_sql) for keyword in cls.WRITE_KEYWORDS)


def add_limit(sql: str, db_type: str, limit: int) -> str:
    """Add a row limit when the query does not already contain one."""
    clean_sql = sql.rstrip("; \t\n\r")
    lowered = clean_sql.lower()
    if limit <= 0 or re.search(r"\blimit\s+\d+\b", lowered) or re.search(r"\btop\s+\d+\b", lowered):
        return clean_sql

    db = (db_type or "").lower()
    if db in ("mysql", "postgresql", "pg", "sqlite", "dm"):
        return f"{clean_sql} LIMIT {limit}"
    if db in ("mssql", "sqlserver"):
        return re.sub(r"^\s*select", f"SELECT TOP {limit}", clean_sql, count=1, flags=re.I)
    if db == "oracle":
        return f"SELECT * FROM ({clean_sql}) WHERE ROWNUM <= {limit}"
    return clean_sql
