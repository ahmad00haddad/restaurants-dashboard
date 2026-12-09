"""Insert drafts-round2.json into the leads system as PENDING drafts (nothing is sent; Ahmad approves in Telegram/site).
  python insert_drafts.py --dry | --go"""
import sys, json, re, pathlib
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent / "tools" / "agent"))
import agent
GO = "--go" in sys.argv
drafts = json.load(open(HERE / ("drafts-v3.json" if "--v3" in sys.argv else "drafts-v2.json" if "--v2" in sys.argv else "drafts-round2.json"), encoding="utf-8"))
master = {t["email"].lower(): t for t in json.load(open(HERE / "master-confirmed.json", encoding="utf-8"))}
db = agent.db
made = skipped = existing = 0
for d in drafts:
    e = d["email"].strip().lower()
    t = master[e]
    L = (db.get("leads", select="id,name,status,deleted_at,email", email=f"ilike.{e}") or [None])[0]
    if L and (L["status"] != "new" or L.get("deleted_at")):
        print("SKIP not new:", d["name"], L["status"]); skipped += 1; continue
    if not L:
        site = t.get("website") or None
        lead = {"kind": "restaurant" if d["client"] != "tabarak" else "brand", "name": t.get("name_ar") or t.get("name_en") or d["name"],
                "city": (t.get("city") or "")[:60], "email": e, "website": site, "instagram": t.get("instagram"), "facebook": t.get("facebook"),
                "status": "new", "source": f"competitor:{d['client']}", "notes": f"منافس لعميل {d['client']}؛ مصدر الإيميل: {d.get('email_source')}"}
        if GO:
            try:
                L = db.req("POST", "leads", body=lead, prefer="return=representation")[0]
            except Exception as ex:
                host = re.sub(r"^(?:https?://)?(?:www\.)?([^/:?#]+).*", r"", (site or "").lower())
                cand = (db.get("leads", select="id,name,status,email,deleted_at", domain=f"eq.{host}") if host else []) or                        db.get("leads", select="id,name,status,email,deleted_at", name=f"eq.{lead['name']}")
                if not cand or cand[0]["status"] != "new" or cand[0].get("deleted_at"):
                    print("LEAD FAIL", d["name"], str(ex)[:60], cand[:1]); skipped += 1; continue
                L = cand[0]
                if not L.get("email"):
                    db.patch("leads", {"id": L["id"]}, {"email": e})
                print("matched existing:", d["name"], "->", L["name"])
        else:
            L = {"id": "dry"}
        made += 1
    else:
        existing += 1
    if GO and L["id"] != "dry":
        ex = db.get("lead_messages", select="id,review", lead_id=f"eq.{L['id']}", draft="eq.true", review="in.(pending,approved)")
        if ex:
            if ("--v2" in sys.argv or "--v3" in sys.argv) and ex[0]["review"] == "pending":
                db.patch("lead_messages", {"id": ex[0]["id"]}, {"subject": d["subject"], "body": d["body"]}); print("updated:", d["name"])
            else:
                print("has draft already:", d["name"])
            continue
        db.req("POST", "lead_messages", body={"lead_id": L["id"], "channel": "email", "direction": "out", "subject": d["subject"], "body": d["body"],
                                              "draft": True, "review": "pending", "review_note": f"منافس {d['client']} · أولوية {d['priority']}"})
print(("DONE" if GO else "DRY"), "new leads:", made, "existing leads:", existing, "skipped:", skipped)
