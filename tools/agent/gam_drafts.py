"""First-email drafts for the Amman Municipality partners, through the dashboard's own writer. Left 'pending'; sends nothing.
  python gam_drafts.py 3      first 3 only (to check the voice)
  python gam_drafts.py        all the rest
  python gam_drafts.py export write the review file
Run only while agent.py is NOT running (both would write the same rows)."""
import re
import sys
import time
from pathlib import Path

import agent
import local_ai

OUT = Path(__file__).parent.parent.parent / "outreach" / "gam-drafts-2026-12-08.md"
HOLD = {  # name starts with → why no draft
    "Community Jameel": "شريك مسابقة Minecraft التي يبدو أن فيلمها من أعمالك: يعرفونك، لا رسالة تعريف",
    "Mais Al Ward": "نفس السبب",
    "Embassy of the Netherlands": "على قائمة الاستبعاد",
    "رؤية عمان للاستثمار": "نفس عنوان شركة رؤية عمان للنقل",
    "شركة ضفاف": "عنوان شخصي على yahoo",
}
ENGLISH = ("AECID", "AECOM", "Agence Française", "AgiBot", "Bloomberg", "CDM Smith", "EBRD", "Gensler", "German Energy", "Holcim", "ICLEI",
           "IFC", "IIED", "Metropolis", "OniGroup", "Replit", "Vital", "Volkswagen", "FAO", "UNESCO", "UNIDO", "KfW", "European Union",
           "HelpAge", "HAVA", "Rosa Luxemburg", "UCLG", "Arab Towns Organization_never")
CAVEATS = {
    "الاتحاد الأردني لشركات التأمين": "نطاق الإيميل jif.jo يختلف عن الموقع joif.org",
    "مؤسسة إرث الأردن": "نطاق الإيميل يختلف عن الموقع",
    "شركة الأسواق الحرة": "نطاق الإيميل يختلف عن الموقع",
    "BYD": "العنوان لشركة mstc: تأكد أنها الوكيل",
    "AECID": "عنوان المقر في إسبانيا", "IFC": "صندوق عالمي لا مكتب عمّان", "Replit": "شركة عالمية، فائدة ضعيفة",
    "AgiBot": "شركة عالمية، فائدة ضعيفة", "EBRD": "عنوان الإعلام", "الهيئة الملكية الأردنية للأفلام": "جهة أفلام: عرض التصوير لها غريب، راجع",
    "Volkswagen": "عنوان خدمة العملاء",
}


def pick(table, name):
    return next((v for k, v in table.items() if name.startswith(k)), "")


def leads():
    rows = agent.db.get("leads", select="id,name,email,status,deleted_at", source="eq.gam-facebook", order="name", limit="500")
    return [x for x in rows if x["email"] and not x["deleted_at"] and x["status"] == "new"]


def messages(rows):
    return agent.db.get("lead_messages", select="*,leads(*)", lead_id="in.(%s)" % ",".join(x["id"] for x in rows), order="created_at")


_lang, _src = local_ai.lang_for, local_ai.org_sources
local_ai.lang_for = lambda L: "en" if (L.get("name") or "").startswith(ENGLISH) else _lang(L)
# our own note ("mentioned on the Municipality page") is not a fact about them to open a letter with
local_ai.org_sources = lambda L: _src({**L, "about": "" if (L.get("about") or "").startswith("ورد في صفحة أمانة") else L.get("about")})
agent.push_pending = lambda: None  # the running agent sends the Telegram cards later

# no guessing of named people: the address reviewed is the address on the lead
local_ai.find_people = lambda *a, **k: []
local_ai.person_email = lambda *a, **k: None

BRAND = {  # companies get fixed text: the model has nothing verified about them and invented a partnership
    "ar": ("أنا أحمد حدّاد، مخرج ومدير تصوير من الأردن، وأصنع مع فريقي أفلاماً قصيرة للشركات عن الناس الذين يقفون خلف عملها.",
           "يمكننا تصوير فيلم قصير يتابع فريقكم وهو ينجز أحد أعمالكم، ويُظهر الناس خلف ما تقدمونه.",
           "هذا مثال على فيلم صوّرته لشركة، يتحدث فيه فريقها عن دور موظفيها:"),
    "en": ("I'm Ahmad Haddad, a director and cinematographer in Jordan; with my team I make short films for companies about the people behind their work.",
           "We could film a short piece following your team as it delivers one of your projects, showing the people behind what you offer.",
           "Here is a film I made for a company, where its team talks about the role of their colleagues:"),
}
_write = local_ai.write


def write_one(L, team, history, channel, mode, hint, model):
    lang = "ar" if local_ai.lang_for(L) == "ar" else "en"
    name = local_ai.short_name(L["name"])
    h = sum(map(ord, L["id"]))
    if L.get("kind") == "brand":
        intro, idea, lead = BRAND[lang]
        sig = (["أحمد حدّاد", "مخرج ومدير تصوير، FAII HOUSE", f"بعض أعمالي ومن عملت معهم: {local_ai.SITES['personal']}"] if lang == "ar" else
               ["Ahmad Haddad", "Director & Cinematographer, FAII HOUSE", f"Selected work: {local_ai.SITES['personal']}"])
        greeting = f"السادة في {name} المحترمين،" if lang == "ar" else f"Dear {name} team,"
        nl = chr(10)
        body = (nl * 2).join([greeting, intro, idea, lead + nl + local_ai.NGO_WORKS["company"], local_ai.NGO_PLAIN[lang][1], nl.join(sig)])
        return (f"فيلم قصير عن فريق {name}" if lang == "ar" else f"A short film about the {name} team"), body
    subject, body = local_ai.ngo_first(L, team, model)
    if re.search(r"[€$£]|دينار|دولار|يورو|million|مليون", body):  # a sum of money reads as a price to the send gate
        subject, body = local_ai.ngo_plain(L, team, lang, h)
    return subject, body


local_ai.write = write_one


def write(limit):
    rows = [x for x in leads() if not pick(HOLD, x["name"])]
    have = {m["lead_id"] for m in messages(rows)}
    todo = [x for x in rows if x["id"] not in have][:limit]
    for x in todo:
        agent.db.req("POST", "lead_messages", body={"lead_id": x["id"], "channel": "email", "direction": "out", "draft": True,
                                                     "review": "write", "body": ""})
    ids = {x["id"] for x in rows}
    idle = 0
    while idle < 40:
        left = [m for m in agent.db.get("lead_messages", select="lead_id", review="eq.write", limit="500") if m["lead_id"] in ids]
        if not left:
            break
        agent.write_requested()
        after = len([m for m in agent.db.get("lead_messages", select="lead_id", review="eq.write", limit="500") if m["lead_id"] in ids])
        if after >= len(left):
            idle += 1
            time.sleep(30)
    print("queued", len(todo))


def export():
    rows = leads()
    by = {m["lead_id"]: m for m in messages(rows)}
    out, n = ["# مسودات شركاء أمانة عمّان (لم يُرسل شيء)", ""], 0
    for x in rows:
        m = by.get(x["id"])
        if not m or m["review"] != "pending":
            continue
        n += 1
        why = agent.gate(m, m["leads"])
        out += [f"## {n}. {x['name']}", f"- إلى: {agent.recipients(m['leads'])[0]}", f"- العنوان: {m['subject']}"]
        out += [f"- ⛔ بوابة الإرسال: {' · '.join(why)}"] if why else []
        out += [f"- ملاحظة: {t}" for t in (m.get("review_note"), pick(CAVEATS, x["name"])) if t]
        out += ["", m["body"], ""]
    out += ["## بدون مسودة", ""]
    for x in rows:
        m = by.get(x["id"])
        if not m or m["review"] != "pending":
            out.append(f"- {x['name']} ({x['email']}): {pick(HOLD, x['name']) or (m or {}).get('review_note') or 'لم تُكتب'}")
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print("drafts", n, "->", OUT)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg != "export":
        write(int(arg) if arg else 999)
    export()
