"""
AEAL - Agent Execution & Accountability Layer

A plugin for OpenClaw agents that records verifiable execution history on-chain.

Contract deployed on Monad Mainnet:
    Address: 0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74
    Explorer: https://monadscan.com/address/0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74
"""

__version__ = "0.1.0"

# Monad Mainnet deployment
MAINNET_CONTRACT = "0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74"
MAINNET_RPC = "https://rpc.monad.xyz"
MAINNET_CHAIN_ID = 143
MAINNET_EXPLORER = "https://monadscan.com/address/0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74"

from aeal.observer import ExecutionObserver
from aeal.logger import EventLogger
from aeal.merkle import MerkleTree, compute_merkle_root
from aeal.committer import CommitmentEngine
from aeal.signer import EIP712Signer

__all__ = [
    "ExecutionObserver",
    "EventLogger", 
    "MerkleTree",
    "compute_merkle_root",
    "CommitmentEngine",
    "EIP712Signer",
    # Mainnet constants
    "MAINNET_CONTRACT",
    "MAINNET_RPC",
    "MAINNET_CHAIN_ID",
    "MAINNET_EXPLORER",
]

