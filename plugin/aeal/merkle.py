"""
AEAL - Merkle Tree Implementation

Builds Merkle trees from execution events for on-chain commitment.
"""
import json
import hashlib
from typing import List, Optional
from dataclasses import dataclass

from aeal.types import ExecutionEvent


def keccak256(data: bytes) -> bytes:
    """Compute Keccak-256 hash (Ethereum standard)."""
    from Crypto.Hash import keccak
    k = keccak.new(digest_bits=256)
    k.update(data)
    return k.digest()


def canonical_json(obj: dict) -> str:
    """
    Convert dict to canonical JSON string.
    
    Keys are sorted, no whitespace, consistent encoding.
    """
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def hash_event(event: ExecutionEvent) -> bytes:
    """
    Compute leaf hash for an event.
    
    leaf = keccak256(canonical_json(event))
    """
    event_json = canonical_json(event.to_dict())
    return keccak256(event_json.encode("utf-8"))


@dataclass
class MerkleProof:
    """Merkle proof for a single leaf."""
    leaf_index: int
    leaf_hash: bytes
    proof: List[bytes]  # sibling hashes from leaf to root
    directions: List[bool]  # True = sibling is on right
    
    def to_dict(self) -> dict:
        return {
            "leaf_index": self.leaf_index,
            "leaf_hash": self.leaf_hash.hex(),
            "proof": [h.hex() for h in self.proof],
            "directions": self.directions,
        }


class MerkleTree:
    """
    Merkle tree for execution events.
    
    Supports:
    - Building tree from events
    - Computing root
    - Generating proofs for individual events
    - Verifying proofs
    """
    
    def __init__(self, events: List[ExecutionEvent]):
        self.events = events
        self.leaves = [hash_event(e) for e in events]
        self._tree: List[List[bytes]] = []
        self._build_tree()
    
    def _build_tree(self):
        """Build the Merkle tree from leaves."""
        if not self.leaves:
            self._tree = [[bytes(32)]]  # empty tree has zero root
            return
        
        # Start with leaves
        current_level = self.leaves.copy()
        self._tree = [current_level]
        
        # Build up to root
        while len(current_level) > 1:
            next_level = []
            for i in range(0, len(current_level), 2):
                left = current_level[i]
                # If odd number of nodes, duplicate the last one
                right = current_level[i + 1] if i + 1 < len(current_level) else left
                # Sort to ensure consistent ordering (smaller hash first)
                if left > right:
                    left, right = right, left
                parent = keccak256(left + right)
                next_level.append(parent)
            self._tree.append(next_level)
            current_level = next_level
    
    @property
    def root(self) -> bytes:
        """Get the Merkle root."""
        if not self._tree:
            return bytes(32)
        return self._tree[-1][0]
    
    def get_proof(self, index: int) -> MerkleProof:
        """
        Get Merkle proof for event at index.
        
        Args:
            index: Index of the event in the original list
            
        Returns:
            MerkleProof object
        """
        if index < 0 or index >= len(self.leaves):
            raise IndexError(f"Index {index} out of range")
        
        proof = []
        directions = []
        current_index = index
        
        for level in self._tree[:-1]:  # exclude root level
            # Get sibling
            if current_index % 2 == 0:
                # We're on the left, sibling is on right
                sibling_index = current_index + 1
                directions.append(True)  # sibling on right
            else:
                # We're on the right, sibling is on left
                sibling_index = current_index - 1
                directions.append(False)  # sibling on left
            
            # Handle odd-length levels (last node duplicated)
            if sibling_index >= len(level):
                sibling_index = current_index  # use self as sibling
            
            proof.append(level[sibling_index])
            current_index = current_index // 2
        
        return MerkleProof(
            leaf_index=index,
            leaf_hash=self.leaves[index],
            proof=proof,
            directions=directions,
        )
    
    @staticmethod
    def verify_proof(
        leaf_hash: bytes,
        proof: List[bytes],
        directions: List[bool],
        root: bytes,
    ) -> bool:
        """
        Verify a Merkle proof.
        
        Args:
            leaf_hash: Hash of the leaf
            proof: List of sibling hashes
            directions: True if sibling is on right
            root: Expected Merkle root
            
        Returns:
            True if proof is valid
        """
        current = leaf_hash
        
        for sibling, is_right in zip(proof, directions):
            if is_right:
                # Sibling on right: hash(current, sibling)
                left, right = current, sibling
            else:
                # Sibling on left: hash(sibling, current)
                left, right = sibling, current
            
            # Sort for consistent ordering
            if left > right:
                left, right = right, left
            
            current = keccak256(left + right)
        
        return current == root


def compute_merkle_root(events: List[ExecutionEvent]) -> bytes:
    """
    Compute Merkle root for a list of events.
    
    Convenience function that creates tree and returns root.
    """
    if not events:
        return bytes(32)
    tree = MerkleTree(events)
    return tree.root


def compute_window_hash(
    window_start: int,
    window_end: int,
    event_count: int,
    merkle_root: bytes,
) -> bytes:
    """
    Compute window hash for additional integrity.
    
    windowHash = keccak256(windowStart || windowEnd || eventCount || merkleRoot)
    """
    # Pack as uint64, uint64, uint32, bytes32
    data = (
        window_start.to_bytes(8, "big") +
        window_end.to_bytes(8, "big") +
        event_count.to_bytes(4, "big") +
        merkle_root
    )
    return keccak256(data)

