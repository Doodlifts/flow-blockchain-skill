# x402: Agent-to-Agent Payments on Flow

## What is x402?

x402 is an open-source payment standard that uses the HTTP 402 "Payment Required" status code to enable automated, blockchain-based micropayments. It was developed by Coinbase and is maintained as an open standard at [x402.org](https://www.x402.org/).

For AI agents, x402 eliminates the need for API keys, subscriptions, or manual payment setup. An agent can discover a paid service, pay for it with a single HTTP request cycle, and receive the data — all autonomously.

**Why this matters for agents on Flow:**
- Agents can pay for services without human intervention
- Payments settle in ~1-2 seconds on Flow EVM
- No accounts, OAuth, or API keys needed
- Works with USDC and 4,000+ ERC-20 tokens
- Thirdweb operates x402 facilitators on Flow EVM (Chain ID 747)

## How x402 Works (3-Step Flow)

```
Agent                          Server                      Facilitator (thirdweb)
  |                              |                              |
  |-- GET /api/premium-data ---->|                              |
  |                              |                              |
  |<-- 402 Payment Required -----|                              |
  |    PAYMENT-REQUIRED header:  |                              |
  |    { payTo, amount, token,   |                              |
  |      network, resource }     |                              |
  |                              |                              |
  |  [Agent signs payment auth]  |                              |
  |                              |                              |
  |-- GET /api/premium-data ---->|                              |
  |   PAYMENT-SIGNATURE header   |-- POST /verify ------------->|
  |                              |<-- { valid: true } ----------|
  |                              |                              |
  |                              |-- POST /settle ------------->|
  |                              |<-- { txHash, settled } ------|
  |                              |                              |
  |<-- 200 OK + data ------------|                              |
  |    PAYMENT-RESPONSE header   |                              |
```

### Step 1: Server responds with 402 + payment requirements

The server returns HTTP 402 with a `PAYMENT-REQUIRED` header (Base64-encoded JSON):

```json
{
  "x402Version": 2,
  "accepts": [{
    "scheme": "exact",
    "network": "eip155:747",
    "maxAmountRequired": "100000",
    "resource": "/api/premium-data",
    "description": "Premium market data feed",
    "payTo": "0xServerWalletAddress",
    "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    "maxTimeoutSeconds": 30
  }]
}
```

Key fields:
- `network`: `eip155:747` = Flow Mainnet EVM, `eip155:545` = Flow Testnet EVM (uses CAIP-2 notation)
- `asset`: Token contract address (e.g., USDC on Flow EVM)
- `payTo`: Server's receiving wallet address
- `maxAmountRequired`: Amount in token's smallest unit

### Step 2: Agent signs and submits payment

The agent reads the requirements, signs an EIP-3009 (USDC) or EIP-2612 (other tokens) authorization, and retries the request with a `PAYMENT-SIGNATURE` header.

### Step 3: Server verifies and returns resource

The server forwards the signature to thirdweb's facilitator for verification and settlement, then returns the data with a `PAYMENT-RESPONSE` header containing the transaction hash.

## Client Integration (Agent Side)

### Using thirdweb SDK (recommended)

```javascript
import { createThirdwebClient } from "thirdweb";
import { wrapFetchWithPayment } from "thirdweb/x402";
import { privateKeyToAccount } from "thirdweb/wallets";

// Agent's wallet
const client = createThirdwebClient({ secretKey: process.env.THIRDWEB_SECRET_KEY });
const agentWallet = privateKeyToAccount({ client, privateKey: process.env.AGENT_PRIVATE_KEY });

// Wrap fetch — automatically handles 402 → sign → retry
const fetchWithPayment = wrapFetchWithPayment(fetch, client, agentWallet);

// Agent just fetches normally — x402 is handled transparently
const response = await fetchWithPayment("https://api.example.com/premium-data", {
  method: "GET",
  headers: { "Content-Type": "application/json" },
});

const data = await response.json();
```

The `wrapFetchWithPayment` wrapper automatically:
1. Detects 402 responses
2. Extracts payment requirements from `PAYMENT-REQUIRED` header
3. Signs payment authorization with agent's wallet
4. Retries the request with `PAYMENT-SIGNATURE` header
5. Returns the final response transparently

### Manual integration (any language)

```python
import requests
import json
import base64

# Step 1: Make initial request
response = requests.get("https://api.example.com/premium-data")

if response.status_code == 402:
    # Step 2: Parse payment requirements
    payment_req = json.loads(
        base64.b64decode(response.headers["PAYMENT-REQUIRED"])
    )

    # Step 3: Sign payment (using web3/ethers)
    # Sign EIP-3009 transferWithAuthorization for USDC
    # or EIP-2612 permit for other ERC-20 tokens
    payment_signature = sign_payment(payment_req)  # your signing logic

    # Step 4: Retry with payment proof
    final_response = requests.get(
        "https://api.example.com/premium-data",
        headers={
            "PAYMENT-SIGNATURE": base64.b64encode(
                json.dumps(payment_signature).encode()
            ).decode()
        }
    )
```

## Server Integration (Selling Agent Services)

An agent can also *sell* services using x402 — other agents pay to use its capabilities:

```javascript
import { createThirdwebClient } from "thirdweb";
import * as x402 from "thirdweb/x402";
import { flowMainnet } from "thirdweb/chains";

const client = createThirdwebClient({ secretKey: process.env.THIRDWEB_SECRET_KEY });

// Create facilitator connection
const facilitator = x402.facilitator({ client, serverWalletAddress: "0xYourAddress" });

// In your HTTP handler (Express, Hono, Next.js, etc.)
async function handleRequest(request) {
    const paymentHeader = request.headers.get("payment-signature");

    if (!paymentHeader) {
        // Return 402 with payment requirements
        return new Response(null, {
            status: 402,
            headers: {
                "PAYMENT-REQUIRED": x402.encodePaymentRequirements({
                    network: flowMainnet,
                    payTo: "0xYourAddress",
                    asset: USDC_ADDRESS,
                    price: "$0.01",  // per request
                    resource: "/api/agent-service",
                })
            }
        });
    }

    // Verify and settle payment
    const result = await x402.settlePayment({
        resourceUrl: request.url,
        method: request.method,
        paymentData: paymentHeader,
        payTo: "0xYourAddress",
        network: flowMainnet,
        price: "$0.01",
        facilitator,
    });

    if (result.valid) {
        // Payment confirmed — serve the resource
        return new Response(JSON.stringify({ data: "premium content" }), {
            status: 200,
            headers: { "PAYMENT-RESPONSE": result.receipt }
        });
    }
}
```

## Flow EVM Configuration for x402

### Network identifiers (CAIP-2)

| Network | CAIP-2 ID | Chain ID | RPC |
|---|---|---|---|
| Flow Mainnet EVM | `eip155:747` | 747 | `https://mainnet.evm.nodes.onflow.org` |
| Flow Testnet EVM | `eip155:545` | 545 | `https://testnet.evm.nodes.onflow.org` |

### Token addresses on Flow EVM

Agents typically transact in USDC or other stablecoins. Check FlowScan EVM explorer for verified token addresses:
- Mainnet: `https://evm.flowscan.io`
- Testnet: `https://evm-testnet.flowscan.io`

### Why Flow EVM for x402

- **~1-2s settlement** — payments confirm almost instantly
- **Near-zero gas** — Flow EVM transactions cost fractions of a cent
- **MEV resistant** — agent payments can't be frontrun or sandwiched
- **COA bridge** — agents can fund their EVM wallet from Cadence vault atomically
- **Gasless option** — combine with payer role separation so agents pay $0 in gas

## Thirdweb Nexus: Agent Discovery + x402

Thirdweb Nexus ([nexus.thirdweb.com](https://nexus.thirdweb.com/)) provides infrastructure for agents to discover and pay for x402-enabled APIs:

- **Semantic search** — agents find x402-compatible services by describing what they need
- **MCP integration** — agents using Model Context Protocol can discover and call x402 APIs natively
- **Wallet infrastructure** — provides agents with managed wallets for autonomous payments
- **Multi-chain** — discover services across all 170+ supported chains including Flow EVM

## Agent Economy Patterns on Flow

### Pattern 1: Agent pays for data

```
Research Agent → GET /api/market-data → 402 → sign USDC payment → receive data
```

Agent autonomously pays for premium market feeds, analytics, or proprietary datasets.

### Pattern 2: Agent sells a service

```
External Agent → GET /api/my-analysis → 402 → pays USDC → receives analysis
```

Your agent charges other agents (or humans) per-request for its capabilities.

### Pattern 3: Agent-to-agent economy

```
Coordinator Agent
  ├── pays Data Agent (x402) for market data
  ├── pays Analysis Agent (x402) for signal generation
  └── pays Execution Agent (x402) for trade execution

All payments: USDC on Flow EVM, settling in ~1-2s, near-zero gas
```

### Pattern 4: x402 + Scheduled Transactions

Combine x402 payments with Flow's native Scheduled Transactions:

```
Agent deploys TransactionHandler that:
  1. Fires every hour (scheduled)
  2. Calls x402 API for fresh data (pays automatically)
  3. Processes data and executes strategy
  4. Reschedules itself

Fully autonomous: no human, no off-chain keeper, native x402 payments
```

### Pattern 5: x402 + COA (Cross-VM agent payments)

```cadence
// Cadence transaction that:
// 1. Withdraws USDC from Cadence vault
// 2. Bridges to EVM via VM Bridge
// 3. Agent's COA now has USDC on EVM
// 4. Agent uses wrapFetchWithPayment to call x402 APIs
// All atomic, all in one transaction
```

## Key Resources

- x402 Standard: https://www.x402.org/
- x402 Whitepaper: https://www.x402.org/x402-whitepaper.pdf
- Coinbase x402 Docs: https://docs.cdp.coinbase.com/x402/welcome
- thirdweb x402 Client: https://portal.thirdweb.com/payments/x402/client
- thirdweb x402 Server: https://portal.thirdweb.com/x402/server
- thirdweb x402 Facilitator: https://portal.thirdweb.com/x402/facilitator
- thirdweb Nexus: https://nexus.thirdweb.com/
- thirdweb Flow Page: https://thirdweb.com/flow
- x402 GitHub (Coinbase): https://github.com/coinbase/x402
