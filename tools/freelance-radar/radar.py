"""Freelance film radar: UNDP + DARPE + ReliefWeb -> one Arabic page. Reads public pages only; never applies or sends.

Run: python tools/freelance-radar/radar.py [--open]     Output: docs/private/radar/index.html (gitignored)
"""
import html, json, re, sys, urllib.error, urllib.parse, urllib.request, webbrowser
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "private" / "radar"
CACHE = OUT / "cache.json"
DARPE_Q = ["videographer", "video production", "documentary", "audiovisual", "photography", "multimedia", "film", "storytelling"]
RELIEF_Q = ["videographer", "photographer", "filmmaker", "documentary", "video production", "multimedia consultant"]
TITLE = re.compile(r"video|film|documentar|photo|audio.?visual|multimedia|media prod|storytell|cinemat|camera|visual content|تصوير|فيديو|فيلم|أفلام|مصور|audiovisuel|vidéo", re.I)
NOT_FILM = re.compile(r"photocop|photovolt|video.?conferenc|surveillance|cctv|security camera|video wall|supply of|purchase of|equipment|photo.?voltaic", re.I)
LOCAL = re.compile(
    r"(national consultant|nationals? only|"
    r"(?:must|should|is|are|be) (?:be )?(?:based|located|resident|residing) in|"
    r"local(?:ly)?[- ](?:based|registered|hire)|(?:registered|licensed) in |"
    r"right to work in|work permit|legally able to|residency in|valid residency|"
    r"مقيم|يحمل الجنسية|مسجلة في)", re.I)
COMPANY = re.compile(r"(company registration|registration certificate|commercial regist|certificate of (?:registration|incorporation)|legally registered|سجل تجاري|شهادة تسجيل)", re.I)
STAFF = re.compile(r"(full[- ]time|fixed[- ]term|monthly salary|annual leave|social security|دوام كامل)", re.I)
FREE = re.compile(r"(consultan|freelanc|service contract|service provider|framework agreement|individual contract|independent contractor|\brf[pq]\b|request for (?:quotation|proposal)|call for proposal|tender|\beoi\b|expression of interest|استشار|عطاء)", re.I)


class Blocked(Exception):
    """The site asks for a human check. Skip it and say so."""


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            if r.status == 202:  # ReliefWeb's bot check: respected, never worked around
                raise Blocked()
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 403:  # DARPE's bot check
            raise Blocked() from None
        raise


def text(s):
    s = re.sub(r"(?s)<(script|style).*?</\1>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def day(s):
    m = re.search(r"(\d{1,2}) (\w{3})\w* (20\d\d)", s or "")
    try:
        return datetime.strptime(" ".join(m.groups()), "%d %b %Y").date().isoformat() if m else ""
    except ValueError:
        return ""


def parse_darpe(url, page):
    t = text(page)
    t = t[max(0, t.find("Details Title:")):]

    def field(name, *ends):
        m = re.search(name + r": ?(.*?) (?:" + "|".join(ends) + "):", t)
        return m.group(1).strip()[:200] if m else ""

    status = re.search(r"Status: ?(Accepting|Open|Closed|\w+)", t)
    posted = re.search(r"Post Date:? (\d+ \w+ \d{4})", t)
    return dict(url=url, source="DARPE", title=field("Title", "Type"), type=field("Type", "Donor", "Status"),
                org=field("Donor", "Status"), deadline=day(field("Deadline", "Duration", "Locations", "Budget", "Value")),
                place=field("Locations", "Sectors", "Type of"), posted=day(posted.group(1) if posted else ""),
                closed=bool(status and status.group(1).lower().startswith("clos")), body=t[:9000])


def parse_relief(xml):
    for it in ET.fromstring(xml).iter("item"):
        raw = it.findtext("description") or ""
        t = text(raw)
        tag = lambda c: text((re.search(r'<div class="' + c + r'">(.*?)</div>', raw, re.S) or [0, ""])[1]).split(":", 1)[-1].strip()
        try:
            posted = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
        except (TypeError, ValueError):
            posted = ""
        yield dict(url=it.findtext("link"), source="ReliefWeb", title=it.findtext("title") or "", type="",
                   org=tag("tag source"), place=tag("tag country"), deadline=day(tag("date closing")),
                   posted=posted, closed=False, body=t[:9000])


def parse_undp(page):
    """UNDP's public notice list (one page, all offices). Titles, deadline and process type come from the table itself."""
    for u, r in re.findall(r'(?s)<a href="(view_\w+\.cfm\?[^"]+)" class="vacanciesTableLink[^>]*>(.*?)</a>', page):
        f = {text(k): text(v) for k, v in re.findall(r'(?s)cell__label">(.*?)</div>\s*<span>(.*?)</span>', r)}
        iso = lambda s: day(re.sub(r"(\d+)-(\w{3})-(\d\d)\b", r"\1 \2 20\3", s or ""))
        proc = f.get("Process", "")
        yield dict(url="https://procurement-notices.undp.org/" + html.unescape(u), source="UNDP", title=f.get("Title", ""),
                   type="Individual contractor" if proc.startswith("IC") else proc, org="UNDP",
                   place=f.get("UNDP Office/Country", "").split("/")[-1].strip().title(), deadline=iso(f.get("Deadline")),
                   posted=iso(f.get("Posted")), closed=False, body=proc)


def judge(x, today):
    """(group, reasons). Groups: good, check, unlikely, None = drop."""
    if x["closed"] or not TITLE.search(x["title"]) or NOT_FILM.search(x["title"]):
        return None, []
    if x["deadline"] and x["deadline"] < today.isoformat():
        return None, []
    why, group = [], "check"
    blob = x["title"] + " " + x["body"]
    individual = "individual" in x["type"].lower()
    if individual:
        why.append("مفتوح للأفراد"); group = "good"
    elif x["type"]:
        why.append("غير مذكور أنه للأفراد")
    if x["source"] == "ReliefWeb":
        if STAFF.search(blob) and not FREE.search(blob):
            why.append("يبدو وظيفة لا مشروعاً"); group = "unlikely"
        elif FREE.search(blob):
            why.append("عقد خدمة أو استشارة")
    if x["source"] == "UNDP":  # only the title is read here, the conditions are in the attached papers
        why.append("اقرأ الشروط في ملفات الإعلان"); group = "check"
        if re.search(r"\b(national|local) (consultant|expert|audio)|\bnational\b", x["title"], re.I):
            why.append("لمواطني البلد غالباً"); group = "unlikely"
    m = LOCAL.search(blob)
    if m and "jordan" not in x["place"].lower():
        cut = blob[max(0, m.start() - 50):m.end() + 60].strip()
        why.append("قد يشترط الإقامة: «…" + cut + "…»"); group = "unlikely"
    if COMPANY.search(blob):
        why.append("يطلب أوراق شركة"); group = "check" if group == "good" else group
    if "jordan" in x["place"].lower():
        why.append("في الأردن")
    if not x["deadline"]:
        why.append("الموعد غير واضح"); group = "check" if group == "good" else group
    elif (date.fromisoformat(x["deadline"]) - today).days < 3:
        why.append("باقي أقل من 3 أيام"); group = "check" if group == "good" else group
    return group, why


def page(groups, new, errors, today):
    e = html.escape
    names = [("good", "مناسبة، ابدأ بها"), ("check", "افحص الشروط"), ("unlikely", "غالباً لا تناسب")]
    parts = []
    for key, label in names:
        rows = groups[key]
        parts.append(f"<h2>{label} <span>{len(rows)}</span></h2>")
        for x, why in rows:
            left = f"{(date.fromisoformat(x['deadline']) - today).days} يوم" if x["deadline"] else "؟"
            tag = '<b class="new">جديد</b> ' if x["url"] in new else ""
            parts.append(f'<article>{tag}<a href="{e(x["url"], True)}" target="_blank" rel="noopener"><bdi>{e(x["title"])}</bdi></a>'
                         f'<p><bdi>{e(x["org"])}</bdi> · <bdi>{e(x["place"])}</bdi> · {x["source"]} · يُغلق {x["deadline"] or "؟"} (باقي {left})</p>'
                         f'<p class="why">{e("، ".join(why))}</p></article>')
        if not rows:
            parts.append("<p class='why'>لا شيء اليوم.</p>")
    warn = f'<p class="err">مصادر لم تُفتح: {e("، ".join(errors))}. القائمة ناقصة.</p>' if errors else ""
    manual = " · ".join(f'<a href="{u}" target="_blank" rel="noopener">{n}</a>' for n, u in [
        ("UNGM (ابحث video ثم documentary)", "https://www.ungm.org/Public/Notice"),
        ("Daleel Madani", "https://daleel-madani.org/calls-for-proposals"),
        ("NCCI العراق", "https://www.ncciraq.org/en/")])
    return f"""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>رادار المشاريع</title><style>body{{font:17px/1.7 Tahoma,sans-serif;max-width:820px;margin:32px auto;padding:0 18px;background:#fbfaf7;color:#22211e}}
h1{{font-size:26px;margin:0}}h2{{font-size:20px;margin:34px 0 8px}}h2 span{{color:#77736a;font-weight:400}}article{{border-top:1px solid #dedad0;padding:12px 0}}
a{{color:#0b5a50}}article a{{font-weight:700}}p{{margin:2px 0}}.why{{color:#66625a;font-size:15px}}.new{{background:#0b5a50;color:#fff;font-size:13px;padding:1px 8px;border-radius:4px}}
.err{{background:#fbe9e4;color:#8a2a12;padding:8px 12px;border-radius:6px}}</style>
<h1>رادار المشاريع</h1><p class="why">{datetime.now():%Y-%m-%d %H:%M} · الفرز آلي، افتح الإعلان واقرأ الشروط قبل التقديم.</p>{warn}
{''.join(parts)}<h2>تُفتح يدوياً مرة أسبوعياً</h2><p>{manual}</p></html>"""


def collect():
    """Scan all sources. Returns (groups, new urls, errors, number scanned) and refreshes the local page."""
    today = date.today()
    OUT.mkdir(parents=True, exist_ok=True)
    first = not CACHE.exists()
    cache = {} if first else json.loads(CACHE.read_text(encoding="utf-8"))
    done, seen = cache.setdefault("closed", {}), set(cache.setdefault("seen", []))
    errors, items = [], {}

    def safe(label, fn, *a):
        try:
            return fn(*a)
        except Exception as ex:  # one dead page must not hide the rest, but it must be reported
            errors.append(f"{label} ({type(ex).__name__})")
            return None

    with ThreadPoolExecutor(3) as pool:
        undp = pool.submit(safe, "UNDP", lambda: list(parse_undp(get("https://procurement-notices.undp.org/search.cfm"))))
        d = [pool.submit(safe, f"DARPE {q}", get, "https://darpe.me/?s=" + urllib.parse.quote(q)) for q in DARPE_Q]
        r = [pool.submit(safe, f"ReliefWeb {q}", lambda q: list(parse_relief(get(
            "https://reliefweb.int/jobs/rss.xml?search=" + urllib.parse.quote(q)))), q) for q in RELIEF_Q]
        links = set()
        for f in d:
            found = set(re.findall(r'href="(https://darpe\.me/darpe-entries/[^"#?]+)"', f.result() or ""))
            links |= found
        if not links and not any(x.startswith("DARPE") for x in errors):
            errors.append("DARPE: لا نتائج، ربما تغيّر شكل الموقع")
        rows = undp.result()
        if rows == []:
            errors.append("UNDP: لا نتائج، ربما تغيّر شكل الموقع")
        for f in r:
            items.update({x["url"]: x for x in f.result() or []})
        items.update({x["url"]: x for x in rows or []})
        todo = sorted(links - set(done))
        for x in pool.map(lambda u: safe("DARPE صفحة", lambda: parse_darpe(u, get(u))), todo):
            if not x:
                continue
            if not x["title"]:
                errors.append("DARPE: صفحة لم تُقرأ")
                continue
            if x["closed"] or (x["deadline"] and x["deadline"] < today.isoformat()):
                done[x["url"]] = x["deadline"]  # closed entries are not fetched again
            items[x["url"]] = x

    groups = {"good": [], "check": [], "unlikely": []}
    for x in items.values():
        g, why = judge(x, today)
        if g:
            groups[g].append((x, why))
    for rows in groups.values():
        rows.sort(key=lambda r: r[0]["deadline"] or "9999")
    if not items:  # every source failed: keep yesterday's page instead of replacing it with an empty one
        return groups, set(), sorted(set(errors)) or ["لا نتائج"], 0
    shown = {x["url"] for rows in groups.values() for x, _ in rows}
    new = set() if first else shown - seen
    (OUT / "index.html").write_text(page(groups, new, sorted(set(errors)), today), encoding="utf-8")
    cache["seen"] = sorted(seen | shown)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    return groups, new, sorted(set(errors)), len(items)


GULF = ("saudi", "emirates", "qatar", "kuwait", "oman", "bahrain", "uae", "ksa")


def db_rows(groups):
    """Rows for the site's opportunities table (only what is worth opening)."""
    rows = []
    for g, fit in (("good", 90), ("check", 70)):
        for x, why in groups[g]:
            place = x["place"].lower()
            rows.append({"title": x["title"][:200], "organizer": (x["org"] or x["source"])[:120],
                         "kind": "tender" if x["source"] in ("DARPE", "UNDP") else "job", "field": "both",
                         "scope": "local" if "jordan" in place else "regional", "url": x["url"], "deadline": x["deadline"] or None,
                         "eligibility": "، ".join(why)[:200] or None, "description": f"{x['source']}: {x['place']}"[:300],
                         "fit": min(99, fit + (5 if any(k in place for k in GULF + ("jordan",)) else 0)),
                         "source": "freelance", "last_checked": date.today().isoformat()})
    return rows


def main():
    groups, new, errors, n = collect()
    print(f"scanned {n} | good {len(groups['good'])} | check {len(groups['check'])} | unlikely {len(groups['unlikely'])} | new {len(new)} | errors {len(errors)}")
    for e in errors[:3]:
        print("  error:", e)
    if "--open" in sys.argv:
        webbrowser.open((OUT / "index.html").as_uri())
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
