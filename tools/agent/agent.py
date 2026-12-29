"""FAII Agent — runs on your PC.

- Every draft queued from the site ("📤 للموافقة") arrives on your Telegram with ✅ / ✏️ / ❌.
- ✅ on an email → sent from your Gmail and logged in the site. ✅ on WhatsApp → you get a one-tap link.
- ✏️ → reply with the new text, it comes back for approval.
- Morning report every day + /report /queue /pause /resume commands.
Config: agent.env (see agent.env.example).
"""
import json, os, random, re, smtplib, sys, threading, time, traceback
from datetime import date, datetime, timedelta
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid
from pathlib import Path
from urllib.parse import quote
import httpx

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).parent
STATE_FILE = HERE / "state.json"


ENV_KEYS = ("SUPABASE_URL", "SUPABASE_KEY", "AGENT_EMAIL", "AGENT_PASSWORD", "GMAIL_USER", "GMAIL_APP_PASSWORD", "SENDER_NAME",
            "DAILY_CAP", "DAILY_MAX", "RAMP_STEP", "RAMP_DAYS", "RUSH_DAYS", "RUSH_EXTRA", "SEND_HOURS", "OFF_DAYS", "ALLOWED_LINKS", "PACED", "WHATSAPP_NUMBER", "REOON_API_KEY")


def load_env():
    """agent.env on the PC; in the cloud sender (GitHub Actions) there is no file, the same keys come from the environment."""
    env = {k: os.environ[k] for k in ENV_KEYS if os.environ.get(k)}
    f = HERE / "agent.env"
    for line in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


E = load_env()
for _k in ("NVIDIA_API_KEY", "OLLAMA_MODEL", "EXA_API_KEY", "WHATSAPP_NUMBER", "REOON_API_KEY"):  # local_ai reads these from the environment
    if E.get(_k):
        os.environ[_k] = E[_k]
_state_lock = threading.RLock()


def _load_state():
    """A half-written state.json (power cut) must not stop the agent: fall back to the backup, then to empty."""
    for f in (STATE_FILE, STATE_FILE.with_suffix(".bak")):
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
    return {}


STATE = _load_state()


def save_state():
    """Write a temp file and swap it in, so a crash mid-write never leaves a broken state.json. Several threads save."""
    with _state_lock:
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(STATE), encoding="utf-8")
        if STATE_FILE.exists():
            os.replace(STATE_FILE, STATE_FILE.with_suffix(".bak"))
        os.replace(tmp, STATE_FILE)


def log(*a):
    print(datetime.now().strftime("%H:%M:%S"), *a, flush=True)


# ---------------- Supabase (signed in as the agent's own team account) ----------------
class DB:
    def __init__(self):
        self.url, self.key = E["SUPABASE_URL"].rstrip("/"), E["SUPABASE_KEY"]
        self.token, self.refresh, self.exp = None, None, 0

    def _auth(self):
        if self.token and time.time() < self.exp - 60:
            return
        body = ({"grant_type": "refresh_token", "refresh_token": self.refresh} if self.refresh
                else {"email": E["AGENT_EMAIL"], "password": E["AGENT_PASSWORD"]})
        grant = "refresh_token" if self.refresh else "password"
        r = httpx.post(f"{self.url}/auth/v1/token?grant_type={grant}", json=body, headers={"apikey": self.key}, timeout=30)
        if r.status_code != 200:
            self.refresh = None
            raise RuntimeError(f"Supabase login failed: {r.text[:200]}")
        j = r.json()
        self.token, self.refresh, self.exp = j["access_token"], j["refresh_token"], time.time() + j["expires_in"]

    def req(self, method, table, params=None, body=None, prefer=None):
        self._auth()
        body = clean(body)
        h = {"apikey": self.key, "Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}
        if prefer:
            h["Prefer"] = prefer
        for attempt in range(4):  # the VPN/proxy drops connections now and then
            try:
                r = httpx.request(method, f"{self.url}/rest/v1/{table}", params=params, json=body, headers=h, timeout=30)
                break
            except httpx.TransportError as e:
                # a read is safe to repeat; a write only when the request never left (a repeat could insert or claim twice)
                if attempt == 3 or not (method == "GET" or isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout))):
                    raise
                time.sleep(2 * (attempt + 1))
        if r.status_code >= 300:
            raise RuntimeError(f"{method} {table}: {r.text[:300]}")
        return r.json() if r.text else None

    def get(self, table, **params):
        return self.req("GET", table, params)

    def patch(self, table, match: dict, body):
        return self.req("PATCH", table, {k: f"eq.{v}" for k, v in match.items()}, body)


CTRL = re.compile("[" + "".join(chr(c) for c in list(range(0, 9)) + [11, 12] + list(range(14, 32))) + "]")


def clean(v):
    """Postgres text can't hold NUL (\u0000) — some websites contain it. Strip it (and other control chars) everywhere."""
    if isinstance(v, str):
        return CTRL.sub("", v)
    if isinstance(v, dict):
        return {k: clean(x) for k, x in v.items()}
    if isinstance(v, list):
        return [clean(x) for x in v]
    return v


db = DB()


# ---------------- Telegram ----------------
TG = f"https://api.telegram.org/bot{E.get('TELEGRAM_TOKEN', '')}/"


TG_PROXY = E.get("TELEGRAM_PROXY", "http://127.0.0.1:12334")  # local VPN proxy; "" = direct only


def _tg_post(method, p):
    # VPN runs as a local proxy (not system-wide): try it first, then direct
    for proxy in ([TG_PROXY] if TG_PROXY else []) + [None]:
        try:
            return httpx.post(TG + method, json=p, timeout=70, proxy=proxy)
        except Exception as e:
            err = e
    raise err


def tg(method, **p):
    if method in ("sendMessage", "editMessageText") and not p.get("parse_mode") and MD_LINK.search(p.get("text") or ""):
        p.update(text=link_html(p["text"]), parse_mode="HTML")  # cards show link names, like the email
    try:
        r = _tg_post(method, p)
        j = r.json()
    except Exception as e:  # Telegram is blocked without a VPN: never let it stop sending, inbox sync or bounces
        log("telegram unreachable", method, str(e)[:100])
        time.sleep(5)
        return None
    if not j.get("ok") and "query is too old" not in str(j.get("description")):  # a button pressed while the agent was busy/off: its action still runs
        log("telegram error", method, j.get("description"))
    return j.get("result")


def say(text, **kw):
    if STATE.get("chat"):
        return tg("sendMessage", chat_id=STATE["chat"], text=text[:4096], disable_web_page_preview=True, **kw)


# ---------------- Gmail ----------------
MD_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)")  # [name](url): the reader sees the name, the link is hidden


def link_html(text):
    """Escaped HTML where [name](url) shows only the name and a bare url stays clickable."""
    import html as _html
    esc = _html.escape(text, quote=False)
    return re.sub(MD_LINK.pattern + r"|(https?://[^\s<]+)",
                  lambda m: f'<a href="{m[2]}">{m[1]}</a>' if m[1] else f'<a href="{m[3]}">{m[3]}</a>', esc)


def build_mime(body):
    """Plain text for English without named links. Otherwise an HTML part (dir=rtl for Arabic) plus the plain-text fallback."""
    plain = MD_LINK.sub(r"\1: \2", body)
    words = URL_RX.sub("", MD_LINK.sub(r"\1", body))
    ar = len(re.findall(r"[؀-ۿ]", words)) >= len(re.findall(r"[A-Za-z]", words))
    if not ar and not MD_LINK.search(body):
        return MIMEText(body, "plain", "utf-8")
    from email.mime.multipart import MIMEMultipart
    d, lang, side = ("rtl", "ar", "right") if ar else ("ltr", "en", "left")
    paras = "".join(f'<p dir="{d}" style="margin:0 0 14px">{p.replace(chr(10), "<br>")}</p>' for p in link_html(body).split("\n\n"))
    html_body = (f'<div dir="{d}" lang="{lang}" style="direction:{d};text-align:{side};font-family:Tahoma,Arial,sans-serif;'
                 f'font-size:15px;line-height:1.8;color:#222">{paras}</div>')
    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(plain, "plain", "utf-8"))
    alt.attach(MIMEText(html_body, "html", "utf-8"))
    return alt


def current_cap():
    """Daily limit that grows only while mail stays healthy: DAILY_CAP, +RAMP_STEP every RAMP_DAYS sending days, up to DAILY_MAX.
    Bounces (read from the inbox) freeze the growth, and a high rate sends the limit back to DAILY_CAP."""
    base, top = int(E.get("DAILY_CAP", "20")), int(E.get("DAILY_MAX", "40"))
    step, every = int(E.get("RAMP_STEP", "5")), int(E.get("RAMP_DAYS", "3"))
    log_ = STATE.get("sent_log", {})
    days_sent = sum(1 for v in log_.values() if v > 0)
    cap = min(top, base + step * (days_sent // every))
    week = [(date.today() - timedelta(days=i)).isoformat() for i in range(7)]
    sent7, bad7 = sum(log_.get(d, 0) for d in week), sum(1 for d in STATE.get("bounces", {}).values() if d in week)
    rate = bad7 / sent7 if sent7 >= 20 else 0
    if rate > 0.08:
        return base, rate
    if rate > 0.04:
        return min(cap, int(STATE.get("held_cap") or cap)), rate
    STATE["held_cap"] = cap
    return cap, rate


def archive_patch(L):
    """A bounced address is never deleted (the collector would find the same organisation again and re-add it; the bounce record would be lost).
    The lead leaves the working lists: no follow-up is due, and when email was its only way in it is archived as 'skip'.
    A lead that also has a phone or Instagram keeps its status and can still be reached there."""
    patch = {"next_action_at": None, "needs_reply": False}
    if not (L.get("phone") or L.get("instagram")) and L.get("status") in ("new", "contacted"):
        patch.update(status="skip", notes=((L.get("notes") or "") + " | بريد مرتد: أُرشف تلقائياً").strip(" |"))
    return patch


def gmail_mark(mids, star=False, archive=False, label=None):
    """Change Gmail itself, only what is asked: add a label, star (\\Flagged), archive (remove from the inbox; never deleted).
    Messages are found by Message-ID and handled by UID. Nothing is marked read. Returns how many messages were changed."""
    import imaplib
    done = 0
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
    try:
        box.login(E["GMAIL_USER"], E["GMAIL_APP_PASSWORD"].replace(" ", ""))
        box.select("INBOX")
        for mid in dict.fromkeys(m for m in mids if m):
            _, found = box.uid("SEARCH", None, "HEADER", "Message-ID", f'"{mid}"')
            for uid in found[0].split():
                if label:
                    box.uid("STORE", uid, "+X-GM-LABELS", f'("{label}")')
                if star:
                    box.uid("STORE", uid, "+FLAGS", "(\\Flagged)")
                if archive:  # Gmail ignores "-X-GM-LABELS \Inbox"; moving to All Mail is what archiving is (labels stay), done last: the UID changes
                    box.uid("MOVE", uid, '"[Gmail]/All Mail"')
                done += 1
    finally:
        try:
            box.logout()
        except Exception:
            pass
    return done


def check_bounces(days=7, limit=100):
    """Read bounce notices (MAILER-DAEMON) from Gmail over IMAP, remember the failed addresses, mark those leads' email as bad,
    then move the notices out of the inbox (archive + label 'Bounced'; never deleted) so the inbox only holds real mail."""
    import imaplib, email as _email
    since = (date.today() - timedelta(days=days)).strftime("%d-%b-%Y")
    found, bounce_mids = {}, []
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
    try:
        box.login(E["GMAIL_USER"], E["GMAIL_APP_PASSWORD"].replace(" ", ""))
        box.select("INBOX", readonly=True)
        _, ids = box.search(None, f'(SINCE {since} OR OR FROM "mailer-daemon" FROM "postmaster" SUBJECT "Undeliverable")')
        for i in ids[0].split()[-limit:]:
            _, data = box.fetch(i, "(RFC822)")
            msg = _email.message_from_bytes(data[0][1])
            text = ""
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    text += (part.get_payload(decode=True) or b"").decode("utf-8", "ignore") + "\n"
                elif part.get_content_type() == "message/delivery-status":  # payload = list of header blocks, not text
                    pl = part.get_payload()
                    text += "\n".join(str(x) for x in (pl if isinstance(pl, list) else [pl])) + "\n"
            addrs = set(re.findall(r"(?:Final-Recipient:\s*rfc822;|wasn['’]t delivered to|to the following address[^\n]*\n+)\s*<?([\w.+-]+@[\w.-]+\.\w+)", text, re.I))
            for addr in addrs:
                found[addr.lower()] = date.today().isoformat()
            if addrs and msg.get("Message-ID"):  # only notices we understood are moved; anything else stays where it is
                bounce_mids.append(msg["Message-ID"].strip())
    finally:
        try:
            box.logout()
        except Exception:
            pass
    new = {a: d for a, d in found.items() if a not in STATE.setdefault("bounces", {}) and a != E["GMAIL_USER"].lower()}
    for addr, d in new.items():
        STATE["bounces"][addr] = d
        for L in db.get("leads", select="id,profile", **{"profile->contact->>email": f"eq.{addr}"}):
            prof = {k: v for k, v in (L.get("profile") or {}).items() if k != "contact"}  # their address bounced: back to info@
            db.patch("leads", {"id": L["id"]}, {"profile": prof})
        for L in db.get("leads", select="id,profile,status,phone,instagram,notes", email=f"ilike.{addr}"):
            prof = {**(L.get("profile") or {}), "email_check": {"ok": False, "role": False, "reason": "ارتدّ البريد (bounce)"}}
            db.patch("leads", {"id": L["id"]}, {"profile": prof, **archive_patch(L)})
    if new:
        log(f"bounces: {list(new)}")
        cap, rate = current_cap()
        if rate > 0.04:
            say(f"⚠️ ارتدادات البريد {rate:.0%} آخر 7 أيام — جمّدت رفع الحد (الحد اليوم {cap}). راجع قائمة الإيميلات.")
    save_state()  # the addresses are recorded: only now is it safe to move the notices out of the inbox
    if bounce_mids:
        try:
            log(f"archived {gmail_mark(bounce_mids, archive=True, label='Bounced')} bounce notices in Gmail")
        except Exception as e:
            log("could not archive bounce notices:", str(e)[:150])
    save_state()


FREE_MAIL = {"gmail.com", "googlemail.com", "hotmail.com", "outlook.com", "live.com", "yahoo.com", "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com"}
AUTO_SUBJ = re.compile(r"automatic reply|auto.?reply|out of (the )?office|autoreply|away from|on leave|رد تلقائي|ردّ تلقائي|إجابة تلقائية|خارج المكتب", re.I)
# Big platforms write to everyone: never a client's own domain (a lead saved as press@google.com caught Google One support mail).
PLATFORM_DOMAINS = {"google.com", "facebookmail.com", "meta.com", "instagram.com", "linkedin.com", "youtube.com", "microsoft.com", "apple.com"}
AUTO_BODY = re.compile(r"thank you for contacting|automated (message|reply|response)|this is an automatic|auto-?reply|higher-than-usual volume|"
                       r"verify that you are a real|verification was received|email address has been changed|رسالة تلقائية|تم استلام بريدكم", re.I)
SYSTEM_SENDER = re.compile(r"^(postmaster|mailer-daemon|no-?reply|do-?not-?reply|notifications?|newsletters?|bounces?)@", re.I)
BOUNCE_SUBJ = re.compile(r"undeliverable|delivery (status|has failed|failure)|mail delivery failed|returned mail|not delivered", re.I)
QUOTE_START = re.compile(r"^(on .{5,200} wrote:|في .{5,200} كتب.{0,20}:|-{2,}\s*original message|from:\s|sent from my|من:\s)", re.I | re.M)


def _plain_body(msg):
    """The reply text only: first text/plain part (HTML stripped as a fallback), quoted thread and '>' lines removed."""
    import html as _html
    text = ""
    for ctype in ("text/plain", "text/html"):
        for part in msg.walk():
            if part.get_content_type() == ctype and not part.get_filename():
                raw = part.get_payload(decode=True) or b""
                text = raw.decode(part.get_content_charset() or "utf-8", "ignore")
                if ctype == "text/html":
                    text = _html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", text)))
                break
        if text.strip():
            break
    m = QUOTE_START.search(text)
    if m:  # reply above the quote (usual); a reply written BELOW the quote (Al-Gharaa, 2026-10-14) is what follows the quoted lines
        text = text[:m.start()] if text[:m.start()].strip() else text[m.end():]
    text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith(">"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:4000]


def _lead_for(addr, is_reply):
    """The lead this sender belongs to: exact email first, else same company domain (never for gmail/hotmail…) among leads we
    wrote to, and only when the mail really answers something (Re: / In-Reply-To) — a newsletter from their domain is not a reply."""
    if addr.split("@")[-1] in PLATFORM_DOMAINS:
        return None
    rows = db.get("leads", select="id,name,status,email,followups", email=f"ilike.{addr}", deleted_at="is.null", limit="2") \
        or db.get("leads", select="id,name,status,email,followups", deleted_at="is.null", limit="2", **{"profile->contact->>email": f"eq.{addr}"})         or db.get("leads", select="id,name,status,email,followups", deleted_at="is.null", limit="2", profile=f'cs.{{"alt_emails":["{addr}"]}}')
    if rows:
        return rows[0]
    dom = addr.split("@")[-1]
    if dom in FREE_MAIL or not is_reply:
        return None
    rows = db.get("leads", select="id,name,status,email,followups", email=f"ilike.*@{dom}", deleted_at="is.null",
                  status="in.(contacted,replied,meeting,won)", limit="2")
    return rows[0] if len(rows) == 1 else None  # two contacted leads on one domain → ambiguous, skip


GENERIC_NAME_WORDS = {"the", "of", "and", "for", "foundation", "organization", "organisation", "association", "society", "school", "schools", "academy",
                      "center", "centre", "office", "jordan", "jordanian", "international", "مدرسة", "مدارس", "جمعية", "مؤسسة", "شركة", "مركز", "منظمة",
                      "الأردنية", "الأردني", "الاردنية", "الاردني", "الأردن", "الاردن", "للتنمية", "العالمية", "الدولية"}


def _norm(t):
    t = re.sub("[ً-ْـ]", "", (t or "").lower())  # Arabic diacritics + tatweel
    t = re.sub(r"[إأآ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[^\w\s]", " ", t)


def _subj(t):
    return _norm(re.sub(r"(?i)^\s*((re|aw|sv|fw|fwd|رد)\s*:\s*)+", "", t or "")).split()


def _lead_by_content(subject, body):
    """A colleague answers from another address (the party's women's secretary replied from her own Gmail): find the lead by the SUBJECT we
    sent. Name words found in the text attached unrelated mail ("new"+"english" caught a residency rejection), so only a reply whose subject
    is one of ours, sent to exactly one lead, is accepted; anything else goes to the "could not match" notice."""
    if not re.match(r"(?i)\s*(re|aw|sv|رد)\s*:", subject or ""):
        return None
    want = _subj(subject)
    if len(want) < 3:
        return None
    outs = db.get("lead_messages", select="subject,lead_id", direction="eq.out", draft="eq.false", order="created_at.desc", limit="1000")
    ids = {o["lead_id"] for o in outs if _subj(o.get("subject")) == want}
    if len(ids) != 1:
        return None
    rows = db.get("leads", select="id,name,status,email,followups,profile", id=f"eq.{ids.pop()}", deleted_at="is.null", limit="1")
    return rows[0] if rows else None


def _remember_alt_email(L, addr):
    prof = L.get("profile") or {}
    alts = list(dict.fromkeys((prof.get("alt_emails") or []) + [addr]))
    db.patch("leads", {"id": L["id"]}, {"profile": {**prof, "alt_emails": alts}})


def check_inbox():
    """Every few minutes: read new mail over IMAP (read-only, nothing is marked read). Bounces → bad email.
    A reply from a lead → logged in the site, follow-ups stopped, queued drafts cancelled, Telegram alert + a reply draft written."""
    import imaplib, email as _email
    from email.header import decode_header, make_header
    from email.utils import parseaddr, parsedate_to_datetime
    seen = STATE.setdefault("inbox_seen", [])
    since = (date.today() - timedelta(days=3)).strftime("%d-%b-%Y")
    me = E["GMAIL_USER"].lower()
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
    replies = []
    try:
        box.login(E["GMAIL_USER"], E["GMAIL_APP_PASSWORD"].replace(" ", ""))
        for folder in ("INBOX", '"[Gmail]/Spam"'):  # replies that Gmail filed as spam (Irbid Municipality, 2026-12-13) must not be lost
            box.select(folder, readonly=True)
            _, ids = box.search(None, f'(SINCE {since} NOT FROM "{me}" NOT FROM "mailer-daemon")')
            ids = ids[0].split()[-200:]
            heads = []
            if ids:  # all headers in ONE round trip (the Telegram buttons wait while this runs)
                _, data = box.fetch(b",".join(ids), "(BODY.PEEK[HEADER.FIELDS (FROM MESSAGE-ID SUBJECT IN-REPLY-TO REFERENCES LIST-UNSUBSCRIBE PRECEDENCE)])")
                heads = [(re.match(rb"(\d+)", d[0]).group(1), _email.message_from_bytes(d[1])) for d in data if isinstance(d, tuple)]
            for i, head in heads:
                mid = (head.get("Message-ID") or f"{i.decode()}-{head.get('From')}").strip()
                if mid in seen:
                    continue
                addr = parseaddr(head.get("From") or "")[1].lower()
                subj0 = str(make_header(decode_header(head.get("Subject") or "")))
                bulk = bool(head.get("List-Unsubscribe")) or (head.get("Precedence") or "").lower() in ("bulk", "list", "junk")
                if "@" not in addr or bulk or SYSTEM_SENDER.match(addr) or BOUNCE_SUBJ.search(subj0):
                    seen.append(mid)  # newsletters, bounces, system mail: never a conversation
                    continue
                is_reply = bool(head.get("In-Reply-To") or head.get("References") or re.match(r"\s*(re|aw|sv|رد)\s*:", subj0, re.I))
                L = _lead_for(addr, is_reply)
                _, data = box.fetch(i, "(BODY.PEEK[])")
                msg = _email.message_from_bytes(data[0][1])
                subject = str(make_header(decode_header(msg.get("Subject") or "")))
                if not L:
                    L = _lead_by_content(subject, _plain_body(msg))
                    if L:
                        _remember_alt_email(L, addr)  # next time this address is recognised at once
                        log(f"reply matched by content to {L['name']} from another address")
                    else:
                        if folder == "INBOX" and len(_plain_body(msg)) > 40:  # (spam: matched replies only) a real person wrote but we could not tell which client: never lose it silently
                            say(f"📩 رسالة من {addr} لم أستطع ربطها بعميل:\nالموضوع: {subject or '—'}\n────────\n{_plain_body(msg)[:900]}\n────────\nافتحها في Gmail، وإن كانت ردّاً على عميل فأضف إيميلها إلى صفحته.")
                        seen.append(mid)
                        continue
                auto = bool(msg.get("Auto-Submitted", "no").lower() != "no" or msg.get("X-Autoreply") or AUTO_SUBJ.search(subject) or AUTO_BODY.search(_plain_body(msg)[:600]))
                try:
                    when = parsedate_to_datetime(msg.get("Date")).astimezone().isoformat()
                except Exception:
                    when = datetime.now().astimezone().isoformat()
                replies.append((mid, L, addr, subject, _plain_body(msg), when, auto))
    finally:
        try:
            box.logout()
        except Exception:
            pass
    STATE["inbox_seen"] = seen[-3000:]
    save_state()
    for mid, L, addr, subject, body, when, auto in replies:
        process_reply(L, addr, subject, body, when, auto, mid)
        STATE["inbox_seen"].append(mid)  # only once it is saved: a database hiccup means we try again next round
        save_state()



def check_sent():
    """Replies Ahmad writes himself in Gmail count too (Nour Al-Khair and ACHR, 2026-10-13, stayed 'waiting for your answer' after he had
    answered): each sent mail to a lead that the agent did not send is logged in the site, the lead stops waiting, its drafts are cancelled."""
    import imaplib, email as _email
    from email.header import decode_header, make_header
    from email.utils import getaddresses, parsedate_to_datetime
    seen = STATE.setdefault("sent_seen", [])
    since = (date.today() - timedelta(days=3)).strftime("%d-%b-%Y")
    box = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
    found = []
    try:
        box.login(E["GMAIL_USER"], E["GMAIL_APP_PASSWORD"].replace(" ", ""))
        box.select('"[Gmail]/Sent Mail"', readonly=True)
        _, ids = box.search(None, f"(SINCE {since})")
        for i in ids[0].split()[-200:]:
            _, data = box.fetch(i, "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID)])")
            mid = (_email.message_from_bytes(data[0][1]).get("Message-ID") or i.decode()).strip()
            if mid in seen:
                continue
            seen.append(mid)
            _, data = box.fetch(i, "(BODY.PEEK[])")
            msg = _email.message_from_bytes(data[0][1])
            to = [a.lower() for _, a in getaddresses(msg.get_all("To", []) + msg.get_all("Cc", [])) if "@" in a]
            try:
                when = parsedate_to_datetime(msg.get("Date")).astimezone()
            except Exception:
                when = datetime.now().astimezone()
            found.append((to, str(make_header(decode_header(msg.get("Subject") or ""))), _plain_body(msg), when))
    finally:
        try:
            box.logout()
        except Exception:
            pass
    STATE["sent_seen"] = seen[-3000:]
    save_state()
    for to, subject, body, when in found:
        L = next((x for x in (_lead_for(a, True) for a in to) if x), None)
        if not L or not body:
            continue
        key = re.sub(r"\s+", " ", body)[:80]
        outs = db.get("lead_messages", select="body", lead_id=f"eq.{L['id']}", direction="eq.out", draft="eq.false", order="created_at.desc", limit="20")
        if any(re.sub(r"\s+", " ", o.get("body") or "")[:80] == key for o in outs):
            continue  # the agent's own send, already in the site
        db.req("POST", "lead_messages", body={"lead_id": L["id"], "channel": "email", "direction": "out", "draft": False, "review": "sent",
                                              "subject": subject or None, "body": body, "created_at": when.isoformat(), "sent_at": when.isoformat()})
        last_in = db.get("lead_messages", select="created_at", lead_id=f"eq.{L['id']}", direction="eq.in", order="created_at.desc", limit="1")
        if last_in and datetime.fromisoformat(last_in[0]["created_at"]) > when:
            continue  # they wrote again after this answer: still waiting for a reply
        db.req("PATCH", "lead_messages", {"lead_id": f"eq.{L['id']}", "draft": "eq.true", "review": "in.(pending,approved,write,failed)"},
               {"review": "rejected", "review_note": "أُلغيت: أجبتَ بنفسك من Gmail"})
        after_send(L)
        log(f"✉️ your own Gmail reply to {L['name']} logged")


def answered(last_in, last_out):
    """True when our newest sent message is newer than their newest one (ISO timestamps; None = no such message)."""
    return bool(last_in and last_out) and datetime.fromisoformat(last_out) > datetime.fromisoformat(last_in)


def settle_answered():
    """A lead still flagged 'waiting for your answer' although an answer already went out (Gmail reply logged before theirs was read,
    or a draft written afterwards: JAWA and Jordan Museum, 2026-12-21): clear the flag and drop the second reply."""
    for L in db.get("leads", select="id,name", needs_reply="eq.true", limit="500"):
        last = lambda direction: (db.get("lead_messages", select="created_at", lead_id=f"eq.{L['id']}", direction=f"eq.{direction}",
                                         draft="eq.false", order="created_at.desc", limit="1") or [{}])[0].get("created_at")
        if not answered(last("in"), last("out")):
            continue
        db.patch("leads", {"id": L["id"]}, {"needs_reply": False})
        db.req("PATCH", "lead_messages", {"lead_id": f"eq.{L['id']}", "draft": "eq.true", "review": "in.(pending,write)"},
               {"review": "rejected", "review_note": "أُلغيت: أجبتَ بنفسك"})
        log(f"✓ {L['name']}: already answered")


REFUSAL = re.compile(r"\b(unsubscribe|remove (me|us|our)|take (me|us) off|stop (e-?mailing|contacting|writing)|do not (contact|email|write)|don['’]?t (contact|email|write)|"
                     r"not interested|no,? thank(s| you)|we (are|['’]re) not looking|please stop)\b|"
                     r"إلغاء الاشتراك|أزيلو|احذفو|لا (نرغب|نحتاج|حاجة)|غير مهتم|لا تراسل|توقفوا عن|نعتذر عن عدم (إمكانية|القدرة|التمكن|المتابعة|المضي|التعاون|الاستمرار|المشاركة)|يؤسفنا|لن (نستطيع|نتمكن) (من )?المضي|شكرا[ًا]?،? لا(?!\w)", re.I)

# They close the exchange themselves (ACHR, 2026-10-13: "إن شاء الله سأتصل بك غداً"): logged, no reply drafted.
CLOSING = re.compile(r"سأتصل|ساتصل|سوف أتصل|سوف اتصل|سنتصل|سنتواصل|سأتواصل|ساتواصل|نتواصل معك|سأكلمك|بحكيك|بتصل فيك|بتصل عليك|"
                     r"I'?ll call|I will call|will call you|we will contact you|will get back to you|we'?ll be in touch", re.I)


def is_refusal(body):
    """A clear "no" or "remove me". Code decides, no model: a refusal must always be honoured, an unclear reply gets a human answer."""
    first = (body or "")[:600]  # their words, not the quoted thread
    return bool(REFUSAL.search(first))


_insight_off = {"warned": False}


def learn_from_reply(L, msg_id, subject, body, auto):
    """Every reply teaches something: classify it with the local model, store the lesson (site: 📊 القياس), tell Telegram, and apply the
    safe automatic fixes (an address that only reaches a support desk is marked bad so no lead is picked by it again)."""
    import local_ai
    model = local_model()
    if not model or not (body or "").strip() or body.startswith("(رسالة بلا نص"):
        return None  # nothing to learn from an empty body: a lesson guessed from nothing is a wrong lesson
    try:
        ours = db.get("lead_messages", select="body", lead_id=f"eq.{L['id']}", direction="eq.out", draft="eq.false", order="created_at.desc", limit="1")
        ins = local_ai.review_reply(model, L, ours[0]["body"] if ours else "", f"{subject or ''}\n{body}", auto)
    except Exception as e:
        log("reply study failed:", str(e)[:120])
        return None
    row = {"lead_id": L["id"], "message_id": msg_id, "lead_kind": L.get("kind"), **ins}
    try:
        db.req("POST", "reply_insights", {"on_conflict": "message_id"}, row, prefer="resolution=ignore-duplicates")
    except Exception as e:
        if not _insight_off["warned"]:
            log("reply lessons not saved (apply migration 20261011150000_reply_insights.sql):", str(e)[:120])
            _insight_off["warned"] = True
    if ins["category"] in ("auto_reply_support_desk", "wrong_person") and L.get("email"):
        prof = {**(L.get("profile") or {}), "email_check": {"ok": False, "role": True, "reason": "الردّ يدلّ أن هذا العنوان لا يصل للفريق المعني: " + (ins.get("objection") or ins["category"])[:120]}}
        db.patch("leads", {"id": L["id"]}, {"profile": prof})
    log(f"🧠 reply study {L['name']}: {ins['category']} — {ins.get('lesson') or ''}"[:200])
    if not auto or ins["category"] == "auto_reply_support_desk":
        say(f"🧠 درس من ردّ {L['name']}: {ins['category']}\n"
            + (f"المشكلة: {ins['objection']}\n" if ins.get("objection") else "") + (f"الدرس: {ins['lesson']}\n" if ins.get("lesson") else "")
            + (f"اقتراح للنظام: {ins['suggestion']}" if ins.get("suggestion") else ""))
    return ins


def learn_backlog():
    """Once at start: study replies that arrived before this feature existed (or while the table was missing)."""
    try:
        done = {r["message_id"] for r in db.get("reply_insights", select="message_id", limit="2000") if r.get("message_id")}
    except Exception:
        return  # table not there yet
    rows = db.get("lead_messages", select="id,subject,body,leads(*)", direction="eq.in", order="created_at.desc", limit="60")
    for r in rows:
        if r["id"] in done or not r.get("leads"):
            continue
        auto = bool(AUTO_SUBJ.search(r.get("subject") or "")) or bool(re.search(r"thank you for contacting|automated|auto-?reply|do not reply|ticket|higher-than-usual volume", r.get("body") or "", re.I))
        learn_from_reply(r["leads"], r["id"], r.get("subject"), r.get("body") or "", auto)


WANTS_CONTACT = re.compile(r"اجتماع|لقاء|نلتقي|موعد|مكالمة|اتصال|اتصل|تواصل معي|رقم|هاتف|جوال|واتس|zoom|meet|call|schedule|phone|number|whatsapp|appointment", re.I)
STAR_CATEGORIES = {"meeting_request", "interested", "question", "referral"}


def star_if_hot(L, mid, subject, body, auto, ins):
    """A real client who asks for a meeting / a call / his number, or whom the study calls interested, gets a star in Gmail."""
    if auto or not mid:
        return
    hot = bool(WANTS_CONTACT.search(f"{subject or ''}\n{body or ''}")) or bool(ins and ins.get("category") in STAR_CATEGORIES)
    if hot:
        try:
            if gmail_mark([mid], star=True, label="Hot lead"):
                log(f"⭐ starred the reply from {L['name']}")
        except Exception as e:
            log("could not star the reply:", str(e)[:150])


def _learn_and_star(L, msg_id, subject, body, auto, mid):
    ins = learn_from_reply(L, msg_id, subject, body, auto)
    star_if_hot(L, mid, subject, body, auto, ins)


def process_reply(L, addr, subject, body, when, auto, mid=None):
    if not body:
        body = "(رسالة بلا نص — افتحها في Gmail)"
    saved = db.req("POST", "lead_messages", body={"lead_id": L["id"], "channel": "email", "direction": "in", "subject": subject or None,
                                                  "body": body, "created_at": when}, prefer="return=representation")
    threading.Thread(target=_learn_and_star, args=(L, (saved or [{}])[0].get("id"), subject, body, auto, mid), daemon=True).start()
    if auto:  # out-of-office: keep it in the history, but it is not a conversation
        log(f"auto-reply from {L['name']}")
        return
    if is_refusal(body):
        STATE.setdefault("do_not_contact", {})[addr] = date.today().isoformat()
        save_state()
        db.patch("leads", {"id": L["id"]}, {"status": "lost", "needs_reply": False, "next_action_at": None})
        db.req("PATCH", "lead_messages", {"lead_id": f"eq.{L['id']}", "draft": "eq.true", "review": "in.(pending,approved,write,failed)"},
               {"review": "rejected", "review_note": "أُلغيت: طلبوا عدم المراسلة"})
        log(f"🚫 {L['name']} declined — closed, never contacted again")
        say(f"🚫 {L['name']} ({addr}) ردّوا بالرفض أو طلبوا عدم المراسلة:\n────────\n{body[:800]}\n────────\n"
            "صنّفتهم «لم تنجح» ولن يكتب لهم النظام مرة أخرى. إن رأيت أن الرد يستحق جواباً شخصياً، اكتبه بنفسك.")
        return
    if CLOSING.search(body) and not re.search(r"[?؟]", body) and len(body) < 300:  # "thanks, I'll call you tomorrow": nothing to answer
        db.patch("leads", {"id": L["id"]}, {"status": "meeting" if L["status"] in ("meeting", "won") else "replied", "needs_reply": False})
        db.req("PATCH", "lead_messages", {"lead_id": f"eq.{L['id']}", "draft": "eq.true", "review": "in.(pending,approved,write,failed)"},
               {"review": "rejected", "review_note": "أُلغيت: الردّ لا يحتاج جواباً"})
        log(f"📩 {L['name']}: closing reply, nothing to answer")
        say(f"📩 ردّ من {L['name']} ({addr}) لا يحتاج جواباً:\n────────\n{body[:800]}\n────────\nلم أكتب مسودة.")
        return
    db.patch("leads", {"id": L["id"]}, {"status": "meeting" if L["status"] in ("meeting", "won") else "replied",
                                        "needs_reply": True, "next_action_at": date.today().isoformat()})
    # A follow-up written before they answered must never go out now.
    db.req("PATCH", "lead_messages", {"lead_id": f"eq.{L['id']}", "draft": "eq.true", "review": "in.(pending,approved,write,failed)"},
           {"review": "rejected", "review_note": "أُلغيت تلقائياً: العميل ردّ"})
    db.req("POST", "lead_messages", body={"lead_id": L["id"], "channel": "email", "direction": "out", "draft": True,
                                          "review": "write", "body": ""})
    log(f"📩 reply from {L['name']} <{addr}>")
    say(f"📩 ردّ من {L['name']} ({addr})\nالموضوع: {subject or '—'}\n────────\n{body[:1500]}\n────────\n"
        "أوقفت المتابعات لهذا العميل، وأكتب لك مسودة ردّ تصلك هنا للموافقة.")


class Capped(RuntimeError):
    """Daily limit reached: the message stays approved and goes out by itself the next day."""


def send_email(to, subject, body, cc=None, rush=False):
    import emailcheck
    cap, _rate = current_cap()
    if rush:
        cap += int(E.get("RUSH_EXTRA", "5"))  # an opportunity closing soon may go a little over the day's limit, never far
    today = date.today().isoformat()
    if STATE.get("sent_day") != today:
        STATE.update(sent_day=today, sent_count=0)
    if STATE["sent_count"] >= cap:
        raise Capped(f"مؤجلة: وصلت للحد اليومي ({cap}) — تُرسل تلقائياً غداً")
    m = re.fullmatch(r"\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})[\s\\/.,;]*", to or "")
    if not m:
        raise RuntimeError(f"عنوان الإيميل غير صالح: {to!r} — صحّحه في صفحة العميل")
    to = m.group(1)
    chk = emailcheck.check(to)
    if chk["ok"] is False:
        raise RuntimeError(f"الإيميل لن يصل ({chk['reason']}): {to} — صحّحه أو استخدم واتساب")
    if to.lower() in STATE.get("bounces", {}):
        raise RuntimeError(f"هذا الإيميل ارتدّ سابقاً: {to}")
    msg = build_mime(body)
    if "nas-irbid.com" in body or "nas-irbid.lovable.app" in body:  # old address: drafts saved before 2026-12-22. Nas Irbid sponsor mail carries the media kit (the text says it is attached): never send it without
        kit = Path(__file__).parent / "NasIrbid_MediaKit.pdf"
        if not kit.exists():
            raise RuntimeError("ملف NasIrbid_MediaKit.pdf غير موجود في tools/agent — لن تُرسل رسالة تقول إنه مرفق")
        from email.mime.application import MIMEApplication
        from email.mime.multipart import MIMEMultipart
        mixed = MIMEMultipart("mixed")
        mixed.attach(msg)
        att = MIMEApplication(kit.read_bytes(), _subtype="pdf")
        att.add_header("Content-Disposition", "attachment", filename="NasIrbid_MediaKit.pdf")
        mixed.attach(att)
        msg = mixed
    msg["Subject"] = subject or E.get("SENDER_NAME", "")
    msg["From"] = formataddr((E.get("SENDER_NAME", ""), E["GMAIL_USER"]))
    msg["To"] = to
    if cc and cc.lower() != to.lower():
        msg["Cc"] = cc
    msg["Message-ID"] = make_msgid(domain=E["GMAIL_USER"].split("@")[-1])
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(E["GMAIL_USER"], E["GMAIL_APP_PASSWORD"].replace(" ", ""))
        s.send_message(msg)
    STATE["sent_count"] += 1
    log_ = STATE.setdefault("sent_log", {})  # per-day counts drive the gradual cap and the bounce rate
    log_[today] = log_.get(today, 0) + 1
    STATE["sent_log"] = {d: n for d, n in log_.items() if d >= (date.today() - timedelta(days=60)).isoformat()}
    save_state()


def recipients(L):
    """(to, cc). The decision maker's own public address goes in To and the general one (info@…) in Cc, so the message reaches
    the person who decides while the organisation sees it too. Falls back to the general address alone."""
    c = (L.get("profile") or {}).get("contact") or {}
    pe, ge = (c.get("email") or "").strip().lower(), (L.get("email") or "").strip()
    if pe and pe not in STATE.get("bounces", {}) and pe != ge.lower():
        return pe, ge or None
    return ge, None


def is_rush(m, L):
    """Sent at once, outside working hours and the spacing: ⚡ chosen by Ahmad, a tender/opportunity closing within 7 days,
    or an answer to someone who replied (a quick answer is what a human does)."""
    soon = (date.today() + timedelta(days=int(E.get("RUSH_DAYS", "7")))).isoformat()
    return ((m.get("review_note") or "").startswith("⚡")
            or bool(L.get("signal") and L.get("signal_until") and L["signal_until"] <= soon)
            or L.get("status") in ("replied", "meeting") or bool(L.get("needs_reply")))


def tier(m):
    """Ahmad's queue order (2026-12-17): organisations and companies, then Astrolabe-film drafts (roasteries), then Duroub-film
    drafts (schools), then the rest (restaurants, jewellery)."""
    body = m.get("body") or ""
    if (m.get("leads") or {}).get("kind") in ("ngo", "org"):
        return 0
    if re.search(r"gallery/(248490425|249893537)", body):
        return 1
    return 2 if re.search(r"gallery/(242646259|237148893)", body) else 3


def in_send_window():
    """Working hours on working days (local PC time): mail arrives when people read it."""
    h0, h1 = (int(x) for x in E.get("SEND_HOURS", "9-17").split("-"))
    off = {int(x) for x in E.get("OFF_DAYS", "4,5").split(",") if x.strip()}  # Monday=0 … Friday=4, Saturday=5
    now = datetime.now()
    return now.weekday() not in off and h0 <= now.hour < h1


def wa_link(phone, text):
    d = "".join(c for c in phone or "" if c.isdigit())
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("0"):
        d = "962" + d[1:]
    return f"https://wa.me/{d}?text={quote(text)}"


# ---------------- Safety gate (deterministic, fails closed) ----------------
BANNED = ["i hope this", "i wanted to reach out", "just following up", "just checking in", "leverage", "elevate",
          "next level", "unlock", "best price", "discount", "limited time", "عرض خاص", "أسعار منافسة", "خصم",
          "يسعدنا أن نضع بين أيديكم", "نقلة نوعية", "حلول متكاملة", "لا تتردد"]
PRICE = re.compile(r"(\d[\d,.]*\s*(د\.?أ|دينار|jod|jd|usd|\$|€))|((\$|€)\s*\d)", re.I)
URL = re.compile(r"(https?://[^\s)>\]]+|(?:www\.)?[a-z0-9-]+\.(?:com|net|org|app|io|jo|be)/[^\s)>\]]*)", re.I)
_allowed = {"t": 0, "urls": set()}


# The example works the templates link to, plus the portfolio: always allowed, whatever agent.env says (it only ADDS links).
BUILTIN_LINKS = ("ahmadhaddad.lovable.app,nas-irbid.com,nas-irbid.lovable.app,behance.net/ahmad00haddad,behance.com/ahmad00haddad,"
                 "behance.net/gallery/243985595/_,behance.net/gallery/243985595,"
                 "behance.net/gallery/233502359/arafa,behance.net/gallery/215468403/khanzaid-,"
                 "behance.net/gallery/249893537/astrolabe-coffee-house,behance.net/gallery/206884241/em-sherif-cafe-amman,"
                 "behance.net/gallery/193736153/mothers-day-tabarak-al-rahman-jewellery,"
                 "behance.net/gallery/248490425/_,behance.net/gallery/248490425,"
                 "behance.net/gallery/242646259/duroub-with-alma,behance.net/gallery/242646259,"
                 "behance.net/gallery/237148893/duroub-school,behance.net/gallery/237148893,"
                 "behance.net/gallery/240973859/_,behance.net/gallery/240973859,"
                 "behance.net/gallery/226584981/qrta,behance.net/gallery/226584981,"
                 "behance.net/gallery/206048153/rajaa-usaid,behance.net/gallery/206048153,"
                 "behance.net/gallery/248817069/-qrta,behance.net/gallery/248817069,"
                 "behance.net/gallery/256896647/-men-can,behance.net/gallery/256896647,"
                 "behance.net/gallery/173895049/_,behance.net/gallery/173895049,"
                 "behance.net/gallery/179156911/_,behance.net/gallery/179156911,"
                 "behance.net/gallery/249073285/_,behance.net/gallery/249073285,"
                 "behance.net/gallery/256801237/erasmus-event,behance.net/gallery/256801237,"
                 "behance.net/gallery/256292055/minecraft-education-documentary,behance.net/gallery/256292055,"
                 "behance.net/gallery/131010035/-ezwitti,behance.net/gallery/131010035")


# Films Ahmad struck off (docs/films-list.md): never sent, whatever else allows the link.
STRUCK = re.compile(r"behance\.(?:net|com)/gallery/(225987725|118091347|97215567|98788367|201461427|133992723|109517925|107906989|173894345|"
                    r"133944345|94344913|84553343|251521863|190660973|126287243|105726903|143277499|135123435|189485833)\b", re.I)


def allowed_urls():
    """Only Ahmad's own bodies of work may be linked: his site, his Behance profile and the example projects in the templates."""
    if not _allowed["urls"]:
        import lookalike
        links = BUILTIN_LINKS + "," + ",".join(s["work"] for s in lookalike.SEGMENTS.values()) + "," + (E.get("ALLOWED_LINKS") or "") + "," + ",".join(w["url"] for w in load_works())
        _allowed["urls"] = {u.strip().lower().replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/") for u in links.split(",") if u.strip()}
    return _allowed["urls"]


PLACE_OR_YEAR = re.compile(
    r"\b(19|20)\d{2}\b|[٠-٩]{4}|\b(in|at)\s+(amman|irbid|zarqa|ramtha|mafraq|aqaba|salt|madaba|jerash|karak|ajloun|azraq|zaatari|petra|tafileh|ma'?an|jordan valley)\b"
    r"|في\s+(عمّ?ان|إ?اربد|الزرقاء|الرمثا|المفرق|العقبة|السلط|مادبا|جرش|الكرك|عجلون|الأزرق|الزعتري|البتراء|الطفيلة|معان|الأغوار|منطقة)", re.I)
_clients = {"t": 0, "names": []}


def past_client_names():
    """Names from the PAST CLIENTS list in team settings (refreshed every 10 min)."""
    if time.time() - _clients["t"] > 600:
        st = (db.get("app_settings", select="data", id="eq.1") or [{}])[0].get("data") or {}
        names = [l.split("|")[0].strip() for l in (st.get("pastClients") or "").splitlines() if l.strip()]
        names += [re.sub(r"\s*\(.*?\)", "", n) for n in names] + re.findall(r"\(([A-Z]{2,8})\)", st.get("pastClients") or "")
        _clients.update(t=time.time(), names=[n for n in set(names) if len(n) >= 3])
    return _clients["names"]


def email_site_mismatch(L):
    """True when the email clearly belongs to another organisation: its domain and the website's share no name
    (mercycorps.org vs prosperglobal.org). Free mail (gmail…) and leads without a website are not judged."""
    em, site = (L.get("email") or "").lower(), (L.get("website") or "").lower()
    if "@" not in em or not site:
        return False
    ed = em.split("@")[-1]
    if ed in FREE_MAIL:
        return False
    host = re.sub(r"^https?://", "", site.split("%20")[0].split()[0]).split("/")[0].removeprefix("www.")
    if not host or "." not in host:
        return False
    stop = {"com", "org", "net", "jo", "gov", "edu", "int", "co", "ac", "info", "www"}
    names = lambda d: {w for w in re.split(r"[.\-]", d) if len(w) > 2 and w not in stop}
    a, b = names(ed), names(host)
    words = re.findall(r"[a-z]+", (L.get("name") or "").lower())
    inits = ("".join(w[0] for w in words), "".join(w[0] for w in words if w not in {"of", "for", "the", "and", "to"}))
    if any(len(x) >= 2 and x in i for x in a for i in inits):
        return False  # gfp.ngo = Generations For Peace
    return bool(a and b) and not any(x in y or y in x for x in a for y in b)


PLATFORM_MAIL = re.compile(r"@([a-z0-9-]+\.)*(google|googlemail|facebook|instagram|youtube|linkedin|tiktok|whatsapp|wix|wixpress|godaddy|cloudflare|squarespace|shopify|microsoft|apple|twitter|sentry)\.[a-z.]+$", re.I)


# Addresses that never lead to work by cold email: UN / big INGOs buy through tenders, government mail is closed, link pages and news sites are not the org.
WRONG_DOOR = re.compile(r"@([\w.-]+\.)?(unicef|unwomen|unrwa|unhcr|unfpa|undp|wfp|who|iom|ilo|unops|medair|rescue|mercycorps|savethechildren|care)\.(org|int)$"
                        r"|\.gov\.jo$|@(linktr\.ee|alghad\.jo|petra\.gov\.jo|ammonnews\.net|google\.com)$", re.I)


def wrong_door(L):
    """Why this lead's address is a dead end for a first cold email (empty = fine)."""
    e = (L.get("email") or "").strip()
    return "أُغلقت: جهة تشتري بالمناقصات أو عنوان غير مناسب للمراسلة" if e and WRONG_DOOR.search(e) and L.get("status") in ("new", None) and not L.get("signal") else ""  # a live signal (named person, campaign) is worth a try


UNFILLED = re.compile(r"\{\{?[^}]*\}\}?|\[\[[^\]]*\]\]|\[(name|company|link|your|insert|اسم|الاسم|الجهة|الرابط)[^\]]*\]|<[A-Z_]+>|xxx", re.I)


def gate(m, L):
    """Returns a list of reasons to block. Empty list = safe to send. Any doubt → block."""
    body, subj = m.get("body") or "", m.get("subject") or ""
    text = (subj + "\n" + body).lower()
    why = []
    if m.get("channel") == "email":
        to_, _cc = recipients(L)
        if to_ and PLATFORM_MAIL.search(to_):
            why.append(f"عنوان بريد يخص منصة كبرى وليس العميل ({to_}) — غالباً التقطه الجامع من صفحة خارجية. صحّحه في صفحة العميل")
        if to_:
            import emailcheck
            if emailcheck.grade(to_) == "invalid":
                why.append(f"الإيميل لن يصل (فشل التحقق): {to_}")
        first = L.get("status") in ("new", None)
        if first and not subj.strip():
            why.append("بلا عنوان (Subject)")
        if first and len({u.rstrip("/.,") for u in URL.findall(body)}) > 3:
            why.append("أكثر من ثلاثة روابط في رسالة أولى")
    if len(body.strip()) < 40:
        why.append("الرسالة قصيرة جداً أو فارغة")
    if UNFILLED.search(subj) or UNFILLED.search(body):
        why.append("فيها خانة لم تُعبّأ مثل {name}")
    for b in BANNED:
        if b in text:
            why.append(f"عبارة ممنوعة: «{b}»")
    if PRICE.search(body) and L.get("status") in ("new", "contacted", None):
        why.append("تذكر سعراً في رسالة تعريف — الأسعار فقط بعد أن يردّوا")
    if STRUCK.search(body):
        why.append("فيها فيلم شطبتَه من قائمتك — بدّله بزر 🎬")
    ok = allowed_urls()
    for u in URL.findall(body):
        n = u.rstrip("/.,").lower().replace("https://", "").replace("http://", "").replace("www.", "")
        if not any(n == a or n.startswith(a + "/") and a.count("/") >= n.count("/") - 1 and "gallery" not in n for a in ok):
            why.append(f"رابط غير مسموح (المسموح: موقعك، موقع الفريق، Behance فقط): {u}")
    try:
        import local_ai
        # Ahmad names past work when he answers someone who replied; the no-names rule is for first contact only
        wrong = local_ai.wrong_proof(L, body) if L.get("kind") and L.get("status") not in ("replied", "meeting") else []
    except Exception:
        wrong = []
    if wrong:
        why.append(f"يذكر أسماء عملاء سابقين (قاعدتك: لا أسماء، الموقع يعرضهم): {', '.join(wrong)}")
    if L.get("program") != "nas" and L.get("status") in ("new", None) and not re.search(r"فيلم|أفلام|نصوّر|نصور|صوّرت|صورت|ريل|film|shoot|video|reel|documentary", body, re.I):
        why.append("لا توضح أنها عرض تصوير/فيلم — قد تُفهم كتعليق أو شكوى")
    if re.search(r"(بعنوان|تحت عنوان|titled|entitled|called)\s*[«\"“'‘]", body, re.I):
        why.append("يقترح اسماً/عنواناً لفيلم — ممنوع")
    for sent in re.split(r"(?<=[.؟?!\n])", body):
        if any(c and c.lower() in sent.lower() for c in past_client_names()) and PLACE_OR_YEAR.search(sent):
            why.append(f"تفصيل غير موثّق عن عمل سابق (مكان/سنة): «{sent.strip()[:90]}»")
    if m["channel"] == "email" and len(body) > 1600 and not (L.get("status") in ("replied", "meeting")):
        why.append("أطول من اللازم لرسالة أولى")
    if L.get("status") in ("lost", "skip"):
        why.append("العميل مغلق (رفض أو تجاهل)")
    try:
        import local_ai
        for t in local_ai.ai_tells(body):
            why.append(f"تبدو مكتوبة بالذكاء الاصطناعي: {t}")
        for q in local_ai.qa_flags(body, L):
            why.append("خطأ كتابة: " + q)
        fw = local_ai.foreign_words(body, L)
        if fw:
            why.append("كلمات أجنبية غريبة داخل رسالة عربية: " + ", ".join(fw[:5]) + " — عدّلها قبل الإرسال")
    except Exception:
        pass
    dnc = STATE.get("do_not_contact", {})
    if m["channel"] == "email" and L.get("status") in ("lost", "skip") and any((a or "").strip().lower() in dnc for a in recipients(L)):  # a lead a person restored is not blocked by an old automatic closure
        why.append("طلبوا عدم مراسلتهم — لن نراسلهم أبداً")
    if m["channel"] == "email" and L.get("status") in ("new", "skip", None) and L.get("email"):
        addr = L["email"].strip().lower()
        other = db.get("leads", select="name,status", email=f"ilike.{addr}", id=f"neq.{L['id']}", status="in.(contacted,replied,meeting,won,lost)", limit="1")
        sent = db.get("lead_messages", select="id", lead_id=f"eq.{L['id']}", direction="eq.out", draft="eq.false", limit="1")
        if other or sent:
            why.append(f"راسلنا هذا الإيميل سابقاً ({other[0]['name'] if other else 'نفس العميل'}) — لا رسالة أولى ثانية")
    return why


# ---------------- Approval flow ----------------
KIND = {"ngo": "منظمة", "org": "مؤسسة", "restaurant": "مطعم", "roastery": "محمصة قهوة", "pharmacy": "صيدلية", "school": "مدرسة", "brand": "براند", "hotel": "فندق", "event": "فعاليات", "other": "أخرى"}
CH = {"email": "✉️ إيميل", "whatsapp": "💬 واتساب", "instagram": "📷 إنستغرام"}


def card(m):
    L = m["leads"]
    to = L.get("email") if m["channel"] == "email" else L.get("phone") if m["channel"] == "whatsapp" else L.get("instagram")
    head = f"{CH.get(m['channel'], m['channel'])} → {L['name']} ({KIND.get(L['kind'], L['kind'])})\nإلى: {to or '— غير متوفر'}"
    if m["channel"] == "email":
        pto, pcc = recipients(L)
        if pcc:
            c = (L.get("profile") or {}).get("contact") or {}
            head = head.replace(f"إلى: {to}", f"إلى: {pto} ({c.get('name', '')} — {c.get('role', '')})\nنسخة: {pcc}")
    if L.get("score") is not None:
        head += f" · تقييم {L['score']}"
    if L.get("signal"):
        head += f"\n🔔 {L['signal']}"
    if m["channel"] == "email":
        import emailcheck
        s = emailcheck.cached(recipients(L)[0])
        if s:
            head += f"\n📮 التحقق: {emailcheck.REOON[s]} ({s})"
    if m["channel"] == "email" and email_site_mismatch(L):
        head += f"\n⚠️ انتبه: الإيميل لا يشبه موقعهم ({L.get('website')}) — قد يكون لجهة أخرى. تأكد قبل الموافقة."
    if (m.get("review_note") or "").startswith("🔎"):
        head += "\n" + m["review_note"]
    try:  # show now what the send gate would stop, so the card says it before Ahmad presses ✅
        stops = [p for p in gate(m, L) if "راسلنا هذا الإيميل سابقاً" not in p]
        if stops:
            head += "\n⚠️ لن تُرسل قبل أن تُصحَّح: " + " · ".join(stops)[:400]
    except Exception:
        pass
    subj = f"\nالموضوع: {m['subject']}" if m.get("subject") else ""
    return f"{head}{subj}\n────────\n{m['body']}"


WORKS_FILE = Path(__file__).with_name("works.json")
SITE_URLS = ("ahmadhaddad.lovable.app", "faiihouse.lovable.app", "behance.net/ahmad00haddad", "behance.com/ahmad00haddad", "nas-irbid.com", "nas-irbid.lovable.app")
URL_RX = re.compile(r"https?://[^\s<>\"()\[\]]+")


def load_works():
    try:
        return json.loads(WORKS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_works(w):
    WORKS_FILE.write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    _allowed["urls"] = None  # the send gate re-reads the catalogue


def work_url_in(text):
    """The film link inside a message: the first link that is not his site or Behance profile."""
    for u in URL_RX.findall(text or ""):
        if not any(x in u.lower() for x in SITE_URLS):
            return u.rstrip(".,)")
    return None


def swap_work(text, new_url):
    """Replace the paragraph holding the film link (lead-in line + link) by a neutral lead-in + the chosen film. None = no film link found."""
    old = work_url_in(text)
    if not old:
        return None
    ar = len(re.findall(r"[؀-ۿ]", text)) > len(re.findall(r"[A-Za-z]", text))
    lead = "وهذا مثال على ما صوّرته:" if ar else "An example of what I filmed:"
    paras = text.split("\n\n")
    for i, p in enumerate(paras):
        if old in p:
            paras[i] = f"{lead}\n{new_url}"
            return "\n\n".join(paras)
    return None


def buttons(mid):
    return {"inline_keyboard": [[{"text": "✅ أرسل", "callback_data": f"ok:{mid}"},
                                 {"text": "⚡ الآن", "callback_data": f"now:{mid}"},
                                 {"text": "✏️ عدّل", "callback_data": f"ed:{mid}"},
                                 {"text": "❌ ارفض", "callback_data": f"no:{mid}"}],
                                [{"text": "🎬 غيّر الفيلم", "callback_data": f"wk:{mid}"}]]}


_push_lock = threading.Lock()
_unsaved_cards = {}  # draft id -> Telegram message id that is on the phone but not yet written to the database


def save_card(mid, tg_id):
    """Remember which Telegram message shows this draft. Without it the same card is sent again every minute, so the
    write is retried (writing the same id twice is harmless) and kept in memory until it lands."""
    _unsaved_cards[mid] = tg_id
    for attempt in range(4):
        try:
            db.patch("lead_messages", {"id": mid}, {"tg_message_id": tg_id})
            _unsaved_cards.pop(mid, None)
            return
        except Exception as e:
            log("card id not saved:", str(e)[:100])
            time.sleep(2 * (attempt + 1))


def push_pending():
    if STATE.get("paused"):
        return
    with _push_lock:
        _push_pending()


def _push_pending():
    rows = db.get("lead_messages", select="*,leads(*)", review="eq.pending", tg_message_id="is.null", order="created_at", limit="10")
    for m in rows:
        if m["id"] in _unsaved_cards:  # already on the phone: only record it
            save_card(m["id"], _unsaved_cards[m["id"]])
            continue
        text = card(m)
        body = m.get("body") or ""
        if len(re.findall(r"[A-Za-z]", body)) > 3 * len(re.findall(r"[؀-ۿ]", body)) + 20:  # mostly English
            try:
                import local_ai
                model = _local.get("model") or local_model()
                if model:
                    ar = local_ai.translate_ar(body, model)
                    if ar:  # empty when the translation came out in the wrong script — better nothing than garbage
                        text += "\n\n🔤 الترجمة لك فقط (لا تُرسل):\n" + ar
            except Exception as e:
                log("translation failed:", e)
        r = say(text, reply_markup=buttons(m["id"]))
        if r:
            save_card(m["id"], r["message_id"])


def after_send(L):
    if L["status"] in ("new", "skip"):
        patch = {"status": "contacted", "next_action_at": (date.today() + timedelta(days=7)).isoformat(), "needs_reply": False}
    elif L["status"] == "contacted":
        patch = {"followups": L["followups"] + 1, "next_action_at": None, "needs_reply": False}
    else:
        patch = {"needs_reply": False}
    db.patch("leads", {"id": L["id"]}, patch)


def next_gap():
    """Seconds to wait before the next email. Default: fast, 45-120 s (anytime, any day). PACED=1: GAP_MIN-GAP_MAX minutes, working hours only."""
    if E.get("PACED", "0") == "1":
        return random.randint(int(E.get("GAP_MIN", "4")), int(E.get("GAP_MAX", "6"))) * 60
    return random.randint(int(E.get("FAST_GAP_MIN", "45")), int(E.get("FAST_GAP_MAX", "120")))


def claim(mid):
    """Atomically take an approved draft for sending (approved → sending). Only one sender (this PC or the cloud one) can win it,
    so an email is never sent twice."""
    r = db.req("PATCH", "lead_messages", {"id": f"eq.{mid}", "review": "eq.approved"},
               {"review": "sending", "review_note": "⏳ تُرسل الآن"}, prefer="return=representation")
    return bool(r)


def approve(mid, tg_mid, own_claim=False):
    rows = db.get("lead_messages", select="*,leads(*)", id=f"eq.{mid}")
    if not rows or not rows[0].get("leads"):
        return "🚫 هذه المسودة لم تعد موجودة (استُبدلت أو حُذفت)"
    m, L = rows[0], rows[0]["leads"]
    import local_ai
    if L.get("deleted_at"):  # deleted on the site: nothing is ever sent to it
        db.patch("lead_messages", {"id": mid}, {"review": "failed", "review_note": "العميل محذوف"})
        return "🗑 العميل محذوف: لم يُرسل شيء"
    if local_ai.is_blocked(L):  # last gate before anything is sent
        return "⛔ هذا العميل على قائمة الاستبعاد (tools/harvester/blocklist.txt): لم يُرسل شيء"
    if mid in STATE.get("sent_mids", []) and m["review"] != "sent":
        mark_sent(mid, L)  # it went out earlier but the database never heard: record it, never send again
        return "أُرسلت مسبقاً"
    if m["review"] == "sent":
        return "أُرسلت مسبقاً"
    if m["review"] == "sending" and not own_claim:
        return "⏳ قيد الإرسال الآن من مُرسِل آخر"
    if m["review"] == "rejected":
        return f"🚫 لم تُرسل — {m.get('review_note') or 'المسودة مرفوضة'}"
    problems = gate(m, L)
    if problems:
        dup = any("راسلنا هذا الإيميل سابقاً" in x for x in problems)  # nothing to fix: one first message per address, close it
        db.patch("lead_messages", {"id": mid}, {"review": "rejected" if dup else "failed", "review_note": ("أُغلقت: " if dup else "") + " · ".join(problems)[:290]})
        return "🛑 لم تُرسل — الفحص أوقفها:\n• " + "\n• ".join(problems) + "\nعدّلها (✏️ من الموقع) ثم أعد إرسالها للموافقة."
    if m["channel"] == "email":
        to, cc = recipients(L)
        if not to:  # outreach is email only: no switching to WhatsApp, look for the address instead
            L = find_email(L)
            to, cc = recipients(L)
        if not to:
            db.patch("lead_messages", {"id": mid}, {"review": "rejected", "review_note": "أُغلقت: لا إيميل حتى بعد البحث العميق (أضف الإيميل في صفحة العميل وأعد الطلب)"})
            return "📭 لم تُرسل: لا يوجد إيميل لهذا العميل حتى بعد البحث العميق (الموقع، فيسبوك/إنستغرام عبر البحث، الأدلة). أضفه في صفحته ثم أعد الموافقة."
        send_email(to, m.get("subject"), m["body"], cc=cc, rush=is_rush(m, L))
        STATE["sent_mids"] = (STATE.get("sent_mids", []) + [mid])[-500:]  # remembered before the database is told
        STATE["next_send_at"] = time.time() + next_gap()
        save_state()
        done = f"✅ أُرسلت إلى {to}" + (f" (نسخة: {cc})" if cc else "")
    elif m["channel"] == "whatsapp":
        if not L.get("phone"):
            return "لا يوجد رقم لهذا العميل"
        say(f"اضغط لإرسالها من واتسابك إلى {L['name']}:", reply_markup={"inline_keyboard": [[{"text": "💬 افتح واتساب", "url": wa_link(L["phone"], m["body"])}]]})
        done = "✅ جاهزة في واتساب"
    else:
        say(m["body"])
        done = f"✅ انسخ الرسالة أعلاه وأرسلها في الدايركت: {L.get('instagram') or ''}"
    mark_sent(mid, L)
    return done


def mark_sent(mid, L):
    now = datetime.utcnow().isoformat()
    db.patch("lead_messages", {"id": mid}, {"review": "sent", "review_note": None, "draft": False, "sent_at": now, "created_at": now})
    after_send(L)
    strike_card(mid, L)


def strike_card(mid, L):
    """However it was sent (Telegram, site, a script), its Telegram card is struck through and loses its buttons."""
    try:
        m = (db.get("lead_messages", select="tg_message_id,subject,body", id=f"eq.{mid}") or [{}])[0]
        if m.get("tg_message_id") and STATE.get("chat"):
            esc = lambda t: (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            to = recipients(L)[0] or L.get("phone") or ""
            tg("editMessageText", chat_id=STATE["chat"], message_id=m["tg_message_id"], parse_mode="HTML", disable_web_page_preview=True,
               text=f"✅ أُرسلت إلى {esc(L['name'])} — {esc(to)}\n\n<s>{esc(m.get('subject'))}\n\n{esc((m.get('body') or '')[:3000])}</s>")
    except Exception as e:  # a card that cannot be edited never undoes a send
        log("strike card failed:", e)


def enqueue(mid, rush=False):
    """✅: sent at once after the safety check (daily limit still applies). With PACED=1 emails wait in the queue instead, one every 8–20 min in working hours."""
    rows = db.get("lead_messages", select="*,leads(*)", id=f"eq.{mid}")
    if not rows or not rows[0].get("leads"):
        return "🚫 هذه المسودة لم تعد موجودة (استُبدلت أو حُذفت)"
    m, L = rows[0], rows[0]["leads"]
    if rush:
        db.patch("lead_messages", {"id": mid}, {"review_note": "⚡ عاجل"})
        m["review_note"] = "⚡ عاجل"
    if E.get("PACED", "0") != "1" or m["channel"] != "email" or is_rush(m, L) or m["review"] in ("sent", "rejected"):
        return approve(mid, None)  # default: send as soon as it is approved (the daily limit still applies); PACED=1 brings the queue back
    problems = gate(m, L)
    if problems:
        dup = any("راسلنا هذا الإيميل سابقاً" in x for x in problems)  # nothing to fix: one first message per address, close it
        db.patch("lead_messages", {"id": mid}, {"review": "rejected" if dup else "failed", "review_note": ("أُغلقت: " if dup else "") + " · ".join(problems)[:290]})
        return "🛑 لم تُرسل — الفحص أوقفها:\n• " + "\n• ".join(problems) + "\nعدّلها (✏️ من الموقع) ثم أعد إرسالها للموافقة."
    db.patch("lead_messages", {"id": mid}, {"review": "approved", "review_note": "⏳ في طابور الإرسال"})
    n = len(db.get("lead_messages", select="id", review="eq.approved", channel="eq.email"))
    return (f"⏳ في الطابور (رقم {n}). تُرسل وقت الدوام، رسالة كل {E.get('GAP_MIN', '8')}–{E.get('GAP_MAX', '20')} دقيقة."
            " للإرسال فوراً اضغط ⚡ على البطاقة أو من الموقع.")


def hold_capped(mid, e):
    db.patch("lead_messages", {"id": mid}, {"review": "approved", "review_note": str(e)[:300]})
    if STATE.get("capped_day") != date.today().isoformat():
        STATE["capped_day"] = date.today().isoformat()
        save_state()
        say(f"⏸ {e}")


def send_site_approved():
    """The sending queue (approved on Telegram or the site). Urgent ones and WhatsApp/Instagram go at once. Other emails go ONE
    at a time, 8–20 random minutes apart, in working hours only: a burst of identical-looking mail is what spam filters catch."""
    if STATE.get("paused"):  # /pause stops sending too, not only the new cards
        return
    rows = db.get("lead_messages", select="id,tg_message_id,channel,review_note,body,leads(kind,status,signal,signal_until,needs_reply)",
                  review="eq.approved", order="created_at", limit="1000")
    rows.sort(key=tier)
    capped = STATE.get("capped_day") == date.today().isoformat()
    urgent = [m for m in rows if m["channel"] != "email" or is_rush(m, m.get("leads") or {})]
    normal = [m for m in rows if m not in urgent]
    if E.get("PACED", "0") != "1":  # default: fast, one every 45-120 s, any hour; the daily limit still applies
        batch = urgent + (normal[:1] if time.time() >= STATE.get("next_send_at", 0) and not capped else [])
    else:
        paced_ok = in_send_window() and time.time() >= STATE.get("next_send_at", 0) and not capped
        batch = urgent + (normal[:1] if paced_ok else [])
    for m in batch:
        if m["channel"] == "email" and not claim(m["id"]):
            continue  # the cloud sender took it first
        try:
            say(approve(m["id"], m["tg_message_id"], own_claim=m["channel"] == "email"))
        except Capped as e:
            hold_capped(m["id"], e)
            if m in normal:
                break
        except Exception as e:
            db.patch("lead_messages", {"id": m["id"]}, {"review": "failed", "review_note": str(e)[:300]})
            say(f"⚠️ {e}")


def work_picker(q, action, arg):
    """🎬 on a card: list his films as buttons; picking one swaps the film link in the draft and in the card, in place."""
    chat, tg_mid = STATE["chat"], q["message"]["message_id"]
    works = load_works()
    if action == "wk":
        rows, row = [], []
        for i, w in enumerate(works[:30]):
            row.append({"text": w["label"][:28], "callback_data": f"wp:{arg}:{i}"})
            if len(row) == 2:
                rows.append(row); row = []
        rows += ([row] if row else []) + [[{"text": "↩️ رجوع", "callback_data": f"wb:{arg}"}]]
        tg("editMessageReplyMarkup", chat_id=chat, message_id=tg_mid, reply_markup={"inline_keyboard": rows})
        return
    mid, _, idx = arg.rpartition(":")
    try:
        w = works[int(idx)]
        m = db.get("lead_messages", select="id,body,review", id=f"eq.{mid}")[0]
        if m["review"] != "pending":
            return say("⚠️ هذه الرسالة لم تعد معلّقة")
        body = swap_work(m["body"], w["url"])
        if not body:
            tg("editMessageReplyMarkup", chat_id=chat, message_id=tg_mid, reply_markup=buttons(mid))
            return say("⚠️ ما وجدت رابط فيلم في هذه المسودة لأستبدله. استخدم ✏️ عدّل")
        db.patch("lead_messages", {"id": mid}, {"body": body})
        text = swap_work(q["message"].get("text") or "", w["url"]) or (q["message"].get("text") or "")
        tg("editMessageText", chat_id=chat, message_id=tg_mid, text=text[:4096], disable_web_page_preview=True, reply_markup=buttons(mid))
        say(f"🎬 بدّلت الفيلم إلى: {w['label']}")
    except Exception as e:
        say(f"⚠️ {e}")


def on_callback(q):
    if str(q["message"]["chat"]["id"]) != str(STATE.get("chat")):
        return
    action, mid = q["data"].split(":", 1)
    if action == "wb":  # back from the film list
        tg("answerCallbackQuery", callback_query_id=q["id"])
        return tg("editMessageReplyMarkup", chat_id=STATE["chat"], message_id=q["message"]["message_id"], reply_markup=buttons(mid))
    tg_mid = q["message"]["message_id"]
    tg("answerCallbackQuery", callback_query_id=q["id"], text="⏳")  # instantly, so Telegram never times out
    if action in ("wk", "wp"):
        return work_picker(q, action, mid)
    try:
        if action in ("ok", "now"):
            try:
                res = enqueue(mid, rush=action == "now")
            except Capped as e:
                hold_capped(mid, e)
                res = f"⏸ {e}"
        elif action == "no":
            db.patch("lead_messages", {"id": mid}, {"review": "rejected"})
            res = "❌ رُفضت"
        else:
            STATE["editing"] = mid
            save_state()
            res = "✏️ أرسل لي النص الجديد للرسالة كاملاً (أول سطر يبدأ بـ «الموضوع:» إن أردت تغيير العنوان)"
    except Exception as e:
        db.patch("lead_messages", {"id": mid}, {"review_note": str(e)[:300]})
        res = f"⚠️ {e}"
    tg("editMessageReplyMarkup", chat_id=STATE["chat"], message_id=tg_mid, reply_markup={"inline_keyboard": []})
    say(res)


def on_text(msg):
    chat, text = msg["chat"]["id"], (msg.get("text") or "").strip()
    if text == "/start" and not STATE.get("chat"):
        STATE["chat"] = chat
        save_state()
        say("أهلاً أحمد 👋 ربطت هذا الحساب بالوكيل. ستصلك هنا الرسائل للموافقة والتقرير الصباحي.\nالأوامر: /jobs /report /today /queue /analyze /opps /radar /pause /resume")
        return
    if str(chat) != str(STATE.get("chat")):
        return  # only the owner can control the agent
    if STATE.get("editing") and not text.startswith("/"):
        mid = STATE.pop("editing")
        save_state()
        patch = {"tg_message_id": None, "review": "pending"}
        if text.startswith("الموضوع:"):
            first, _, rest = text.partition("\n")
            patch["subject"], text = first.replace("الموضوع:", "").strip(), rest.strip()
        patch["body"] = text
        db.patch("lead_messages", {"id": mid}, patch)
        push_pending()
        return
    if text == "/today":
        daily_report()
    elif text == "/report":
        report()
    elif text == "/queue":
        n = len(db.get("lead_messages", select="id", review="eq.pending"))
        wait = len(db.get("lead_messages", select="id", review="in.(approved,sending)"))
        st = _load_state()
        sent = st.get("sent_count", 0) if st.get("sent_day") == date.today().isoformat() else 0
        say(f"📤 أُرسل اليوم: {sent}/{current_cap()[0]}\n⏳ موافَق عليها وتنتظر الإرسال: {wait}\n📝 تنتظر موافقتك: {n}")
        db.req("PATCH", "lead_messages", {"review": "eq.pending"}, {"tg_message_id": None})
        push_pending()
    elif text == "/works":
        w = load_works()
        say("🎬 أفلامك في القائمة:\n" + "\n".join(f"{i + 1}. {x['label']}\n{x['url']}" for i, x in enumerate(w)) +
            "\n\nللإضافة: /addwork الرابط | الاسم\nللحذف: /delwork الرقم")
    elif text.startswith("/addwork"):
        url, _, label = text[8:].strip().partition("|")
        url, label = url.strip(), label.strip()
        if not url.startswith("http") or not label:
            say("الصيغة: /addwork https://... | اسم الفيلم")
        else:
            w = load_works(); w.append({"label": label, "url": url}); save_works(w)
            say(f"✅ أضفت «{label}». عندك الآن {len(w)} فيلماً.")
    elif text.startswith("/delwork"):
        w = load_works()
        try:
            gone = w.pop(int(text[8:].strip()) - 1); save_works(w); say(f"🗑 حذفت «{gone['label']}»")
        except Exception:
            say("الصيغة: /delwork الرقم (الأرقام من /works)")
    elif text == "/analyze":
        left = len(db.get("leads", select="id", profile="is.null", deleted_at="is.null", limit="2000"))
        say(f"🧠 التحليل المحلي ({_local['model'] or 'متوقف — Ollama غير شغّال'}): حلّلت {_local['done']} منذ التشغيل، وبقي {left}")
    elif text == "/opps":
        import threading
        threading.Thread(target=lambda: (run_opportunities(manual=True)), daemon=True).start()
    elif text == "/radar":
        import threading
        threading.Thread(target=lambda: run_radar(manual=True), daemon=True).start()
    elif text == "/jobs":
        threading.Thread(target=run_jobs, args=(True,), daemon=True).start()
    elif text == "/pause":
        STATE["paused"] = True; save_state(); say("⏸ توقّف كل شيء: لا بطاقات جديدة ولا إرسال. /resume للاستئناف")
    elif text == "/resume":
        STATE["paused"] = False; save_state(); say("▶️ استأنفت"); push_pending()


# ---------------- Morning report ----------------
def report():
    """Full morning report (also /report): sending today / yesterday / week, queue, replies, sectors, opportunities, health, pipeline."""
    import reports
    leads = []
    for off in range(0, 20000, 1000):
        page = db.req("GET", "leads", {"select": "id,name,kind,status,score,email,phone,signal,signal_until,next_action_at,needs_reply,followups,deal_value",
                                       "deleted_at": "is.null", "offset": off, "limit": 1000})
        leads += page
        if len(page) < 1000:
            break
    say(reports.full(sys.modules[__name__], leads))


def daily_report():
    """Short end-of-day summary (also /today): how many were sent today, replies, what waits for tomorrow."""
    import reports
    say(reports.daily(sys.modules[__name__]))


# ---------------- Local analysis (Ollama on this PC, no credit) ----------------
_local = {"team": None, "t": 0, "model": None, "done": 0, "warned": False}


def nv_model():
    """NVIDIA hosted model (free tier) when a key is set; Ollama stays the automatic fallback."""
    return "nv:" + E.get("NVIDIA_MODEL", "nvidia/nemotron-3-ultra-550b-a55b") if E.get("NVIDIA_API_KEY") else None


def local_model():
    import local_ai
    if nv_model():
        return nv_model()
    for m in [E.get("OLLAMA_MODEL", "qwen2.5:14b"), "qwen2.5:14b", "qwen2.5-coder:7b"]:
        if local_ai.available(m):
            return m
    return None


_school_cache = {}


def school_gate(L, cached_only=False):
    """Private-or-public check by all available AI models (local_ai.school_type). Returns the verdict dict, or None when the school is
    public (the lead is then marked skip). Unknown stays in the list, flagged for a human look. Cached per lead for this run."""
    import local_ai
    st = ((L.get("profile") or {}).get("school_type")) or _school_cache.get(L["id"])
    if st is None and not cached_only:
        st = local_ai.school_type(L)
        _school_cache[L["id"]] = st
        names = ", ".join(v["model"] for v in st["votes"]) or "-"
        log(f"🏫 {L['name']}: {st['verdict']} ({st['confidence']}) by {names} — {st['evidence'][:80]}")
    if st and st["verdict"] == "public":
        db.patch("leads", {"id": L["id"]}, {"status": "skip", "notes": "مدرسة حكومية (تأكّدت منها النماذج): " + st["evidence"][:150],
                                            "profile": {"summary": "مدرسة حكومية", "analysed_by": "school_type", "school_type": st}, "score": 0})
        return None
    return st


def analyze_one():
    """Profile the next un-analysed lead on the local GPU. Organisations first, those with a website first."""
    if E.get("LOCAL_ANALYSIS", "1") != "1" or STATE.get("paused"):
        return
    import local_ai
    if time.time() - _local["t"] > 600:
        _local.update(t=time.time(), model=local_model(),
                      team=((db.get("app_settings", select="data", id="eq.1") or [{}])[0].get("data") or {}))
    if not _local["model"]:
        if not _local["warned"]:
            log("local analysis off: Ollama not running or no model (ollama pull qwen2.5:14b)")
            _local["warned"] = True
        return
    rows = db.get("leads", select="*", profile="is.null", deleted_at="is.null", program="neq.nas",
                  **{"or": "(email.not.is.null,phone.not.is.null,instagram.not.is.null)"}, limit="40")
    if not rows:
        refresh_one()
        return
    for L in [r for r in rows if local_ai.is_blocked(r)]:  # an old client / big chain from tools/harvester/blocklist.txt
        db.patch("leads", {"id": L["id"]}, {"status": "skip", "notes": "قائمة الاستبعاد (عميل قديم أو سلسلة كبيرة)",
                                             "profile": {"summary": "مستبعد", "analysed_by": "blocklist"}, "score": 0})
        log(f"⛔ {L['name']} is on the blocklist, skipped")
    for L in [r for r in rows if r.get("kind") == "school" and not local_ai.school_ok(r)]:  # government schools: no budget
        db.patch("leads", {"id": L["id"]}, {"status": "skip", "notes": "مدرسة حكومية: لا ميزانية للتصوير السينمائي",
                                             "profile": {"summary": "مدرسة حكومية", "analysed_by": "filter"}, "score": 0})
        log(f"⛔ {L['name']} looks like a government school, skipped")
    rows = [r for r in rows if not local_ai.is_blocked(r) and not (r.get("kind") == "school" and not local_ai.school_ok(r))]
    if not rows:
        return
    rank = {"roastery": 0, "pharmacy": 0, "school": 0, "ngo": 1, "org": 2, "hotel": 3, "brand": 4, "event": 5, "restaurant": 6}
    irbid = lambda L: not re.search(r"irbid|إربد|اربد", f"{L.get('city') or ''} {L.get('address') or ''}", re.I)
    rows.sort(key=lambda L: (not L.get("signal"), not local_ai.is_local(L), irbid(L), rank.get(L["kind"], 7), not L.get("website")))
    L = rows[0]
    try:
        if L.get("kind") == "school" and school_gate(L) is None:
            return  # a government school: marked skip, nothing else to do
        p = local_ai.analyze(db, L, _local["team"], _local["model"])
        if L.get("kind") == "school":
            st = school_gate(L, cached_only=True)
            if st:
                p["profile"]["school_type"] = st
                db.patch("leads", {"id": L["id"]}, {"profile": p["profile"]})
        _local["done"] += 1
        log(f"🧠 {L['name']}: {p['score']} — {p['profile'].get('angle', '')[:80]}")
    except Exception as e:
        log(f"analysis failed for {L['name']}: {e}")
        db.patch("leads", {"id": L["id"]}, {"profile": {"summary": "تعذّر التحليل المحلي", "why": str(e)[:200], "analysed_by": "failed"}, "score": 0})


def refresh_one():
    """Nothing new to analyse: re-check an already analysed lead (fresh news, buying signal, decision makers, tier).
    Highest score first, Irbid first; each lead is re-checked at most every REFRESH_DAYS (default 14)."""
    import local_ai
    if local_ai.exa_limited():
        return  # Exa is cooling down; the same leads stay due
    cutoff = (date.today() - timedelta(days=int(E.get("REFRESH_DAYS", "14")))).isoformat()
    rows = db.get("leads", select="*", status="eq.new", deleted_at="is.null", profile="not.is.null", program="neq.nas",
                  **{"or": f"(profile->>signal_checked.is.null,profile->>signal_checked.lt.{cutoff})"}, order="score.desc.nullslast", limit="40")
    rows = [L for L in rows if (L.get("profile") or {}).get("analysed_by") != "failed" and (L.get("email") or L.get("phone") or L.get("instagram"))]
    if not rows:
        return
    irbid = lambda L: not re.search(r"irbid|إربد|اربد", f"{L.get('city') or ''} {L.get('address') or ''}", re.I)
    rows.sort(key=lambda L: (irbid(L), -(L.get("score") or 0)))
    L = rows[0]
    try:
        p = local_ai.refresh(db, L, _local["model"])
        _local["done"] += 1
        sig = p.get("signal")
        log(f"🔄 {L['name']}: {p['score']} tier {p['profile'].get('tier')}" + (f" 🔔 {sig[:70]}" if sig else ""))
    except local_ai.ExaLimit:
        log("Exa rate limit: pausing news refresh for 30 min (set EXA_API_KEY in agent.env for a real quota)")
    except Exception as e:
        log(f"refresh failed for {L['name']}: {e}")
        pr = {**(L.get("profile") or {}), "signal_checked": date.today().isoformat()}  # do not retry the same lead in a loop
        db.patch("leads", {"id": L["id"]}, {"profile": pr})


_hb = {"t": 0, "warned": False}


def heartbeat(note=None):
    """Tell the site the agent is alive (every ~20s). Missing table (migration not applied yet) is ignored."""
    if time.time() - _hb["t"] < 20 and not note:
        return
    _hb["t"] = time.time()
    try:
        db.patch("agent_status", {"id": 1}, {"last_seen": datetime.utcnow().isoformat() + "Z",
                                             "model": _local.get("model"), "note": note})
    except Exception as e:
        if not _hb["warned"]:
            log("heartbeat off (apply migration 20261009230000_agent_heartbeat.sql):", str(e)[:120])
            _hb["warned"] = True


def ensure_contact(L):
    """No email yet but a website: read it once for an address and social accounts (the same reader the collector uses)."""
    if L.get("email") or not L.get("website"):
        return L
    try:
        d = local_ai_read_site({"website": L["website"], "name": L["name"]})
    except Exception:
        return L
    patch = {k: d[k] for k in ("email", "instagram", "facebook", "linkedin", "youtube", "tiktok") if d.get(k) and not L.get(k)}
    if patch:
        db.patch("leads", {"id": L["id"]}, patch)
        log(f"found contact for {L['name']}: {', '.join(patch)}")
        L = {**L, **patch}
    return L


def find_email(L):
    """Deep search (find_emails.hunt: website, opportunity page, Exa, DuckDuckGo, directory copies of their Facebook page).
    Only a confident address is saved; the lead comes back with it, or unchanged."""
    if L.get("email"):
        return L
    try:
        import find_emails
        v = find_emails.hunt(L)
    except Exception as e:
        log(f"email hunt failed for {L['name']}: {e}")
        return L
    if v.get("email") and v.get("confidence") in ("high", "medium"):
        db.patch("leads", {"id": L["id"]}, {"email": v["email"]})
        log(f"found email for {L['name']}: {v['email']} ({v['confidence']})")
        return {**L, "email": v["email"]}
    return L


def local_ai_read_site(d):
    import local_ai
    return local_ai.read_site(d)


_write_backoff, _write_tries = {}, {}
TRANSIENT = re.compile(r"resting|timed? ?out|timeout|connection|connect|unavailable|rate|429|502|503|504|NVIDIA|Ollama|ReadError|RemoteProtocol", re.I)


def write_requested():
    """Drafts the site asked this PC to write (review='write'), then they go to Telegram for approval."""
    rows = [r for r in db.get("lead_messages", select="*,leads(*)", review="eq.write", order="created_at", limit="10")
            if _write_backoff.get(r["id"], 0) <= time.time()]  # a draft that failed for a passing reason waits, it does not block the others
    rows = rows[:1]
    if not rows:
        return
    import local_ai
    if time.time() - _local["t"] > 600 or not _local["team"]:
        _local.update(t=time.time(), model=local_model(),
                      team=((db.get("app_settings", select="data", id="eq.1") or [{}])[0].get("data") or {}))
    m, L = rows[0], rows[0]["leads"]
    if L.get("deleted_at"):
        db.patch("lead_messages", {"id": m["id"]}, {"review": "failed", "review_note": "العميل محذوف"})
        return
    if local_ai.is_blocked(L):
        db.patch("lead_messages", {"id": m["id"]}, {"review": "failed", "review_note": "على قائمة الاستبعاد: لا نراسله"})
        return
    if wrong_door(L):
        db.patch("lead_messages", {"id": m["id"]}, {"review": "rejected", "review_note": wrong_door(L)})
        return
    twins = sorted(db.get("lead_messages", select="id,created_at", lead_id=f"eq.{L['id']}", draft="eq.true",
                          review="in.(write,pending,approved,sending)"), key=lambda x: (x["created_at"], x["id"]))
    if twins and twins[0]["id"] != m["id"]:  # the same lead was queued twice (double click, two batches): one draft is enough
        db.patch("lead_messages", {"id": m["id"]}, {"review": "rejected", "review_note": "أُغلقت: مسودة مكررة لنفس العميل"})
        return
    if L.get("kind") == "school" and _local["model"] and school_gate(L) is None:
        db.patch("lead_messages", {"id": m["id"]}, {"review": "failed", "review_note": "مدرسة حكومية: لا ميزانية للتصوير السينمائي"})
        return
    if not _local["model"]:
        db.patch("lead_messages", {"id": m["id"]}, {"review": "failed", "review_note": "Ollama غير شغّال على الجهاز"})
        return
    if m["channel"] == "email" and not recipients(L)[0]:  # outreach is email only: find the address (site, then deep search), never switch channel
        L = find_email(ensure_contact(L))
        if not recipients(L)[0]:
            db.patch("lead_messages", {"id": m["id"]}, {"review": "rejected", "review_note": "أُغلقت: لا إيميل حتى بعد البحث العميق (أضف الإيميل في صفحة العميل وأعد الطلب)"})
            return
    hist = db.get("lead_messages", select="direction,channel,subject,body,created_at", lead_id=f"eq.{L['id']}", draft="eq.false", order="created_at")
    history = "\n\n".join(f"[{'THEM' if h['direction'] == 'in' else 'US'} · {h['channel']} · {h['created_at'][:10]}]\n{h['body']}" for h in hist)
    mode = "reply" if L.get("needs_reply") else "followup" if L.get("status") == "contacted" else "first" if L.get("status") in ("new", "skip") else "reply"
    try:
        if not L.get("profile"):
            local_ai.analyze(db, L, _local["team"], _local["model"])
            L = db.get("leads", select="*", id=f"eq.{L['id']}")[0]
        p = L.get("profile") or {}
        general = (p.get("email_check") or {}).get("role") or re.match(r"(info|contact|hello|office|admin|mail|enquiries|inquiries)@", L.get("email") or "", re.I)
        if mode == "first" and m["channel"] == "email" and general and not p.get("people") and L.get("kind") in local_ai.ORG_KINDS and L.get("program") != "nas":
            people = local_ai.find_people(L, _local["model"])  # who decides there (public sources only)
            if people:
                p = {**p, "people": people}
                db.patch("leads", {"id": L["id"]}, {"profile": p})
                L = {**L, "profile": p}
        if mode == "first" and m["channel"] == "email" and p.get("people") and not (p.get("contact") or {}).get("email"):
            who = local_ai.person_email(L, p["people"])
            if who:
                p = {**p, "contact": who}
                db.patch("leads", {"id": L["id"]}, {"profile": p})
                L = {**L, "profile": p}
                log(f"👤 decision maker for {L['name']}: {who['name']} <{who['email']}>")
        writer = nv_model() or E.get("WRITE_MODEL", "gemma3:12b")  # better Arabic; analysis stays on the faster model
        writer = writer if local_ai.available(writer) else _local["model"]
        subject, body = local_ai.write(L, _local["team"], history, m["channel"], mode, m.get("review_note"), writer)
        if m["channel"] != "email":
            subject = None  # WhatsApp / Instagram have no subject
        elif mode == "reply":  # same subject with "Re:" so Gmail keeps it in the conversation
            theirs_subj = next((h.get("subject") for h in reversed(hist) if h["direction"] == "in" and h.get("subject")), None)
            if theirs_subj:
                subject = theirs_subj if re.match(r"\s*(re|رد)\s*:", theirs_subj, re.I) else "Re: " + theirs_subj
        issues = local_ai.LAST_REVIEW.get("issues") or []
        local_ai.LAST_REVIEW["issues"] = []
        note = ("🔎 ملاحظات المراجعة الآلية: " + " | ".join(issues))[:300] if issues else None
        db.patch("lead_messages", {"id": m["id"]}, {"subject": subject, "body": body, "review": "pending", "review_note": note, "tg_message_id": None})
        log(f"✍️ wrote {mode} for {L['name']}")
        push_pending()
    except Exception as e:
        tries = _write_tries[m["id"]] = _write_tries.get(m["id"], 0) + 1
        if TRANSIENT.search(str(e)) and tries < 5:  # models resting / network: try again in 10 minutes, quietly
            _write_backoff[m["id"]] = time.time() + 600
            log(f"write for {L['name']} postponed ({tries}/5): {str(e)[:80]}")
            return
        db.patch("lead_messages", {"id": m["id"]}, {"review": "failed", "review_note": f"الكتابة المحلية فشلت: {e}"[:300]})
        log(f"write failed for {L['name']}: {e}")


# ---------------- Global opportunities (tenders + prospects abroad) ----------------
_opp_busy = threading.Lock()


def run_opportunities(manual=False):
    """Daily scan (or /opps). New finds are saved as leads with a live signal and announced on Telegram right away."""
    if not _opp_busy.acquire(blocking=False):
        if manual:
            say("🌍 البحث عن الفرص يعمل الآن — انتظر نتيجته.")
        return
    try:
        _run_opportunities(manual)
    except Exception as e:
        log("opportunities failed:", e)
        if manual:
            say(f"⚠️ فشل البحث عن الفرص: {str(e)[:200]}")
    finally:
        _opp_busy.release()


_radar_busy = threading.Lock()


def run_radar(manual=False):
    """Daily (or /radar): competitions, festivals, grants, open calls and jobs for a photographer / cinematographer. New finds go to the
    site's 🏆 tab and a short digest to Telegram; the official pages of the seeded programmes get their current deadline filled in."""
    if not _radar_busy.acquire(blocking=False):
        if manual:
            say("🏆 الرادار يعمل الآن — انتظر نتيجته.")
        return
    try:
        import radar
        model = local_model()
        if not model:
            if manual:
                say("🏆 الرادار يحتاج نموذجاً: شغّل Ollama أو أضف مفتاح NVIDIA.")
            return
        done = radar.refresh(db, model, log=log)
        new = radar.scan(db, model, log=log)
        log(f"🏆 radar: {len(new)} new, {done} official pages refreshed")
        msg = radar.digest(new)
        if msg:
            say(msg)
        elif manual:
            say(f"🏆 لا فرص جديدة الآن ({done} صفحة رسمية حُدّثت). الفرص المحفوظة في تبويب 🏆 بالموقع.")
    except Exception as e:
        log("radar failed:", e)
        if manual:
            say(f"⚠️ فشل الرادار: {str(e)[:200]}")
    finally:
        _radar_busy.release()


_jobs_busy = threading.Lock()


def run_jobs(manual=False):
    """Daily (or /jobs): paid project work. UN / donor notices plus a web search for Gulf project calls and crew registration pages.
    Saves to the site and sends a digest. Never applies or writes to anyone."""
    if not _jobs_busy.acquire(blocking=False):
        if manual:
            say("💼 البحث عن المشاريع يعمل الآن، انتظر نتيجته.")
        return
    try:
        import importlib.util
        import radar
        if manual:
            say("💼 أبحث عن مشاريع مدفوعة (الخليج والمنظمات)… دقيقة أو دقيقتان.")
        spec = importlib.util.spec_from_file_location("freelance_radar", Path(__file__).resolve().parents[1] / "freelance-radar" / "radar.py")
        fr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fr)
        groups, _, errors, n = fr.collect()
        rows, model = fr.db_rows(groups), local_model()
        found, failed = radar.scan_work(model, log=log) if model else ([], len(radar.WORK_QUERIES))
        have = {r["url"] for r in rows}
        rows += [{**{k: None for k in ("prize", "evidence")}, **r} for r in found if r["url"] not in have]
        keys = {k for r in rows for k in r}  # the database wants the same keys in every row
        rows = [{k: r.get(k) for k in keys} for r in rows]
        if not n and failed == len(radar.WORK_QUERIES):
            raise RuntimeError("كل المصادر لم تُفتح")
        new = (db.req("POST", "opportunities", {"on_conflict": "url"}, rows, prefer="resolution=ignore-duplicates,return=representation") or []) if rows else []
        log(f"💼 jobs: {n} notices, {len(rows)} open, {len(new)} new, {len(errors)} sources blocked, {failed} searches failed")
        if new or manual:
            show = sorted(new or rows, key=lambda x: -(x["fit"] or 0))
            lines = [f"💼 {len(new)} فرصة شغل جديدة:" if new else f"💼 لا جديد اليوم. المفتوح: {len(rows)}"]
            for x in show[:10]:
                tag = "📋 سجّل اسمك" if x["kind"] == "crew" else "🎬 مشروع"
                lines.append(f"\n{tag}: {x['title']}\n{x['organizer']} | {x['description'] or ''}" + (f" | يُغلق {x['deadline']}" if x["deadline"] else "")
                             + (f"\nالشروط: {x['eligibility']}" if x["eligibility"] else "") + f"\n{x['url']}")
            if failed or errors:
                lines.append(f"\nلم يُفتح: {len(errors)} مصدر و{failed} بحث.")
            say("\n".join(lines))
    except Exception as e:
        log("jobs failed:", e)
        say(f"⚠️ فشل البحث عن المشاريع: {str(e)[:200]}")
    finally:
        _jobs_busy.release()


def _run_opportunities(manual):
    import opportunities
    model = _local.get("model") or local_model()
    if not model:
        if manual:
            say("لا يوجد نموذج متاح للبحث (NVIDIA أو Ollama).")
        return
    say("🌍 أبحث عن عطاءات وفرص جديدة (الأردن أولاً ثم العالم)…") if manual else None
    saved, seen = opportunities.scan(db, model, STATE.get("opp_seen", []), log=log)
    if opportunities.limited and not saved:
        STATE["opp_day"], STATE["opp_after"] = None, time.time() + 3600  # Exa refused: retry in an hour instead of losing the day
        save_state()
        say("🌍 البحث متوقف مؤقتاً: Exa المجاني وصل حده. سأعيد المحاولة بعد ساعة. (حل دائم: مفتاح Exa مجاني من dashboard.exa.ai ثم EXA_API_KEY في agent.env)")
        return
    STATE["opp_seen"] = seen
    save_state()
    if not saved:
        say("🌍 لا فرص جديدة الآن.") if manual else None
        return
    lines = [f"🌍 {len(saved)} فرصة جديدة (الأردن أولاً):"]
    for o in saved[:8]:
        due = f" — آخر موعد {o['deadline']}" if o["deadline"] else ""
        lines.append(f"\n{'🇯🇴 ' if o.get('jo') else ''}{o['org']}{due}\n{o['what'][:150]}\n{o['url']}")
    lines.append("\nتجدها في الموقع: تبويب 🔔 فرص الآن. اكتب لها من زر «اكتب لأفضل 10».")
    say("\n".join(lines))


# ---------------- Main loop ----------------
def worker():
    """Local AI work (writing + analysis) in its own thread: a 40s Gemma call never blocks the Telegram buttons."""
    while True:
        try:
            if not STATE.get("paused"):
                write_requested()
                analyze_one()
        except Exception as e:
            log("worker error:", e)
        time.sleep(3)


def draft_opportunities():
    """Every open opportunity gets a first email written by itself (Ahmad, 2026-10-17: no opportunity left unwritten). It is only
    a draft: it waits for his ✅ like every other message. A lead already written to or tried (any message or draft) is skipped."""
    today = date.today().isoformat()
    leads = db.get("leads", select="id,name,signal_until", signal="not.is.null", status="eq.new", deleted_at="is.null", kind="in.(ngo,org)", limit="500")
    leads = [L for L in leads if not L.get("signal_until") or L["signal_until"] >= today]
    if not leads:
        return
    tried = {m["lead_id"] for m in db.get("lead_messages", select="lead_id", lead_id=f"in.({','.join(L['id'] for L in leads)})")}
    for L in leads:
        if L["id"] in tried:
            continue
        db.req("POST", "lead_messages", body={"lead_id": L["id"], "channel": "email", "direction": "out", "draft": True, "review": "write", "body": ""})
        log(f"🔔 opportunity {L['name']}: first email queued for writing")


def draft_followups(limit=3, dry=False):
    """The one gracious follow-up (local_ai mode "followup") was never queued by anything: 240+ contacted leads sat past their date.
    Queue a few per day, best score first. Drafts only: each waits for Ahmad's approval. Small number on purpose (Telegram stays short)."""
    today = date.today().isoformat()
    leads = db.get("leads", select="id,name,score,email,next_action_at,source", status="eq.contacted", followups="eq.0", deleted_at="is.null",
                   kind="in.(ngo,org)", next_action_at=f"lte.{today}", order="score.desc", limit="60")
    bounced = set(STATE.get("bounces", {}))
    leads = [L for L in leads if (L.get("email") or "").lower() not in bounced and L.get("source") != "opportunities"
             and not re.match(r"(tender|job|career|hr|procurement|recruit|donation|donate)", (L.get("email") or "").lower())]  # signal leads were written for one call, not a follow-up
    out = []
    for L in leads:
        if len(out) >= limit:
            break
        if db.get("lead_messages", select="id", lead_id=f"eq.{L['id']}", direction="eq.in", limit="1"):
            continue  # they answered once: that is a reply, not a follow-up
        if db.get("lead_messages", select="id", lead_id=f"eq.{L['id']}", draft="eq.true", review="in.(write,pending,approved,sending)", limit="1"):
            continue
        out.append(L)
        if not dry:
            db.req("POST", "lead_messages", body={"lead_id": L["id"], "channel": "email", "direction": "out", "draft": True, "review": "write", "body": ""})
            log(f"follow-up queued for writing: {L['name']}")
    return out


def main():
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=learn_backlog, daemon=True).start()
    log("FAII Agent started. Open Telegram and send /start to your bot." if not STATE.get("chat") else "FAII Agent started.")
    offset, last_push, last_bounce, report_hour = STATE.get("offset", 0), 0, 0, int(E.get("REPORT_HOUR", "8"))
    while True:
        try:
            ups = tg("getUpdates", offset=offset, timeout=20) or []
            for u in ups:
                offset = u["update_id"] + 1
                if "callback_query" in u:
                    on_callback(u["callback_query"])
                elif "message" in u:
                    on_text(u["message"])
            STATE["offset"] = offset
            save_state()
            heartbeat()
            if STATE.get("chat") and time.time() - last_push > 60:
                push_pending()
                send_site_approved()
                last_push = time.time()
            if time.time() - last_bounce > 300:  # inbox: replies + bounces, every 5 min
                last_bounce = time.time()
                for fn in (check_inbox, check_sent, settle_answered, check_bounces, draft_opportunities):
                    try:
                        fn()
                    except Exception as e:
                        log(f"{fn.__name__} failed:", str(e)[:200])
            today = date.today().isoformat()
            if STATE.get("chat") and datetime.now().hour >= int(E.get("EVENING_HOUR", "21")) and STATE.get("evening_day") != today:
                STATE["evening_day"] = today
                save_state()
                try:
                    daily_report()
                except Exception as e:
                    log("daily report failed:", str(e)[:150])
            if STATE.get("chat") and datetime.now().hour >= report_hour and STATE.get("report_day") != today:
                report()
                STATE["report_day"] = today
                save_state()
            if STATE.get("chat") and datetime.now().hour >= report_hour and STATE.get("opp_day") != today and time.time() > STATE.get("opp_after", 0) and not _opp_busy.locked():
                STATE["opp_day"] = today  # once a day, even if the scan fails half-way
                save_state()
                threading.Thread(target=run_opportunities, daemon=True).start()
            if STATE.get("chat") and datetime.now().hour >= report_hour and STATE.get("jobs_day") != today and not _jobs_busy.locked():
                STATE["jobs_day"] = today  # once a day
                save_state()
                threading.Thread(target=run_jobs, daemon=True).start()
            if STATE.get("chat") and datetime.now().hour >= report_hour and STATE.get("radar_day") != today and not _radar_busy.locked():
                STATE["radar_day"] = today  # once a day
                save_state()
                threading.Thread(target=run_radar, daemon=True).start()
            if STATE.get("chat") and datetime.now().hour >= report_hour and STATE.get("fu_day") != today and not STATE.get("paused") and E.get("AUTO_FOLLOWUPS") == "1":  # off until the follow-up text matches his voice
                STATE["fu_day"] = today  # once a day
                save_state()
                try:
                    draft_followups()
                except Exception as e:
                    log("follow-up queue failed:", str(e)[:150])
        except Exception as e:
            log("error:", e)
            traceback.print_exc()
            time.sleep(15)


if __name__ == "__main__":
    import atexit
    atexit.register(lambda: heartbeat("stopped"))
    try:
        main()
    except KeyboardInterrupt:
        heartbeat("stopped")
