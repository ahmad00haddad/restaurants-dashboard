"""Push drafts-v3 text into the pending DB drafts AND edit their existing Telegram cards in place. Sends no email."""
import sys, json, time, pathlib
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent / "tools" / "agent"))
import agent
def retry(f, *a, **k):
    for i in range(6):
        try: return f(*a, **k)
        except Exception as e:
            if i == 5: raise
            print("retry:", str(e)[:80]); time.sleep(5)
new = {d["email"].lower(): d for d in json.load(open(HERE / "drafts-v3.json", encoding="utf-8"))}
rows = retry(agent.db.get, "lead_messages", select="*,leads(*)", draft="eq.true", review="eq.pending", review_note="like.منافس*", limit="200")
print("pending:", len(rows))
changed = cards = failed = 0
stale = []
for m in rows:
    d = new.get(((m.get("leads") or {}).get("email") or "").strip().lower())
    if not d:
        stale.append((m["leads"] or {}).get("name")); continue
    if m["body"] != d["body"] or m["subject"] != d["subject"]:
        retry(agent.db.patch, "lead_messages", {"id": m["id"]}, {"subject": d["subject"], "body": d["body"]})
        m.update(subject=d["subject"], body=d["body"]); changed += 1
    if m.get("tg_message_id"):
        r = agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(m)[:4096],
                     disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
        if r: cards += 1
        else: failed += 1
        time.sleep(1.2)
print("db changed:", changed, "| cards edited:", cards, "| card edit failed/unchanged:", failed)
print("no v3 text:", len(stale), stale)
