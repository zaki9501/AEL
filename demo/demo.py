#!/usr/bin/env python3
"""
AEAL Demo Script

Demonstrates the full AEAL flow:
1. Run an agent that uses tools
2. AEAL plugin logs events locally
3. Commit Merkle root on-chain
4. Verify local logs match on-chain commitment

Usage:
    python demo.py --private-key YOUR_KEY --contract 0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74
    
For offline demo (no chain):
    python demo.py --offline

Contract deployed on Monad Mainnet: 0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74
"""
import os
import sys
import time
import json
import click
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "plugin"))

from aeal import ExecutionObserver, CommitmentEngine
from aeal.types import AEALConfig
from aeal.merkle import compute_merkle_root
from aeal.verifier import Verifier

console = Console()


def simulate_agent_execution(observer: ExecutionObserver, num_actions: int = 10):
    """
    Simulate an OpenClaw agent executing various tools.
    """
    console.print("\n[bold cyan]🤖 Simulating Agent Execution[/bold cyan]\n")
    
    # Simulated tools an agent might use
    tools = [
        ("browser.act", True),
        ("web_fetch", True),
        ("file_read", True),
        ("api_call", True),
        ("browser.act", False),  # Simulate a failure
        ("data_process", True),
        ("web_fetch", True),
        ("browser.screenshot", True),
        ("api_call", True),
        ("task_complete", True),
    ]
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Executing tools...", total=num_actions)
        
        for i, (tool_name, success) in enumerate(tools[:num_actions]):
            # Simulate tool execution
            time.sleep(0.3)
            
            # Log with AEAL
            observer.log_tool(
                name=tool_name,
                ok=success,
                ref=f"req_{i+1}",
            )
            
            status = "[green]✓[/green]" if success else "[red]✗[/red]"
            progress.update(task, advance=1, description=f"{status} {tool_name}")
    
    # Log a heartbeat
    observer.log_heartbeat(ok=True)
    
    console.print(f"\n[green]✓[/green] Logged {observer.get_event_count()} events")


def display_events(observer: ExecutionObserver):
    """Display logged events."""
    console.print("\n[bold cyan]📋 Logged Events[/bold cyan]\n")
    
    events = observer.get_events()
    
    table = Table(title=f"Execution Log ({len(events)} events)")
    table.add_column("#", style="dim")
    table.add_column("Type", style="cyan")
    table.add_column("Name", style="white")
    table.add_column("Status", style="white")
    table.add_column("Ref", style="dim")
    
    for e in events:
        status = "[green]✓[/green]" if e.ok else "[red]✗[/red]"
        table.add_row(
            str(e.n),
            e.type.value,
            e.name,
            status,
            e.ref or "-",
        )
    
    console.print(table)


def build_commitment_offline(observer: ExecutionObserver, output_dir: Path):
    """Build commitment without submitting on-chain."""
    console.print("\n[bold cyan]🔐 Building Commitment[/bold cyan]\n")
    
    events = observer.get_events()
    merkle_root = compute_merkle_root(events)
    
    # Create window data
    window_data = {
        "window_start": int(time.time()) - 60,
        "window_end": int(time.time()),
        "merkle_root": merkle_root.hex(),
        "event_count": len(events),
        "commit_seq": 1,
        "refs_hash": "0" * 64,
    }
    
    # Save window
    window_file = output_dir / "window.json"
    with open(window_file, "w") as f:
        json.dump(window_data, f, indent=2)
    
    console.print(Panel(
        f"[bold]Merkle Root:[/bold]\n{merkle_root.hex()}\n\n"
        f"[bold]Events:[/bold] {len(events)}\n"
        f"[bold]Saved to:[/bold] {window_file}",
        title="Commitment Built",
        border_style="green",
    ))
    
    return merkle_root, window_file


def verify_offline(events_file: Path, window_file: Path, expected_root: bytes):
    """Verify commitment offline (simulated)."""
    console.print("\n[bold cyan]✅ Verifying Commitment[/bold cyan]\n")
    
    # Load events and recompute
    events = []
    with open(events_file, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                from aeal.types import ExecutionEvent
                events.append(ExecutionEvent.from_dict(json.loads(line)))
    
    computed_root = compute_merkle_root(events)
    
    # Load window
    with open(window_file, "r") as f:
        window = json.load(f)
    
    onchain_root = bytes.fromhex(window["merkle_root"])
    
    # Compare
    match = computed_root == onchain_root
    
    if match:
        console.print(Panel(
            f"[bold green]✅ VERIFICATION PASSED[/bold green]\n\n"
            f"Local logs match commitment!\n\n"
            f"[bold]Computed:[/bold]\n{computed_root.hex()}\n\n"
            f"[bold]Committed:[/bold]\n{onchain_root.hex()}",
            title="Verification Result",
            border_style="green",
        ))
    else:
        console.print(Panel(
            f"[bold red]❌ VERIFICATION FAILED[/bold red]\n\n"
            f"Roots do not match!\n\n"
            f"[bold]Computed:[/bold]\n{computed_root.hex()}\n\n"
            f"[bold]Committed:[/bold]\n{onchain_root.hex()}",
            title="Verification Result",
            border_style="red",
        ))
    
    return match


@click.command()
@click.option("--private-key", "-k", help="Agent private key (hex)")
@click.option("--rpc", "-r", default="https://rpc.monad.xyz", help="RPC URL")
@click.option("--contract", "-c", help="AEAL contract address")
@click.option("--offline", is_flag=True, help="Run in offline mode (no chain)")
@click.option("--output", "-o", default="./demo_output", help="Output directory")
def main(private_key, rpc, contract, offline, output):
    """
    AEAL Demo - Agent Execution & Accountability Layer
    
    Demonstrates verifiable execution history for AI agents.
    """
    console.print(Panel(
        "[bold]AEAL - Agent Execution & Accountability Layer[/bold]\n\n"
        "This demo shows how agents can create verifiable,\n"
        "cryptographic proofs of their execution history.",
        title="🔐 AEAL Demo",
        border_style="cyan",
    ))
    
    # Setup output directory
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Create config
    config = AEALConfig(
        agent_address=private_key[:42] if private_key else "0x" + "0" * 40,
        private_key=private_key or "0" * 64,
        log_dir=str(output_dir),
        rpc_url=rpc,
        contract_address=contract,
        auto_commit=False,  # Manual commit for demo
        commit_interval_seconds=60,
        max_events_per_window=50,
    )
    
    # Create observer
    observer = ExecutionObserver(config)
    
    # Step 1: Simulate agent execution
    console.print("\n" + "="*60)
    console.print("[bold]STEP 1: Agent Execution[/bold]")
    console.print("="*60)
    simulate_agent_execution(observer, num_actions=10)
    
    # Step 2: Display logged events
    console.print("\n" + "="*60)
    console.print("[bold]STEP 2: View Execution Log[/bold]")
    console.print("="*60)
    display_events(observer)
    
    # Step 3: Build commitment
    console.print("\n" + "="*60)
    console.print("[bold]STEP 3: Build Merkle Commitment[/bold]")
    console.print("="*60)
    
    if offline:
        merkle_root, window_file = build_commitment_offline(observer, output_dir)
        
        # Find the events file
        events_files = list(output_dir.glob("events_*.jsonl"))
        if events_files:
            events_file = events_files[0]
        else:
            console.print("[red]No events file found![/red]")
            return
        
        # Step 4: Verify (offline simulation)
        console.print("\n" + "="*60)
        console.print("[bold]STEP 4: Verify Commitment[/bold]")
        console.print("="*60)
        verify_offline(events_file, window_file, merkle_root)
        
    else:
        if not contract or not private_key:
            console.print("[red]For on-chain demo, provide --private-key and --contract[/red]")
            console.print("[yellow]Running offline demo instead...[/yellow]")
            merkle_root, window_file = build_commitment_offline(observer, output_dir)
            return
        
        # On-chain commit
        console.print("\n[bold]Submitting to Monad...[/bold]")
        result = observer.commit()
        
        if result.success:
            console.print(Panel(
                f"[bold green]✅ Committed On-Chain![/bold green]\n\n"
                f"[bold]TX Hash:[/bold]\n{result.tx_hash}\n\n"
                f"[bold]Merkle Root:[/bold]\n{result.window.merkle_root.hex()}",
                title="On-Chain Commitment",
                border_style="green",
            ))
            
            # Step 4: Verify
            console.print("\n" + "="*60)
            console.print("[bold]STEP 4: Verify On-Chain[/bold]")
            console.print("="*60)
            
            verifier = Verifier(rpc_url=rpc, contract_address=contract)
            events_files = list(output_dir.glob("events_*.jsonl"))
            
            if events_files:
                verify_result = verifier.verify(
                    log_file=events_files[0],
                    tx_hash=result.tx_hash,
                )
                console.print(str(verify_result))
        else:
            console.print(f"[red]Commit failed: {result.error}[/red]")
    
    # Summary
    console.print("\n" + "="*60)
    console.print("[bold cyan]Demo Complete![/bold cyan]")
    console.print("="*60)
    console.print(f"\nOutput files saved to: {output_dir}")
    console.print("\nKey takeaways:")
    console.print("  • Agent execution was logged locally (metadata only)")
    console.print("  • Merkle root was computed from all events")
    console.print("  • Commitment can be verified cryptographically")
    console.print("  • No raw data was exposed - only hashes")


if __name__ == "__main__":
    main()

