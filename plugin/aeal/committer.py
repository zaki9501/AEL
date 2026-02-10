"""
AEAL - Commitment Engine

Manages the commitment lifecycle: collect events, build Merkle tree, sign, submit on-chain.
"""
import json
import time
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from aeal.types import AEALConfig, CommitmentWindow, ExecutionEvent
from aeal.logger import EventLogger
from aeal.merkle import MerkleTree, compute_merkle_root
from aeal.signer import EIP712Signer


# ABI for the commit functions
AEAL_ABI = [
    {
        "inputs": [
            {"name": "windowStart", "type": "uint64"},
            {"name": "windowEnd", "type": "uint64"},
            {"name": "merkleRoot", "type": "bytes32"},
            {"name": "eventCount", "type": "uint32"},
            {"name": "refsHash", "type": "bytes32"},
            {"name": "commitSeq", "type": "uint64"},
            {"name": "sig", "type": "bytes"},
        ],
        "name": "commit",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"name": "windowStart", "type": "uint64"},
            {"name": "windowEnd", "type": "uint64"},
            {"name": "merkleRoot", "type": "bytes32"},
            {"name": "eventCount", "type": "uint32"},
            {"name": "refsHash", "type": "bytes32"},
            {"name": "commitSeq", "type": "uint64"},
        ],
        "name": "commitDirect",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [{"name": "agent", "type": "address"}],
        "name": "lastCommitSeq",
        "outputs": [{"name": "", "type": "uint64"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "agent", "type": "address"}],
        "name": "nextCommitSeq",
        "outputs": [{"name": "", "type": "uint64"}],
        "stateMutability": "view",
        "type": "function",
    },
]


@dataclass
class CommitResult:
    """Result of a commitment submission."""
    success: bool
    tx_hash: Optional[str] = None
    window: Optional[CommitmentWindow] = None
    error: Optional[str] = None


class CommitmentEngine:
    """
    Manages the full commitment lifecycle.
    
    1. Collects events via EventLogger
    2. Builds Merkle tree when ready to commit
    3. Signs commitment with EIP-712
    4. Submits to on-chain contract
    5. Saves window metadata locally
    """
    
    def __init__(self, config: AEALConfig):
        self.config = config
        self.logger = EventLogger(config)
        
        # Web3 setup
        self.w3 = Web3(Web3.HTTPProvider(config.rpc_url))
        # Add POA middleware for non-mainnet chains
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        
        # Contract (if address provided)
        self.contract = None
        if config.contract_address:
            self.contract = self.w3.eth.contract(
                address=Web3.to_checksum_address(config.contract_address),
                abi=AEAL_ABI,
            )
        
        # Signer
        self.signer = None
        if config.contract_address:
            self.signer = EIP712Signer(
                private_key=config.private_key,
                contract_address=config.contract_address,
                chain_id=config.chain_id,
            )
        
        # Local commit sequence (will sync with chain)
        self._local_seq: Optional[int] = None
        
        # Windows directory
        self.windows_dir = Path(config.log_dir) / "windows"
        self.windows_dir.mkdir(parents=True, exist_ok=True)
    
    @property
    def agent_address(self) -> str:
        """Get agent address."""
        if self.signer:
            return self.signer.address
        return self.config.agent_address
    
    def get_next_seq(self) -> int:
        """Get next commit sequence number."""
        if self._local_seq is not None:
            return self._local_seq + 1
        
        # Try to get from chain
        if self.contract:
            try:
                on_chain_seq = self.contract.functions.lastCommitSeq(
                    Web3.to_checksum_address(self.agent_address)
                ).call()
                self._local_seq = on_chain_seq
                return on_chain_seq + 1
            except Exception:
                pass
        
        # Default to 1
        self._local_seq = 0
        return 1
    
    def log_tool(self, name: str, ok: bool, ref: Optional[str] = None):
        """Log a tool execution event."""
        self.logger.log_tool(name, ok, ref)
        self._maybe_auto_commit()
    
    def log_task(self, name: str, ok: bool, ref: Optional[str] = None):
        """Log a task execution event."""
        self.logger.log_task(name, ok, ref)
        self._maybe_auto_commit()
    
    def log_payment(self, name: str, ok: bool, ref: Optional[str] = None):
        """Log a payment event."""
        self.logger.log_payment(name, ok, ref)
        self._maybe_auto_commit()
    
    def log_heartbeat(self, ok: bool = True):
        """Log a heartbeat event."""
        self.logger.log_heartbeat(ok)
        self._maybe_auto_commit()
    
    def _maybe_auto_commit(self):
        """Check if we should auto-commit."""
        if self.config.auto_commit and self.logger.should_commit():
            self.commit()
    
    def build_commitment(self) -> Optional[CommitmentWindow]:
        """
        Build a commitment from current events.
        
        Returns None if no events to commit.
        """
        events = self.logger.get_events()
        if not events:
            return None
        
        window_start = self.logger.get_window_start()
        window_end = int(time.time())
        
        # Build Merkle tree
        merkle_root = compute_merkle_root(events)
        
        # Get next sequence
        commit_seq = self.get_next_seq()
        
        # Create window
        window = CommitmentWindow(
            window_start=window_start,
            window_end=window_end,
            merkle_root=merkle_root,
            event_count=len(events),
            commit_seq=commit_seq,
            refs_hash=bytes(32),  # 0x0 for MVP
            salt=self.logger.get_window_salt(),
        )
        
        return window
    
    def commit(self, use_signature: bool = True) -> CommitResult:
        """
        Commit current window to chain.
        
        Args:
            use_signature: If True, use EIP-712 signed commit. 
                          If False, use direct commit (simpler).
        
        Returns:
            CommitResult with success status and details
        """
        # Build commitment
        window = self.build_commitment()
        if window is None:
            return CommitResult(
                success=False,
                error="No events to commit",
            )
        
        # Check contract is configured
        if not self.contract:
            return CommitResult(
                success=False,
                error="Contract not configured",
                window=window,
            )
        
        try:
            # Build transaction
            if use_signature and self.signer:
                # Sign the commitment
                sig_bytes, sig_hex = self.signer.sign_commit(
                    window_start=window.window_start,
                    window_end=window.window_end,
                    merkle_root=window.merkle_root,
                    event_count=window.event_count,
                    refs_hash=window.refs_hash,
                    commit_seq=window.commit_seq,
                )
                
                # Build signed commit transaction
                tx = self.contract.functions.commit(
                    window.window_start,
                    window.window_end,
                    window.merkle_root,
                    window.event_count,
                    window.refs_hash,
                    window.commit_seq,
                    sig_bytes,
                ).build_transaction({
                    "from": self.agent_address,
                    "nonce": self.w3.eth.get_transaction_count(self.agent_address),
                    "gas": 100000,
                    "gasPrice": self.w3.eth.gas_price,
                })
            else:
                # Build direct commit transaction
                tx = self.contract.functions.commitDirect(
                    window.window_start,
                    window.window_end,
                    window.merkle_root,
                    window.event_count,
                    window.refs_hash,
                    window.commit_seq,
                ).build_transaction({
                    "from": self.agent_address,
                    "nonce": self.w3.eth.get_transaction_count(self.agent_address),
                    "gas": 100000,
                    "gasPrice": self.w3.eth.gas_price,
                })
            
            # Sign and send transaction
            signed_tx = self.w3.eth.account.sign_transaction(
                tx, 
                private_key=self.config.private_key,
            )
            tx_hash = self.w3.eth.send_raw_transaction(signed_tx.raw_transaction)
            
            # Wait for receipt
            receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
            
            if receipt.status == 1:
                # Success - save window and rotate
                self._save_window(window)
                self._local_seq = window.commit_seq
                self.logger.rotate_window()
                
                return CommitResult(
                    success=True,
                    tx_hash=tx_hash.hex(),
                    window=window,
                )
            else:
                return CommitResult(
                    success=False,
                    tx_hash=tx_hash.hex(),
                    window=window,
                    error="Transaction reverted",
                )
                
        except Exception as e:
            return CommitResult(
                success=False,
                window=window,
                error=str(e),
            )
    
    def _save_window(self, window: CommitmentWindow):
        """Save window metadata to local file."""
        filename = f"window_{window.commit_seq}_{window.window_start}.json"
        filepath = self.windows_dir / filename
        
        with open(filepath, "w") as f:
            json.dump(window.to_dict(), f, indent=2)
    
    def commit_offline(self) -> Optional[CommitmentWindow]:
        """
        Build and save commitment without submitting on-chain.
        
        Useful for testing or when chain is unavailable.
        
        Returns:
            The commitment window, or None if no events
        """
        window = self.build_commitment()
        if window:
            self._save_window(window)
            self.logger.rotate_window()
        return window
    
    def get_events(self) -> List[ExecutionEvent]:
        """Get current window events."""
        return self.logger.get_events()
    
    def get_event_count(self) -> int:
        """Get current event count."""
        return self.logger.get_event_count()

