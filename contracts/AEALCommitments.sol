// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title AEALCommitments
 * @notice Agent Execution & Accountability Layer - On-chain commitment storage
 * @dev Minimal gas design: event-first with anti-replay state only
 * 
 * Agents commit Merkle roots of their execution history windows.
 * Raw execution data stays off-chain; only cryptographic commitments are stored.
 */
contract AEALCommitments {
    
    // ============ Events ============
    
    /**
     * @notice Emitted when an agent commits an execution window
     * @param agent The agent's wallet address (identity)
     * @param windowStart Start timestamp of the execution window (unix seconds)
     * @param windowEnd End timestamp of the execution window (unix seconds)
     * @param merkleRoot Merkle root of all events in the window
     * @param eventCount Number of events in this window
     * @param refsHash Hash of payment/external references (0x0 if none)
     * @param commitSeq Monotonic sequence number for this agent
     */
    event Committed(
        address indexed agent,
        uint64 indexed windowStart,
        uint64 indexed windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq
    );

    // ============ State ============
    
    /// @notice Last commit sequence per agent (anti-replay)
    mapping(address => uint64) public lastCommitSeq;
    
    /// @notice Total commits across all agents
    uint256 public totalCommits;

    // ============ EIP-712 ============
    
    bytes32 public constant DOMAIN_TYPEHASH = keccak256(
        "EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
    );
    
    bytes32 public constant COMMIT_TYPEHASH = keccak256(
        "Commit(address agent,uint64 windowStart,uint64 windowEnd,bytes32 merkleRoot,uint32 eventCount,bytes32 refsHash,uint64 commitSeq)"
    );
    
    bytes32 public immutable DOMAIN_SEPARATOR;
    
    // ============ Constructor ============
    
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

    // ============ External Functions ============
    
    /**
     * @notice Commit an execution window on-chain
     * @param windowStart Start timestamp of the window
     * @param windowEnd End timestamp of the window
     * @param merkleRoot Merkle root of events
     * @param eventCount Number of events in window
     * @param refsHash Hash of payment references (0x0 for MVP)
     * @param commitSeq Sequence number (must be > lastCommitSeq for this agent)
     * @param sig EIP-712 signature from the agent
     */
    function commit(
        uint64 windowStart,
        uint64 windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq,
        bytes calldata sig
    ) external {
        // Recover signer from EIP-712 signature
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
            abi.encodePacked("\x19\x01", DOMAIN_SEPARATOR, structHash)
        );
        
        address signer = _recover(digest, sig);
        
        // Verify signer is the caller (agent)
        require(signer == msg.sender, "AEAL: invalid signature");
        
        // Anti-replay: enforce monotonic sequence
        require(commitSeq > lastCommitSeq[msg.sender], "AEAL: invalid sequence");
        
        // Validate window
        require(windowEnd > windowStart, "AEAL: invalid window");
        require(eventCount > 0, "AEAL: empty window");
        
        // Update state
        lastCommitSeq[msg.sender] = commitSeq;
        totalCommits++;
        
        // Emit event (primary storage mechanism)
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
    
    /**
     * @notice Commit without signature (caller is the agent)
     * @dev Simpler version for direct agent transactions
     */
    function commitDirect(
        uint64 windowStart,
        uint64 windowEnd,
        bytes32 merkleRoot,
        uint32 eventCount,
        bytes32 refsHash,
        uint64 commitSeq
    ) external {
        // Anti-replay: enforce monotonic sequence
        require(commitSeq > lastCommitSeq[msg.sender], "AEAL: invalid sequence");
        
        // Validate window
        require(windowEnd > windowStart, "AEAL: invalid window");
        require(eventCount > 0, "AEAL: empty window");
        
        // Update state
        lastCommitSeq[msg.sender] = commitSeq;
        totalCommits++;
        
        // Emit event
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

    // ============ View Functions ============
    
    /**
     * @notice Get the next valid commit sequence for an agent
     * @param agent The agent address
     * @return The next valid commitSeq value
     */
    function nextCommitSeq(address agent) external view returns (uint64) {
        return lastCommitSeq[agent] + 1;
    }
    
    /**
     * @notice Compute the EIP-712 digest for a commit
     * @dev Useful for off-chain signing
     */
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
            abi.encodePacked("\x19\x01", DOMAIN_SEPARATOR, structHash)
        );
    }

    // ============ Internal Functions ============
    
    /**
     * @notice Recover signer from signature
     * @param digest The message digest
     * @param sig The signature (65 bytes: r, s, v)
     */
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
        
        // EIP-2: Ensure s is in the lower half of the curve
        require(
            uint256(s) <= 0x7FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF5D576E7357A4501DDFE92F46681B20A0,
            "AEAL: invalid signature s"
        );
        
        // Adjust v if needed
        if (v < 27) {
            v += 27;
        }
        require(v == 27 || v == 28, "AEAL: invalid signature v");
        
        address signer = ecrecover(digest, v, r, s);
        require(signer != address(0), "AEAL: invalid signature");
        
        return signer;
    }
}

