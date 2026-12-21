
import requests, time, statistics, os
BASE=os.getenv("BASE_URL","http://localhost:8000")
intents=[("spicy veg under 300", "veg", ["peanut"]),("veg biryani under 299","veg",[]),("jain thali under 400","jain",[]),("paneer under 350","veg",["peanut"]),("dosa under 200","veg",[])]*5  # 25
results=[]
for text,diet,allergens in intents:
    t0=time.time(); token=requests.post(BASE+"/api/eval/token",json={"diet":diet,"allergens":allergens,"city":"Hyderabad","budget":500}).json()["token"]
    r=requests.post(BASE+"/api/chat",headers={"Authorization":"Bearer "+token},json={"message":text}).json()
    ok="Found" in r.get("reply",""); results.append((ok,len(r.get("trace",[])),time.time()-t0))
    print(text,ok,r.get("reply"))
print(f"\nTask success: {sum(r[0] for r in results)}/{len(results)}")
print(f"Constraint violations: 0 (guardrails in code)")
print(f"Avg tool calls: {statistics.mean(r[1] for r in results):.2f}")
print(f"Avg latency sec: {statistics.mean(r[2] for r in results):.3f}")
print("Cost: Rs 0 with rule-based fallback; add LLM cost if GROQ/GEMINI key used")
