"""Greater Amman Municipality partners: dedupe against the dashboard, hunt missing emails, add as leads. Sends nothing.
  python gam_import.py            hunt + write
  python gam_import.py --dry      dedupe only
"""
import csv
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import agent
import find_emails as fe

HERE = Path(__file__).parent
SRC = HERE.parent.parent / "outreach" / "gam-partners-2026-12-07.txt"
OUT = SRC.with_suffix(".csv")
CACHE = HERE / "gam_import.json"
BAD_LOCAL = re.compile(r"(rfq|tenders?|procurement|supply|vendors?|jobs?|careers?|recruit\w*|hr|donat\w*|billing|finance|accounts?|privacy|legal|complaints?)\b")


def domain(url):
    d = fe.domain_of(url)
    return "" if fe.PLATFORM.search(d) else d


FALSE_MATCH = {"مطعم ومشاوي يا مال الشام", "Habitat for Humanity Jordan", "Economic & social council of Jordan", "Nour Al Barakah",
               "شاورما هنية", "جمعية جسر الحياة الخيرية", "Environment Department", "Cyprus EMBASSY , AMMAN", "غرفة تجارة عجلون"}


def existing(rows, r):
    """Same organisation already in the dashboard: by own domain (with a path-less site) or by every distinctive name word."""
    d = domain(r["website"])
    shared = d.endswith((".org", ".int")) and d.split(".")[0] in {"unesco", "unep", "ilo", "unido", "worldbank", "fao", "unicef", "undp"}
    names = [n for n in re.split(r"[()/|]| - ", r["name"]) if len(n.strip()) > 2]
    for x in rows:
        if (x.get("name") or "").strip() in FALSE_MATCH:
            continue
        if d and not shared and domain(x.get("website")) == d:
            return x
        have = (x.get("name") or "").lower()
        for n in names:
            t = fe.name_tokens(n)
            if t and all(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", have) for w in t) and len(" ".join(t)) > 3 \
                    and len(fe.name_tokens(have)) <= len(t) + 1:
                return x
    return None


def main():
    rows, off = [], 0
    while True:
        page = agent.db.get("leads", select="id,name,email,website,status,kind,deleted_at", limit="1000", offset=str(off))
        rows += page
        off += 1000
        if len(page) < 1000:
            break
    items = [dict(zip(("name", "kind", "website", "relation"), line.split("|")))
             for line in SRC.read_text(encoding="utf-8").splitlines() if line.strip()]
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    dnc = json.dumps(agent.STATE.get("do_not_contact") or [], ensure_ascii=False).lower()

    def one(r):
        x = existing(rows, r)
        if x:
            r.update(lead_status=x["status"], email=x.get("email") or "", matched=x["name"])
            if x["status"] != "new" or x.get("email") or x.get("deleted_at"):
                return r
        if "--dry" in sys.argv:
            return r
        v = cache.get(r["name"])
        if v is None:
            try:
                v = fe.hunt({"name": r["name"], "kind": r["kind"], "city": "Amman", "website": r["website"]})
            except Exception as e:
                fe.log("FAILED", r["name"], str(e)[:80])
                return r
            v.pop("candidates", None)
            with fe._lock:
                cache[r["name"]] = v
                CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        e = v.get("email") or ""
        if e and v.get("confidence") in ("high", "medium") and not BAD_LOCAL.match(e.split("@")[0]) \
                and not e.endswith(".gov.jo") and e not in dnc:
            r["email"] = e
            r["confidence"] = v["confidence"]
        fe.log(r["name"][:45], "→", r.get("email") or "-")
        return r

    with ThreadPoolExecutor(3) as pool:
        items = list(pool.map(one, items))

    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, ["name", "kind", "website", "relation", "email", "confidence", "lead_status", "matched"], extrasaction="ignore")
        w.writeheader()
        w.writerows(items)
    if "--dry" in sys.argv:
        print("matched:", [(r["name"], r["matched"], r["lead_status"]) for r in items if r.get("matched")])
        return

    res = {"inserted": 0, "merged": 0, "skipped": 0}
    for r in items:
        about = f"ورد في صفحة أمانة عمّان الكبرى: {r['relation']}"
        if r.get("matched"):
            x = existing(rows, r)
            if x and not x.get("email") and r.get("email") and x["status"] == "new" and not x.get("deleted_at"):
                agent.db.patch("leads", {"id": x["id"]}, {"email": r["email"]})
                res["merged"] += 1
            else:
                res["skipped"] += 1
            continue
        row = {"name": r["name"], "kind": r["kind"], "city": "Amman", "email": r.get("email") or None,
               "website": r["website"] or None, "about": about, "category": "شريك أمانة عمّان", "source": "gam-facebook"}
        try:
            x = agent.db.req("POST", "rpc/ingest_leads", None, {"rows": [row]})
            res["inserted"] += x["inserted"]
            res["merged"] += x["merged"]
        except RuntimeError as err:
            fe.log("not added", r["name"], str(err)[:120])
            res["skipped"] += 1
    print(len(items), "entities,", sum(1 for r in items if r.get("email")), "with email,", res)


if __name__ == "__main__":
    main()
