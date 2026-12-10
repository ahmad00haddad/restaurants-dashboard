"""Final template: fixed text, only the five client works, links hidden behind names. Updates pending/approved competitor drafts and pending Telegram cards. Sends no email."""
import sys, re, time
exec(open(__file__.replace("apply_links.py", "sync_cards.py"), encoding="utf-8").read().split("new = {")[0])
G = "https://www.behance.net/gallery/"
FOOD = "أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على أفلام وإعلانات للمطاعم والمقاهي."
JW = "أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على إعلانات وأفلام لمحلات المجوهرات والعلامات التجارية."
SETS = {"arafa": (FOOD, "صوّرتُ إعلاناً لمطعم فطور شامي، وهذا هو:", [("إعلان مطعم الفطور الشامي", "233502359/Arafa")]),
        "kz": (FOOD, "صوّرتُ إعلانات لسلسلة شاورما أردنية، وهذه هي:", [("إعلانات سلسلة الشاورما", "215468403/KhanZaid-")]),
        "astro": (FOOD, "صوّرتُ لمقهى في عمّان، وهذه من أعمالنا معه:", [("فيلم يوم العمال", "248490425/_"), ("فيلم المقهى", "249893537/Astrolabe-coffee-house")]),
        "em": (FOOD, "صوّرتُ فيلماً لمطعم شامي راقٍ في عمّان، وهذا هو:", [("فيلم المطعم الشامي", "206884241/Em-Sherif-Cafe-Amman")]),
        "mom": (JW, "صوّرتُ إعلان عيد الأم لمحل مجوهرات، وهذا هو:", [("إعلان عيد الأم لمحل المجوهرات", "193736153/Mothers-Day-Tabarak-Al-Rahman-Jewellery")])}
BY_ID = {"233502359": "arafa", "215468403": "kz", "220753233": "kz", "248490425": "astro", "249893537": "astro", "206884241": "em", "193736153": "mom"}
def build(greet, key):
    intro, line, links = SETS[key]
    shown = "\n".join(f"[{n}]({G}{u})" for n, u in links)
    return "\n\n".join([greet, intro, f"{line}\n{shown}",
        "أظن أن عملاً كهذا قريب منكم ومناسب لنصوّره لكم. يسعدني أن نتحدث عن ذلك في لقاء قصير أونلاين.",
        "وإن لم يكن هذا وقته فلا بأس، وكل التوفيق لكم.",
        "أحمد حدّاد\nمخرج ومدير تصوير، FAII HOUSE\n[بعض أعمالي](https://ahmadhaddad.lovable.app)"])
rows = retry(agent.db.get, "lead_messages", select="*,leads(*)", draft="eq.true", review="in.(pending,approved)", review_note="like.منافس*", limit="200")
todo = []
for m in rows:
    ids = re.findall(r"gallery/(\d+)", m["body"])
    greet = m["body"].split("\n\n")[0]
    key = "astro" if "بن العميد" in greet else BY_ID.get(ids[0]) if ids else None
    if key: todo.append((m, build(greet, key)))
if "--dry" in sys.argv:
    print("drafts:", len(rows), "| to update:", len(todo), "| approved:", sum(m["review"] == "approved" for m, _ in todo))
    blocked = {}
    for m, body in [next(x for x in todo if u in x[1]) for u in ("248490425", "233502359", "193736153")]:
        for why in agent.gate(dict(m, body=body), m["leads"]):
            if "رابط" in why or "أطول" in why or "ذكاء" in why or "أجنبية" in why or "أسماء" in why or "كتابة" in why:
                blocked.setdefault(why[:90], []).append(m["leads"]["name"])
    print("gate:", {k: len(v) for k, v in blocked.items()})
    s = next(b for m, b in todo if "248490425" in b); print(s)
    print(agent.build_mime(s).get_payload()[1].get_payload(decode=True).decode()[:900])
    sys.exit()
n = c = 0
for m, body in todo:
    if m["body"] == body: continue
    m["body"] = body
    retry(agent.db.patch, "lead_messages", {"id": m["id"]}, {"body": body}); n += 1
    if m["review"] == "pending" and m.get("tg_message_id"):
        r = agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(m)[:4096], disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
        c += bool(r); time.sleep(1.2)
print("updated:", n, "of", len(rows), "| cards:", c)
