"""
AEAL - Verifier

Verifies that local execution logs match on-chain commitments.
This is the "cryptographic memory proof" component.
"""
import json
from pathlib import Path
from typing import Optional, List, Tuple
from dataclasses import dataclass

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from aeal.types import ExecutionEvent, CommitmentWindow
from aeal.merkle import MerkleTree, compute_merkle_root, hash_event


@dataclass
class VerificationResult:
    """Result of verification."""
    valid: bool
    computed_root: str
    onchain_root: str
    event_count: int
    window_start: int
    window_end: int
    tx_hash: Optional[str] = None
    block_number: Optional[int] = None
    error: Optional[str] = None
    
    def __str__(self) -> str:
        status = "✅ VALID" if self.valid else "❌ INVALID"
        lines = [
            f"\n{'='*60}",
            f"AEAL Verification Result: {status}",
            f"{'='*60}",
            f"Window: {self.window_start} → {self.window_end}",
            f"Events: {self.event_count}",
            f"",
            f"Computed Merkle Root:",
            f"  {self.computed_root}",
            f"",
            f"On-chain Merkle Root:",
            f"  {self.onchain_root}",
            f"",
            f"Match: {'✅ YES' if self.valid else '❌ NO'}",
        ]
        
        if self.tx_hash:
            lines.append(f"")
            lines.append(f"Transaction: {self.tx_hash}")
        if self.block_number:
            lines.append(f"Block: {self.block_number}")
        if self.error:
            lines.append(f"")
            lines.append(f"Error: {self.error}")
        
        lines.append(f"{'='*60}\n")
        return "\n".join(lines)


# Event signature for Committed event
COMMITTED_EVENT_SIGNATURE = Web3.keccak(
    text="Committed(address,uint64,uint64,bytes32,uint32,bytes32,uint64)"
).hex()


class Verifier:
    """
    Verifies execution logs against on-chain commitments.
    
    Usage:
        verifier = Verifier(rpc_url, contract_address)
        result = verifier.verify(
            log_file="events.jsonl",
            window_file="window.json",
        )
        print(result)
    """
    
    def __init__(
        self,
        rpc_url: str,
        contract_address: str,
    ):
        self.rpc_url = rpc_url
        self.contract_address = Web3.to_checksum_address(contract_address)
        
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    
    def load_events(self, log_file: Path) -> List[ExecutionEvent]:
        """Load events from JSONL file."""
        events = []
        with open(log_file, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(ExecutionEvent.from_dict(json.loads(line)))
        return events
    
    def load_window(self, window_file: Path) -> CommitmentWindow:
        """Load window metadata from JSON file."""
        with open(window_file, "r") as f:
            data = json.load(f)
        return CommitmentWindow.from_dict(data)
    
    def compute_root(self, events: List[ExecutionEvent]) -> bytes:
        """Compute Merkle root from events."""
        return compute_merkle_root(events)
    
    def get_onchain_commitment(
        self,
        agent: str,
        commit_seq: int,
    ) -> Optional[Tuple[bytes, int, int, int]]:
        """
        Get commitment from chain by querying events.
        
        Returns:
            Tuple of (merkle_root, window_start, window_end, event_count)
            or None if not found
        """
        agent_address = Web3.to_checksum_address(agent)
        
        # Query Committed events for this agent
        # We look for events with matching agent and commitSeq
        logs = self.w3.eth.get_logs({
            "address": self.contract_address,
            "topics": [
                COMMITTED_EVENT_SIGNATURE,
                Web3.keccak(hexstr=agent_address.lower()).hex(),  # indexed agent
            ],
            "fromBlock": 0,
            "toBlock": "latest",
        })
        
        for log in logs:
            # Decode the event data
            # Topics: [sig, agent, windowStart, windowEnd]
            # Data: [merkleRoot, eventCount, refsHash, commitSeq]
            
            window_start = int(log["topics"][2].hex(), 16)
            window_end = int(log["topics"][3].hex(), 16)
            
            # Decode data
            data = log["data"]
            if isinstance(data, str):
                data = bytes.fromhex(data[2:])  # Remove 0x
            
            merkle_root = data[0:32]
            event_count = int.from_bytes(data[32:36], "big")
            # refs_hash = data[36:68]  # Not needed for verification
            log_commit_seq = int.from_bytes(data[68:76], "big")
            
            if log_commit_seq == commit_seq:
                return (merkle_root, window_start, window_end, event_count)
        
        return None
    
    def get_commitment_by_tx(self, tx_hash: str) -> Optional[dict]:
        """
        Get commitment details from a specific transaction.
        
        Returns dict with commitment details or None.
        """
        try:
            receipt = self.w3.eth.get_transaction_receipt(tx_hash)
            
            for log in receipt.logs:
                if log.address.lower() == self.contract_address.lower():
                    if log.topics[0].hex() == COMMITTED_EVENT_SIGNATURE:
                        # Found the Committed event
                        window_start = int(log.topics[2].hex(), 16)
                        window_end = int(log.topics[3].hex(), 16)
                        
                        data = log.data
                        if isinstance(data, str):
                            data = bytes.fromhex(data[2:])
                        
                        return {
                            "agent": Web3.to_checksum_address("0x" + log.topics[1].hex()[-40:]),
                            "window_start": window_start,
                            "window_end": window_end,
                            "merkle_root": data[0:32],
                            "event_count": int.from_bytes(data[32:36], "big"),
                            "refs_hash": data[36:68],
                            "commit_seq": int.from_bytes(data[68:76], "big"),
                            "block_number": receipt.blockNumber,
                            "tx_hash": tx_hash,
                        }
            
            return None
            
        except Exception as e:
            return None
    
    def verify(
        self,
        log_file: Path,
        window_file: Optional[Path] = None,
        tx_hash: Optional[str] = None,
        agent: Optional[str] = None,
    ) -> VerificationResult:
        """
        Verify local logs against on-chain commitment.
        
        Args:
            log_file: Path to events.jsonl
            window_file: Path to window.json (optional if tx_hash provided)
            tx_hash: Transaction hash to verify against (optional)
            agent: Agent address (optional, read from window if not provided)
            
        Returns:
            VerificationResult
        """
        # Load events
        try:
            events = self.load_events(Path(log_file))
        except Exception as e:
            return VerificationResult(
                valid=False,
                computed_root="",
                onchain_root="",
                event_count=0,
                window_start=0,
                window_end=0,
                error=f"Failed to load events: {e}",
            )
        
        # Compute local Merkle root
        computed_root = self.compute_root(events)
        
        # Get on-chain commitment
        onchain_data = None
        
        if tx_hash:
            # Get from specific transaction
            onchain_data = self.get_commitment_by_tx(tx_hash)
            if not onchain_data:
                return VerificationResult(
                    valid=False,
                    computed_root=computed_root.hex(),
                    onchain_root="not found",
                    event_count=len(events),
                    window_start=0,
                    window_end=0,
                    tx_hash=tx_hash,
                    error="Commitment not found in transaction",
                )
        elif window_file:
            # Load window and query by commit_seq
            try:
                window = self.load_window(Path(window_file))
                agent_addr = agent or window_file.parent.parent.name  # Try to infer
                
                result = self.get_onchain_commitment(agent_addr, window.commit_seq)
                if result:
                    merkle_root, ws, we, ec = result
                    onchain_data = {
                        "merkle_root": merkle_root,
                        "window_start": ws,
                        "window_end": we,
                        "event_count": ec,
                    }
            except Exception as e:
                return VerificationResult(
                    valid=False,
                    computed_root=computed_root.hex(),
                    onchain_root="error",
                    event_count=len(events),
                    window_start=0,
                    window_end=0,
                    error=f"Failed to load window or query chain: {e}",
                )
        
        if not onchain_data:
            return VerificationResult(
                valid=False,
                computed_root=computed_root.hex(),
                onchain_root="not found",
                event_count=len(events),
                window_start=0,
                window_end=0,
                error="On-chain commitment not found",
            )
        
        # Compare roots
        onchain_root = onchain_data["merkle_root"]
        if isinstance(onchain_root, str):
            onchain_root = bytes.fromhex(onchain_root.replace("0x", ""))
        
        valid = computed_root == onchain_root
        
        return VerificationResult(
            valid=valid,
            computed_root=computed_root.hex(),
            onchain_root=onchain_root.hex(),
            event_count=len(events),
            window_start=onchain_data.get("window_start", 0),
            window_end=onchain_data.get("window_end", 0),
            tx_hash=onchain_data.get("tx_hash"),
            block_number=onchain_data.get("block_number"),
        )
    
    def verify_event_inclusion(
        self,
        event: ExecutionEvent,
        log_file: Path,
        onchain_root: bytes,
    ) -> bool:
        """
        Verify that a specific event is included in a commitment.
        
        Uses Merkle proof to verify inclusion without revealing other events.
        """
        events = self.load_events(log_file)
        tree = MerkleTree(events)
        
        # Find event index
        event_hash = hash_event(event)
        try:
            index = tree.leaves.index(event_hash)
        except ValueError:
            return False
        
        # Get and verify proof
        proof = tree.get_proof(index)
        return MerkleTree.verify_proof(
            proof.leaf_hash,
            proof.proof,
            proof.directions,
            onchain_root,
        )

