#!/usr/bin/env python3
"""
AEAL Contract Deployment Script - Monad Mainnet

Deploys AEALCommitments.sol to Monad Mainnet (Chain ID: 143)

Usage:
    python deploy_mainnet.py --private-key YOUR_PRIVATE_KEY
    
Or set environment variable:
    set PRIVATE_KEY=your_key
    python deploy_mainnet.py
"""
import os
import json
import click
from web3 import Web3
from eth_account import Account
from solcx import compile_standard, install_solc

# Monad Mainnet Configuration
MONAD_MAINNET = {
    "chain_id": 143,
    "rpc_url": "https://rpc.monad.xyz",
    "explorer": "https://monadscan.com",
    "currency": "MON",
}

# Contract source
CONTRACT_SOURCE = '''
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title AEALCommitments
 * @notice Agent Execution & Accountability Layer - On-chain commitment storage
 * @dev Minimal gas design: event-first with anti-replay state only
 */
contract AEALCommitments {
    
    event Committed(
        address indexed agent,
        uint64 indexed windowStart,
        uint64 indexed windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq
    );

    mapping(address => uint64) public lastCommitSeq;
    uint256 public totalCommits;

    bytes32 public constant DOMAIN_TYPEHASH = keccak256(
        "EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
    );
    
    bytes32 public constant COMMIT_TYPEHASH = keccak256(
        "Commit(address agent,uint64 windowStart,uint64 windowEnd,bytes32 merkleRoot,uint32 eventCount,bytes32 refsHash,uint64 commitSeq)"
    );
    
    bytes32 public immutable DOMAIN_SEPARATOR;
    
    constructor() {
        DOMAIN_SEPARATOR = keccak256(
            abi.encode(
                DOMAIN_TYPEHASH,
                keccak256("AEALCommitments"),
                keccak256("1"),
                block.chainid,
                address(this)
            )
        );
    }

    function commit(
        uint64 windowStart,
        uint64 windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq,
        bytes calldata sig
    ) external {
        bytes32 structHash = keccak256(
            abi.encode(
                COMMIT_TYPEHASH,
                msg.sender,
                windowStart,
                windowEnd,
                merkleRoot,
                eventCount,
                refsHash,
                commitSeq
            )
        );
        
        bytes32 digest = keccak256(
            abi.encodePacked("\\x19\\x01", DOMAIN_SEPARATOR, structHash)
        );
        
        address signer = _recover(digest, sig);
        require(signer == msg.sender, "AEAL: invalid signature");
        require(commitSeq > lastCommitSeq[msg.sender], "AEAL: invalid sequence");
        require(windowEnd > windowStart, "AEAL: invalid window");
        require(eventCount > 0, "AEAL: empty window");
        
        lastCommitSeq[msg.sender] = commitSeq;
        totalCommits++;
        
        emit Committed(
            msg.sender,
            windowStart,
            windowEnd,
            merkleRoot,
            eventCount,
            refsHash,
            commitSeq
        );
    }
    
    function commitDirect(
        uint64 windowStart,
        uint64 windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq
    ) external {
        require(commitSeq > lastCommitSeq[msg.sender], "AEAL: invalid sequence");
        require(windowEnd > windowStart, "AEAL: invalid window");
        require(eventCount > 0, "AEAL: empty window");
        
        lastCommitSeq[msg.sender] = commitSeq;
        totalCommits++;
        
        emit Committed(
            msg.sender,
            windowStart,
            windowEnd,
            merkleRoot,
            eventCount,
            refsHash,
            commitSeq
        );
    }

    function nextCommitSeq(address agent) external view returns (uint64) {
        return lastCommitSeq[agent] + 1;
    }
    
    function getCommitDigest(
        address agent,
        uint64 windowStart,
        uint64 windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq
    ) external view returns (bytes32) {
        bytes32 structHash = keccak256(
            abi.encode(
                COMMIT_TYPEHASH,
                agent,
                windowStart,
                windowEnd,
                merkleRoot,
                eventCount,
                refsHash,
                commitSeq
            )
        );
        
        return keccak256(
            abi.encodePacked("\\x19\\x01", DOMAIN_SEPARATOR, structHash)
        );
    }

    function _recover(bytes32 digest, bytes calldata sig) internal pure returns (address) {
        require(sig.length == 65, "AEAL: invalid signature length");
        
        bytes32 r;
        bytes32 s;
        uint8 v;
        
        assembly {
            r := calldataload(sig.offset)
            s := calldataload(add(sig.offset, 32))
            v := byte(0, calldataload(add(sig.offset, 64)))
        }
        
        require(
            uint256(s) <= 0x7FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF5D576E7357A4501DDFE92F46681B20A0,
            "AEAL: invalid signature s"
        );
        
        if (v < 27) {
            v += 27;
        }
        require(v == 27 || v == 28, "AEAL: invalid signature v");
        
        address signer = ecrecover(digest, v, r, s);
        require(signer != address(0), "AEAL: invalid signature");
        
        return signer;
    }
}
'''


def compile_contract():
    """Compile the contract using py-solc-x."""
    print("📦 Installing Solidity compiler...")
    install_solc("0.8.20")
    
    print("🔨 Compiling contract...")
    compiled = compile_standard(
        {
            "language": "Solidity",
            "sources": {
                "AEALCommitments.sol": {"content": CONTRACT_SOURCE}
            },
            "settings": {
                "optimizer": {"enabled": True, "runs": 200},
                "outputSelection": {
                    "*": {
                        "*": ["abi", "metadata", "evm.bytecode", "evm.sourceMap"]
                    }
                },
            },
        },
        solc_version="0.8.20",
    )
    
    contract_data = compiled["contracts"]["AEALCommitments.sol"]["AEALCommitments"]
    return contract_data["abi"], contract_data["evm"]["bytecode"]["object"]


@click.command()
@click.option("--private-key", "-k", envvar="PRIVATE_KEY", help="Deployer private key")
@click.option("--rpc", "-r", default=MONAD_MAINNET["rpc_url"], help="RPC URL")
@click.option("--dry-run", is_flag=True, help="Simulate without deploying")
def deploy(private_key, rpc, dry_run):
    """
    Deploy AEALCommitments contract to Monad Mainnet.
    """
    print("\n" + "="*60)
    print("🚀 AEAL Contract Deployment - Monad Mainnet")
    print("="*60 + "\n")
    
    if not private_key:
        print("❌ Error: Private key required!")
        print("   Use --private-key or set PRIVATE_KEY environment variable")
        return
    
    # Ensure key has 0x prefix
    if not private_key.startswith("0x"):
        private_key = f"0x{private_key}"
    
    # Connect to Monad
    print(f"🔗 Connecting to {rpc}...")
    w3 = Web3(Web3.HTTPProvider(rpc))
    
    if not w3.is_connected():
        print("❌ Failed to connect to RPC!")
        return
    
    chain_id = w3.eth.chain_id
    print(f"✅ Connected! Chain ID: {chain_id}")
    
    if chain_id != MONAD_MAINNET["chain_id"]:
        print(f"⚠️  Warning: Expected chain {MONAD_MAINNET['chain_id']}, got {chain_id}")
    
    # Get deployer account
    account = Account.from_key(private_key)
    deployer = account.address
    print(f"👤 Deployer: {deployer}")
    
    # Check balance
    balance = w3.eth.get_balance(deployer)
    balance_mon = w3.from_wei(balance, "ether")
    print(f"💰 Balance: {balance_mon} MON")
    
    if balance == 0:
        print("❌ Insufficient balance! Need MON for gas.")
        return
    
    # Compile contract
    abi, bytecode = compile_contract()
    print(f"✅ Contract compiled! Bytecode size: {len(bytecode)//2} bytes")
    
    # Create contract instance
    Contract = w3.eth.contract(abi=abi, bytecode=bytecode)
    
    # Estimate gas
    print("⛽ Estimating gas...")
    try:
        gas_estimate = Contract.constructor().estimate_gas({"from": deployer})
        print(f"   Estimated gas: {gas_estimate:,}")
    except Exception as e:
        print(f"   Gas estimation failed, using default: {e}")
        gas_estimate = 1_000_000
    
    # Get gas price
    gas_price = w3.eth.gas_price
    print(f"   Gas price: {w3.from_wei(gas_price, 'gwei')} gwei")
    
    # Calculate cost
    cost = gas_estimate * gas_price
    cost_mon = w3.from_wei(cost, "ether")
    print(f"   Estimated cost: {cost_mon} MON")
    
    if dry_run:
        print("\n🔍 DRY RUN - Not deploying")
        print("   Would deploy AEALCommitments contract")
        return
    
    # Build transaction
    print("\n📝 Building deployment transaction...")
    nonce = w3.eth.get_transaction_count(deployer)
    
    tx = Contract.constructor().build_transaction({
        "from": deployer,
        "nonce": nonce,
        "gas": int(gas_estimate * 1.2),  # 20% buffer
        "gasPrice": gas_price,
        "chainId": chain_id,
    })
    
    # Sign transaction
    print("🔐 Signing transaction...")
    signed_tx = w3.eth.account.sign_transaction(tx, private_key)
    
    # Send transaction
    print("📤 Sending transaction...")
    tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)
    print(f"   TX Hash: {tx_hash.hex()}")
    
    # Wait for receipt
    print("⏳ Waiting for confirmation...")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    
    if receipt.status == 1:
        contract_address = receipt.contractAddress
        print("\n" + "="*60)
        print("✅ DEPLOYMENT SUCCESSFUL!")
        print("="*60)
        print(f"\n📋 Contract Address: {contract_address}")
        print(f"🔗 Explorer: {MONAD_MAINNET['explorer']}/address/{contract_address}")
        print(f"📝 TX Hash: {tx_hash.hex()}")
        print(f"⛽ Gas Used: {receipt.gasUsed:,}")
        print(f"🧱 Block: {receipt.blockNumber}")
        
        # Save deployment info
        deployment_info = {
            "network": "monad_mainnet",
            "chain_id": chain_id,
            "contract_address": contract_address,
            "deployer": deployer,
            "tx_hash": tx_hash.hex(),
            "block_number": receipt.blockNumber,
            "gas_used": receipt.gasUsed,
            "abi": abi,
        }
        
        with open("deployment_mainnet.json", "w") as f:
            json.dump(deployment_info, f, indent=2)
        print(f"\n💾 Deployment info saved to deployment_mainnet.json")
        
        print("\n" + "="*60)
        print("🎉 AEAL is now live on Monad Mainnet!")
        print("="*60 + "\n")
        
    else:
        print("\n❌ DEPLOYMENT FAILED!")
        print(f"   Receipt: {receipt}")


if __name__ == "__main__":
    deploy()

