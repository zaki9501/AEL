# AEAL - Agent Execution & Accountability Layer

**Verifiable execution history for autonomous AI agents.**

AEAL is an OpenClaw plugin that records cryptographic proofs of agent execution on-chain, without logging raw data. It gives agents a public, verifiable memory of what they've done.

## 🎯 The Problem

Today's AI agents can:
- ✅ Act autonomously
- ✅ Make payments
- ✅ Claim reputation

But they lack:
- ❌ Verifiable execution history
- ❌ Accountability
- ❌ Auditable behavior over time

This makes agent marketplaces risky, long-running agents untrustworthy, and payments disconnected from behavior.

## 💡 The Solution

AEAL provides a **cryptographic accountability layer**:

1. **Observe** - Hook into agent execution (tools, tasks, payments, heartbeats)
2. **Log** - Record metadata locally (no raw data)
3. **Commit** - Submit Merkle root on-chain (Monad)
4. **Verify** - Prove execution history when challenged

```
┌─────────────────────────────────────────────────────────────┐
│                        AEAL Flow                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   Agent Execution    →    Local Log    →    Merkle Tree    │
│   (tools, tasks)         (JSONL)           (compute root)  │
│                                                   │         │
│                                                   ▼         │
│                                            On-Chain Commit  │
│                                            (Monad tx)       │
│                                                   │         │
│                                                   ▼         │
│                                             Verification    │
│                                            (prove history)  │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## 🔐 What Goes On-Chain

Only cryptographic commitments:

```solidity
event Committed(
    address indexed agent,      // Agent identity
    uint64 indexed windowStart, // Time window start
    uint64 indexed windowEnd,   // Time window end
    bytes32 merkleRoot,         // Root of all events
    uint32 eventCount,          // Number of events
    bytes32 refsHash,           // Payment references (optional)
    uint64 commitSeq            // Sequence number
);
```

**What does NOT go on-chain:**
- ❌ Raw logs
- ❌ API responses
- ❌ Private data
- ❌ Prompts
- ❌ Tool outputs

## 📦 Components

### 1. Smart Contract (`contracts/AEALCommitments.sol`)

Minimal Solidity contract for Monad:
- Event-first design (cheap gas)
- EIP-712 signed commits
- Anti-replay protection
- ~100k gas per commit

### 2. Python Plugin (`plugin/aeal/`)

OpenClaw integration:
- `ExecutionObserver` - Hooks into agent execution
- `EventLogger` - Append-only JSONL logging
- `MerkleTree` - Builds Merkle trees from events
- `EIP712Signer` - Signs commitments
- `CommitmentEngine` - Manages commit lifecycle
- `Verifier` - Verifies logs against on-chain commits

### 3. CLI (`aeal` command)

```bash
# Verify local logs against on-chain commitment (Monad Mainnet)
aeal verify --log events.jsonl --tx 0x123... --rpc https://rpc.monad.xyz --contract 0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74

# Inspect a log file
aeal inspect --log events.jsonl

# Build commitment offline
aeal build --log events.jsonl --output window.json
```

## 🚀 Quick Start

### Installation

```bash
cd AEAL/plugin
pip install -e .
```

### Basic Usage

```python
from aeal import ExecutionObserver
from aeal.types import AEALConfig

# Configure (Monad Mainnet - contract already deployed!)
config = AEALConfig(
    agent_address="0x...",
    private_key="...",
    # Contract deployed on Monad Mainnet
    contract_address="0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74",
    rpc_url="https://rpc.monad.xyz",
    commit_interval_seconds=600,  # 10 minutes
    max_events_per_window=50,
)

# Create observer
observer = ExecutionObserver(config)

# Log tool executions
observer.log_tool("browser.act", ok=True, ref="req_123")
observer.log_tool("web_fetch", ok=True)
observer.log_task("process_data", ok=True)

# Commit to chain (automatic or manual)
result = observer.commit()
print(f"TX: {result.tx_hash}")
```

### Decorator Pattern

```python
@observer.observe_tool("browser.act")
def browser_act(url):
    return fetch(url)

@observer.observe_task("analyze")
def analyze_data(data):
    return process(data)
```

### Context Manager

```python
with observer.tool("web_fetch"):
    response = requests.get(url)

with observer.task("process"):
    result = process(data)
```

## 📊 Event Schema

Minimal, privacy-preserving event format:

```json
{
  "t": 1738912345000,    // Timestamp (bucketed to 60s)
  "type": "tool",        // tool | task | pay | hb
  "name": "browser.act", // Tool/task name
  "ok": true,            // Success/failure
  "n": 123,              // Monotonic counter
  "ref": "abc123"        // Hashed reference (optional)
}
```

## 🔍 Verification

When challenged, an agent can prove their execution history:

```bash
# Verify using transaction hash
aeal verify \
  --log events.jsonl \
  --tx 0x123... \
  --rpc https://testnet.monad.xyz \
  --contract 0xABC...

# Output:
# ✅ VERIFICATION PASSED
# Local logs match on-chain commitment!
# Computed: 0x7a8b9c...
# On-chain: 0x7a8b9c...
```

## 🎬 Demo

Run the demo script:

```bash
# Offline demo (no chain required)
python AEAL/demo/demo.py --offline

# On-chain demo (Monad Mainnet)
python AEAL/demo/demo.py \
  --private-key YOUR_KEY \
  --contract 0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74
```

Demo flow (2 minutes):
1. Simulate agent using tools
2. AEAL logs events locally
3. Build Merkle commitment
4. Submit on-chain (or simulate)
5. Verify logs match commitment

## 🏗️ Architecture

```
AEAL/
├── contracts/
│   └── AEALCommitments.sol    # Solidity contract
├── plugin/
│   ├── aeal/
│   │   ├── __init__.py
│   │   ├── types.py           # Type definitions
│   │   ├── logger.py          # Event logging
│   │   ├── merkle.py          # Merkle tree
│   │   ├── signer.py          # EIP-712 signing
│   │   ├── committer.py       # Commitment engine
│   │   ├── observer.py        # Execution observer
│   │   ├── verifier.py        # Verification
│   │   └── cli.py             # CLI commands
│   ├── requirements.txt
│   └── setup.py
├── demo/
│   └── demo.py                # Demo script
└── README.md
```

## 🔗 Integration with Agent Ecosystem

| Component | Role |
|-----------|------|
| **ERC-8004** | Agent identity & metadata |
| **OpenClaw Heartbeat** | Continuous execution loop |
| **x402** | Agent-native payments |
| **AEAL** | Accountability & history |
| **Monad** | Scalable settlement layer |

Together → **Agent Trust Infrastructure**

## 📈 Why This Matters

AEAL enables:
- **Hireable agents** - Verifiable track record
- **Higher pricing** - Proven reliability commands premium
- **Dispute resolution** - Cryptographic evidence
- **Insurance** - Auditable behavior for underwriting
- **Marketplaces** - Trust without intermediaries

## 🛠️ Development

### Deployed Contract

**AEAL is live on Monad Mainnet!**

| Network | Contract Address | Explorer |
|---------|-----------------|----------|
| Monad Mainnet | `0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74` | [View on Monadscan](https://monadscan.com/address/0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74) |

### Deploy Your Own (Optional)

```bash
# Using the deploy script
cd AEAL/deploy
python deploy_mainnet.py --private-key YOUR_KEY
```

### Run Tests

```bash
cd plugin
pytest
```

## 📄 License

MIT

---

**AEAL - Building accountability for the autonomous agent era.**

