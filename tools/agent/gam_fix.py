"""Rewrite the held Amman Municipality drafts (Ahmad, 2026-12-08): a fact only where we read one, an example film only where one
is close, otherwise a plain introduction and an open door. Drafts stay pending; sends nothing.
  python gam_fix.py dry    show and gate
  python gam_fix.py write  save on the same rows and update their Telegram cards"""
import sys
import time

import agent
import daily_auto
import gam_drafts as g
import local_ai

NL = chr(10)
SITE = "https://ahmadhaddad.lovable.app"
G = "https://www.behance.net/gallery/"
KEEP_OUT = {"الهيئة الملكية": "بينكم مراسلات سابقة", "Bitar": "اسم ضمن عملائك السابقين: تأكد قبل أي رسالة"}
INTRO = {"ar": "أنا أحمد حدّاد، مخرج ومدير تصوير من الأردن، أصنع أفلاماً قصيرة عن الناس الذين يقفون خلف البرامج والمبادرات.",
         "en": "I'm Ahmad Haddad, a director and cinematographer based in Jordan, and I make short films about the people behind programmes and initiatives."}
TEAM = {"ar": " ومع فريقي في FAII HOUSE نصوّر للشركات والمؤسسات أيضاً.", "en": " With my team at FAII HOUSE I also film for companies and organisations."}
DOOR = {"ar": "إن كانت لديكم حاجة لتصوير فيلم وثائقي قصير أو أي عمل تصوير آخر، يسعدني أن نتحدث عنه.",
        "en": "If you ever need a short documentary or any other filming, I'd be glad to hear about it."}
CLOSE = {"ar": ["يسعدني أن نتعارف ولو في لقاء قصير أونلاين. وإن لم يكن هذا وقته فلا بأس، وكل التوفيق لكم.",
                "ويسعدني لقاء قصير أونلاين متى ناسبكم. وإن لم تكن هناك حاجة الآن فلا بأس، ويعطيكم العافية."],
         "en": ["A short online call would be enough. If the timing isn't right, no problem at all.",
                "I'm happy to have a short online call whenever it suits you. If there is no need right now, that is perfectly fine."]}
SIG = {"ar": ["أحمد حدّاد", "مخرج ومدير تصوير، FAII HOUSE", f"بعض أعمالي ومن عملت معهم: {SITE}"],
       "en": ["Ahmad Haddad", "Director & Cinematographer, FAII HOUSE", f"Selected work: {SITE}"]}
SUBJECT = {"ar": "أفلام قصيرة من الأردن", "en": "A filmmaker in Jordan"}
ENGLISH = tuple(x for x in g.ENGLISH if "never" not in x)
NAMES = {"Arab Towns": "منظمة المدن العربية"}

FACTS = {  # name prefix: (subject, fact read on their site or in news naming them, film idea, example film or None)
    "FAO": ("Permaculture training with NARC",
            "I read about the permaculture and natural farming training that NARC launched with support from FAO and Japan.",
            "We could film a short documentary following one participant from the training back to their own land.", None),
    "UNIDO": ("The agri-food systems joint project",
              "I read about the joint project launched in Jordan to support the transformation of agri-food systems, with UNIDO among its implementers.",
              "We could film a short documentary following one producer of fresh fruit and vegetables and what changes in their daily work.", None),
    "UNESCO": ("Jordan's Education Strategic Plan",
               "I read about the launch of Jordan's Education Strategic Plan 2026–2030 with the Ministry of Education.",
               "We could film a short documentary from inside one classroom, following a teacher and a student as the plan reaches them.",
               G + "248817069/-QRTA"),
    "مؤسسة الحسين": ("خمسة وعشرون عاماً من الأمل",
                     "قرأت عن احتفالكم بمرور 25 عاماً على التأسيس، وعن مشروعكم القادم لمستشفى للأطفال المصابين بالسرطان.",
                     "يمكننا تصوير فيلم وثائقي قصير يتابع أحد الناس الذين رافقتموهم، ويروي رحلته بصوته.", None),
    "المسرح الحر": ("كواليس مهرجان المسرح الحر",
                    "قرأت كيف أقمتم الدورة الحادية والعشرين من مهرجان ليالي المسرح الحر رغم الظروف الصعبة.",
                    "يمكننا تصوير فيلم وثائقي قصير من كواليس الدورة القادمة، يتابع من يصنعونها قبل رفع الستارة.", None),
    "جمعية صناع": ("حكايات صنّاع الحرف",
                   "قرأت عن افتتاح المعرض الدائم لصنّاع الحرف الفنية التقليدية في بيت شقير.",
                   "يمكننا تصوير فيلم وثائقي قصير يتابع أحد الحرفيين في ورشته، ويروي حكاية حرفته بصوته.", G + "249073285/_"),
    "معهد الإعلام": ("قافلة الدراية الإعلامية",
                     "رأيت على موقعكم قافلة الدراية الإعلامية والمعلوماتية.",
                     "يمكننا تصوير فيلم وثائقي قصير يرافق القافلة في إحدى محطاتها، ويتابع ما يتغير عند أحد المشاركين.", None),
    "المعهد العربي": ("المدن العربية ومعرفتها",
                      "قرأت أنكم أول منظمة عربية متخصصة تُعنى بالتنمية الحضرية والتعاون البلدي.",
                      "يمكننا تصوير فيلم وثائقي قصير يتابع بلدية استفادت من برامجكم، ويُظهر ما تغيّر على أرضها.", None),
    "مؤسسة رواد": ("فيلم عن عمل رواد المستقبل",
                   "قرأت عن إطلاقكم فرعكم الدولي في سوريا بعد سنوات من العمل المجتمعي.",
                   "يمكننا تصوير فيلم وثائقي قصير يتابع أحد الناس الذين وصلت إليهم مشاريعكم، ويروي ما تغيّر بصوته.", None),
}


def pick(table, name):
    return next((v for k, v in table.items() if name.startswith(k)), None)


def compose(L, i):
    name = L["name"]
    lang = "en" if name.startswith(ENGLISH) else "ar"
    short = pick(NAMES, name) or local_ai.short_name(name)
    hello = f"Dear {short} team," if lang == "en" else f"السادة في {short} المحترمين،"
    fact = pick(FACTS, name)
    if fact:
        subject, line, idea, film = fact
        lead = ("Here is one of my films close to your field:" if lang == "en" else "مثال على فيلم صوّرته في مجال قريب من عملكم:")
        work = lead + NL + film if film else daily_auto.PORTFOLIO_LINE[lang]
        parts = [hello, line, INTRO[lang], idea, work, CLOSE[lang][i % 2], NL.join(SIG[lang])]
    else:
        subject = SUBJECT[lang]
        parts = [hello, INTRO[lang] + (TEAM[lang]), DOOR[lang], daily_auto.PORTFOLIO_LINE[lang], CLOSE[lang][i % 2], NL.join(SIG[lang])]
    return subject, (NL * 2).join(parts)


def main(save):
    rows = [m for m in g.messages(g.leads()) if m["draft"] and m["review"] == "pending"]
    n, blocked, facts, cards, odd = 0, [], 0, 0, []
    for i, m in enumerate(rows):
        L = m["leads"]
        out = pick(KEEP_OUT, L["name"])
        if out:
            blocked.append(f"{L['name']}: {out}")
            if save:
                agent.db.patch("lead_messages", {"id": m["id"]}, {"review": "rejected", "review_note": "أُغلقت: " + out})
                if m.get("tg_message_id"):
                    agent.tg("editMessageReplyMarkup", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], reply_markup={"inline_keyboard": []})
            continue
        subject, body = compose(L, i)
        new = {**m, "subject": subject, "body": body}
        why = agent.gate(new, L)
        if why:
            blocked.append(f"{L['name']}: {' · '.join(why)}")
        if agent.email_site_mismatch(L):
            odd.append(f"{L['name']} <{L['email']}>")
        n += 1
        facts += bool(pick(FACTS, L["name"]))
        if not save:
            if i < 3 or pick(FACTS, L["name"]) and i % 4 == 0:
                print("==", subject, NL + body, NL)
            continue
        note = " · ".join(why)[:250] or None
        agent.db.req("PATCH", "lead_messages", {"id": f"eq.{m['id']}", "review": "eq.pending"}, {"subject": subject, "body": body, "review_note": note})
        if m.get("tg_message_id"):
            new["review_note"] = note
            r = agent.tg("editMessageText", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"], text=agent.card(new)[:4096],
                         disable_web_page_preview=True, reply_markup=agent.buttons(m["id"]))
            cards += bool(r)
            time.sleep(1.2)  # Telegram allows about one edit a second in a chat
    print(f"rewritten {n} ({facts} with a fact), cards updated {cards}")
    print("gate/excluded:", *blocked, sep=NL + "  ")
    print("email differs from website:", *odd, sep=NL + "  ")
    if save:
        ok, skipped = daily_auto.eligible()
        mine = {m["id"] for m in rows}
        print("autopilot could pick from these:", sum(m["id"] in mine for m in ok))
        g.export()


if __name__ == "__main__":
    main(sys.argv[1] == "write")
