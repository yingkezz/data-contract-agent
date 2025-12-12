#!/usr/bin/env python3
"""
Demo script to simulate breaking schema changes.
Run this to trigger the agent and see it in action.
"""

import sys
import time
from rich.console import Console
from rich.panel import Panel

# Add parent directory to path
sys.path.insert(0, '.')

from src.db import execute_command, execute_query, test_view

console = Console()


def show_current_state():
    """Show current state of tables and views."""
    console.print("\n[bold]Current Database State:[/bold]")
    
    # Show upstream_orders columns
    columns = execute_query("""
        SELECT column_name, data_type 
        FROM information_schema.columns 
        WHERE table_name = 'upstream_orders'
        ORDER BY ordinal_position
    """)
    
    console.print("\n[cyan]upstream_orders columns:[/cyan]")
    for col in columns:
        console.print(f"  - {col['column_name']}: {col['data_type']}")
    
    # Test downstream views
    console.print("\n[cyan]View Status:[/cyan]")
    views = ['downstream_orders_view', 'downstream_customer_orders_view']
    for view in views:
        result = test_view(view)
        status = "[green]OK[/green]" if result['status'] == 'ok' else f"[red]BROKEN: {result['error']}[/red]"
        console.print(f"  - {view}: {status}")


def break_schema_rename_column():
    """Simulate breaking change: rename email to email_address."""
    console.print(Panel(
        "[bold red]Simulating Breaking Change[/bold red]\n"
        "Renaming column: email -> email_address",
        title="Demo Action"
    ))
    
    try:
        execute_command("ALTER TABLE upstream_orders RENAME COLUMN email TO email_address")
        console.print("[green]Column renamed successfully![/green]")
    except Exception as e:
        if "does not exist" in str(e):
            console.print("[yellow]Column already renamed (running demo again?)[/yellow]")
        else:
            console.print(f"[red]Error: {e}[/red]")


def break_schema_drop_column():
    """Simulate breaking change: drop a column."""
    console.print(Panel(
        "[bold red]Simulating Breaking Change[/bold red]\n"
        "Dropping column: created_at",
        title="Demo Action"
    ))
    
    try:
        execute_command("ALTER TABLE upstream_orders DROP COLUMN IF EXISTS created_at")
        console.print("[green]Column dropped successfully![/green]")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")


def reset_schema():
    """Reset schema to original state."""
    console.print(Panel(
        "[bold blue]Resetting Schema[/bold blue]\n"
        "Restoring original column names",
        title="Reset"
    ))
    
    try:
        # Try to rename back
        execute_command("ALTER TABLE upstream_orders RENAME COLUMN email_address TO email")
        console.print("[green]Column renamed back to 'email'[/green]")
    except Exception as e:
        if "does not exist" in str(e):
            console.print("[yellow]Column already named 'email'[/yellow]")
        else:
            console.print(f"[yellow]Note: {e}[/yellow]")
    
    try:
        # Re-add created_at if missing
        execute_command("""
            ALTER TABLE upstream_orders 
            ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        """)
        console.print("[green]created_at column restored[/green]")
    except Exception as e:
        console.print(f"[yellow]Note: {e}[/yellow]")


def main():
    console.print("""
[bold cyan]
╔═══════════════════════════════════════════════════════════════╗
║           DEMO: Break Schema Script                           ║
║           Simulates upstream changes that break downstream    ║
╚═══════════════════════════════════════════════════════════════╝
[/bold cyan]
    """)
    
    console.print("Choose an action:")
    console.print("  [1] Rename column (email -> email_address)")
    console.print("  [2] Drop column (created_at)")
    console.print("  [3] Reset schema to original")
    console.print("  [4] Show current state")
    console.print("  [5] Exit")
    
    while True:
        console.print("\n[yellow]Enter choice (1-5):[/yellow] ", end="")
        choice = input().strip()
        
        if choice == '1':
            show_current_state()
            console.print("\n")
            break_schema_rename_column()
            time.sleep(1)
            show_current_state()
            console.print("\n[bold]Now run:[/bold] python run_agent.py")
            
        elif choice == '2':
            show_current_state()
            console.print("\n")
            break_schema_drop_column()
            time.sleep(1)
            show_current_state()
            console.print("\n[bold]Now run:[/bold] python run_agent.py")
            
        elif choice == '3':
            reset_schema()
            show_current_state()
            
        elif choice == '4':
            show_current_state()
            
        elif choice == '5':
            console.print("[green]Goodbye![/green]")
            break
            
        else:
            console.print("[red]Invalid choice[/red]")


if __name__ == "__main__":
    main()

