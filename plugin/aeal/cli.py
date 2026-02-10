"""
AEAL - Command Line Interface

Provides CLI commands for verification and management.
"""
import json
import click
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from aeal.verifier import Verifier
from aeal.merkle import MerkleTree, compute_merkle_root
from aeal.types import ExecutionEvent, CommitmentWindow

console = Console()

# Deployed contract on Monad Mainnet
MAINNET_CONTRACT = "0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74"
MAINNET_RPC = "https://rpc.monad.xyz"


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """AEAL - Agent Execution & Accountability Layer CLI"""
    pass


@cli.command()
@click.option("--log", "-l", required=True, type=click.Path(exists=True), help="Path to events.jsonl")
@click.option("--commit", "-c", type=click.Path(exists=True), help="Path to window.json")
@click.option("--tx", "-t", help="Transaction hash to verify against")
@click.option("--rpc", "-r", default=MAINNET_RPC, help="RPC URL (default: Monad Mainnet)")
@click.option("--contract", default=MAINNET_CONTRACT, help="AEAL contract address (default: Monad Mainnet)")
@click.option("--agent", "-a", help="Agent address (optional)")
def verify(log, commit, tx, rpc, contract, agent):
    """
    Verify local execution logs against on-chain commitment.
    
    This is the "cryptographic memory proof" command.
    
    Examples:
    
        # Verify using transaction hash (Monad Mainnet - default)
        aeal verify --log events.jsonl --tx 0x123...
        
        # Verify using window file
        aeal verify --log events.jsonl --commit window.json
    """
    console.print("\n[bold cyan]AEAL Verification[/bold cyan]\n")
    
    verifier = Verifier(rpc_url=rpc, contract_address=contract)
    
    with console.status("[bold green]Verifying..."):
        result = verifier.verify(
            log_file=Path(log),
            window_file=Path(commit) if commit else None,
            tx_hash=tx,
            agent=agent,
        )
    
    # Display result
    if result.valid:
        console.print(Panel(
            f"[bold green]✅ VERIFICATION PASSED[/bold green]\n\n"
            f"Local logs match on-chain commitment!\n\n"
            f"Events: {result.event_count}\n"
            f"Window: {result.window_start} → {result.window_end}",
            title="Result",
            border_style="green",
        ))
    else:
        console.print(Panel(
            f"[bold red]❌ VERIFICATION FAILED[/bold red]\n\n"
            f"Local logs do NOT match on-chain commitment.\n\n"
            f"Computed: {result.computed_root[:16]}...\n"
            f"On-chain: {result.onchain_root[:16]}...\n\n"
            f"Error: {result.error or 'Roots do not match'}",
            title="Result",
            border_style="red",
        ))
    
    # Details table
    table = Table(title="Verification Details")
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("Log File", str(log))
    table.add_row("Event Count", str(result.event_count))
    table.add_row("Computed Root", result.computed_root)
    table.add_row("On-chain Root", result.onchain_root)
    if result.tx_hash:
        table.add_row("Transaction", result.tx_hash)
    if result.block_number:
        table.add_row("Block", str(result.block_number))
    
    console.print(table)


@cli.command()
@click.option("--log", "-l", required=True, type=click.Path(exists=True), help="Path to events.jsonl")
def inspect(log):
    """
    Inspect a local event log file.
    
    Shows event count, types, and computed Merkle root.
    """
    console.print("\n[bold cyan]AEAL Log Inspector[/bold cyan]\n")
    
    # Load events
    events = []
    with open(log, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(ExecutionEvent.from_dict(json.loads(line)))
    
    if not events:
        console.print("[yellow]No events found in log file.[/yellow]")
        return
    
    # Compute root
    root = compute_merkle_root(events)
    
    # Count by type
    type_counts = {}
    success_count = 0
    for e in events:
        type_counts[e.type.value] = type_counts.get(e.type.value, 0) + 1
        if e.ok:
            success_count += 1
    
    # Display summary
    console.print(Panel(
        f"[bold]Events:[/bold] {len(events)}\n"
        f"[bold]Success Rate:[/bold] {success_count}/{len(events)} ({100*success_count//len(events)}%)\n"
        f"[bold]Merkle Root:[/bold] {root.hex()}",
        title=f"Log: {log}",
        border_style="cyan",
    ))
    
    # Type breakdown
    table = Table(title="Event Types")
    table.add_column("Type", style="cyan")
    table.add_column("Count", style="white")
    
    for t, c in sorted(type_counts.items()):
        table.add_row(t, str(c))
    
    console.print(table)
    
    # Recent events
    console.print("\n[bold]Recent Events (last 5):[/bold]")
    for e in events[-5:]:
        status = "[green]✓[/green]" if e.ok else "[red]✗[/red]"
        console.print(f"  {status} [{e.type.value}] {e.name} (n={e.n})")


@cli.command()
@click.option("--window", "-w", required=True, type=click.Path(exists=True), help="Path to window.json")
def show_window(window):
    """
    Display commitment window details.
    """
    console.print("\n[bold cyan]AEAL Window Details[/bold cyan]\n")
    
    with open(window, "r") as f:
        data = json.load(f)
    
    w = CommitmentWindow.from_dict(data)
    
    table = Table(title=f"Window #{w.commit_seq}")
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("Commit Sequence", str(w.commit_seq))
    table.add_row("Window Start", str(w.window_start))
    table.add_row("Window End", str(w.window_end))
    table.add_row("Duration (s)", str(w.window_end - w.window_start))
    table.add_row("Event Count", str(w.event_count))
    table.add_row("Merkle Root", w.merkle_root.hex())
    table.add_row("Refs Hash", w.refs_hash.hex())
    if w.salt:
        table.add_row("Salt", w.salt)
    
    console.print(table)


@cli.command()
@click.option("--log", "-l", required=True, type=click.Path(exists=True), help="Path to events.jsonl")
@click.option("--output", "-o", required=True, type=click.Path(), help="Output window.json path")
@click.option("--seq", "-s", type=int, default=1, help="Commit sequence number")
def build(log, output, seq):
    """
    Build a commitment from a log file (offline mode).
    
    Creates window.json without submitting on-chain.
    """
    console.print("\n[bold cyan]AEAL Commitment Builder[/bold cyan]\n")
    
    # Load events
    events = []
    with open(log, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(ExecutionEvent.from_dict(json.loads(line)))
    
    if not events:
        console.print("[red]No events found in log file.[/red]")
        return
    
    # Compute root
    root = compute_merkle_root(events)
    
    # Get time bounds from events
    window_start = min(e.t for e in events) // 1000
    window_end = max(e.t for e in events) // 1000
    
    # Create window
    window = CommitmentWindow(
        window_start=window_start,
        window_end=window_end,
        merkle_root=root,
        event_count=len(events),
        commit_seq=seq,
        refs_hash=bytes(32),
    )
    
    # Save
    with open(output, "w") as f:
        json.dump(window.to_dict(), f, indent=2)
    
    console.print(Panel(
        f"[bold green]✅ Commitment Built[/bold green]\n\n"
        f"Events: {len(events)}\n"
        f"Merkle Root: {root.hex()[:32]}...\n"
        f"Saved to: {output}",
        border_style="green",
    ))


def main():
    """Entry point for CLI."""
    cli()


if __name__ == "__main__":
    main()

