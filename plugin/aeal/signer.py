"""
AEAL - EIP-712 Signing

Signs commitment data using EIP-712 typed data standard.
"""
from typing import Tuple
from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_abi import encode


class EIP712Signer:
    """
    EIP-712 signer for AEAL commitments.
    
    Signs commitment data in a format compatible with the on-chain contract.
    """
    
    # EIP-712 Domain
    DOMAIN_NAME = "AEALCommitments"
    DOMAIN_VERSION = "1"
    
    def __init__(
        self,
        private_key: str,
        contract_address: str,
        chain_id: int,
    ):
        """
        Initialize signer.
        
        Args:
            private_key: Agent's private key (hex string with or without 0x)
            contract_address: AEAL contract address
            chain_id: Chain ID (e.g., 10143 for Monad testnet)
        """
        self.private_key = private_key if private_key.startswith("0x") else f"0x{private_key}"
        self.contract_address = contract_address
        self.chain_id = chain_id
        self.account = Account.from_key(self.private_key)
    
    @property
    def address(self) -> str:
        """Get the signer's address."""
        return self.account.address
    
    def get_domain(self) -> dict:
        """Get EIP-712 domain data."""
        return {
            "name": self.DOMAIN_NAME,
            "version": self.DOMAIN_VERSION,
            "chainId": self.chain_id,
            "verifyingContract": self.contract_address,
        }
    
    def get_commit_types(self) -> dict:
        """Get EIP-712 type definitions for Commit."""
        return {
            "EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"},
            ],
            "Commit": [
                {"name": "agent", "type": "address"},
                {"name": "windowStart", "type": "uint64"},
                {"name": "windowEnd", "type": "uint64"},
                {"name": "merkleRoot", "type": "bytes32"},
                {"name": "eventCount", "type": "uint32"},
                {"name": "refsHash", "type": "bytes32"},
                {"name": "commitSeq", "type": "uint64"},
            ],
        }
    
    def sign_commit(
        self,
        window_start: int,
        window_end: int,
        merkle_root: bytes,
        event_count: int,
        refs_hash: bytes,
        commit_seq: int,
    ) -> Tuple[bytes, str]:
        """
        Sign a commitment.
        
        Args:
            window_start: Start timestamp (unix seconds)
            window_end: End timestamp (unix seconds)
            merkle_root: 32-byte Merkle root
            event_count: Number of events
            refs_hash: 32-byte refs hash (0x0 for MVP)
            commit_seq: Sequence number
            
        Returns:
            Tuple of (signature_bytes, signature_hex)
        """
        # Ensure bytes are correct length
        if len(merkle_root) != 32:
            raise ValueError("merkle_root must be 32 bytes")
        if len(refs_hash) != 32:
            raise ValueError("refs_hash must be 32 bytes")
        
        # Build typed data
        typed_data = {
            "types": self.get_commit_types(),
            "primaryType": "Commit",
            "domain": self.get_domain(),
            "message": {
                "agent": self.address,
                "windowStart": window_start,
                "windowEnd": window_end,
                "merkleRoot": merkle_root,
                "eventCount": event_count,
                "refsHash": refs_hash,
                "commitSeq": commit_seq,
            },
        }
        
        # Sign
        signed = self.account.sign_typed_data(
            typed_data["domain"],
            typed_data["types"],
            typed_data["message"],
        )
        
        return signed.signature, signed.signature.hex()
    
    def get_commit_digest(
        self,
        window_start: int,
        window_end: int,
        merkle_root: bytes,
        event_count: int,
        refs_hash: bytes,
        commit_seq: int,
    ) -> bytes:
        """
        Get the EIP-712 digest for a commitment (for verification).
        
        Returns the 32-byte digest that would be signed.
        """
        typed_data = {
            "types": self.get_commit_types(),
            "primaryType": "Commit",
            "domain": self.get_domain(),
            "message": {
                "agent": self.address,
                "windowStart": window_start,
                "windowEnd": window_end,
                "merkleRoot": merkle_root,
                "eventCount": event_count,
                "refsHash": refs_hash,
                "commitSeq": commit_seq,
            },
        }
        
        encoded = encode_typed_data(
            typed_data["domain"],
            typed_data["types"],
            typed_data["message"],
        )
        
        return encoded.body

