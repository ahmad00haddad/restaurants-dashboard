"""Opportunity radar: photo / film competitions, festivals, grants, fellowships, open calls, tenders and jobs.

Two jobs, both feeding the `opportunities` table (the site's 🏆 tab):
  Free calls only: anything with an entry, submission or membership fee is dropped (scan) or hidden (refresh). Japan gets extra
  searches and a higher fit, since travelling there to shoot is the goal.
  scan()    web search (Exa) for open calls, in English and Arabic, worldwide / regional / Jordan, plus public LinkedIn job and post
            pages that the search engine already indexes (we never scrape LinkedIn itself).
  refresh() re-reads the official page of each seeded programme and fills in the CURRENT deadline, prize and fee.

Nothing is invented: the model only extracts. Code decides: the url must appear in the text we read, the organiser must be named
there, the deadline must parse and lie in the future (and not absurdly far), and a call that says it is closed is dropped.
Everything the model claimed is kept as `evidence` so a person can verify before applying.
"""
import html
import json
import re
from datetime import date, datetime, timedelta

import httpx

import local_ai

Y = date.today().year
QUERIES = [
    # international photography
    ("photo", "international", "photography competition open for entries {y} deadline"),
    ("photo", "international", "photography awards call for entries {y} professional photographers"),
    ("photo", "international", "photojournalism award submissions open {y}"),
    # international film / cinematography
    ("film", "international", "cinematography award competition {y} submissions open"),
    ("both", "international", "emerging filmmakers fellowship programme applications open {y}"),
    ("both", "international", "artist residency photography film application deadline {y}"),
    # regional (Arab world / MENA)
    ("both", "regional", "Middle East photography award open for submissions {y}"),
    ("film", "regional", "مسابقة أفلام قصيرة التقديم مفتوح {y} الوطن العربي"),
    ("photo", "regional", "مسابقة تصوير فوتوغرافي عربية التقديم حتى {y}"),
    # Jordan
    ("both", "local", "Jordan photography competition {y}"),
    ("both", "local", "مسابقة تصوير الأردن {y}"),
    ("both", "local", "Jordan youth media award photography video {y} application"),
    # Japan: Ahmad's goal is to travel there to shoot, so free residencies, grants, festivals and commissions in Japan get their own searches
    ("both", "international", "artist residency Japan open call {y} photography film airfare covered"),
    ("both", "international", "Japan residency fully funded international artists travel stipend {y}"),
    ("both", "international", "AIR Japan open call {y} filmmaker photographer accommodation travel expenses"),
    ("film", "international", "Japan documentary pitch OR co-production forum call for projects {y}"),
    ("photo", "international", "Japan international photo contest free entry {y}"),
    ("both", "international", "Japan Foundation OR Japanese embassy program artists filmmakers Middle East {y}"),
    ("both", "international", "hiring videographer photographer shoot in Japan foreign crew {y}"),
    ("both", "regional", "منحة اليابان تصوير أفلام {y} الأردن"),
    # free residencies elsewhere that pay the trip
    ("both", "international", "fully funded artist residency photographer filmmaker {y} travel covered no application fee"),
    # jobs / commissions seen on public pages (LinkedIn pages the search engine indexes; never scraped by us)
    ("both", "local", "videographer cinematographer hiring Jordan site:linkedin.com"),
    ("both", "local", "video producer photographer vacancy Amman site:linkedin.com"),
    ("both", "local", "freelance videographer wanted Jordan {y}"),
]
KINDS = {"competition", "festival", "grant", "fellowship", "residency", "open_call", "tender", "job"}

EXTRACT_SYSTEM = """You extract opportunities for a freelance film director / cinematographer / photographer in Jordan from web search snippets.
An opportunity = a photo or film COMPETITION, festival call for entries, grant, fellowship, residency, open call, tender, or a paid job/commission.
Return JSON only: {"items":[{"index":<snippet number>,"title":"","organizer":"","kind":"competition|festival|grant|fellowship|residency|open_call|tender|job",
"field":"photo|film|both","deadline":"YYYY-MM-DD or null","prize":"","fee":"","open_to_jordan":"yes|no|unknown","eligibility":"one short line",
"description":"one line","evidence":"a short exact quote from the snippet that shows the deadline or that the call is open"}]}
"fee": copy the entry / application fee exactly as written (e.g. "$25 per image", "free", "no application fee"); empty if the snippet does not say.
Rules: only what the snippet says; never guess a date; if the snippet only shows an old edition or a closed call, skip it; if the deadline is not
in the snippet use null. The organiser must be named in the snippet. Skip news articles that are not an open call, and skip anything not about
photography, film, video or media production."""
PAGE_SYSTEM = """You read the official page of a recurring photo/film programme and report its CURRENT state.
Return JSON only: {"status":"open|closed|upcoming|unknown","deadline":"YYYY-MM-DD or null","prize":"","fee":"","eligibility":"one short line",
"evidence":"a short exact quote from the page"}. Use only what the page says. If the page shows only a past edition, status is closed and deadline null.
If there are several deadlines (early / regular / late), give the latest one that is still ahead. Never guess a date."""


def _chunks(text):
    out = []
    for ch in re.split(r"(?m)^Title: ", text)[1:]:
        url = (re.search(r"^URL: (\S+)", ch, re.M) or [None, ""])[1]
        out.append((url.strip(), "Title: " + ch[:1400]))
    return out


def _parse_date(s):
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _deadline_ok(d):
    """In the future (today counts) but not absurdly far: a hallucinated or misread year is dropped."""
    return d is not None and date.today() <= d <= date.today() + timedelta(days=550)


NOT_A_CALL = re.compile(r"volunteer|wolontariusz|ticket|bilet|accreditation|press pass|careers?|vacanc|job opening|newsletter|cookie", re.I)


def supports_deadline(evidence, dl):
    """A deadline is believed only when the quote the model gave actually contains that date (its year or day number) and is not about
    volunteers, tickets or jobs. Found by testing: Camerimage's volunteer recruitment was read as the film submission deadline."""
    if not evidence or dl is None or NOT_A_CALL.search(evidence):
        return False
    return str(dl.year) in evidence or re.search(r"(?<!\d)0?%d(?!\d)" % dl.day, evidence) is not None


PAID = re.compile(r"\d|\$|€|£|¥|usd|eur|chf|jpy|yen|membership|subscription|اشتراك|رسوم", re.I)
FREE = re.compile(r"free|no (entry |submission |application )?fee|without fee|waived|بدون رسوم|مجان", re.I)


def is_paid(fee):
    """Ahmad wants free calls only: a fee that names money or a membership, and does not also say free / no fee, is paid.
    "Not specified" or empty is unknown, not paid."""
    fee = str(fee or "")
    return bool(PAID.search(fee)) and not FREE.search(fee) and not re.search(r"not (specified|mentioned|stated)|unknown", fee, re.I)


JAPAN = re.compile(r"japan|tokyo|kyoto|osaka|hokkaido|okinawa|aomori|yamagata|hiroshima|nagoya|fukuoka|nikon|اليابان|طوكيو", re.I)
TRAVEL = re.compile(r"airfare|flight|travel (cost|expense|grant|support|allowance|stipend)|round.?trip|fully funded|تذاكر|سفر", re.I)


def fit_score(it):
    """0-100, decided in code: how well the opportunity fits a Jordanian cinematographer-photographer."""
    s = 40
    s += {"local": 25, "regional": 18, "international": 8}.get(it.get("scope"), 0)
    s += {"grant": 15, "fellowship": 12, "competition": 10, "festival": 8, "open_call": 12, "residency": 8, "tender": 12, "job": 10}.get(it.get("kind"), 0)
    if it.get("field") in ("film", "both"):
        s += 8
    fee = (it.get("fee") or "").lower()
    if not fee or FREE.search(fee):
        s += 8
    blob = " ".join(str(it.get(k) or "") for k in ("title", "organizer", "description", "eligibility", "prize", "url"))
    if JAPAN.search(blob):
        s += 15
    if TRAVEL.search(blob):
        s += 8
    if it.get("open_to_jordan") == "unknown":
        s -= 5
    d = _parse_date(it.get("deadline"))
    if d:
        left = (d - date.today()).days
        s += 10 if left <= 21 else 5 if left <= 60 else 0
    return max(5, min(99, s))


def _extract(model, field, scope, query, text):
    chunks = _chunks(text)[:10]
    if not chunks:
        return []
    snippets = "\n\n".join(f"[{i}] {c[1]}" for i, c in enumerate(chunks))
    try:
        out = local_ai.chat(model, EXTRACT_SYSTEM, f"Today is {date.today().isoformat()}.\n\nSNIPPETS:\n{snippets}")
    except Exception:
        return []
    items = []
    for x in out.get("items") or []:
        try:
            i = int(x.get("index"))
        except (TypeError, ValueError):
            continue
        if not 0 <= i < len(chunks):
            continue
        url, body = chunks[i]
        title, org = str(x.get("title") or "").strip(), str(x.get("organizer") or "").strip()
        if not url or len(title) < 6 or len(org) < 2 or org.lower().split()[0] not in body.lower():
            continue  # the organiser must be named in the text we read
        kind = str(x.get("kind") or "").lower()
        if kind not in KINDS or str(x.get("open_to_jordan")).lower() == "no" or is_paid(x.get("fee")):
            continue  # not open to Jordanians, or charges an entry / membership fee (free calls only)
        dl = _parse_date(x.get("deadline"))
        if x.get("deadline") and not _deadline_ok(dl):
            continue  # a stated deadline that is past or implausible: the call is closed or misread
        if dl is not None and not supports_deadline(x.get("evidence"), dl):
            dl = None  # the quote does not show that date: keep the opportunity, drop the unproven deadline
        f = str(x.get("field") or field).lower()
        it = {"title": title[:200], "organizer": org[:120], "kind": kind, "field": f if f in ("photo", "film", "both") else field,
              "scope": scope, "url": url, "deadline": dl.isoformat() if dl else None,
              "prize": str(x.get("prize") or "")[:160] or None, "fee": str(x.get("fee") or "")[:120] or None,
              "eligibility": str(x.get("eligibility") or "")[:200] or None, "description": str(x.get("description") or "")[:300] or None,
              "evidence": str(x.get("evidence") or "")[:300] or None, "open_to_jordan": str(x.get("open_to_jordan") or "unknown").lower(),
              "source": "radar"}
        it["fit"] = fit_score(it)
        items.append(it)
    return items


FOR9A = {  # for9a.com category → our kind (scholarships for students, courses and volunteering are not for Ahmad)
    "منح-مالية": "grant", "جوائز-ومسابقات": "competition", "زمالات": "fellowship", "برامج-تبادل-ثقافي-و-اقامات": "residency",
    "فعاليات-ومؤتمرات": "open_call",
}
RELEVANT = re.compile(r"تصوير|فوتوغراف|أفلام|افلام|فيلم|سينما|وثائقي|إخراج|اخراج|مخرج|صناع المحتوى|صناعة المحتوى|بصري|مرئي|رواة القصص|صحفي|إعلامي|اعلامي|"
                      r"film|photo|cinema|documentar|storytell|video|visual|journalis|\bmedia\b", re.I)
ARTIST = re.compile(r"فنان|فنون|فنية|ثقاف|إبداع|ابداع|artist|\barts?\b|cultur|creative", re.I)  # counts only for grants, residencies, fellowships
OFF = re.compile(r"أطفال|اطفال|للاطفال|لحضور|زيارة|رسم|أزياء|ازياء|معماري|بوستر|مقالات|شعر|رواية|كتّاب|الكتاب|خط عربي|موسيق|جامعة|احتضان|الشركات الناشئة|لليافعين|"
                 r"children|kids|poster|fashion|architect|poetry|novel|essay|universit|startup|incubat|rotary", re.I)
STUDENT = re.compile(r"ماجستير|دكتوراه|بكالوريوس|طلاب|طالب|الجامعي|مدرسي|master|phd|bachelor|undergrad|students?\b", re.I)
ARAB = {"jo", "sa", "ae", "qa", "kw", "bh", "om", "eg", "lb", "ps", "iq", "sy", "ma", "tn", "dz", "ly", "sd", "ye"}


FOR9A_Q = """query { opportunities(first: 50, page: PAGE, input: {type: EDU, landing_filter: {field: "all", funding: "all", nationality: "all",
  opportunityLocation: "all", subType: "all", type: "CAT"}}) { paginatorInfo { hasMorePages } data { url title deadline closed
  tags { keyword } organization { name } country { place { code } } } } }"""


def for9a(log=print, pages=6):
    """Open calls listed on for9a.com (grants, awards, fellowships, residencies, events) that fit a film director / photographer.
    Read from the site's own public data API (no model): closed or past calls are dropped, student scholarships too."""
    out, today = [], date.today()
    for cat, kind in FOR9A.items():
        for page in range(1, pages + 1):
            try:
                r = httpx.post("https://lara.for9a.com/graphql", timeout=30, json={"query": FOR9A_Q.replace("PAGE", str(page)).replace("CAT", cat)},
                               headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128 Safari/537.36",
                                        "Origin": "https://www.for9a.com", "Referer": "https://www.for9a.com/"})
                ops = r.json()["data"]["opportunities"]
            except Exception as e:
                log("radar: for9a failed:", cat, str(e)[:60])
                break
            for o in ops.get("data") or []:
                title = (o.get("title") or "").strip()
                tags = " ".join(t.get("keyword") or "" for t in o.get("tags") or [])
                org = ((o.get("organization") or {}).get("name") or "").strip()
                dl = _parse_date(o.get("deadline"))
                if o.get("closed") or (dl and dl < today) or not (RELEVANT.search(f"{title} {tags}") or kind in ("grant", "residency", "fellowship") and ARTIST.search(f"{title} {tags}")) \
                        or STUDENT.search(title) or OFF.search(title):
                    continue
                code = (((o.get("country") or {}).get("place") or {}).get("code") or "").lower()
                it = {"title": title[:200], "organizer": org[:120] or "for9a", "kind": kind,
                      "field": "film" if re.search(r"أفلام|افلام|فيلم|سينما|وثائقي|film|cinema|documentar", title + tags, re.I) else "both",
                      "scope": "local" if code == "jo" else "regional" if code in ARAB else "international", "url": o["url"],
                      "deadline": dl.isoformat() if dl else None, "prize": None, "fee": None, "eligibility": None,
                      "description": tags[:300] or None, "evidence": None, "source": "for9a"}
                it["fit"] = fit_score(it)
                out.append(it)
            if not (ops.get("paginatorInfo") or {}).get("hasMorePages"):
                break
    log(f"radar: for9a {len(out)} relevant open calls")
    return out


def scan(db, model, log=print, limit_queries=None):
    """Run the searches; return the NEW rows that were inserted (duplicates by url are ignored by the database)."""
    found, seen_urls = [], set()
    for it in for9a(log):
        if it["url"] not in seen_urls:
            seen_urls.add(it["url"])
            found.append(it)
    for n, (field, scope, q) in enumerate(QUERIES):
        if limit_queries and n >= limit_queries:
            break
        try:
            text = local_ai._search(q.format(y=Y), n=8)
        except local_ai.ExaLimit:
            log("radar: search limit reached, will continue next time")
            break
        except Exception as e:
            log("radar: search failed:", str(e)[:80])
            continue
        for it in _extract(model, field, scope, q, text):
            if it["url"] not in seen_urls:
                seen_urls.add(it["url"])
                found.append(it)
    if not found:
        return []
    rows = [{k: v for k, v in it.items() if k != "open_to_jordan"} for it in found]
    new = db.req("POST", "opportunities", {"on_conflict": "url"}, rows, prefer="resolution=ignore-duplicates,return=representation") or []
    log(f"radar: {len(found)} candidates, {len(new)} new")
    return new


# ---------------- Paid project work (/jobs) ----------------
# Commissions, crew calls and freelancer registration pages for a DOP / director / photographer: Gulf first, then NGOs and documentaries.
WORK_QUERIES = [
    ("regional", "freelance crew registration page film production company Riyadh OR Jeddah director of photography"),
    ("regional", "join our freelance roster production company Dubai OR Abu Dhabi cinematographer videographer"),
    ("regional", "film production company Doha Qatar freelancers register crew cameraman"),
    ("regional", "production company Kuwait OR Bahrain OR Oman freelance videographer photographer join our network"),
    ("regional", "looking for freelance DOP OR cinematographer shoot Saudi Arabia {m}"),
    ("regional", "looking for freelance videographer OR DOP shoot Dubai OR Abu Dhabi {m}"),
    ("regional", "looking for freelance cameraman OR filmmaker Doha OR Kuwait OR Muscat OR Manama {m}"),
    ("regional", "مطلوب مدير تصوير فريلانسر مشروع الرياض أو جدة {y}"),
    ("regional", "مطلوب مصور فيديو فريلانس مشروع دبي أو الدوحة أو الكويت {y}"),
    ("regional", "سجل معنا مصورين مستقلين شركة إنتاج أفلام الخليج انضم إلى طاقم التصوير"),
    ("regional", "consultancy documentary film video production NGO Middle East terms of reference {m}"),
    ("local", "consultancy videographer photographer NGO Jordan terms of reference {m}"),
    ("international", "call for local filmmakers network Middle East freelance documentary camera assignments"),
    ("international", "documentary production seeking cinematographer Middle East paid {m}"),
]
WORK_SYSTEM = """You read web search snippets for a freelance director of photography / director / photographer who lives in Jordan, travels for projects,
and has no registered company. Keep ONLY: (a) "project": a paid freelance project, commission, consultancy or tender for filming, directing or photography that
is open now; (b) "crew": a company page that invites freelance film / photo crew to register or send their work.
Return JSON only: {"items":[{"index":<snippet number>,"kind":"project|crew","title":"","organizer":"","place":"country or city","pay":"","deadline":"YYYY-MM-DD or null",
"eligibility":"one short line, include any residence, visa, nationality, gender or company-licence condition","evidence":"a short EXACT quote from the snippet that shows
the invitation or the call"}]}
Skip: full-time or part-time staff jobs, internships, unpaid work, competitions, festivals, grants, courses, freelancers advertising themselves, companies that only sell
their services, and lists or directories of companies. "organizer" must be named in the snippet. Never guess."""
STAFF = re.compile(r"full.?time|permanent|monthly salary|annual leave|intern\b|internship|volunteer|unpaid|دوام كامل|راتب شهري|متطوع", re.I)
INVITES = re.compile(r"freelanc|crew|roster|network|talent|join|register|apply|send|hiring|looking for|wanted|consultan|tender|proposal|quotation|request|فريلانس|مستقل|سجل|انضم|مطلوب|عطاء|استشار|أرسل|قدم", re.I)
LOCAL_ONLY = re.compile(r"\b(based in|resident|residing|must be in|valid visa|work permit|own visa|nationals? only)\b|مقيم|إقامة", re.I)
GULF = re.compile(r"\.(?:sa|ae|qa|com\.kw|com\.om|com\.bh)(?:/|$)|saudi|riyadh|jeddah|ksa|uae|emirates|dubai|abu dhabi|sharjah|qatar|doha|kuwait|oman|muscat|bahrain|manama|السعودية|الرياض|جدة|الإمارات|دبي|قطر|الدوحة|الكويت|عمان|البحرين", re.I)


def work_items(raw, chunks, scope, today=None):
    """Code decides what the model may keep: quote and organiser must be in the text, no staff jobs, no old undated project calls."""
    today, out = today or date.today(), []
    flat = lambda s: re.sub(r"\W+", " ", str(s or "")).strip().lower()
    for x in raw or []:
        try:
            i = int(x.get("index"))
        except (TypeError, ValueError, AttributeError):
            continue
        if not 0 <= i < len(chunks):
            continue
        url, body = chunks[i]
        title, org, quote, crew = str(x.get("title") or "").strip(), str(x.get("organizer") or "").strip(), str(x.get("evidence") or "").strip(), x.get("kind") == "crew"
        if x.get("kind") not in ("project", "crew") or not url or len(title) < 4 or len(org) < 2 or len(quote) < 12:
            continue
        if flat(quote) not in flat(body) or flat(org) not in flat(body + " " + url) or not INVITES.search(quote):
            continue
        if STAFF.search(f"{title} {quote} {x.get('eligibility') or ''}"):
            continue
        dl = _parse_date(x.get("deadline"))
        if dl and dl < today:
            continue
        pub = _parse_date((re.search(r"(?m)^Published: (\S+)", body) or [None, ""])[1])
        if not crew and not dl and not (pub and (today - pub).days <= 45):
            continue  # a project call with no closing date must at least be recent
        place, elig = str(x.get("place") or "")[:60], str(x.get("eligibility") or "")[:160]
        fit = 60 + (15 if GULF.search(f"{place} {title} {url}") else 0) + (10 if not crew else 5) - (20 if LOCAL_ONLY.search(f"{elig} {quote}") else 0)
        out.append({"title": title[:200], "organizer": org[:120], "kind": "crew" if crew else "job", "field": "both", "scope": scope, "url": url,
                    "deadline": dl.isoformat() if dl else None, "prize": str(x.get("pay") or "")[:160] or None, "eligibility": elig or None,
                    "description": place or None, "evidence": quote[:300], "fit": fit, "source": "work", "last_checked": today.isoformat()})
    return out


def scan_work(model, log=print):
    """Search for paid project calls and crew registration pages. Returns (rows, searches that failed)."""
    from concurrent.futures import ThreadPoolExecutor

    def one(job):
        scope, q = job
        try:
            chunks = _chunks(local_ai._search(q.format(y=Y, m=date.today().strftime("%B %Y")), n=8))[:8]
            if not chunks:
                return []
            snippets = "\n\n".join(f"[{i}] {c[1]}" for i, c in enumerate(chunks))
            out = local_ai.chat(model, WORK_SYSTEM, f"Today is {date.today().isoformat()}.\n\nSNIPPETS:\n{snippets}")
            return work_items(out.get("items"), chunks, scope)
        except Exception as e:
            log("work search failed:", q[:50], type(e).__name__, str(e)[:80])
            return None
    with ThreadPoolExecutor(3) as pool:
        res = list(pool.map(one, WORK_QUERIES))
    rows = {}
    for it in (x for r in res if r for x in r):
        rows.setdefault(it["url"], it)
    return sorted(rows.values(), key=lambda r: -r["fit"]), sum(r is None for r in res)


def _page_text(url):
    r = httpx.get(url, timeout=25, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128 Safari/537.36"})
    if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
        return ""
    h = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer)[^>]*>.*?</\1>", " ", r.text[:600_000])
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def refresh(db, model, log=print, max_pages=3):
    """Read the official pages of seeded / unchecked programmes and fill in the current deadline (oldest check first)."""
    cutoff = (date.today() - timedelta(days=10)).isoformat()
    rows = db.get("opportunities", select="*", source="eq.seed", status="neq.skip",
                  **{"or": f"(last_checked.is.null,last_checked.lt.{cutoff})"}, order="last_checked.nullsfirst", limit=str(max_pages))
    done = 0
    for r in rows:
        patch = {"last_checked": date.today().isoformat()}
        try:
            text = _page_text(r["url"])
            if len(text) > 300:
                out = local_ai.chat(model, PAGE_SYSTEM, f"Today is {date.today().isoformat()}.\nProgramme: {r['title']}\nPAGE TEXT:\n{text[:7000]}")
                st, dl = str(out.get("status") or "unknown").lower(), _parse_date(out.get("deadline"))
                if st in ("open", "upcoming") and _deadline_ok(dl) and supports_deadline(out.get("evidence"), dl):
                    patch.update(deadline=dl.isoformat())
                elif st == "closed":
                    patch.update(deadline=None, notes=((r.get("notes") or "") + " [الدورة الحالية مغلقة حسب الصفحة]").strip())
                for k in ("prize", "fee", "eligibility"):
                    if out.get(k):
                        patch[k] = str(out[k])[:200]
                if is_paid(out.get("fee")) and r.get("status") == "new":
                    patch.update(status="skip", notes=((r.get("notes") or "") + " [مدفوعة: أُخفيت تلقائياً]").strip())
                if out.get("evidence") and "deadline" in patch:
                    patch["evidence"] = str(out["evidence"])[:300]
                patch["fit"] = fit_score({**r, **patch})
                done += 1
        except Exception as e:
            log("radar: page check failed:", r["title"][:40], str(e)[:60])
        db.patch("opportunities", {"id": r["id"]}, patch)
    return done


def digest(new, limit=8):
    """Telegram text for the new finds, best fit first."""
    if not new:
        return None
    new = sorted(new, key=lambda r: -(r.get("fit") or 0))[:limit]
    lines = ["🏆 فرص جديدة في الرادار:"]
    for r in new:
        dl = f" — تُغلق {r['deadline']}" if r.get("deadline") else ""
        lines.append(f"• {r['title']} ({r.get('organizer') or ''}){dl}\n  {r['url']}")
    lines.append("افتح تبويب 🏆 في الموقع للتفاصيل والحفظ.")
    return "\n".join(lines)
