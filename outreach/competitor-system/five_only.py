"""Only the five client works are allowed. Rebuild any pending competitor draft that links something else; update its Telegram card. Sends no email."""
import re, time
here = __file__.replace("five_only.py", "")
src = open(here + "apply_template.py", encoding="utf-8").read()
exec(open(here + "sync_cards.py", encoding="utf-8").read().split("new = {")[0])
exec(src[src.index("WORK = {"):src.index("rows = retry(")])
URL = {"mom": "https://www.behance.net/gallery/193736153/Mothers-Day-Tabarak-Al-Rahman-Jewellery",
       "kz": "https://www.behance.net/gallery/215468403/KhanZaid-"}
FIVE = ("193736153", "249893537", "233502359", "215468403", "220753233", "206884241")
rows = retry(agent.db.get, "lead_messages", select="*,leads(*)", draft="eq.true", review="in.(pending,approved)", review_note="like.منافس*", limit="200")
n = 0
for m in rows:
    u = re.search(r"https://www\.behance\.net/gallery/(\d+)\S*", m["body"])
    if not u or u.group(1) in FIVE: continue
    greet = m["body"].split("\n\n")[0]
    jw = u.group(1) == "154459483" or "مجوهرات" in greet or "للساعات" in greet
    m["body"] = build(greet + "\n\n" + URL["mom" if jw else "kz"])
    retry(agent.db.patch, "lead_messages", {"id": m["id"]}, {"body": m["body"]}); n += 1
    print(m["review"], "|", greet, "|", u.group(1), "->", "Tabarak" if jw else "KhanZaid")
    if m["review"] == "pending" and m.get("tg_message_id"):
        agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(m)[:4096], disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
        time.sleep(1.2)
rows = retry(agent.db.get, "lead_messages", select="body,review", draft="eq.true", review="in.(pending,approved)", review_note="like.منافس*", limit="200")
print("fixed:", n, "| remaining outside five:", sum(1 for m in rows if any(i not in FIVE for i in re.findall(r"gallery/(\d+)", m["body"]))), "| competitor drafts:", len(rows))
