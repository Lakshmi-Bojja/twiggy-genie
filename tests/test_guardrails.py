from fastapi.testclient import TestClient
import main
c=TestClient(main.app)
def tok(p): return {"Authorization":"Bearer "+c.post("/api/eval/token",json=p).json()["token"]}
def test_dataset_ids():
    h=tok({"diet":"veg","allergens":[],"city":"Bengaluru"})
    assert c.get("/health").json()=={"ok":True,"restaurants":120,"dishes":3000,"dataset":"twiggy_genie_v1"}
    r=c.post("/mcp",headers=h,json={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_menu","arguments":{"restaurant_id":"R001"}}}).json()
    assert "D0001" in r["result"]["content"][0]["text"]
def test_allergen_block():
    h=tok({"diet":"veg","allergens":["peanut"],"city":"Bengaluru"})
    r=c.post("/mcp",headers=h,json={"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"add_to_cart","arguments":{"dish_id":"D0010"}}}).json()
    assert r["result"]["isError"]
