"""Find published emails for the old-system competitor pool (no DB writes). Output: pool-emails.json (resumable).
  python hunt_pool.py [N]   hunt the top-N no-email pool leads that have a website or social page."""
import sys, json, re, pathlib, threading
from concurrent.futures import ThreadPoolExecutor
here = pathlib.Path(__file__).parent
sys.path.insert(0, str(here.parent.parent / "tools" / "agent"))
import find_emails as F
N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
OUT = here / "pool-emails.json"
EXCLUDE = re.compile(r"arafa|عرفة|astrolabe|أسطرلاب|اسطرلاب|em sherif|أم شريف|khan ?zaid|خان زيد|tabarak|تبارك|talabat|hotel|فندق", re.I)
contacted = json.load(open(here / "already-contacted.json", encoding="utf-8"))
pool = json.load(open(here / "pool.json", encoding="utf-8"))
rep = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
todo = [x for x in pool if not x.get("email") and (x.get("website") or x.get("instagram") or x.get("facebook"))
        and not EXCLUDE.search(x["name"]) and x["id"] not in rep and x["name"] not in contacted["names"]][:N]
lock = threading.Lock()
def one(L):
    try:
        v = F.hunt(L)
    except Exception as e:
        v = {"email": "", "confidence": "error", "why": str(e)[:100]}
    v.update(name=L["name"], city=L.get("city"), tags=L["tags"], website=L.get("website"), instagram=L.get("instagram"), facebook=L.get("facebook"))
    with lock:
        rep[L["id"]] = v
        OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(L["name"][:40], "->", v.get("email") or "-", v.get("confidence"), flush=True)
with ThreadPoolExecutor(3) as p:
    list(p.map(one, todo))
print("done", len(todo))
