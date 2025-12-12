"""
Reasoning Agent - Uses LLM to autonomously plan and execute fix workflow.
Implements ReAct (Reasoning + Acting) pattern.
"""

import json
from typing import List, Dict, Any, Optional
from rich.console import Console
from rich.panel import Panel

from src.db import (
    get_all_upstream_tables,
    get_view_definition,
    test_view,
    apply_fix
)
from src.schema_diff import detect_schema_changes, update_schema_snapshot
from src.metadata import find_impacted_dependencies, auto_discover_all_view_dependencies
from src.llm import model, SYSTEM_PROMPT, generate_fix_sql
import google.generativeai as genai


console = Console()


class ReasoningAgent:
    """
    Autonomous reasoning agent that uses LLM to plan and execute actions.
    
    Instead of following fixed steps, the LLM decides what to do next based on:
    - Current goal
    - Available tools
    - Observation from previous actions
    """
    
    def __init__(self, max_iterations: int = 10, require_approval: bool = True):
        """
        Initialize reasoning agent.
        
        Args:
            max_iterations: Maximum reasoning loops to prevent infinite thinking
            require_approval: If True, submit fixes for approval instead of auto-applying
        """
        self.max_iterations = max_iterations
        self.require_approval = require_approval
        
        # Auto-discover all view dependencies from database
        auto_discover_all_view_dependencies()
        
        # Define available tools
        self.tools = {
            "get_upstream_tables": self._get_upstream_tables,
            "detect_schema_changes": self._detect_schema_changes,
            "find_impacted_views": self._find_impacted_views,
            "test_view": self._test_view,
            "get_view_definition": self._get_view_definition,
            "generate_fix_sql": self._generate_fix_sql,
            "submit_for_approval": self._submit_for_approval,
            "apply_fix": self._apply_fix,
            "update_snapshot": self._update_snapshot,
            "finish": self._finish
        }
        
        self.history = []
        self.fixes_applied = 0
        self.fixes_rejected = 0
        
        mode_text = "APPROVAL REQUIRED" if require_approval else "AUTO-APPLY"
        console.print(Panel(f"[bold green]Reasoning Agent Initialized[/bold green]\n[dim]Mode: {mode_text}[/dim]"))
    
    # Tool implementations
    def _get_upstream_tables(self, params: dict) -> str:
        """Get list of upstream tables."""
        tables = get_all_upstream_tables()
        return f"Found {len(tables)} upstream tables: {', '.join(tables)}"
    
    def _detect_schema_changes(self, params: dict) -> str:
        """Detect schema changes for a table."""
        table = params.get("table")
        if not table:
            return "Error: table name required"
        
        changes = detect_schema_changes(table)
        if not changes:
            return f"No schema changes detected in {table}"
        
        descriptions = [c.description for c in changes]
        return f"Found {len(changes)} changes in {table}: {'; '.join(descriptions)}"
    
    def _find_impacted_views(self, params: dict) -> str:
        """Find views impacted by table change."""
        table = params.get("table")
        if not table:
            return "Error: table name required"
        
        deps = find_impacted_dependencies(table)
        if not deps:
            return f"No views depend on {table}"
        
        view_names = [d.name for d in deps]
        return f"Found {len(deps)} impacted views: {', '.join(view_names)}"
    
    def _test_view(self, params: dict) -> str:
        """Test if a view is working."""
        view = params.get("view")
        if not view:
            return "Error: view name required"
        
        result = test_view(view)
        if result["status"] == "ok":
            return f"View {view} is working correctly"
        else:
            return f"View {view} is BROKEN: {result['error']}"
    
    def _get_view_definition(self, params: dict) -> str:
        """Get SQL definition of a view."""
        view = params.get("view")
        if not view:
            return "Error: view name required"
        
        definition = get_view_definition(view)
        if not definition:
            return f"Could not get definition for {view}"
        
        return f"View definition: {definition[:200]}..."
    
    def _generate_fix_sql(self, params: dict) -> str:
        """Generate fix SQL using LLM based on view definition and schema changes."""
        view = params.get("view")
        table = params.get("table")
        
        if not view:
            return "Error: view name required"
        if not table:
            return "Error: upstream table name required to detect changes"
        
        # Get view definition
        view_def = get_view_definition(view)
        if not view_def:
            return f"Error: Could not get definition for {view}"
        
        # Detect schema changes
        schema_changes = detect_schema_changes(table)
        
        # Test view to get error message
        test_result = test_view(view)
        
        # If view is working and no changes, nothing to fix
        if test_result["status"] == "ok" and not schema_changes:
            return f"View {view} is working correctly and no changes detected in {table}"
        
        # If view is broken but no schema changes detected, still try to fix
        if not schema_changes:
            schema_changes = []  # Empty list for LLM
            error_msg = test_result.get("error", "View is broken but no recent schema changes detected")
        else:
            error_msg = test_result.get("error", "View is not working properly")
        
        # Generate fix using LLM
        fix_result = generate_fix_sql(
            view_name=view,
            view_definition=view_def,
            schema_changes=schema_changes,
            error_message=error_msg
        )
        
        if fix_result["status"] == "success":
            # Store for later use
            self.pending_fix = {
                "view": view,
                "table": table,
                "sql": fix_result["sql"]
            }
            return f"Generated fix SQL for {view}. Ready to submit for approval or apply. SQL: {fix_result['sql'][:100]}..."
        else:
            return f"Failed to generate fix: {fix_result.get('error', 'Unknown error')}"
    
    def _submit_for_approval(self, params: dict) -> str:
        """Submit a fix for human approval (shows in console, waits for user input)."""
        view = params.get("view")
        sql = params.get("sql")
        reason = params.get("reason", "Schema change detected")
        
        # If SQL not provided, try to use pending fix
        if not sql and hasattr(self, 'pending_fix') and self.pending_fix.get('view') == view:
            sql = self.pending_fix.get('sql')
        
        if not view or not sql:
            return "Error: view and sql required. Generate fix SQL first using generate_fix_sql()"
        
        # Display fix for approval
        console.print("\n" + "="*60)
        console.print(f"[bold yellow]APPROVAL REQUIRED[/bold yellow]")
        console.print(f"[cyan]View:[/cyan] {view}")
        console.print(f"[cyan]Reason:[/cyan] {reason}")
        console.print(f"[cyan]Fix SQL:[/cyan]\n{sql}")
        console.print("="*60)
        
        # Ask for approval
        response = console.input("[bold]Apply this fix? (yes/no): [/bold]").strip().lower()
        
        if response in ['yes', 'y']:
            # Apply the fix
            result = apply_fix(sql)
            if result["status"] == "success":
                self.fixes_applied += 1
                console.print("[green]✓ Fix applied successfully[/green]")
                return f"Fix approved and applied successfully for {view}"
            else:
                console.print(f"[red]✗ Fix failed: {result['error']}[/red]")
                return f"Fix was approved but failed to apply: {result['error']}"
        else:
            self.fixes_rejected += 1
            console.print("[yellow]Fix rejected by user[/yellow]")
            return f"Fix for {view} was rejected by user"
    
    def _apply_fix(self, params: dict) -> str:
        """Apply a fix SQL (only use if approval not required)."""
        if self.require_approval:
            return "Error: Cannot auto-apply. Use 'submit_for_approval' instead when approval is required."
        
        sql = params.get("sql")
        if not sql:
            return "Error: sql required"
        
        result = apply_fix(sql)
        if result["status"] == "success":
            self.fixes_applied += 1
            return f"Fix applied successfully"
        else:
            return f"Fix failed: {result['error']}"
    
    def _update_snapshot(self, params: dict) -> str:
        """Update schema snapshot for a table."""
        table = params.get("table")
        if not table:
            return "Error: table name required"
        
        update_schema_snapshot(table)
        return f"Schema snapshot updated for {table}"
    
    def _finish(self, params: dict) -> str:
        """Signal completion."""
        return "DONE"
    
    def run(self) -> Dict[str, Any]:
        """
        Run the reasoning agent.
        
        The LLM will autonomously decide what actions to take.
        """
        console.print("\n[bold blue]Starting Reasoning Agent...[/bold blue]")
        
        # Initial prompt
        goal = "Detect schema changes in upstream tables and fix any broken downstream views."
        
        tools_description = self._get_tools_description()
        
        prompt = f"""You are a database maintenance agent.

GOAL: {goal}

AVAILABLE TOOLS:
{tools_description}

INSTRUCTIONS:
1. Think about what to do next
2. Use tools to check and fix issues
3. When done, call 'finish'

RESPONSE FORMAT (must be valid JSON):
{{
    "thought": "your reasoning",
    "action": "tool_name",
    "params": {{"param": "value"}}
}}

When done:
{{
    "thought": "completed",
    "action": "finish",
    "params": {{}}
}}

Start by getting upstream tables.
"""
        
        context = prompt
        iteration = 0
        
        while iteration < self.max_iterations:
            iteration += 1
            console.print(f"\n[cyan]--- Iteration {iteration} ---[/cyan]")
            
            # LLM decides next action
            try:
                response = model.generate_content(
                    context,
                    generation_config=genai.types.GenerationConfig(
                        temperature=0.3,
                        max_output_tokens=800  # Increased to avoid truncation
                    ),
                    safety_settings={
                        genai.types.HarmCategory.HARM_CATEGORY_HARASSMENT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                        genai.types.HarmCategory.HARM_CATEGORY_HATE_SPEECH: genai.types.HarmBlockThreshold.BLOCK_NONE,
                        genai.types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                        genai.types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                    }
                )
                
                # Check if response was blocked
                if not response.candidates or not response.candidates[0].content.parts:
                    console.print("[yellow]Response blocked, finishing early[/yellow]")
                    break
                
                response_text = response.text.strip()
                
                # Clean markdown if present
                if response_text.startswith("```json"):
                    response_text = response_text[7:]
                if response_text.startswith("```"):
                    response_text = response_text[3:]
                if response_text.endswith("```"):
                    response_text = response_text[:-3]
                response_text = response_text.strip()
                
                # Parse LLM response
                decision = json.loads(response_text)
                
                thought = decision.get("thought", "")
                action = decision.get("action", "")
                params = decision.get("params", {})
                
                console.print(f"[yellow]Thought:[/yellow] {thought}")
                console.print(f"[blue]Action:[/blue] {action}({params})")
                
                # Execute action
                if action not in self.tools:
                    observation = f"Error: Unknown action '{action}'"
                else:
                    observation = self.tools[action](params)
                
                console.print(f"[green]Observation:[/green] {observation}")
                
                # Check if done
                if action == "finish" or observation == "DONE":
                    console.print("\n[bold green]Agent completed its goal![/bold green]")
                    break
                
                # Add to history
                self.history.append({
                    "thought": thought,
                    "action": action,
                    "params": params,
                    "observation": observation
                })
                
                # Update context for next iteration
                # Keep recent observations but summarize to avoid context explosion
                if len(self.history) <= 3:
                    # Early iterations: keep full context
                    context += f"\n\nObservation: {observation}\n\nWhat next?"
                else:
                    # Later iterations: rebuild with summary to keep context manageable
                    summary = f"Checked {len([h for h in self.history if h['action'] == 'detect_schema_changes'])} tables. "
                    if any('changes' in h['observation'].lower() and 'no schema changes' not in h['observation'].lower() for h in self.history):
                        summary += "Found schema changes. "
                    
                    recent_obs = "\n".join([
                        f"{h['action']}: {h['observation'][:100]}" 
                        for h in self.history[-2:]
                    ])
                    context = f"{prompt}\n\nProgress: {summary}\nLast actions:\n{recent_obs}\n\nWhat next?"
                
            except json.JSONDecodeError as e:
                console.print(f"[red]Failed to parse LLM response: {e}[/red]")
                console.print(f"[dim]Response: {response_text}[/dim]")
                break
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                break
        
        if iteration >= self.max_iterations:
            console.print(f"[yellow]Reached max iterations ({self.max_iterations})[/yellow]")
        
        # Summary
        self._print_summary()
        
        return {
            "iterations": iteration,
            "history": self.history,
            "fixes_applied": self.fixes_applied,
            "fixes_rejected": self.fixes_rejected
        }
    
    def _get_tools_description(self) -> str:
        """Generate tool descriptions for LLM."""
        descriptions = [
            "- get_upstream_tables(): Get list of upstream tables to monitor",
            "- detect_schema_changes(table): Check if a table's schema changed",
            "- find_impacted_views(table): Find which views depend on a table",
            "- test_view(view): Test if a view is working or broken",
            "- get_view_definition(view): Get the SQL definition of a view",
            "- generate_fix_sql(view, table): Generate fix SQL for a broken view based on schema changes in table",
        ]
        
        if self.require_approval:
            descriptions.append("- submit_for_approval(view, sql, reason): Submit fix for human approval (REQUIRED before applying)")
        else:
            descriptions.append("- apply_fix(sql): Execute a fix SQL statement immediately")
        
        descriptions.extend([
            "- update_snapshot(table): Update schema snapshot after fixing",
            "- finish(): Signal that all tasks are completed"
        ])
        
        return "\n".join(descriptions)
    
    def _print_summary(self):
        """Print execution summary."""
        console.print("\n[bold]Reasoning Agent Summary:[/bold]")
        console.print(f"Total steps taken: {len(self.history)}")
        
        if self.fixes_applied > 0 or self.fixes_rejected > 0:
            console.print(f"\n[bold]Fix Results:[/bold]")
            if self.fixes_applied > 0:
                console.print(f"[green]✓ {self.fixes_applied} fix(es) applied[/green]")
            if self.fixes_rejected > 0:
                console.print(f"[yellow]✗ {self.fixes_rejected} fix(es) rejected[/yellow]")
        
        if self.history:
            console.print("\n[bold]Execution trace:[/bold]")
            for i, step in enumerate(self.history, 1):
                console.print(f"{i}. {step['action']} → {step['observation'][:80]}...")

