"""
Web Dashboard for Data Contract Agent.
Provides a visual interface to monitor and manage schema changes.
"""

import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

from src.config import db_config, gemini_config, agent_config
from src.db import (
    get_all_upstream_tables,
    get_all_downstream_views,
    get_current_schema,
    get_view_definition,
    test_view,
    execute_query,
    execute_command,
    apply_fix
)
from src.schema_diff import (
    detect_schema_changes,
    get_stored_schema,
    update_schema_snapshot,
    get_schema_diff_summary
)
from src.metadata import (
    find_impacted_dependencies,
    get_all_dependencies,
    auto_discover_all_view_dependencies
)
from src.llm import generate_fix_sql


# Initialize FastAPI app
app = FastAPI(
    title="Data Contract Agent",
    description="Self-healing data pipeline dashboard",
    version="1.0.0"
)

# Setup templates and static files
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# Mount static files if directory exists
static_dir = BASE_DIR / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# Store for agent run history (in-memory for demo)
agent_history: List[Dict[str, Any]] = []


@app.on_event("startup")
async def startup_event():
    """Initialize dependencies on startup."""
    auto_discover_all_view_dependencies()


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    # Get upstream tables
    upstream_tables = get_all_upstream_tables()
    
    # Get downstream views with status
    views = get_all_downstream_views()
    view_status = []
    for view in views:
        result = test_view(view)
        view_status.append({
            "name": view,
            "status": result["status"],
            "error": result.get("error")
        })
    
    # Get pending changes
    pending_changes = []
    for table in upstream_tables:
        changes = detect_schema_changes(table)
        if changes:
            for change in changes:
                pending_changes.append({
                    "table": table,
                    "type": change.change_type,
                    "description": change.description
                })
    
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "upstream_tables": upstream_tables,
        "view_status": view_status,
        "pending_changes": pending_changes,
        "agent_history": agent_history[-10:],  # Last 10 runs
        "config": {
            "db_host": db_config.host,
            "db_name": db_config.name,
            "model": gemini_config.model,
            "mode": agent_config.mode
        }
    })


@app.get("/sql-editor", response_class=HTMLResponse)
async def sql_editor(request: Request):
    """SQL Editor page with AI-powered fix suggestions."""
    return templates.TemplateResponse("sql_editor.html", {
        "request": request
    })


@app.get("/api/status")
async def get_status():
    """Get overall system status."""
    upstream_tables = get_all_upstream_tables()
    views = get_all_downstream_views()
    
    broken_views = []
    for view in views:
        result = test_view(view)
        if result["status"] != "ok":
            broken_views.append(view)
    
    pending_changes = 0
    for table in upstream_tables:
        changes = detect_schema_changes(table)
        pending_changes += len(changes)
    
    return {
        "status": "healthy" if not broken_views else "degraded",
        "upstream_tables": len(upstream_tables),
        "downstream_views": len(views),
        "broken_views": len(broken_views),
        "pending_changes": pending_changes,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/tables")
async def list_tables():
    """List all upstream tables with their schemas."""
    tables = get_all_upstream_tables()
    result = []
    
    for table in tables:
        schema = get_current_schema(table)
        stored_schema = get_stored_schema(table)
        changes = detect_schema_changes(table)
        
        result.append({
            "name": table,
            "columns": schema,
            "has_changes": len(changes) > 0,
            "changes": [c.description for c in changes]
        })
    
    return {"tables": result}


@app.get("/api/tables/{table_name}")
async def get_table_details(table_name: str):
    """Get detailed information about a specific table."""
    schema = get_current_schema(table_name)
    if not schema:
        raise HTTPException(status_code=404, detail=f"Table {table_name} not found")
    
    stored_schema = get_stored_schema(table_name)
    changes = detect_schema_changes(table_name)
    impacted = find_impacted_dependencies(table_name)
    
    return {
        "name": table_name,
        "current_schema": schema,
        "stored_schema": stored_schema,
        "changes": [{"type": c.change_type, "description": c.description} for c in changes],
        "impacted_views": [d.name for d in impacted]
    }


@app.get("/api/views")
async def list_views():
    """List all downstream views with their status."""
    views = get_all_downstream_views()
    result = []
    
    for view in views:
        test_result = test_view(view)
        definition = get_view_definition(view)
        
        result.append({
            "name": view,
            "status": test_result["status"],
            "error": test_result.get("error"),
            "definition": definition
        })
    
    return {"views": result}


@app.get("/api/views/{view_name}")
async def get_view_details(view_name: str):
    """Get detailed information about a specific view."""
    definition = get_view_definition(view_name)
    if not definition:
        raise HTTPException(status_code=404, detail=f"View {view_name} not found")
    
    test_result = test_view(view_name)
    
    return {
        "name": view_name,
        "definition": definition,
        "status": test_result["status"],
        "error": test_result.get("error")
    }


@app.post("/api/views/{view_name}/generate-fix")
async def generate_view_fix(view_name: str):
    """Generate a fix for a broken view using LLM."""
    # Get view definition
    definition = get_view_definition(view_name)
    if not definition:
        raise HTTPException(status_code=404, detail=f"View {view_name} not found")
    
    # Test if actually broken
    test_result = test_view(view_name)
    if test_result["status"] == "ok":
        return {"status": "not_needed", "message": "View is working correctly"}
    
    # Find relevant schema changes
    upstream_tables = get_all_upstream_tables()
    relevant_changes = []
    
    for table in upstream_tables:
        deps = find_impacted_dependencies(table)
        if any(d.name == view_name for d in deps):
            changes = detect_schema_changes(table)
            relevant_changes.extend(changes)
    
    if not relevant_changes:
        return {
            "status": "error",
            "message": "No schema changes detected that would affect this view"
        }
    
    # Generate fix
    fix_result = generate_fix_sql(
        view_name=view_name,
        view_definition=definition,
        schema_changes=relevant_changes,
        error_message=test_result["error"]
    )
    
    return fix_result


@app.post("/api/views/{view_name}/apply-fix")
async def apply_view_fix(view_name: str, request: Request):
    """Apply a SQL fix to a view."""
    body = await request.json()
    sql = body.get("sql")
    
    if not sql:
        raise HTTPException(status_code=400, detail="SQL is required")
    
    # Apply the fix
    result = apply_fix(sql)
    
    if result["status"] == "success":
        # Verify it worked
        verify_result = test_view(view_name)
        result["verified"] = verify_result["status"] == "ok"
        result["verify_error"] = verify_result.get("error")
        
        # Record in history
        agent_history.append({
            "timestamp": datetime.now().isoformat(),
            "action": "fix_applied",
            "view": view_name,
            "success": result["verified"],
            "sql": sql
        })
    
    return result


@app.post("/api/tables/{table_name}/update-snapshot")
async def update_table_snapshot(table_name: str):
    """Update the schema snapshot for a table."""
    try:
        update_schema_snapshot(table_name)
        return {"status": "success", "message": f"Snapshot updated for {table_name}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/dependencies")
async def list_dependencies():
    """List all registered dependencies."""
    deps = get_all_dependencies()
    return {
        "dependencies": [
            {
                "name": d.name,
                "type": d.type,
                "depends_on": d.depends_on,
                "owner": d.owner,
                "description": d.description
            }
            for d in deps
        ]
    }


@app.get("/api/history")
async def get_history():
    """Get agent run history."""
    return {"history": agent_history}


@app.post("/api/run-agent")
async def run_agent_once(background_tasks: BackgroundTasks):
    """Trigger an AI agent run in the background."""
    from src.reasoning_agent import ReasoningAgent
    
    def run_in_background():
        agent = ReasoningAgent(max_iterations=10, require_approval=False)
        result = agent.run()
        agent_history.append({
            "timestamp": datetime.now().isoformat(),
            "action": "agent_run",
            "iterations": result.get("iterations", 0),
            "fixes_applied": result.get("fixes_applied", 0),
            "fixes_rejected": result.get("fixes_rejected", 0)
        })
    
    background_tasks.add_task(run_in_background)
    
    return {"status": "started", "message": "AI agent started in background"}


# =============================================================================
# SQL Executor with Auto-Fix Suggestions
# =============================================================================

@app.post("/api/execute-sql")
async def execute_sql_with_suggestions(request: Request):
    """
    Execute arbitrary SQL and return fix suggestions for impacted views.
    
    Workflow:
    1. Execute the SQL (ALTER TABLE, etc.)
    2. Detect which views are now broken
    3. Generate AI-powered fix suggestions
    4. Return results + suggestions
    """
    from src.schema_diff import detect_schema_changes
    from src.llm import validate_sql_syntax
    
    body = await request.json()
    sql = body.get("sql", "").strip()
    
    if not sql:
        raise HTTPException(status_code=400, detail="SQL is required")
    
    # Step 1: Validate SQL syntax
    validation = validate_sql_syntax(sql)
    if not validation["valid"]:
        return {
            "status": "invalid",
            "message": validation["message"],
            "executed": False
        }
    
    # Step 2: Execute the SQL
    try:
        result = execute_command(sql)
        
        # Record in history
        agent_history.append({
            "timestamp": datetime.now().isoformat(),
            "action": "sql_executed",
            "sql": sql,
            "success": True
        })
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Execution failed: {str(e)}",
            "executed": False
        }
    
    # Step 3: Find impacted views and generate fixes
    upstream_tables = get_all_upstream_tables()
    broken_views = []
    fix_suggestions = []
    
    for view in get_all_downstream_views():
        test_result = test_view(view)
        if test_result["status"] != "ok":
            broken_views.append(view)
            
            # Get view definition
            view_def = get_view_definition(view)
            
            # Find which upstream tables this view depends on
            relevant_changes = []
            for table in upstream_tables:
                deps = find_impacted_dependencies(table)
                if any(d.name == view for d in deps):
                    changes = detect_schema_changes(table)
                    if changes:
                        relevant_changes.extend(changes)
            
            # Generate fix suggestion
            if relevant_changes and view_def:
                fix_result = generate_fix_sql(
                    view_name=view,
                    view_definition=view_def,
                    schema_changes=relevant_changes,
                    error_message=test_result.get("error", "View is broken")
                )
                
                if fix_result["status"] == "success":
                    fix_suggestions.append({
                        "view": view,
                        "error": test_result.get("error"),
                        "fix_sql": fix_result["sql"],
                        "explanation": fix_result.get("explanation", "")
                    })
    
    return {
        "status": "success",
        "message": f"SQL executed successfully. {len(broken_views)} view(s) affected.",
        "executed": True,
        "broken_views": broken_views,
        "fix_suggestions": fix_suggestions
    }


@app.post("/api/apply-suggested-fix")
async def apply_suggested_fix(request: Request):
    """Apply a suggested fix from the SQL executor."""
    body = await request.json()
    view_name = body.get("view_name")
    fix_sql = body.get("fix_sql")
    
    if not view_name or not fix_sql:
        raise HTTPException(status_code=400, detail="view_name and fix_sql are required")
    
    # Apply the fix
    try:
        apply_result = apply_fix(fix_sql)
        
        if apply_result["status"] == "success":
            # Verify it worked
            verify_result = test_view(view_name)
            
            agent_history.append({
                "timestamp": datetime.now().isoformat(),
                "action": "fix_applied",
                "view": view_name,
                "success": verify_result["status"] == "ok",
                "sql": fix_sql
            })
            
            return {
                "status": "success",
                "verified": verify_result["status"] == "ok",
                "message": "Fix applied successfully" if verify_result["status"] == "ok" else f"Applied but still broken: {verify_result.get('error')}"
            }
        else:
            return {
                "status": "error",
                "message": apply_result.get("error", "Failed to apply fix")
            }
    
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the web server."""
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()
