"""Fixed template (Ahmad's choice, no per-lead idea): intro, similar work + link, 'this fits you', close. Updates pending drafts and their Telegram cards. Sends no email."""
import sys, re, time
exec(open(__file__.replace("apply_template.py", "sync_cards.py"), encoding="utf-8").read().split("new = {")[0])
WORK = {"233502359": ("صوّرتُ إعلاناً لمطعم فطور شامي، وهذا هو:", "food"),
        "215468403": ("صوّرتُ إعلانات لسلسلة شاورما أردنية، وهذه هي:", "food"),
        "220753233": ("صوّرتُ حملة رمضان لسلسلة شاورما أردنية، وهذه هي:", "food"),
        "249893537": ("صوّرتُ فيلماً لمقهى في عمّان، وهذا هو:", "food"),
        "206884241": ("صوّرتُ فيلماً لمطعم شامي راقٍ في عمّان، وهذا هو:", "food"),
        "193736153": ("صوّرتُ إعلان عيد الأم لمحل مجوهرات، وهذا هو:", "jw"),
        "154459483": ("صوّرتُ إعلاناً لإطلاق مجموعة تصميم، وهذا هو:", "jw")}
INTRO = {"food": "أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على أفلام وإعلانات للمطاعم والمقاهي.",
         "jw": "أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على إعلانات وأفلام لمحلات المجوهرات والعلامات التجارية."}
def build(body):
    url = re.search(r"https://www\.behance\.net/gallery/(\d+)\S*", body)
    greet = body.split("\n\n")[0]
    line, kind = WORK.get(url.group(1), (None, None)) if url else (None, None)
    if not line:
        jw = "مجوهرات" in greet or "للساعات" in greet
        line, kind = "صوّرتُ عملاً قريباً من عملكم، وهذا هو:", "jw" if jw else "food"
    return "\n\n".join([greet, INTRO[kind], line + "\n" + url.group(0),
        "أظن أن عملاً كهذا قريب منكم ومناسب لنصوّره لكم. يسعدني أن نتحدث عن ذلك في لقاء قصير أونلاين.",
        "وإن لم يكن هذا وقته فلا بأس، وكل التوفيق لكم.",
        "أحمد حدّاد\nمخرج ومدير تصوير، FAII HOUSE\nبعض أعمالي: https://ahmadhaddad.lovable.app"])
rows = retry(agent.db.get, "lead_messages", select="*,leads(*)", draft="eq.true", review="eq.pending", review_note="like.منافس*", limit="200")
if "--dry" in sys.argv:
    print(len(rows), sum(1 for m in rows if "behance.net/gallery" not in m["body"])); print(build(rows[0]["body"])); sys.exit()
n = c = skip = 0
for m in rows:
    if "behance.net/gallery" not in m["body"]:
        skip += 1; continue
    name = m["body"].split("\n\n")[0].replace("السادة في ", "").replace(" المحترمين،", "")
    m["body"], m["subject"] = build(m["body"]), f"{name}: عمل قريب منكم"
    retry(agent.db.patch, "lead_messages", {"id": m["id"]}, {"body": m["body"], "subject": m["subject"]}); n += 1
    if m.get("tg_message_id"):
        r = agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(m)[:4096], disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
        c += bool(r); time.sleep(1.2)
print("updated:", n, "| cards:", c, "| skipped:", skip)
