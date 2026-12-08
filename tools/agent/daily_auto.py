"""Daily outreach autopilot (Ahmad, 2026-12-08). Sends nothing itself: it only marks drafts approved; the running agent
re-checks and paces them.

    python daily_auto.py remind [HH:MM]      Telegram reminder (once a day); remembers when it was sent
    python daily_auto.py list                did he approve? how many slots? which drafts are eligible (first contact only)
    python daily_auto.py link <id> <url|none>  change only the example film of an eligible draft
    python daily_auto.py approve <id> ...    approve up to the free slots, then report on Telegram
"""
import json, re, sys
from datetime import date, datetime, timezone
from pathlib import Path

import agent, emailcheck, local_ai

HERE = Path(__file__).parent
MARK = HERE / "daily_auto_state.json"
DAILY = 30
CLIENTS = ["un women", "erasmus", "unicef", "usaid", "mercy corps", "jameel", "global youth coalition", "occitane", "qrta",
           "queen rania teacher", "kitco", "crafttec", "graphite studio", "kareem hyper", "astrolabe", "khan zaid", "em sherif",
           "duroub", "weflowers", "salwa", "tabarak", "simma", "jerusalem roast", "bitar", "saadoun", "c40"]
FREE_MAIL = {"gmail.com", "hotmail.com", "yahoo.com", "outlook.com", "live.com", "icloud.com"}
OLD_STYLE = ("أصنع أفلاماً قصيرة عن الناس", "make short films about the people behind")
JOBS_BOX = re.compile(r"^(vacanc\w*|jobs?|careers?|hr|recruit\w*|no-?reply)@", re.I)
PORTFOLIO_LINE = {"ar": "وأعمالي في الرابط أدناه، شاهدوها على مهلكم.", "en": "My work is at the link below, to look through at your own pace."}


def marks():
    try:
        d = json.loads(MARK.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return d if d.get("day") == date.today().isoformat() else {"day": date.today().isoformat()}


def pages(table, **params):
    out, off = [], 0
    while True:
        rows = agent.db.get(table, limit="1000", offset=str(off), **params)
        out += rows
        if len(rows) < 1000:
            return out
        off += 1000


def drafts(review):
    return pages("lead_messages", select="*,leads(*)", draft="eq.true", channel="eq.email", review=f"eq.{review}", order="created_at,id")


def domain(addr):
    d = (addr or "").split("@")[-1].strip().lower()
    return "" if d in FREE_MAIL else d


def history():
    """Names, addresses and domains of everyone already contacted."""
    rows = pages("leads", select="id,name,email", status="in.(contacted,replied,meeting,won,lost,skip)", order="id")
    rows += [m["leads"] for m in pages("lead_messages", select="id,leads(id,name,email)", draft="eq.false", order="id") if m.get("leads")]
    emails = {(r.get("email") or "").strip().lower() for r in rows} - {""}
    return ({r["id"] for r in rows}, {local_ai.short_name(r.get("name") or "").strip().lower() for r in rows} - {""},
            emails, {domain(e) for e in emails} - {""})


def why_not(m, hist):
    """Hard rules, never left to judgment. None = eligible."""
    L = m.get("leads") or {}
    ids, names, emails, domains = hist
    body, subj = m.get("body") or "", m.get("subject") or ""
    if L.get("status") != "new" or L.get("deleted_at") or L.get("followups") or L.get("needs_reply"):
        return "not a new contact"
    if L.get("program") == "nas" or subj.lower().startswith("re:"):
        return "reply / other programme"
    if L["id"] in ids or local_ai.short_name(L.get("name") or "").strip().lower() in names:
        return "already contacted (name)"
    to, cc = agent.recipients(L)
    if not to:
        return "no address"
    for a in filter(None, (to.lower(), (cc or "").lower())):
        if a in emails or domain(a) in domains:
            return "already contacted (address or domain)"
        if JOBS_BOX.match(a) or a in agent.STATE.get("bounces", {}):
            return "jobs inbox or bounced"
    who = f"{L.get('name')} {to}".lower()
    past = CLIENTS + [n.lower() for n in agent.past_client_names()]
    if any(re.search(r"(?<![a-z])" + re.escape(c), who) for c in past):
        return "past client"
    if local_ai.is_blocked(L):
        return "blocklist"
    if not any(s in body for s in OLD_STYLE):
        return "not our style"
    if any(local_ai.NGO_PLAIN[k][0] in body for k in ("ar", "en")):
        return "no specific fact about them"
    if agent.email_site_mismatch(L):
        return "email does not match their website"
    probs = agent.gate(m, L)
    if probs:
        return "gate: " + probs[0]
    if emailcheck.check(to)["ok"] is False:
        return "address will not deliver"
    return None


def day_status():
    s, mk = agent._load_state(), marks()
    sent = s.get("sent_count", 0) if s.get("sent_day") == date.today().isoformat() else 0
    queued = len(drafts("approved")) + len(drafts("sending"))
    since = mk.get("reminded_at")
    sent_since = len(agent.db.get("lead_messages", select="id", review="eq.sent", sent_at=f"gte.{since}")) if since else sent
    slots = max(0, min(DAILY, agent.current_cap()[0]) - sent - queued)
    approved_by_him = not mk.get("auto_done") and (queued > 0 or sent_since > 0)
    return {"paused": bool(s.get("paused")), "sent_today": sent, "queued": queued, "slots": slots,
            "he_approved": approved_by_him, "auto_done": bool(mk.get("auto_done")), "reminded_at": since}


def eligible():
    hist = history()
    out, skipped = [], {}
    rows = sorted(drafts("pending"), key=lambda m: -((m.get("leads") or {}).get("score") or 0))
    seen = set()
    for m in rows:
        why = why_not(m, hist)
        to = (agent.recipients(m["leads"])[0] or "").lower() if not why else ""
        if not why and (domain(to) or to) in seen:
            why = "second draft to the same organisation"
        if why:
            skipped[why.split(":")[0]] = skipped.get(why.split(":")[0], 0) + 1
            continue
        seen.add(domain(to) or to)
        out.append(m)
    return out, skipped


def cmd_remind(deadline="11:00"):
    mk = marks()
    if mk.get("reminded_at"):
        return print("already reminded today")
    n = len(drafts("pending"))
    if not agent.say(f"⏰ صباح الخير. {n} مسودة تنتظر ✅.\nإن لم توافق على شيء قبل {deadline} أختار أفضل {DAILY} لجهات جديدة فقط، أفحصها وأرسلها بالتدريج.\nلإيقافي: /pause"):
        sys.exit("Telegram did not accept the reminder")
    mk["reminded_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    MARK.write_text(json.dumps(mk), encoding="utf-8")
    print("reminded", n)


def cmd_list():
    st = day_status()
    print(json.dumps(st))
    if st["paused"] or st["he_approved"] or st["auto_done"] or not st["slots"]:
        return print("STOP: nothing to do today")
    rows, skipped = eligible()
    print("skipped:", json.dumps(skipped, ensure_ascii=False))
    print("eligible:", len(rows), "· pick at most", st["slots"])
    for m in rows[: st["slots"] + 20]:
        L = m["leads"]
        print(f"\n### {m['id']} | {L['name']} | {agent.recipients(L)[0]} | score {L.get('score')} | note: {m.get('review_note')}")
        print("SUBJECT:", m["subject"])
        print(m["body"].split("\n\nأحمد حدّاد\n")[0].split("\n\nAhmad Haddad\n")[0])


def cmd_link(mid, url):
    rows, _ = eligible()
    m = next((x for x in rows if x["id"] == mid), None)
    if not m:
        sys.exit("not an eligible draft")
    films = (HERE.parent.parent / "docs" / "films-list.md").read_text(encoding="utf-8").split("## ")[0]
    parts = m["body"].split("\n\n")
    ar = "السادة" in parts[0]
    i = next((k for k, p in enumerate(parts) if re.search(r"behance\.net/gallery|youtu\.be", p) or p in PORTFOLIO_LINE.values()), None)
    if i is None:
        sys.exit("no film paragraph found")
    if url == "none":
        parts[i] = PORTFOLIO_LINE["ar" if ar else "en"]
    elif url in films:
        parts[i] = ("مثال على فيلم صوّرته في مجال قريب من عملكم:\n" if ar else "Here is one of my films close to your field:\n") + url
    else:
        sys.exit("url is not in docs/films-list.md")
    new = {**m, "body": "\n\n".join(parts)}
    probs = agent.gate(new, m["leads"])
    if probs:
        sys.exit("gate: " + " · ".join(probs))
    agent.db.req("PATCH", "lead_messages", {"id": f"eq.{mid}", "review": "eq.pending"}, {"body": new["body"]})
    print("link updated")


def cmd_approve(ids):
    st = day_status()
    if st["paused"] or st["he_approved"] or st["auto_done"]:
        sys.exit("STOP: " + json.dumps(st))
    rows = {m["id"]: m for m in eligible()[0]}
    done = []
    for mid in ids:
        m = rows.get(mid)
        if not m or len(done) >= st["slots"]:
            print("skipped", mid)
            continue
        if not agent.db.req("PATCH", "lead_messages", {"id": f"eq.{mid}", "review": "eq.pending"},
                            {"review": "approved", "review_note": "موافقة تلقائية"}, prefer="return=representation"):
            continue
        if m.get("tg_message_id"):
            agent.tg("editMessageReplyMarkup", chat_id=agent.STATE["chat"], message_id=m["tg_message_id"],
                     reply_markup={"inline_keyboard": []})
        done.append(f"{m['leads']['name']} — {agent.recipients(m['leads'])[0]}")
    if done:
        mk = marks()
        mk["auto_done"] = True
        MARK.write_text(json.dumps(mk), encoding="utf-8")
        agent.say(f"🤖 وافقت تلقائياً على {len(done)} (تُرسل بالتدريج وقت الدوام):\n" + "\n".join(f"{i + 1}. {x}" for i, x in enumerate(done)))
    print("approved", len(done))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if cmd == "remind":
        cmd_remind(*args[:1])
    elif cmd == "list":
        cmd_list()
    elif cmd == "link" and len(args) == 2:
        cmd_link(*args)
    elif cmd == "approve" and args:
        cmd_approve(args)
    else:
        print(__doc__)
