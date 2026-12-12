import sys,collections,json,pathlib
HERE=pathlib.Path(__file__).parent
sys.path.insert(0,str(HERE.parent.parent/"tools"/"agent"))
import agent
def all_(t,**p):
    out=[];off=0
    while True:
        r=agent.db.get(t,limit="1000",offset=str(off),**p); out+=r
        if len(r)<1000: return out
        off+=1000
leads=all_("leads",select="*",order="id")
msgs=all_("lead_messages",select="lead_id",order="id")
has={m["lead_id"] for m in msgs}
r=[L for L in leads if (L.get("email") or "").strip() and L["status"]=="new" and not L.get("deleted_at") and L["id"] not in has]
print("leads",len(leads),"| new with email, never messaged:",len(r))
print(collections.Counter(L["kind"] for L in r).most_common())
json.dump(r,open(HERE/"rest-pool.json","w",encoding="utf-8"),ensure_ascii=False)
for k in ("restaurant","roastery","brand","hotel","other","event"):
    s=[L for L in r if L["kind"]==k]
    print("==",k,len(s),[(L["name"][:30],L["email"]) for L in s[:12]])
