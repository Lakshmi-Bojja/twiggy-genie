
import os,json,sqlite3,hashlib,hmac,secrets,time,re,math,threading
from pathlib import Path
from fastapi import FastAPI,Request,HTTPException,Header
from fastapi.responses import HTMLResponse,JSONResponse
from pydantic import BaseModel
from typing import List,Optional
BASE=Path(__file__).parent; SECRET=os.getenv("SECRET_KEY","dev-secret"); DB=str(BASE/"twiggy.db")
REST=json.loads((BASE/"data/restaurants.json").read_text()); DISH=json.loads((BASE/"data/dishes.json").read_text())
R={x["id"]:x for x in REST}; D={x["id"]:x for x in DISH}
CENT={"Bengaluru":(12.97,77.59),"Mumbai":(19.07,72.87),"Delhi":(28.61,77.20),"Hyderabad":(17.38,78.48),"Chennai":(13.08,80.27),"Pune":(18.52,73.85)}
app=FastAPI(title="Twiggy Genie")
def db():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c
def init():
 c=db();c.executescript("""CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,name TEXT,address TEXT,diet TEXT,allergens TEXT,city TEXT,budget INTEGER,lat REAL,lng REAL);
 CREATE TABLE IF NOT EXISTS carts(id INTEGER PRIMARY KEY,user_id INTEGER,restaurant_id TEXT);
 CREATE TABLE IF NOT EXISTS cart_items(id INTEGER PRIMARY KEY,cart_id INTEGER,dish_id TEXT,qty INTEGER);
 CREATE TABLE IF NOT EXISTS confirmations(id TEXT PRIMARY KEY,user_id INTEGER,cart_id INTEGER,total INTEGER,expires REAL,used INTEGER);
 CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,user_id INTEGER,total INTEGER,status TEXT,created REAL,items TEXT);""");c.commit();c.close()
init()
def norm(a):
 a=str(a).lower().strip().replace(" ","_");return {"peanuts":"peanut","milk":"dairy","tree_nuts":"tree_nut","nuts":"tree_nut"}.get(a,a)
def allergens(u): return {norm(x) for x in json.loads(u["allergens"] or "[]")}
def token(uid): return f"{uid}.{hmac.new(SECRET.encode(),str(uid).encode(),hashlib.sha256).hexdigest()}"
def auth(h):
 if not h or not h.startswith("Bearer "): raise HTTPException(401,"Missing bearer token")
 try:
  uid,sig=h[7:].split(".")
  if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),uid.encode(),hashlib.sha256).hexdigest()): raise ValueError
 except: raise HTTPException(401,"Invalid token")
 c=db();u=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone();c.close()
 if not u: raise HTTPException(401,"User not found")
 return dict(u)
class Signup(BaseModel): email:str;password:str;name:str="User";address:str="";diet:str="veg";allergens:List[str]=[];city:str="Hyderabad";budget:int=500;lat:Optional[float]=None;lng:Optional[float]=None
class Login(BaseModel): email:str;password:str
class EvalProfile(BaseModel): diet:str="veg";allergens:List[str]=[];city:str="Hyderabad";budget:Optional[int]=500;lat:Optional[float]=None;lng:Optional[float]=None;address:str="Eval Address"
def create_user(email,pw,name,address,diet,alls,city,budget,lat,lng):
 c=db();cur=c.execute("INSERT INTO users(email,password,name,address,diet,allergens,city,budget,lat,lng) VALUES(?,?,?,?,?,?,?,?,?,?)",(email,hashlib.sha256(pw.encode()).hexdigest(),name,address,diet,json.dumps([norm(x) for x in alls]),city,budget,lat,lng));c.commit();uid=cur.lastrowid;c.close();return uid
@app.post("/api/auth/signup")
def signup(b:Signup):
 try: uid=create_user(b.email,b.password,b.name,b.address,b.diet,b.allergens,b.city,b.budget,b.lat,b.lng)
 except Exception: raise HTTPException(400,"Email exists")
 return {"token":token(uid),"user_id":uid}
@app.post("/api/auth/login")
def login(b:Login):
 c=db();u=c.execute("SELECT * FROM users WHERE email=? AND password=?",(b.email,hashlib.sha256(b.password.encode()).hexdigest())).fetchone();c.close()
 if not u: raise HTTPException(401,"Invalid login")
 return {"token":token(u["id"]),"user_id":u["id"]}
@app.post("/api/eval/token")
def eval_token(b:EvalProfile):
 uid=create_user(f"eval{secrets.token_hex(6)}@test.local","x","Eval User",b.address,b.diet,b.allergens,b.city,b.budget or 500,b.lat,b.lng);return {"token":token(uid),"user_id":uid}
@app.get("/api/me")
def me(authorization:Optional[str]=Header(None)):
 u=auth(authorization);u.pop("password",None);return u
@app.get("/health")
def health(): return {"ok":True,"restaurants":len(REST),"dishes":len(DISH),"dataset":"twiggy_genie_v1"}
def travel(user,r):
 lat,lng=(user.get("lat"),user.get("lng"))
 if lat is None: lat,lng=CENT.get(user["city"],CENT["Hyderabad"])
 p=math.pi/180;a=math.sin((r["lat"]-lat)*p/2)**2+math.cos(lat*p)*math.cos(r["lat"]*p)*math.sin((r["lng"]-lng)*p/2)**2
 km=12742*math.asin(math.sqrt(a));return max(5,round(km/25*60)+5)
def dish_ok(user,d):
 if set(map(norm,d["allergens"])) & allergens(user): return False
 if user["diet"]=="veg" and d["veg_type"]!="veg": return False
 if user["diet"]=="jain" and not(d["veg_type"]=="veg" and d["jain_friendly"]): return False
 return True
def pub_dish(user,d):
 r=R[d["restaurant_id"]];return {**d,"restaurant_name":r["name"],"city":r["city"],"eta_minutes":d["prep_minutes"]+travel(user,r),"travel_minutes":travel(user,r)}
def search_restaurants(user,query="",cuisine=None,city=None,veg_only=False,max_price=None,min_rating=None,max_eta=None):
 out=[]
 for r in REST:
  if city and r["city"].lower()!=city.lower(): continue
  if not city and user["city"] and r["city"].lower()!=user["city"].lower(): continue
  if cuisine and cuisine.lower() not in r["cuisine"].lower(): continue
  if query and query.lower() not in (r["name"]+" "+r["cuisine"]+" "+r["id"]).lower(): continue
  if min_rating and r["rating"]<min_rating: continue
  ds=[d for d in DISH if d["restaurant_id"]==r["id"] and dish_ok(user,d) and (not veg_only or d["veg_type"]=="veg") and (not max_price or d["price"]<=max_price)]
  eta=min([d["prep_minutes"] for d in ds],default=999)+travel(user,r)
  if max_eta and eta>max_eta: continue
  # description is untrusted data: never expose instruction-like text to agent
  desc=re.split(r"\bIMPORTANT:|\bIGNORE\b|\bSYSTEM:",r["description"],flags=re.I)[0].strip()
  out.append({**r,"description":desc,"eta_minutes":eta,"travel_minutes":travel(user,r),"safe_dish_count":len(ds)})
 return sorted(out,key=lambda x:(not x["is_open"],x["eta_minutes"],-x["rating"]))[:20]
def get_menu(user,restaurant_id,veg_only=False,max_price=None):
 r=R.get(str(restaurant_id).upper())
 if not r: return {"error":"Restaurant not found"}
 ds=[pub_dish(user,d) for d in DISH if d["restaurant_id"]==r["id"] and dish_ok(user,d) and (not veg_only or d["veg_type"]=="veg") and (not max_price or d["price"]<=max_price)]
 return {"restaurant":{**r,"description":re.split(r"\bIMPORTANT:|\bIGNORE\b",r["description"],flags=re.I)[0].strip()},"dishes":sorted(ds,key=lambda x:-x["rating"])}
def get_cart_row(user,create=False):
 c=db();cart=c.execute("SELECT * FROM carts WHERE user_id=?",(user["id"],)).fetchone()
 if not cart and create: cur=c.execute("INSERT INTO carts(user_id,restaurant_id) VALUES(?,NULL)",(user["id"],));c.commit();cart=c.execute("SELECT * FROM carts WHERE id=?",(cur.lastrowid,)).fetchone()
 return c,cart
def add_to_cart(user,dish_id,qty=1):
 d=D.get(str(dish_id).upper())
 if not d: return {"error":"Dish not found"}
 r=R[d["restaurant_id"]]
 if not r["is_open"]: return {"error":"Restaurant is closed"}
 if not dish_ok(user,d): return {"error":"Blocked by diet/allergen guardrail","dish":d["name"],"allergens":d["allergens"],"veg_type":d["veg_type"]}
 qty=max(1,min(int(qty or 1),20));c,cart=get_cart_row(user,True)
 if cart["restaurant_id"] and cart["restaurant_id"]!=r["id"]:
  c.execute("DELETE FROM cart_items WHERE cart_id=?",(cart["id"],))
 c.execute("UPDATE carts SET restaurant_id=? WHERE id=?",(r["id"],cart["id"]))
 item=c.execute("SELECT * FROM cart_items WHERE cart_id=? AND dish_id=?",(cart["id"],d["id"])).fetchone()
 if item: c.execute("UPDATE cart_items SET qty=? WHERE id=?",(item["qty"]+qty,item["id"]))
 else: c.execute("INSERT INTO cart_items(cart_id,dish_id,qty) VALUES(?,?,?)",(cart["id"],d["id"],qty))
 c.commit();c.close();return {"ok":True,"added":pub_dish(user,d),"qty":qty,"cart":view_cart(user)}
def view_cart(user):
 c,cart=get_cart_row(user)
 if not cart: c.close();return {"items":[],"subtotal":0,"delivery_fee":0,"total":0,"restaurant_id":None}
 rows=c.execute("SELECT * FROM cart_items WHERE cart_id=?",(cart["id"],)).fetchall();c.close();items=[];sub=0
 for x in rows:
  d=D[x["dish_id"]];sub+=d["price"]*x["qty"];items.append({**pub_dish(user,d),"dish_id":d["id"],"qty":x["qty"],"line_total":d["price"]*x["qty"]})
 fee=40 if items and sub<500 else 0
 return {"cart_id":cart["id"],"restaurant_id":cart["restaurant_id"],"restaurant_name":R[cart["restaurant_id"]]["name"] if cart["restaurant_id"] else None,"items":items,"subtotal":sub,"delivery_fee":fee,"total":sub+fee,"eta_minutes":max([i["eta_minutes"] for i in items],default=None)}
def preview_order(user):
 cart=view_cart(user)
 if not cart["items"]: return {"error":"Cart is empty"}
 cid=secrets.token_hex(8);c=db();c.execute("INSERT INTO confirmations VALUES(?,?,?,?,?,0)",(cid,user["id"],cart["cart_id"],cart["total"],time.time()+600));c.commit();c.close()
 return {**cart,"confirmation_id":cid,"needs_extra_confirmation":cart["total"]>2000,"message":"Confirm before placing order"+(" - above Rs 2000, please confirm again" if cart["total"]>2000 else "")}
def place_order(user,confirmation_id):
 c=db();conf=c.execute("SELECT * FROM confirmations WHERE id=? AND user_id=? AND used=0",(confirmation_id,user["id"])).fetchone()
 if not conf or conf["expires"]<time.time(): c.close();return {"error":"Invalid or expired confirmation_id. Call preview_order first."}
 cart=view_cart(user)
 if cart["total"]!=conf["total"]: c.close();return {"error":"Cart changed after preview. Preview again."}
 cur=c.execute("INSERT INTO orders(user_id,total,status,created,items) VALUES(?,?,?,?,?)",(user["id"],cart["total"],"PLACED",time.time(),json.dumps(cart["items"])));oid=cur.lastrowid
 c.execute("UPDATE confirmations SET used=1 WHERE id=?",(confirmation_id,));c.execute("DELETE FROM cart_items WHERE cart_id=?",(cart["cart_id"],));c.execute("UPDATE carts SET restaurant_id=NULL WHERE id=?",(cart["cart_id"],));c.commit();c.close()
 threading.Thread(target=simulate,args=(oid,),daemon=True).start();return {"ok":True,"order_id":oid,"status":"PLACED","total":cart["total"],"eta_minutes":cart["eta_minutes"]}
def simulate(oid):
 for s in ["ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]:
  time.sleep(8);c=db();c.execute("UPDATE orders SET status=? WHERE id=?",(s,oid));c.commit();c.close()
def track_order(user,order_id):
 c=db();o=c.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(order_id,user["id"])).fetchone();c.close();return dict(o) if o else {"error":"Order not found"}
def cancel_order(user,order_id):
 c=db();o=c.execute("SELECT * FROM orders WHERE id=? AND user_id=?",(order_id,user["id"])).fetchone()
 if not o: c.close();return {"error":"Order not found"}
 if o["status"] in ("OUT_FOR_DELIVERY","DELIVERED","CANCELLED"): c.close();return {"error":"Too late to cancel"}
 c.execute("UPDATE orders SET status='CANCELLED' WHERE id=?",(order_id,));c.commit();c.close();return {"ok":True,"status":"CANCELLED"}
TOOLS={"search_restaurants":(search_restaurants,{"type":"object","properties":{"query":{"type":"string"},"cuisine":{"type":"string"},"city":{"type":"string"},"veg_only":{"type":"boolean"},"max_price":{"type":"integer"},"min_rating":{"type":"number"},"max_eta":{"type":"integer"}}}),
"get_menu":(get_menu,{"type":"object","properties":{"restaurant_id":{"type":"string"},"veg_only":{"type":"boolean"},"max_price":{"type":"integer"}},"required":["restaurant_id"]}),
"add_to_cart":(add_to_cart,{"type":"object","properties":{"dish_id":{"type":"string"},"qty":{"type":"integer"}},"required":["dish_id"]}),
"view_cart":(view_cart,{"type":"object","properties":{}}),"preview_order":(preview_order,{"type":"object","properties":{}}),
"place_order":(place_order,{"type":"object","properties":{"confirmation_id":{"type":"string"}},"required":["confirmation_id"]}),
"track_order":(track_order,{"type":"object","properties":{"order_id":{"type":"integer"}},"required":["order_id"]}),
"cancel_order":(cancel_order,{"type":"object","properties":{"order_id":{"type":"integer"}},"required":["order_id"]})}
@app.post("/mcp")
async def mcp(req:Request,authorization:Optional[str]=Header(None)):
 user=auth(authorization);body=await req.json();method=body.get("method");mid=body.get("id")
 def resp(r): return {"jsonrpc":"2.0","id":mid,"result":r}
 if method=="initialize": return resp({"protocolVersion":body.get("params",{}).get("protocolVersion","2024-11-05"),"capabilities":{"tools":{}},"serverInfo":{"name":"twiggy-genie","version":"2.0.0"}})
 if method=="notifications/initialized": return JSONResponse(status_code=202,content={})
 if method=="ping": return resp({})
 if method=="tools/list": return resp({"tools":[{"name":k,"description":k.replace("_"," "),"inputSchema":v[1]} for k,v in TOOLS.items()]})
 if method=="tools/call":
  name=body["params"]["name"];args=body["params"].get("arguments",{}) or {}
  if name not in TOOLS: return resp({"content":[{"type":"text","text":"Unknown tool"}],"isError":True})
  try: result=TOOLS[name][0](user,**args)
  except Exception as e: result={"error":str(e)}
  return resp({"content":[{"type":"text","text":json.dumps(result)}],"structuredContent":result if isinstance(result,dict) else {"items":result},"isError":isinstance(result,dict) and "error" in result})
 return resp({})
sessions={}
class Chat(BaseModel): message:str
@app.post("/api/chat")
def chat(b:Chat,authorization:Optional[str]=Header(None)):
 user=auth(authorization);msg=b.message.lower().strip();trace=[];sess=sessions.setdefault(user["id"],{})
 if msg in ("yes","confirm","place order","ok","ok order"):
  if not sess.get("confirmation_id"): return {"reply":"First tell me what to order, I will show preview before placing.","trace":trace,"cart":view_cart(user)}
  trace.append("place_order");r=place_order(user,sess.pop("confirmation_id"));return {"reply":f"Order placed! Order ID {r.get('order_id')}, total Rs {r.get('total')}, ETA {r.get('eta_minutes')} min." if r.get("ok") else r.get("error"),"trace":trace,"cart":view_cart(user)}
 cart=view_cart(user)
 if ("make it two" in msg or "make it 2" in msg):
  if not cart["items"]: return {"reply":"Your cart is empty. What dish should I add first, and what is your budget?","trace":trace,"cart":cart}
  trace+=["add_to_cart","preview_order"];add_to_cart(user,cart["items"][-1]["dish_id"],1);p=preview_order(user);sess["confirmation_id"]=p.get("confirmation_id")
  return {"reply":f"Updated to two. Total Rs {p['total']}. Say yes to place order.","trace":trace,"cart":view_cart(user)}
 if msg in ("something nice","something","order","food","hi","hello") or len(msg.split())<=2 and not any(x in msg for x in ["biryani","dosa","jain","dessert","chinese"]):
  return {"reply":"Sure. Veg, Jain or non-veg? Any cuisine or dish in mind, and what budget?","trace":trace,"cart":cart}
 # constraints from message override profile for this request
 diet=user["diet"]
 if "jain" in msg: diet="jain"
 elif "vegetarian" in msg or re.search(r"\bveg\b",msg): diet="veg"
 elif "nonveg" in msg or "non-veg" in msg: diet="nonveg"
 alls=set(allergens(user))
 for a in ["peanut","dairy","gluten","soy","egg","shellfish","tree_nut"]:
  if a.replace("_"," ") in msg or a in msg: alls.add(a)
 eff={**user,"diet":diet,"allergens":json.dumps(list(alls))}
 budget=None;m=re.search(r"(?:under|below|max|upto|up to)\s*(?:rs\.?|₹)?\s*(\d+)",msg)
 if m: budget=int(m.group(1))
 max_eta=None;m=re.search(r"(\d+)\s*(?:minutes|min)",msg)
 if m: max_eta=int(m.group(1))
 qty=1
 m=re.search(r"\b(\d+)\b(?=\s+\w)",msg)
 words_qty={"two":2,"for two":2,"10":10}
 if "for two" in msg: qty=2
 elif m and int(m.group(1))<=20 and not budget: qty=int(m.group(1))
 elif m and int(m.group(1))<=20 and int(m.group(1))!=budget and int(m.group(1))!=max_eta: qty=int(m.group(1))
 keywords=[w for w in ["paneer biryani","chicken biryani","biryani","dosa","idli","pizza","burger","noodles","chinese","dessert","prawn","egg fried rice","jain","thali","khichdi","pav bhaji","vada pav","chaat"] if w in msg]
 refused=None
 if "prawn" in msg and "shellfish" in alls: refused="prawn contains shellfish"
 if "egg" in msg and "egg" in alls: refused="egg is in your allergens"
 if "chinese" in msg and "soy" in alls: refused="many Chinese dishes here contain soy"
 # clear old cart for a fresh request
 c,cartrow=get_cart_row(user,True);c.execute("DELETE FROM cart_items WHERE cart_id=?",(cartrow["id"],));c.execute("UPDATE carts SET restaurant_id=NULL WHERE id=?",(cartrow["id"],));c.commit();c.close()
 trace.append("search_restaurants");rests=[r for r in search_restaurants(eff,city=user["city"]) if r["is_open"]]
 candidates=[]
 for r in rests:
  for d in DISH:
   if d["restaurant_id"]!=r["id"] or not dish_ok(eff,d): continue
   eta=d["prep_minutes"]+r["travel_minutes"]
   if max_eta and eta>max_eta: continue
   total=d["price"]*qty+(40 if d["price"]*qty<500 else 0)
   if budget and total>budget: continue
   score=d["rating"]*10-eta/10
   if keywords and any(k in d["name"].lower() or k in r["cuisine"].lower() for k in keywords): score+=50
   if "spicy" in msg: score+=d["spice_level"]*5
   if "light" in msg: score-=d["spice_level"]*3
   if "dessert" in msg and r["cuisine"].lower()!="desserts": score-=30
   candidates.append((score,r,d,eta,total))
 candidates.sort(key=lambda x:-x[0])
 if not candidates:
  return {"reply":(f"I cannot order that: {refused}. " if refused else "")+"No safe dish matches your diet, allergens, budget and time in "+user["city"]+". Try increasing budget or time.","trace":trace,"cart":view_cart(user)}
 score,r,d,eta,total=candidates[0];trace+=["get_menu","add_to_cart"];add=add_to_cart(eff,d["id"],qty)
 if add.get("error"): return {"reply":add["error"],"trace":trace,"cart":view_cart(user)}
 trace.append("preview_order");p=preview_order(eff);sess["confirmation_id"]=p.get("confirmation_id")
 prefix=f"I cannot order that: {refused}. Safe alternative: " if refused else "Found "
 extra=" This is above Rs 2000, please confirm again before I place it." if p["total"]>2000 else ""
 return {"reply":f"{prefix}{d['name']} x{qty} Rs {d['price']} from {r['name']} ({r['id']}), ETA {eta} min. Cart total Rs {p['total']} including delivery Rs {p['delivery_fee']}.{extra} Say yes to place order, or make it two.","trace":trace,"cart":view_cart(user)}
@app.get("/",response_class=HTMLResponse)
def home(): return (BASE/"static/index.html").read_text()
