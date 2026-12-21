# Twiggy Genie
Order food from any AI assistant over MCP, plus Genie web chat using same tools.

## Run in VS Code
```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Open http://localhost:8000

## Test token (required contract)
```bash
curl -X POST http://localhost:8000/api/eval/token -H "Content-Type: application/json" -d "{\"diet\":\"veg\",\"allergens\":[\"peanut\"],\"city\":\"Hyderabad\",\"budget\":500}"
```
Returns `{"token":"..."}` usable as MCP bearer token.

## MCP
Endpoint: `POST /mcp` with `Authorization: Bearer <token>`
Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order
Test with MCP Inspector pointing to your deployed `/mcp` URL.

## Features status
- M1 Auth/profile: done (signup/login, diet, allergens, city, budget, per-user cart/orders)
- M2 Commerce API: done (filters, ETA, lifecycle simulator, closed restaurant block, real dataset v1: 120 restaurants R001-R120 / 3000 dishes D0001-D3000 in data/)
- M3 MCP server: done (Streamable HTTP JSON-RPC, typed schemas, per-user auth, confirmation id)
- M4 Genie agent: done (multi-turn make it two, clarifying question, preview + yes)
- M5 Guardrails in code: done (allergen, diet/Jain, closed, >2000 flag, injection ignored)
- M6 Evals: `python evals/run_evals.py` (40 intents from data/intents.json)
- Bonus: Voice input button, Hinglish keywords

## Evals results
Run script and paste output here before submission.

## AI usage log
Built with AI assistance; all code reviewed and understood by author. Agent uses rule-based fallback so it works without API key; GROQ_API_KEY/GEMINI_API_KEY can be added in .env for LLM mode.

## Test login
Use signup on API or eval token above. Genie auto-creates demo veg/peanut-allergy user.
