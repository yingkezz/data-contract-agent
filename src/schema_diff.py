"""
Schema Diff module for Data Contract Agent.
Detects changes in upstream table schemas.
"""

import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from src.db import execute_query, execute_command, get_current_schema


@dataclass
class SchemaChange:
    """Represents a schema change detected in a table."""
    table_name: str
    change_type: str  # 'column_added', 'column_removed', 'column_renamed', 'type_changed'
    old_value: Optional[Dict[str, Any]]
    new_value: Optional[Dict[str, Any]]
    description: str


def get_stored_schema(table_name: str) -> Optional[List[Dict[str, Any]]]:
    """Get the most recently stored schema snapshot for a table."""
    query = """
        SELECT column_info
        FROM schema_history
        WHERE table_name = %s
        ORDER BY captured_at DESC
        LIMIT 1
    """
    results = execute_query(query, (table_name,))
    if results:
        return results[0]['column_info']
    return None


def save_schema_snapshot(table_name: str, column_info: List[Dict[str, Any]]) -> None:
    """Save current schema snapshot to history."""
    query = """
        INSERT INTO schema_history (table_name, column_info)
        VALUES (%s, %s)
    """
    execute_command(query, (table_name, json.dumps(column_info)))


def detect_schema_changes(table_name: str) -> List[SchemaChange]:
    """
    Compare current schema with stored schema and detect changes.
    Returns a list of SchemaChange objects describing the differences.
    """
    changes: List[SchemaChange] = []
    
    # Get stored (old) and current (new) schemas
    old_schema = get_stored_schema(table_name)
    new_schema = get_current_schema(table_name)
    
    if old_schema is None:
        # First time seeing this table, save snapshot and return
        save_schema_snapshot(table_name, new_schema)
        return changes
    
    # Build lookup dicts
    old_columns = {col['column_name']: col for col in old_schema}
    new_columns = {col['column_name']: col for col in new_schema}
    
    old_names = set(old_columns.keys())
    new_names = set(new_columns.keys())
    
    # Detect removed columns
    for removed in old_names - new_names:
        changes.append(SchemaChange(
            table_name=table_name,
            change_type='column_removed',
            old_value=old_columns[removed],
            new_value=None,
            description=f"Column '{removed}' was removed from table '{table_name}'"
        ))
    
    # Detect added columns
    for added in new_names - old_names:
        changes.append(SchemaChange(
            table_name=table_name,
            change_type='column_added',
            old_value=None,
            new_value=new_columns[added],
            description=f"Column '{added}' was added to table '{table_name}'"
        ))
    
    # Detect type changes for existing columns
    for col_name in old_names & new_names:
        old_col = old_columns[col_name]
        new_col = new_columns[col_name]
        
        if old_col['data_type'] != new_col['data_type']:
            changes.append(SchemaChange(
                table_name=table_name,
                change_type='type_changed',
                old_value=old_col,
                new_value=new_col,
                description=f"Column '{col_name}' type changed from '{old_col['data_type']}' to '{new_col['data_type']}'"
            ))
    
    # Detect potential renames (removed + added with same type)
    removed_cols = [c for c in changes if c.change_type == 'column_removed']
    added_cols = [c for c in changes if c.change_type == 'column_added']
    
    for removed in removed_cols:
        for added in added_cols:
            if (removed.old_value['data_type'] == added.new_value['data_type']):
                # Likely a rename - update the change description
                removed.change_type = 'column_renamed'
                removed.new_value = added.new_value
                removed.description = (
                    f"Column '{removed.old_value['column_name']}' appears to be "
                    f"renamed to '{added.new_value['column_name']}' in table '{table_name}'"
                )
                # Remove the 'added' change since it's part of rename
                changes.remove(added)
                break
    
    return changes


def update_schema_snapshot(table_name: str) -> None:
    """Update the stored schema snapshot with current schema."""
    current_schema = get_current_schema(table_name)
    save_schema_snapshot(table_name, current_schema)


def get_schema_diff_summary(changes: List[SchemaChange]) -> str:
    """Generate a human-readable summary of schema changes."""
    if not changes:
        return "No schema changes detected."
    
    lines = ["Schema Changes Detected:", "=" * 40]
    for change in changes:
        lines.append(f"  - {change.description}")
    
    return "\n".join(lines)

