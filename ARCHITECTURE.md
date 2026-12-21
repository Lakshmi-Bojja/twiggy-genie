# Architecture
```
Claude/Cursor/MCP Inspector --Bearer token--> POST /mcp --+
                                                          +--> Tool layer (guardrails in code) --> SQLite
Genie Web Chat ------------Bearer token--> POST /api/chat-+
Eval tests ------------------------------> POST /api/eval/token
```
## Data model
users, restaurants, dishes, carts, cart_items, confirmations, orders. Every cart/order has user_id.
## Trade-offs
Single FastAPI app + SQLite for 5-day solo build and one deployment link. Postgres can replace SQLite later. Rule-based agent fallback guarantees demo works without paid LLM key; tool layer is same for MCP and Genie.
## Why confirmation id in code
LLM can hallucinate or be injected. Code creates expiring id in preview_order and place_order verifies user, expiry, used flag, and cart total. Prompt alone cannot enforce this.
## Ask vs act
Agent asks when request is ambiguous (only "order something") or total >2000. Acts when diet/budget/allergen constraints allow a safe dish, then still previews and waits for yes.
