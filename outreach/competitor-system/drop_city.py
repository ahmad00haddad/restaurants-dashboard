"""Remove 'from Irbid' from queued/pending drafts to companies outside Irbid; refresh pending Telegram cards. Sends no email."""
import sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent.parent / "tools" / "agent"))
import agent, local_ai
def retry(f, *a, **k):
    for i in range(6):
        try: return f(*a, **k)
        except Exception:
            if i == 5: raise
            time.sleep(4)
rows = retry(agent.db.get, "lead_messages", select="*,leads(*)", draft="eq.true", review="in.(pending,approved)", limit="1000")
n = 0
for m in rows:
    L = m.get("leads") or {}
    if L.get("program") == "nas": continue  # personal letters to Irbid people
    body = local_ai.no_city(m["body"] or "", L)
    if body == m["body"]: continue
    retry(agent.db.patch, "lead_messages", {"id": m["id"]}, {"body": body}); m["body"] = body; n += 1
    if m["review"] == "pending" and m.get("tg_message_id"):
        agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(m)[:4096], disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
        time.sleep(1.2)
rows = retry(agent.db.get, "lead_messages", select="body,leads(city,name,program)", draft="eq.true", review="in.(pending,approved)", limit="1000")
left = [m for m in rows if local_ai.no_city(m["body"] or "", m.get("leads") or {}) != m["body"] and (m.get("leads") or {}).get("program") != "nas"]
print("changed:", n, "| still to change:", len(left))
