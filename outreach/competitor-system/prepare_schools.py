"""Pending drafts for private schools / kindergartens never messaged, using the school email already sent before (links now behind names). Creates drafts only."""
import sys, re, time, pathlib, collections
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent / "tools" / "agent"))
import agent, emailcheck, local_ai
def retry(f, *a, **k):
    for i in range(6):
        try: return f(*a, **k)
        except Exception:
            if i == 5: raise
            time.sleep(4)
def all_(t, **p):
    out, off = [], 0
    while True:
        r = retry(agent.db.get, t, limit="1000", offset=str(off), **p); out += r
        if len(r) < 1000: return out
        off += 1000
ALMA = "https://www.behance.net/gallery/242646259/Duroub-With-Alma"
DUROUB = "https://www.behance.net/gallery/237148893/Duroub-School"
SITE = "https://ahmadhaddad.lovable.app"
SCHOOL = re.compile(r"school|kindergarten|nursery|preschool|academ|montessori|waldorf|مدرس|مدارس|روضة|حضانة|أكاديمي|اكاديمي", re.I)
NOT = re.compile(r"university|جامعة|تجميل|landscap|picasso|for art|beauty|driving|سواقة", re.I)
def mail(name, ar):
    if ar:
        return f"محتوى مرئي: {name}", "\n\n".join([f"السادة في {name} المحترمين،",
            "أنا أحمد حدّاد، مخرج ومدير تصوير، وجزء من عملي أفلام قصيرة لمدارس ومؤسسات تعليمية.",
            f"ومن أعمالي مع المدارس:\n[فيلم من داخل مدرسة]({ALMA})\n[فيلم مدرسي آخر]({DUROUB})",
            "وأعمالي كلها في الرابط أدناه، وأترك لكم الحكم عليها بعد أن تشاهدوها.",
            "وإن أعجبكم ما رأيتم، يسرّني أن نتحدث عنه متى شئتم. وإن لم يكن هذا ما تحتاجونه الآن فلا بأس، وكل التوفيق لكم.",
            f"أحمد حدّاد\nمخرج ومدير تصوير، FAII HOUSE\n[بعض أعمالي ومن عملت معهم]({SITE})"])
    return f"Visual content: {name}", "\n\n".join([f"Dear {name} team,",
        "I'm Ahmad Haddad, a director and cinematographer; part of my work is short films for schools and education programmes.",
        f"Two projects I shot with schools:\n[A film from inside a school]({ALMA})\n[Another school film]({DUROUB})",
        "All my work is at the link below. I'll leave it to speak for itself.",
        "If you like what you see, I'd be happy to talk about it whenever you wish. And if the timing isn't right, no problem at all; I wish you well with the work.",
        f"Ahmad Haddad\nDirector & Cinematographer, FAII HOUSE\n[Selected work]({SITE})"])
has = {m["lead_id"] for m in all_("lead_messages", select="lead_id", order="id")}
leads = all_("leads", select="*", kind="eq.school", status="eq.new", order="id")
made, why, seen = 0, collections.Counter(), set()
for L in leads:
    e = (L.get("email") or "").strip().lower()
    if not e or L["id"] in has or L.get("deleted_at"): continue
    if e in seen: why["same email"] += 1; continue
    seen.add(e)
    if NOT.search(L["name"]) or not SCHOOL.search(f"{L['name']} {L.get('category') or ''} {L.get('source') or ''}"): why["not a school"] += 1; print("not school:", L["name"]); continue
    if emailcheck.grade(e) == "invalid": why["email invalid"] += 1; continue
    ar = local_ai.lang_for(L) == "ar"
    subject, body = mail(local_ai.short_name(L["name"]), ar)
    m = {"lead_id": L["id"], "channel": "email", "direction": "out", "subject": subject, "body": body, "draft": True, "review": "pending", "review_note": "مدارس خاصة"}
    blocked = retry(agent.gate, m, L)
    if blocked: why["gate"] += 1; print("gate:", L["name"], blocked[0][:100]); continue
    retry(agent.db.req, "POST", "lead_messages", body=m); made += 1; print("added:", L["name"], flush=True)
print("DONE added", made, "| skipped", dict(why))
