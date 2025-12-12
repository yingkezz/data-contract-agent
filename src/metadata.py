"""
Metadata module for Data Contract Agent.
Manages downstream dependency information and auto-discovery.
"""

from typing import List, Optional
from dataclasses import dataclass


@dataclass
class Dependency:
    """Represents a downstream dependency."""
    name: str
    type: str  # 'view', 'table', 'report', 'dashboard'
    depends_on: List[str]  # List of upstream table names
    owner: str
    sql_definition: Optional[str] = None
    description: str = ""


# In-memory dependency registry
DEPENDENCY_REGISTRY: dict[str, Dependency] = {}


def register_dependency(dependency: Dependency) -> None:
    """Register a new downstream dependency."""
    DEPENDENCY_REGISTRY[dependency.name] = dependency


def get_all_dependencies() -> List[Dependency]:
    """Get all registered dependencies."""
    return list(DEPENDENCY_REGISTRY.values())


def find_impacted_dependencies(upstream_table: str) -> List[Dependency]:
    """
    Find all downstream dependencies that depend on a given upstream table.
    This is the core function for identifying what breaks when schema changes.
    """
    impacted = []
    for dep in DEPENDENCY_REGISTRY.values():
        if upstream_table in dep.depends_on:
            impacted.append(dep)
    return impacted


def auto_discover_all_view_dependencies() -> int:
    """
    Automatically discover all view dependencies from database (no naming convention required).
    
    Uses PostgreSQL system tables (pg_depend) to analyze dependency relationships.
    Works with any table/view names!
    """
    from src.db import get_connection
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Query PostgreSQL dependency tracking system tables
        query = """
            SELECT DISTINCT
                dependent_view.relname AS view_name,
                pg_get_viewdef(dependent_view.oid) AS view_definition,
                source_table.relname AS depends_on_table
            FROM pg_depend
            JOIN pg_rewrite ON pg_depend.objid = pg_rewrite.oid
            JOIN pg_class as dependent_view ON pg_rewrite.ev_class = dependent_view.oid
            JOIN pg_class as source_table ON pg_depend.refobjid = source_table.oid
            JOIN pg_namespace dependent_ns ON dependent_ns.oid = dependent_view.relnamespace
            JOIN pg_namespace source_ns ON source_ns.oid = source_table.relnamespace
            WHERE dependent_view.relkind = 'v'  -- Views only
              AND source_table.relkind = 'r'    -- Depends on tables (not other views)
              AND dependent_ns.nspname = 'public'
              AND source_ns.nspname = 'public'
              AND dependent_view.relname NOT LIKE 'pg_%'  -- Exclude system views
            ORDER BY view_name, depends_on_table;
        """
        
        cursor.execute(query)
        rows = cursor.fetchall()
        
        # Group by view name
        view_deps = {}
        for view_name, view_def, table_name in rows:
            if view_name not in view_deps:
                view_deps[view_name] = {
                    'definition': view_def,
                    'depends_on': set()
                }
            view_deps[view_name]['depends_on'].add(table_name)
        
        cursor.close()
    
    # Register all discovered dependencies
    for view_name, info in view_deps.items():
        register_dependency(Dependency(
            name=view_name,
            type="view",
            depends_on=list(info['depends_on']),
            owner="auto-discovered",
            description="Auto-discovered from database metadata",
            sql_definition=info['definition']
        ))
    
    # Log discovered dependencies (optional, can be commented out for production)
    if view_deps:
        from rich.console import Console
        console = Console()
        console.print(f"\n[green]Auto-discovered {len(view_deps)} views with their dependencies:[/green]")
        for view_name, info in view_deps.items():
            deps = ', '.join(sorted(info['depends_on']))
            console.print(f"   - [cyan]{view_name}[/cyan] depends on: [{deps}]")
    
    return len(view_deps)
