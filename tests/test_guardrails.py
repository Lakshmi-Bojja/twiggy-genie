
from main import *
def make_user(diet="veg",allergens='["peanut"]'):
    c=db();cur=c.execute("INSERT INTO users(email,password,name,diet,allergens,city,budget) VALUES(?,?,?,?,?,?,?)",(f"t{time.time()}@x.com","x","T",diet,allergens,"Hyderabad",500));c.commit();uid=cur.lastrowid;c.close()
    return {"id":uid,"diet":diet,"allergens":allergens,"city":"Hyderabad","budget":500}
def test_place_without_confirmation_fails():
    u=make_user(); assert "error" in place_order(u,"fake")
def test_search_works():
    u=make_user(); assert len(search_restaurants(u))>0
