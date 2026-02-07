# Flow SDKs & FCL Reference

## Table of Contents
- React SDK (`@onflow/react-sdk`) — Recommended for React apps
- FCL (JavaScript/TypeScript) — Primary JS SDK
- Flow Go SDK
- Python SDK
- EVM Tooling (ethers/viem/wagmi)
- Key Patterns for Agents

## React SDK (`@onflow/react-sdk`) — Recommended for React Apps

The Flow React SDK wraps FCL in idiomatic React hooks and components. It's designed to be AI-friendly — hooks follow standard React patterns that LLMs generate reliably. Built on `@tanstack/react-query` for caching, revalidation, and background refetching.

### Installation

```bash
npm install @onflow/react-sdk
```

### FlowProvider Setup

Wrap your app in `FlowProvider` to configure blockchain connectivity:

```jsx
import { FlowProvider } from "@onflow/react-sdk"

function App() {
  return (
    <FlowProvider
      config={{
        accessNodeUrl: "https://rest-mainnet.onflow.org",
        flowNetwork: "mainnet",
        appDetailTitle: "My Agent App",
      }}
      colorMode="system"
    >
      {children}
    </FlowProvider>
  )
}
```

### Cadence Hooks

| Hook | Purpose | Returns |
|---|---|---|
| `useFlowQuery` | Execute a Cadence script (read-only) | `{ data, isLoading, error, refetch }` |
| `useFlowQueryRaw` | Same as above but returns raw undecoded response | `{ data, isLoading, error, refetch }` |
| `useFlowMutate` | Send a Cadence transaction | `{ mutate, data: txId, isPending }` |
| `useFlowCurrentUser` | Manage authentication and current user | `{ user, authenticate, unauthenticate }` |
| `useFlowTransactionStatus` | Monitor a transaction's status in real time | `{ status, error, events }` |
| `useFlowAccount` | Fetch account details and balances | `{ data: account, isLoading }` |
| `useFlowBlock` | Query block data (sealed, by ID, or by height) | `{ data: block, isLoading }` |
| `useFlowChainId` | Get the current network chain ID | `string` |
| `useFlowEvents` | Subscribe to real-time blockchain events | `{ events, isLoading }` |
| `useFlowRevertibleRandom` | Generate pseudorandom values via on-chain `revertibleRandom` | `{ data: number }` |
| `useFlowConfig` | Access current Flow configuration | `config object` |
| `useFlowNftMetadata` | Fetch NFT metadata (display, traits, rarity, collection) | `{ data: metadata }` |
| `useFlowAuth` | Get authorization function for transactions | `authz function` |
| `useFlowClient` | Get the underlying FlowClient instance | `FlowClient` |
| `useDarkMode` | Access dark mode state from FlowProvider | `{ isDark }` |

### Cross-VM Hooks (Cadence ↔ Flow EVM)

These hooks bridge both VMs in a single React component:

| Hook | Purpose |
|---|---|
| `useCrossVmBatchTransaction` | Execute multiple EVM transactions in one atomic Cadence transaction |
| `useCrossVmTokenBalance` | Fetch token balance across both Cadence and EVM for a user |
| `useCrossVmSpendToken` | Spend tokens cross-VM — provide addresses, ABIs, and args |
| `useCrossVmSpendNft` | Spend NFTs cross-VM with simplified interface |
| `useCrossVmTransactionStatus` | Monitor cross-VM transaction status |

### Pre-built Components

```jsx
import { Connect, TransactionDialog } from "@onflow/react-sdk"

// One-line wallet connection
<Connect />

// Transaction status dialog
<TransactionDialog
  txId={txId}
  pendingTitle="Sending tokens..."
  successTitle="Transfer complete!"
  closeOnSuccess={true}
/>
```

### Example: Query + Mutate

```jsx
import { useFlowQuery, useFlowMutate } from "@onflow/react-sdk"

function Counter() {
  // Read (free, auto-fetches on mount)
  const { data: count, refetch } = useFlowQuery({
    cadence: `
      import Counter from 0xCounter
      access(all) fun main(): Int { return Counter.getCount() }
    `,
    enabled: true,
  })

  // Write (costs gas)
  const { mutate: increment, isPending } = useFlowMutate()

  const handleIncrement = () => {
    increment(
      {
        cadence: `
          import Counter from 0xCounter
          transaction { execute { Counter.increment() } }
        `,
        limit: 1000,
      },
      { onSuccess: () => refetch() }
    )
  }

  return (
    <div>
      <p>Count: {count}</p>
      <button onClick={handleIncrement} disabled={isPending}>
        {isPending ? "Sending..." : "Increment"}
      </button>
    </div>
  )
}
```

### Example: Cross-VM Batch Transaction

```jsx
import { useCrossVmBatchTransaction } from "@onflow/react-sdk"

function BatchSwap() {
  const { mutate: batchTx, isPending } = useCrossVmBatchTransaction()

  const handleBatch = () => {
    batchTx({
      calls: [
        { to: "0xTokenAddress", abi: erc20Abi, functionName: "approve", args: [routerAddr, amount] },
        { to: "0xRouterAddress", abi: routerAbi, functionName: "swap", args: [tokenIn, tokenOut, amount] },
      ],
    })
  }

  return <button onClick={handleBatch} disabled={isPending}>Approve + Swap (Atomic)</button>
}
```

### When to use React SDK vs FCL

- **React SDK**: Building React/Next.js frontends. Hooks handle caching, loading states, and reactivity automatically. Cross-VM hooks simplify EVM bridging.
- **FCL directly**: Node.js backends, non-React frontends, agent scripts, or when you need lower-level control.

Docs: https://developers.flow.com/build/tools/react-sdk
Hooks reference: https://developers.flow.com/build/tools/react-sdk/hooks

---

## FCL (Flow Client Library) — JavaScript/TypeScript

### Installation

```bash
npm install @onflow/fcl @onflow/typedefs
```

### Configuration

```javascript
import * as fcl from "@onflow/fcl";

// Testnet
fcl.config({
  "accessNode.api": "https://rest-testnet.onflow.org",
  "discovery.wallet": "https://fcl-discovery.onflow.org/testnet/authn",
  "flow.network": "testnet"
});

// Mainnet
fcl.config({
  "accessNode.api": "https://rest-mainnet.onflow.org",
  "discovery.wallet": "https://fcl-discovery.onflow.org/mainnet/authn",
  "flow.network": "mainnet"
});

// Local emulator
fcl.config({
  "accessNode.api": "http://localhost:8888",
  "flow.network": "local"
});
```

### Query (Read-Only Scripts)

```javascript
const balance = await fcl.query({
  cadence: `
    import FungibleToken from 0xFUNGIBLETOKEN
    import FlowToken from 0xFLOWTOKEN

    access(all) fun main(address: Address): UFix64 {
      let account = getAccount(address)
      let vaultRef = account.capabilities.borrow<&{FungibleToken.Balance}>(
        /public/flowTokenBalance
      ) ?? panic("Could not borrow balance")
      return vaultRef.balance
    }
  `,
  args: (arg, t) => [arg("0x1654653399040a61", t.Address)]
});
```

### Mutate (Send Transactions)

```javascript
const txId = await fcl.mutate({
  cadence: `
    import FungibleToken from 0xFUNGIBLETOKEN
    import FlowToken from 0xFLOWTOKEN

    transaction(amount: UFix64, to: Address) {
      let vault: @{FungibleToken.Vault}

      prepare(signer: auth(BorrowValue) &Account) {
        let vaultRef = signer.storage.borrow<auth(FungibleToken.Withdraw) &FlowToken.Vault>(
          from: /storage/flowTokenVault
        ) ?? panic("Could not borrow vault")
        self.vault <- vaultRef.withdraw(amount: amount)
      }

      execute {
        let receiver = getAccount(to)
          .capabilities.borrow<&{FungibleToken.Receiver}>(/public/flowTokenReceiver)
          ?? panic("Could not borrow receiver")
        receiver.deposit(from: <-self.vault)
      }
    }
  `,
  args: (arg, t) => [
    arg("10.0", t.UFix64),
    arg("0x01cf0e2f2f715450", t.Address)
  ],
  limit: 1000
});

// Wait for finality
const txResult = await fcl.tx(txId).onceSealed();
console.log("Status:", txResult.status); // 4 = sealed
console.log("Events:", txResult.events);
```

### Gasless / Sponsored Transactions

```javascript
// Payer is a different account from the authorizer
const txId = await fcl.mutate({
  cadence: transactionCode,
  args: (arg, t) => [...],
  proposer: fcl.currentUser,
  authorizations: [fcl.currentUser],
  payer: sponsorAuthz,  // Sponsor pays gas
  limit: 1000
});
```

### Authentication (Wallet Discovery)

```javascript
// Trigger wallet discovery popup
await fcl.authenticate();

// Get current user
const user = fcl.currentUser.snapshot();
// user.addr = "0x..."
// user.loggedIn = true

// Subscribe to auth changes
fcl.currentUser.subscribe((user) => {
  console.log("User:", user.addr, user.loggedIn);
});

// Logout
await fcl.unauthenticate();
```

### Event Subscription

```javascript
// Subscribe to events
fcl.events("A.0x1654653399040a61.FlowToken.TokensWithdrawn").subscribe((event) => {
  console.log("Withdrawal:", event.data);
});

// Query past events
const events = await fcl.send([
  fcl.getEventsAtBlockHeightRange(
    "A.0x1654653399040a61.FlowToken.TokensWithdrawn",
    startHeight,
    endHeight
  )
]).then(fcl.decode);
```

### FCL Argument Types

```javascript
// Common types for fcl.arg()
t.Address     // "0x..."
t.String      // "hello"
t.UInt64      // "42"
t.UFix64      // "10.5" (always string, 8 decimals)
t.Int         // "42"
t.Bool        // true/false
t.Array(t.String)          // ["a", "b"]
t.Dictionary({key: t.String, value: t.UInt64})
t.Optional(t.Address)      // null or "0x..."
t.Path                     // { domain: "storage", identifier: "vault" }
```

## Flow Go SDK

```bash
go get github.com/onflow/flow-go-sdk
```

```go
import (
    "context"
    "github.com/onflow/flow-go-sdk"
    "github.com/onflow/flow-go-sdk/access/grpc"
)

// Connect
client, err := grpc.NewClient(grpc.MainnetHost)
// grpc.TestnetHost for testnet
defer client.Close()

// Get account
account, err := client.GetAccount(context.Background(), flow.HexToAddress("0x1654653399040a61"))

// Execute script
value, err := client.ExecuteScriptAtLatestBlock(ctx, []byte(`
    access(all) fun main(): String { return "hello" }
`), nil)

// Send transaction
tx := flow.NewTransaction().
    SetScript([]byte(cadenceCode)).
    SetProposalKey(account.Address, 0, account.Keys[0].SequenceNumber).
    SetPayer(account.Address).
    AddAuthorizer(account.Address).
    SetGasLimit(1000)

err = tx.SignEnvelope(account.Address, 0, signer)
err = client.SendTransaction(ctx, *tx)
result, err := client.GetTransactionResult(ctx, tx.ID())
```

## Python SDK

```bash
pip install flow-py-sdk
```

```python
from flow_py_sdk import flow_client, cadence, Tx

# Connect
async with flow_client(host="access.mainnet.nodes.onflow.org", port=9000) as client:
    # Get account
    account = await client.get_account(address=bytes.fromhex("1654653399040a61"))

    # Execute script
    result = await client.execute_script(
        script=cadence.py_to_cadence("""
            access(all) fun main(addr: Address): UFix64 { ... }
        """),
        arguments=[cadence.Address.from_hex("0x1654653399040a61")]
    )
```

## EVM Tooling (for Flow EVM)

Standard Ethereum tools work unchanged on Flow EVM:

```javascript
// ethers.js
import { ethers } from "ethers";
const provider = new ethers.JsonRpcProvider("https://mainnet.evm.nodes.onflow.org");
const balance = await provider.getBalance("0x...");

// viem
import { createPublicClient, http } from "viem";
import { flowMainnet } from "viem/chains";
const client = createPublicClient({ chain: flowMainnet, transport: http() });

// wagmi + RainbowKit — works out of the box
```

## Key Patterns for Agents

### Non-Custodial Agent Pattern
1. Agent generates key pair (`flow keys generate`)
2. Create account with agent key (sponsor pays creation)
3. Agent signs transactions with its own key
4. Parent account can link for oversight (hybrid custody)

### Custodial / Sponsored Pattern
1. Backend holds keys for agent account
2. Agent requests transactions via API
3. Backend signs and submits
4. Payer role enables gasless execution for end users

### Query-Only Agent Pattern
1. No keys needed — scripts are free
2. Agent reads any public on-chain state
3. Useful for monitoring, analytics, price feeds
