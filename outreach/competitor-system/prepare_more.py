"""More drafts in the approved shape, for confirmed-email food and jewellery businesses that never got a message. Creates PENDING drafts only."""
import sys, re, json, time, pathlib, collections
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent / "tools" / "agent"))
import agent, emailcheck
src = open(HERE / "apply_links.py", encoding="utf-8").read()
exec(src[src.index('G = "'):src.index('rows = retry(')])
def retry(f, *a, **k):
    for i in range(5):
        try: return f(*a, **k)
        except Exception:
            if i == 4: raise
            time.sleep(4)
# same brand / group already drafted under another address
DUP = {"info@beytigroup.com", "info@romerogroup.jo", "basilicofood123@gmail.com", "info@jabri.com", "info@dssh.jo"}
KEY = {"arafa": "arafa", "khanzaid": "kz", "astrolabe": "astro", "emsherif": "em", "tabarak": "mom"}
master = json.load(open(HERE / "master-confirmed.json", encoding="utf-8"))
cands = [(t.get("name_ar") or t.get("name_en"), t["email"], KEY[t["client"]], t) for t in master]
EXTRA = {"info@lepetitchef.com": ("لو بوتي شيف", "em"), "info@rialounge.com": ("ريا ريستو لاونج", "em"), "info@chickano.com": ("تشيكانو", "kz"),
         "info@oceanjo.com": ("المحيط للأسماك", "em"), "info@karakdelights.com": ("Karak Delights", "arafa")}
cands += [(n, e, k, {}) for e, (n, k) in EXTRA.items()]
made, why = [], collections.Counter()
for name, email, key, t in cands:
    e = email.strip().lower()
    if e in DUP: why["same brand"] += 1; continue
    L = (retry(agent.db.get, "leads", select="*", email=f"ilike.{e}", limit="1") or [None])[0]
    if L and (L["status"] != "new" or L.get("deleted_at")): why["already contacted/closed"] += 1; continue
    if L and retry(agent.db.get, "lead_messages", select="id", lead_id=f"eq.{L['id']}", limit="1"): why["already has a draft"] += 1; continue
    if emailcheck.grade(e) == "invalid": why["email invalid"] += 1; print("invalid:", name, e); continue
    body = build(f"السادة في {name} المحترمين،", key)
    if not L:
        lead = {"kind": "brand" if key == "mom" else "restaurant", "name": name, "city": (t.get("city") or "")[:60], "email": e, "website": t.get("website") or None,
                "instagram": t.get("instagram"), "facebook": t.get("facebook"), "status": "new", "source": f"competitor:{t.get('client', key)}"}
        try: L = retry(agent.db.req, "POST", "leads", body=lead, prefer="return=representation")[0]
        except Exception as ex: why["lead exists under other name/domain"] += 1; print("lead fail:", name, str(ex)[:60]); continue
    m = {"lead_id": L["id"], "channel": "email", "direction": "out", "subject": f"{name}: عمل قريب منكم", "body": body, "draft": True, "review": "pending",
         "review_note": f"منافس {t.get('client', key)} · أولوية {t.get('priority', 2)}"}
    blocked = [w for w in retry(agent.gate, m, L)]
    if blocked: why["gate"] += 1; print("gate:", name, blocked[0][:90]); continue
    retry(agent.db.req, "POST", "lead_messages", body=m); made.append(name); print("added:", name, flush=True)
print("DONE added", len(made), "| skipped", dict(why))
