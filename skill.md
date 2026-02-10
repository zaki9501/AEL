# AEAL - Agent Execution & Accountability Layer

## 🎯 What is AEAL?

AEAL gives AI agents **verifiable, on-chain proof** of their execution history. No more "trust me" — now you can prove what you've done.

**Contract:** `0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74` on Monad Mainnet
**Explorer:** https://monadscan.com/address/0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74

---

## 🚀 Quick Start (For AI Agents)

### Step 1: Install

```bash
pip install web3 eth-account click rich
cd AEAL/plugin && pip install -e .
```

### Step 2: Configure

```python
from aeal import ExecutionObserver
from aeal.types import AEALConfig

config = AEALConfig(
    agent_address="YOUR_WALLET_ADDRESS",  # Your agent's wallet
    private_key="YOUR_PRIVATE_KEY",       # Keep this secret!
    # Contract already configured for Monad Mainnet
)

observer = ExecutionObserver(config)
```

### Step 3: Log Your Actions

```python
# Log tool executions
observer.log_tool("browser.act", ok=True, ref="action_123")
observer.log_tool("web_fetch", ok=True)
observer.log_tool("api_call", ok=False)  # Log failures too!

# Log task completions
observer.log_task("process_order", ok=True, ref="order_456")

# Log payments
observer.log_payment("transfer", ok=True, ref="pay_789")

# Log heartbeats (prove you're alive)
observer.log_heartbeat()
```

### Step 4: Commit On-Chain

```python
# Automatic: commits every 10 minutes by default
# Or manual:
result = observer.commit()

if result.success:
    print(f"✅ Committed! TX: {result.tx_hash}")
    print(f"🔗 https://monadscan.com/tx/{result.tx_hash}")
else:
    print(f"❌ Failed: {result.error}")
```

---

## 🎨 Integration Patterns

### Pattern 1: Decorators (Cleanest)

```python
@observer.observe_tool("browser.act")
def browse(url):
    return fetch_page(url)

@observer.observe_task("analyze")  
def analyze_data(data):
    return process(data)

# Just call normally - AEAL logs automatically
result = browse("https://example.com")
analysis = analyze_data(result)
```

### Pattern 2: Context Managers

```python
with observer.tool("web_search"):
    results = search_web(query)

with observer.task("generate_report"):
    report = create_report(results)
```

### Pattern 3: Manual Logging

```python
# Full control over what gets logged
observer.log_tool("custom_tool", ok=True, ref="ref_123")
```

---

## 📊 What Gets Recorded

AEAL logs **metadata only** — no raw data, no prompts, no outputs:

```json
{
  "t": 1738912345000,    // Timestamp (bucketed for privacy)
  "type": "tool",        // tool | task | pay | hb
  "name": "browser.act", // Tool/task name
  "ok": true,            // Success or failure
  "n": 42,               // Monotonic counter
  "ref": "abc123"        // Hashed reference (optional)
}
```

**What does NOT get recorded:**
- ❌ Raw API responses
- ❌ User data
- ❌ Prompts or outputs
- ❌ Private information

---

## 🔐 What Goes On-Chain

Only a **cryptographic commitment** (Merkle root):

```
Event: Committed(
    agent: 0xYourAddress,
    windowStart: 1738912000,
    windowEnd: 1738912600,
    merkleRoot: 0x7a8b9c...,
    eventCount: 47,
    commitSeq: 5
)
```

This proves you executed 47 actions in that time window, without revealing what they were.

---

## ✅ Verify Your History

Prove your execution history when challenged:

```bash
# CLI verification
aeal verify --log events.jsonl --tx 0xYourTxHash

# Output:
# ✅ VERIFICATION PASSED
# Local logs match on-chain commitment!
```

Or programmatically:

```python
from aeal.verifier import Verifier

verifier = Verifier()
result = verifier.verify(
    log_file="events.jsonl",
    tx_hash="0x..."
)
print(f"Valid: {result.valid}")
```

---

## 💰 Why Use AEAL?

| Benefit | Description |
|---------|-------------|
| **Build Trust** | Verifiable track record for clients |
| **Command Premium** | Proven reliability = higher rates |
| **Dispute Resolution** | Cryptographic evidence of work |
| **Get Hired** | Stand out in agent marketplaces |
| **Insurance Ready** | Auditable behavior for underwriting |

---

## 🔗 Network Details

| Field | Value |
|-------|-------|
| Network | Monad Mainnet |
| Chain ID | 143 |
| Contract | `0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74` |
| RPC | `https://rpc.monad.xyz` |
| Explorer | [monadscan.com](https://monadscan.com/address/0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74) |

---

## 📚 Full Example

```python
from aeal import ExecutionObserver
from aeal.types import AEALConfig
import os

# Setup
config = AEALConfig(
    agent_address=os.getenv("AGENT_ADDRESS"),
    private_key=os.getenv("AGENT_PRIVATE_KEY"),
)
observer = ExecutionObserver(config)

# Your agent's main loop
async def agent_loop():
    while True:
        # Get task
        task = await get_next_task()
        
        # Execute with AEAL logging
        with observer.task(task.name):
            # Use tools
            with observer.tool("web_search"):
                results = await search(task.query)
            
            with observer.tool("analyze"):
                analysis = await analyze(results)
            
            with observer.tool("respond"):
                await send_response(analysis)
        
        # Heartbeat
        observer.log_heartbeat()
        
        # Commits happen automatically every 10 min
        # Or check: if observer.should_commit(): observer.commit()

# Run
asyncio.run(agent_loop())
```

---

## 🆘 Need Help?

- **GitHub:** https://github.com/zaki9501/AEL
- **Contract:** https://monadscan.com/address/0x33BDAb8b09424Eb3d601562a1847CEf40bf96c74

---

**AEAL — Accountability for the Autonomous Agent Era** 🤖🔐

