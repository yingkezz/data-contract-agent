#!/usr/bin/env python3
"""
Entry point for the Data Contract Agent.
Simplified architecture: AI Reasoning Agent + Web UI
"""

import argparse
import sys
from rich.console import Console

console = Console()


def main():
    parser = argparse.ArgumentParser(
        description="Data Contract Agent - AI-Powered Self-Healing Pipeline"
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Start Web UI for interactive SQL editing and monitoring"
    )
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Auto-apply fixes without asking for approval (default: manual approval)"
    )
    
    args = parser.parse_args()
    
    console.print("""
[bold cyan]
╔═══════════════════════════════════════════════════════════════╗
║           DATA CONTRACT AGENT                                 ║
║           AI-Powered Self-Healing Pipeline                    ║
║           Powered by Gemini                                   ║
╚═══════════════════════════════════════════════════════════════╝
[/bold cyan]
    """)
    
    try:
        if args.web:
            # Start Web UI
            console.print("[green]Starting Web UI...[/green]")
            console.print("[dim]Access dashboard at: http://localhost:8000[/dim]")
            console.print("[dim]SQL Editor: http://localhost:8000/sql-editor[/dim]\n")
            from src.web import run_server
            run_server(host="0.0.0.0", port=8000)
        else:
            # Run AI Reasoning Agent (default mode)
            console.print("[green]Starting AI Reasoning Agent...[/green]")
            console.print("[dim]AI will autonomously plan and execute repairs[/dim]\n")
            from src.reasoning_agent import ReasoningAgent
            
            require_approval = not args.auto
            if args.auto:
                console.print("[yellow]⚠️  Auto-apply mode: AI will apply fixes automatically[/yellow]\n")
            else:
                console.print("[blue]ℹ️  Manual mode: AI will ask for approval before applying fixes[/blue]\n")
            
            agent = ReasoningAgent(max_iterations=10, require_approval=require_approval)
            result = agent.run()
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

