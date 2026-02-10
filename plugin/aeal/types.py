"""
AEAL - Type Definitions
"""
from dataclasses import dataclass, field
from typing import Optional, Literal
from enum import Enum
import time


class EventType(str, Enum):
    """Execution event types."""
    TOOL = "tool"
    TASK = "task"
    PAYMENT = "pay"
    HEARTBEAT = "hb"


@dataclass
class ExecutionEvent:
    """
    Minimal execution event schema.
    
    Privacy-preserving: only metadata, no raw data.
    """
    t: int  # timestamp ms (bucketed to 60s)
    type: EventType  # event type
    name: str  # tool/task name
    ok: bool  # success/failure
    n: int  # monotonic counter
    ref: Optional[str] = None  # opaque reference ID (hashed)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        d = {
            "t": self.t,
            "type": self.type.value,
            "name": self.name,
            "ok": self.ok,
            "n": self.n,
        }
        if self.ref:
            d["ref"] = self.ref
        return d
    
    @classmethod
    def from_dict(cls, d: dict) -> "ExecutionEvent":
        """Create from dictionary."""
        return cls(
            t=d["t"],
            type=EventType(d["type"]),
            name=d["name"],
            ok=d["ok"],
            n=d["n"],
            ref=d.get("ref"),
        )
    
    @staticmethod
    def bucket_timestamp(ts_ms: int, bucket_seconds: int = 60) -> int:
        """Bucket timestamp to specified precision for privacy."""
        bucket_ms = bucket_seconds * 1000
        return (ts_ms // bucket_ms) * bucket_ms


@dataclass
class CommitmentWindow:
    """
    Represents a commitment window with its Merkle root.
    """
    window_start: int  # unix timestamp (seconds)
    window_end: int  # unix timestamp (seconds)
    merkle_root: bytes  # 32 bytes
    event_count: int
    commit_seq: int
    refs_hash: bytes = field(default_factory=lambda: bytes(32))  # 0x0 for MVP
    salt: Optional[str] = None  # per-window salt for ref hashing
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "window_start": self.window_start,
            "window_end": self.window_end,
            "merkle_root": self.merkle_root.hex(),
            "event_count": self.event_count,
            "commit_seq": self.commit_seq,
            "refs_hash": self.refs_hash.hex(),
            "salt": self.salt,
        }
    
    @classmethod
    def from_dict(cls, d: dict) -> "CommitmentWindow":
        """Create from dictionary."""
        return cls(
            window_start=d["window_start"],
            window_end=d["window_end"],
            merkle_root=bytes.fromhex(d["merkle_root"]),
            event_count=d["event_count"],
            commit_seq=d["commit_seq"],
            refs_hash=bytes.fromhex(d["refs_hash"]),
            salt=d.get("salt"),
        )


@dataclass
class AEALConfig:
    """AEAL Plugin Configuration."""
    # Agent identity
    agent_address: str
    private_key: str
    
    # Commit cadence
    commit_interval_seconds: int = 600  # 10 minutes
    max_events_per_window: int = 50
    
    # Privacy
    timestamp_bucket_seconds: int = 60  # 1 minute precision
    hash_refs: bool = True
    
    # Paths
    log_dir: str = "./aeal_logs"
    
    # Chain (Monad Mainnet)
    rpc_url: str = "https://rpc.monad.xyz"
    contract_address: Optional[str] = "0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74"
    chain_id: int = 143  # Monad mainnet
    
    # Behavior
    auto_commit: bool = True

