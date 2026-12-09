"""Build the competitor pool from the old system's leads (leads-snapshot.json): sector-tag, rank, keep new leads only."""
import json, re, pathlib
here = pathlib.Path(__file__).parent
d = json.load(open(here / "leads-snapshot.json", encoding="utf-8"))
SECT = {
 "cafe": r"coffee|caf[eé]|قهو|كوفي|بن |roast|محمص|espresso|brew|dessert|حلوي|sweet|bakery|مخبز|crepe|waffle",
 "shawarma": r"shawarma|shawerma|shawirma|شاورم|فلافل|falafel|grill|مشاو|burger|برجر|chicken|broast|دجاج|فروج",
 "breakfast_levant": r"breakfast|فطور|حمص|فول|hummus|ful\b|مندي|mandi|kebab|كباب|levant|شام|مطعم|restaurant|مأكولات|مائدة|dine",
 "jewelry": r"jewel|gold|مجوهر|ذهب|الماس|diamond|silver|فضة|watch|ساع",
}
rows = []
for x in d:
    if x["status"] != "new" or x["kind"] not in ("restaurant", "brand", "other"):
        continue
    t = " ".join(str(x.get(k) or "") for k in ("name", "category", "notes"))
    tags = [s for s, r in SECT.items() if re.search(r, t, re.I)]
    if not tags:
        continue
    sc = 0
    sc += 3 if x.get("website") and not re.search(r"facebook|instagram|linktr|business\.site|google", x["website"]) else 0
    sc += 2 if x.get("instagram") else 0
    sc += 1 if x.get("facebook") else 0
    sc += 2 if (x.get("rating") or 0) >= 4.3 else 0
    sc += 1 if x.get("phone") else 0
    sc += 3 if x.get("email") and "linktr.ee" not in x["email"] else 0
    x["tags"], x["score"] = tags, sc
    rows.append(x)
rows.sort(key=lambda x: -x["score"])
json.dump(rows, open(here / "pool.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
import collections
print(len(rows), collections.Counter(t for x in rows for t in x["tags"]))
print(sum(1 for x in rows if x.get("email")), "have email;", sum(1 for x in rows if not x.get("email") and (x.get("website") or x.get("instagram") or x.get("facebook"))), "no email but a channel")
for x in rows[:25]:
    print(x["score"], x["name"], x["city"], x["tags"], x.get("email"), x.get("website"))
