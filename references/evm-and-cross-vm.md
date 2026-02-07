# Flow EVM & Cross-VM Bridge

## Table of Contents
- Flow EVM Architecture
- Deploying Solidity on Flow EVM
- Cadence Owned Accounts (COA)
- Calling EVM from Cadence (EVM.run)
- Cross-VM Token Bridge
- Cadence Arch Precompile (VRF, Block Height from Solidity)
- Batched Atomic EVM Transactions
- Cross-VM App Development (wagmi/viem/RainbowKit)
- Gasless / Sponsored EVM Transactions

## Flow EVM Architecture

Flow EVM is **EVM-equivalent** (not just compatible) — it runs the same bytecode as Ethereum mainnet. Key differences from L2s:

- Runs natively at Flow L1 (not a rollup or sidechain)
- BFT finality in seconds (not 7 days like optimistic rollups)
- EVM transactions are wrapped in Cadence transactions for execution
- COAs (Cadence Owned Accounts) bridge control between VMs
- Cadence can call EVM contracts directly and vice versa via precompile

### Two Account Types on Flow EVM

| Type | Controlled By | Created Via |
|---|---|---|
| **EOA** | Private key (standard Ethereum) | MetaMask, ethers.js, etc. |
| **COA** | Cadence resource (on-chain) | Cadence transaction |

COAs are the bridge — a Cadence account owns an EVM address and can execute EVM transactions programmatically.

## Deploying Solidity on Flow EVM

Standard Ethereum tooling works unchanged:

### Hardhat

```javascript
// hardhat.config.js
module.exports = {
  networks: {
    flowMainnet: {
      url: "https://mainnet.evm.nodes.onflow.org",
      chainId: 747,
      accounts: ["0xYOUR_PRIVATE_KEY"],
    },
    flowTestnet: {
      url: "https://testnet.evm.nodes.onflow.org",
      chainId: 545,
      accounts: ["0xYOUR_PRIVATE_KEY"],
    },
  },
};

// Deploy: npx hardhat run scripts/deploy.js --network flowMainnet
```

### Foundry

```toml
# foundry.toml
[rpc_endpoints]
flow_mainnet = "https://mainnet.evm.nodes.onflow.org"
flow_testnet = "https://testnet.evm.nodes.onflow.org"
```

```bash
# Deploy
forge create --rpc-url flow_mainnet --private-key $PRIVATE_KEY src/MyContract.sol:MyContract

# Verify
forge verify-contract --chain 747 <address> MyContract
```

### Standard JSON-RPC Methods

All standard Ethereum methods work: `eth_sendRawTransaction`, `eth_call`, `eth_getBalance`, `eth_getCode`, `eth_getTransactionReceipt`, `eth_estimateGas`, `eth_gasPrice`, `eth_chainId`, `eth_blockNumber`, etc.

## Cadence Owned Accounts (COA)

A COA is a Cadence resource that owns and controls an EVM address. This is the key bridge between VMs.

### Creating a COA

```cadence
import EVM from 0xEVM

transaction {
    prepare(signer: auth(SaveValue, IssueStorageCapabilityController) &Account) {
        // Create COA resource — this generates an EVM address
        let coa <- EVM.createCadenceOwnedAccount()

        // Save to storage
        signer.storage.save(<-coa, to: /storage/evm)

        // Publish capability for public access
        let cap = signer.capabilities.storage.issue<&EVM.CadenceOwnedAccount>(/storage/evm)
        signer.capabilities.publish(cap, at: /public/evm)
    }
}
```

### COA Properties

- Address format: 20-byte EVM address with leading zeros (e.g., `0x000000000000000000000002...`)
- Derived from Cadence resource UUID (NOT from private keys)
- Only the Cadence resource holder can submit EVM transactions
- Multiple EVM transactions can execute atomically from one COA

### Executing EVM Transactions from COA

```cadence
import EVM from 0xEVM

transaction(evmContractAddress: String, calldata: String, gasLimit: UInt64, value: UFix64) {
    let coa: auth(EVM.Call) &EVM.CadenceOwnedAccount

    prepare(signer: auth(BorrowValue) &Account) {
        self.coa = signer.storage.borrow<auth(EVM.Call) &EVM.CadenceOwnedAccount>(
            from: /storage/evm
        ) ?? panic("No COA found")
    }

    execute {
        let result = self.coa.call(
            to: EVM.addressFromString(evmContractAddress),
            data: calldata.decodeHex(),
            gasLimit: gasLimit,
            value: EVM.Balance(attoflow: UInt(value * 1_000_000_000_000_000_000.0))
        )

        assert(result.status == EVM.Status.successful, message: "EVM call failed")
    }
}
```

### COA Entitlements

```cadence
// Fine-grained access control for COA operations
entitlement EVM.Call      // Execute EVM transactions
entitlement EVM.Deploy    // Deploy EVM contracts
entitlement EVM.Owner     // Full COA ownership

// Issue a capability with specific entitlements
let cap = signer.capabilities.storage.issue<
    auth(EVM.Call) &EVM.CadenceOwnedAccount
>(/storage/evm)
// Holder of this capability can CALL but not DEPLOY
```

## Calling EVM from Cadence (EVM.run)

Cadence can directly call EVM contracts without separate user transactions:

### EVM.run (Non-reverting)

```cadence
// Execute EVM transaction — does NOT revert outer Cadence transaction on failure
let result = EVM.run(
    tx: evmTransaction,
    coinbase: coinbaseAddress
)

// Check status
switch result.status {
case EVM.Status.successful:
    // Success — parse result.data
case EVM.Status.failed:
    // EVM error (out of gas, revert, etc.) — included in block, state may change
case EVM.Status.invalid:
    // Validation error (bad nonce, etc.) — NOT included in block, no state change
}
```

### EVM.mustRun (Reverting)

```cadence
// Reverts the entire Cadence transaction if EVM call is invalid
let result = EVM.mustRun(
    tx: evmTransaction,
    coinbase: coinbaseAddress
)
// Only reaches here if status != invalid
```

### Static Calls (Read-Only)

```cadence
// Query EVM state without modifying it
let result = coa.call(
    to: contractAddress,
    data: encodedCalldata,
    gasLimit: 100000,
    value: EVM.Balance(attoflow: 0)
)
// result.data contains ABI-encoded return value
```

## Cross-VM Token Bridge

The VM Bridge enables permissionless, atomic movement of assets between Cadence and Flow EVM.

### How It Works

| Direction | Cadence-Native Assets | EVM-Native Assets |
|---|---|---|
| **Cadence → EVM** | Escrowed in bridge account, ERC-20/721 minted | Unlocked from bridge escrow |
| **EVM → Cadence** | Unlocked from bridge escrow | Escrowed in EVM, Cadence token minted |

### Bridge Cadence FT → EVM ERC-20

```cadence
import FlowEVMBridge from 0xBRIDGE
import FungibleToken from 0xFUNGIBLETOKEN

transaction(amount: UFix64, evmRecipient: String) {
    let vault: @{FungibleToken.Vault}
    let coa: auth(EVM.Call) &EVM.CadenceOwnedAccount

    prepare(signer: auth(BorrowValue) &Account) {
        // Withdraw tokens
        let vaultRef = signer.storage.borrow<auth(FungibleToken.Withdraw) &{FungibleToken.Provider}>(
            from: /storage/flowTokenVault
        ) ?? panic("No vault")
        self.vault <- vaultRef.withdraw(amount: amount)

        // Get COA for EVM interaction
        self.coa = signer.storage.borrow<auth(EVM.Call) &EVM.CadenceOwnedAccount>(
            from: /storage/evm
        ) ?? panic("No COA")
    }

    execute {
        // Bridge tokens to EVM — atomic, same transaction
        FlowEVMBridge.bridgeTokensToEVM(
            vault: <-self.vault,
            to: self.coa
        )
    }
}
```

### Bridge EVM ERC-20 → Cadence FT

```cadence
import FlowEVMBridge from 0xBRIDGE

transaction(evmContractAddress: String, amount: UInt256) {
    let coa: auth(EVM.Call) &EVM.CadenceOwnedAccount

    prepare(signer: auth(BorrowValue, SaveValue) &Account) {
        self.coa = signer.storage.borrow<auth(EVM.Call) &EVM.CadenceOwnedAccount>(
            from: /storage/evm
        ) ?? panic("No COA")
    }

    execute {
        // Bridge from EVM back to Cadence
        let vault <- FlowEVMBridge.bridgeTokensFromEVM(
            owner: self.coa,
            type: Type<@FlowToken.Vault>(),
            amount: amount
        )
        // Deposit into Cadence vault
        // ...
    }
}
```

### Key Bridge Properties

- **Permissionless**: Any token matching FT/NFT standards can bridge
- **Atomic**: Bridge + use in same transaction
- **Fees**: Small fee for onboarding and bridging (prevents spam)
- **Asset onboarding**: First bridge of an asset deploys template contract
- **WFLOW**: Special association for FLOW ↔ WFLOW (ERC-20)
  - Testnet & Mainnet: `0xd3bF53DAC106A0290B0483EcBC89d40FcC961f3e`

## Cadence Arch Precompile

Access Flow-native features from Solidity via the Cadence Arch precompile:

**Address**: `0x0000000000000000000000010000000000000001`

### Available Functions

```solidity
// Interface for Cadence Arch precompile
interface CadenceArch {
    // Get current Flow block height (more predictable than EVM block)
    function FlowBlockHeight() external view returns (uint64);

    // Get protocol-level random number (VRF, no oracle needed)
    function revertibleRandom() external view returns (uint64);

    // Verify COA ownership proof
    function VerifyCOAOwnershipProof(
        bytes32 _hash,
        bytes memory _signature
    ) external view returns (bool);
}
```

### Solidity Usage Example

```solidity
pragma solidity ^0.8.0;

contract FlowFeatures {
    address constant CADENCE_ARCH = 0x0000000000000000000000010000000000000001;

    function getRandomNumber() public view returns (uint64) {
        (bool ok, bytes memory data) = CADENCE_ARCH.staticcall(
            abi.encodeWithSignature("revertibleRandom()")
        );
        require(ok, "VRF call failed");
        return abi.decode(data, (uint64));
    }

    function getFlowBlockHeight() public view returns (uint64) {
        (bool ok, bytes memory data) = CADENCE_ARCH.staticcall(
            abi.encodeWithSignature("FlowBlockHeight()")
        );
        require(ok, "Block height call failed");
        return abi.decode(data, (uint64));
    }
}
```

**Key advantages**: Free VRF (no Chainlink fees), no oracle dependency, protocol-level security.

## Batched Atomic EVM Transactions

COAs enable multiple EVM transactions to execute atomically in one Cadence transaction:

```cadence
import EVM from 0xEVM

transaction {
    let coa: auth(EVM.Call) &EVM.CadenceOwnedAccount

    prepare(signer: auth(BorrowValue) &Account) {
        self.coa = signer.storage.borrow<auth(EVM.Call) &EVM.CadenceOwnedAccount>(
            from: /storage/evm
        ) ?? panic("No COA")
    }

    execute {
        // Step 1: Approve token spend
        let approveResult = self.coa.call(
            to: tokenAddress,
            data: approveCalldata,
            gasLimit: 100000,
            value: EVM.Balance(attoflow: 0)
        )
        assert(approveResult.status == EVM.Status.successful, message: "Approve failed")

        // Step 2: Swap on DEX
        let swapResult = self.coa.call(
            to: dexAddress,
            data: swapCalldata,
            gasLimit: 200000,
            value: EVM.Balance(attoflow: 0)
        )
        assert(swapResult.status == EVM.Status.successful, message: "Swap failed")

        // Step 3: Stake LP tokens
        let stakeResult = self.coa.call(
            to: stakingAddress,
            data: stakeCalldata,
            gasLimit: 150000,
            value: EVM.Balance(attoflow: 0)
        )
        assert(stakeResult.status == EVM.Status.successful, message: "Stake failed")

        // ALL THREE succeed or ALL revert — single user signature
    }
}
```

This is a major UX improvement: approve + swap + stake in one click.

## Cross-VM App Development

### FCL Wagmi Adapter

Build apps that use both Cadence and EVM with the wagmi/viem/RainbowKit stack:

```bash
npm install @onflow/fcl @onflow/fcl-ethereum-provider @onflow/fcl-rainbowkit-adapter
```

```typescript
// wagmi config with Flow support
import { fclWagmiAdapter } from "@onflow/fcl-rainbowkit-adapter";

const config = createConfig({
  chains: [flowMainnet],
  connectors: [fclWagmiAdapter()],
  transports: { [flowMainnet.id]: http("https://mainnet.evm.nodes.onflow.org") },
});
```

### Batched Write Hook

```typescript
// Custom hook for batched EVM transactions via Cadence
function useBatchTransactions() {
  // Detect if user has Cadence-compatible wallet
  // If yes: batch multiple EVM calls into single atomic Cadence tx
  // If no: fall back to sequential EVM transactions
}
```

## Gasless / Sponsored EVM Transactions

### Sponsored EVM Endpoint

Set up a custom RPC endpoint that sponsors all gas fees:

```bash
# Configure gateway with sponsored gas
# Set GAS_PRICE=0 on service account
# All transactions through this endpoint are gas-free
```

**Use cases**: Embedded wallets, gaming, onboarding, backend services.

**Limitation**: Only works with controlled RPC node (not MetaMask on frontend).

### Cadence-Level Sponsorship (Payer Role)

For Cadence transactions wrapping EVM calls, use the payer role:

```
Agent (authorizer) signs the COA call →
Sponsor (payer) pays gas for the Cadence transaction →
Agent's EVM operations execute gas-free
```

This combines Flow's native payer separation with EVM execution for fully gasless agent operation.
