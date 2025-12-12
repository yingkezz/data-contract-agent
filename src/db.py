"""
Database module for Data Contract Agent.
Handles PostgreSQL connections and query execution.
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from typing import List, Dict, Any, Optional

from src.config import db_config


@contextmanager
def get_connection():
    """Context manager for database connections."""
    conn = psycopg2.connect(
        host=db_config.host,
        port=db_config.port,
        dbname=db_config.name,
        user=db_config.user,
        password=db_config.password
    )
    try:
        yield conn
    finally:
        conn.close()


def execute_query(query: str, params: tuple = None) -> List[Dict[str, Any]]:
    """Execute a SELECT query and return results as list of dicts."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            return [dict(row) for row in cur.fetchall()]


def execute_command(command: str, params: tuple = None) -> bool:
    """Execute a DDL/DML command (CREATE, ALTER, INSERT, etc.)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(command, params)
            conn.commit()
            return True


def get_current_schema(table_name: str) -> List[Dict[str, Any]]:
    """Get current column information for a table."""
    query = """
        SELECT 
            column_name,
            data_type,
            is_nullable,
            column_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
            AND table_name = %s
        ORDER BY ordinal_position
    """
    return execute_query(query, (table_name,))


def get_all_upstream_tables() -> List[str]:
    """
    Get all upstream table names to monitor.
    Scans all base tables in the public schema (excluding system tables).
    """
    query = """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
            AND table_name NOT LIKE 'pg_%'
        ORDER BY table_name
    """
    results = execute_query(query)
    return [r['table_name'] for r in results]


def get_all_downstream_views() -> List[str]:
    """
    Get all downstream view names to monitor.
    Scans all views in the public schema (excluding system views).
    """
    query = """
        SELECT table_name
        FROM information_schema.views
        WHERE table_schema = 'public'
            AND table_name NOT LIKE 'pg_%'
        ORDER BY table_name
    """
    results = execute_query(query)
    return [r['table_name'] for r in results]


def get_view_definition(view_name: str) -> Optional[str]:
    """Get the SQL definition of a view."""
    query = """
        SELECT definition
        FROM pg_views
        WHERE schemaname = 'public'
            AND viewname = %s
    """
    results = execute_query(query, (view_name,))
    if results:
        return results[0]['definition']
    return None


def test_view(view_name: str) -> Dict[str, Any]:
    """Test if a view is queryable and return status."""
    try:
        query = f'SELECT * FROM {view_name} LIMIT 1'
        execute_query(query)
        return {"view": view_name, "status": "ok", "error": None}
    except Exception as e:
        return {"view": view_name, "status": "broken", "error": str(e)}


def apply_fix(sql: str) -> Dict[str, Any]:
    """Apply a SQL fix and return the result."""
    try:
        execute_command(sql)
        return {"status": "success", "sql": sql, "error": None}
    except Exception as e:
        return {"status": "failed", "sql": sql, "error": str(e)}

