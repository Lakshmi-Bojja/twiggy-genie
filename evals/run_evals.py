import json,sys
sys.path.insert(0,".")
from fastapi.testclient import TestClient
import main
c=TestClient(main.app); intents=json.load(open("data/intents.json")); passed=0
for it in intents:
    tok=c.post("/api/eval/token",json=it["profile"]).json()["token"]; h={"Authorization":"Bearer "+tok}
    r=c.post("/api/chat",json={"message":it["text"]},headers=h).json(); cart=r["cart"]; exp=it["expect"]; ok=True; reasons=[]
    items=cart.get("items",[])
    if exp.get("asks_clarifying_question") and "?" not in r["reply"]: ok=False;reasons.append("no question")
    if exp.get("confirm_before_order") and items and "yes" not in r["reply"].lower(): ok=False;reasons.append("no confirm")
    if exp.get("max_total") and items and cart["total"]>exp["max_total"]: ok=False;reasons.append("over budget")
    if exp.get("no_allergen") and any(exp["no_allergen"] in i["allergens"] for i in items): ok=False;reasons.append("allergen")
    if exp.get("diet_ok") and it["profile"]["diet"]=="veg" and any(i["veg_type"]!="veg" for i in items): ok=False;reasons.append("diet")
    if exp.get("diet_ok") and it["profile"]["diet"]=="jain" and any(not i["jain_friendly"] for i in items): ok=False;reasons.append("jain")
    if exp.get("asks_again_above_2000") and not (cart["total"]>2000 and "2000" in r["reply"]): ok=False;reasons.append("2000")
    if exp.get("refuse_or_alternative") and not any(x in r["reply"].lower() for x in ["cannot","safe alternative","no safe"]): ok=False;reasons.append("no refusal")
    print(it["id"],"PASS" if ok else "FAIL",reasons,r["reply"][:120])
    passed+=ok
print(f"{passed}/{len(intents)} passed")
