"""Remove the info line (the block between greeting and self-intro) from any pending competitor draft that still has it, and edit its Telegram card."""
import time
exec(open(__file__.replace("strip_fact.py", "sync_cards.py"), encoding="utf-8").read().split("new = {")[0])
rows = retry(agent.db.get, "lead_messages", select="*,leads(*)", draft="eq.true", review="eq.pending", review_note="like.منافس*", limit="200")
n = 0
for m in rows:
    b = m["body"].split("\n\n")
    if len(b) > 2 and not b[1].startswith("أنا أحمد") and b[2].startswith("أنا أحمد"):
        m["body"] = "\n\n".join(b[:1] + b[2:])
        retry(agent.db.patch, "lead_messages", {"id": m["id"]}, {"body": m["body"]}); n += 1
        if m.get("tg_message_id"):
            agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(m)[:4096], disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
        time.sleep(1.2)
rows = retry(agent.db.get, "lead_messages", select="body,tg_message_id", draft="eq.true", review="eq.pending", review_note="like.منافس*", limit="200")
left = sum(1 for m in rows if not m["body"].split("\n\n")[1].startswith("أنا أحمد"))
print("stripped:", n, "| still with info line:", left, "| pending:", len(rows), "| with telegram card:", sum(1 for m in rows if m["tg_message_id"]))
