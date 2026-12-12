"""Pending drafts for organisations/NGOs never messaged; project chosen by the nature of their work (mapping approved by Ahmad). Creates drafts only."""
import sys, re, time, pathlib, collections
HERE = pathlib.Path(__file__).parent
exec(open(HERE / "prepare_schools.py", encoding="utf-8").read().split("ALMA = ")[0])
G = "https://www.behance.net/gallery/"
SITE = "https://ahmadhaddad.lovable.app"
# key: (url, link name ar, sentence ar, link name en, sentence en)
P = {
 "qrta": (G+"226584981/QRTA", "فيلم التعلّم الاجتماعي الانفعالي", "صوّرتُ فيلماً عن التعلّم الاجتماعي الانفعالي، وهذا هو:", "Social-emotional learning film", "I filmed a piece on social-emotional learning; here it is:"),
 "tech": (G+"256292055/Minecraft-Education-Documentary", "الفيلم الوثائقي", "صوّرتُ فيلماً وثائقياً قصيراً عن برنامج يعلّم طلاب المدارس عبر الألعاب والتكنولوجيا، وهذا هو:", "The documentary", "I filmed a short documentary about a programme that teaches school students through games and technology; here it is:"),
 "dev": (G+"206048153/Rajaa-USAID", "فيلم رجاء", "صوّرتُ فيلماً ضمن عمل تنموي، وهذا هو:", "Rajaa film", "I filmed a piece for a development programme; here it is:"),
 "heritage": (G+"179156911/_", "وثائقي جديلة حوران", "صوّرتُ فيلماً وثائقياً عن تراث محلي في بني كنانة، وهذا هو:", "Houran braid documentary", "I filmed a documentary about local heritage in Bani Kinanah; here it is:"),
 "exchange": (G+"256801237/Erasmus-event", "فيلم فعالية Erasmus+", "صوّرتُ فيلماً لفعالية تبادل شبابي، وهذا هو:", "Erasmus+ event film", "I filmed a youth exchange event; here it is:"),
}
SKIP = re.compile(r"travel|tour|rent a car|car rental|transport|div(e|ing)|zipline|teleferic|water (fun|park|&)|temple|church|visitor center|landscap|hotel|resort|conference center|coworking|business (space|center)|hosting|استضافة|website designer|digital agency|marketing|تسويق|polls|HQ\b|exhibition and conference|occupational safety|compani|للسياحة|سفريات|تأجير", re.I)
RULES = [("dev", r"women|woman|gender|\bgirls|مرأة|المرأة|نساء|سيدات"),
         ("exchange", r"erasmus|exchange|تبادل"),
         ("heritage", r"museum|heritage|culture|cultural|art gallery|gallery|متحف|تراث|ثقاف|فنون"),
         ("qrta", r"جمعي|مبادرة|charity|خيري"),
         ("tech", r"software|tech|coding|coder|programmer|robot|stem\b|digital|\bIT\b|\bAI\b|برمج|تقني|تك\b|computer|comput"),
         ("qrta", r"educat|training|learning|university|institute|academy|تدريب|تعليم|أكاديمي|جامعة|autism|hope"),
         ("dev", r"ngo|non-profit|organi[sz]ation|foundation|action|aid|rights|humanitarian|development|fund|مؤسسة|تنمية|صندوق|حقوق|مركز الحياة|love into action|project")]
def mail(name, key, ar, L):
    url, na, sa, ne, se = P[key]
    if ar:
        return f"{name}: فيلم قريب من عملكم", local_ai.no_city("\n\n".join([f"السادة في {name} المحترمين،",
            "أنا أحمد حدّاد، مخرج ومدير تصوير من إربد، أعمل مع فريقي على أفلام وفيديوهات للمؤسسات.", f"{sa}\n[{na}]({url})",
            "أظن أن أثر عملكم يمكن أن يُروى بالطريقة نفسها. يسعدني أن نتحدث عن ذلك في لقاء قصير أونلاين.",
            "وإن لم يكن هذا وقته فلا بأس، وكل التوفيق لكم.", f"أحمد حدّاد\nمخرج ومدير تصوير، FAII HOUSE\n[بعض أعمالي]({SITE})"]), L)
    return f"{name}: a film close to your work", local_ai.no_city("\n\n".join([f"Dear {name} team,",
        "I'm Ahmad Haddad, a director and cinematographer from Irbid, Jordan; with my team I make films and videos for organisations.", f"{se}\n[{ne}]({url})",
        "I think the impact of your work could be told the same way. I'd be glad to talk about it in a short online meeting.",
        "If the timing isn't right, no problem at all, and all the best.", f"Ahmad Haddad\nDirector & Cinematographer, FAII HOUSE\n[Selected work]({SITE})"]), L)
has = {m["lead_id"] for m in all_("lead_messages", select="lead_id", order="id")}
leads = all_("leads", select="*", kind="in.(org,ngo)", status="eq.new", order="id")
made, why, seen, by = 0, collections.Counter(), set(), collections.Counter()
for L in leads:
    e = (L.get("email") or "").strip().lower()
    if not e or L["id"] in has or L.get("deleted_at"): continue
    if e in seen: why["same email"] += 1; continue
    seen.add(e)
    text = f"{L['name']} {L.get('category') or ''}"
    if SKIP.search(text): why["not fitting"] += 1; print("skip:", L["name"]); continue
    key = next((k for k, rx in RULES if re.search(rx, text, re.I)), None)
    if not key: why["unclear work"] += 1; print("unclear:", L["name"]); continue
    if "--dry" in sys.argv: print(key, "|", L["name"]); by[key] += 1; continue
    if emailcheck.grade(e) == "invalid": why["email invalid"] += 1; continue
    subject, body = mail(local_ai.short_name(L["name"]), key, local_ai.lang_for(L) == "ar", L)
    m = {"lead_id": L["id"], "channel": "email", "direction": "out", "subject": subject, "body": body, "draft": True, "review": "pending", "review_note": f"منظمات · {key}"}
    blocked = retry(agent.gate, m, L)
    if blocked: why["gate"] += 1; print("gate:", L["name"], blocked[0][:120], flush=True); continue
    retry(agent.db.req, "POST", "lead_messages", body=m); made += 1; by[key] += 1; print("added:", key, L["name"], flush=True)
print("DONE added", made, dict(by), "| skipped", dict(why))
