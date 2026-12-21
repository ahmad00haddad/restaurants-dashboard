import { useEffect, useState } from "react";
import { useLead, useLeadActions } from "@/hooks/useLeads";
import { useToast } from "@/hooks/useToast";
import { KIND_LABEL, type Lead } from "@/lib/leads";
import type { QueueItem, QueueType } from "@/lib/todayQueue";

const LABEL: Record<QueueType, string> = {
  reply: "💬 ردّ ينتظر جوابك",
  closing: "⚠️ فرصة تُغلق قريباً",
  draft: "📤 رسالة تنتظر موافقتك",
  followup: "↩️ متابعة حان موعدها",
  next: "🤝 خطوة تالية",
};
const day = (plus = 0) => new Date(Date.now() + plus * 864e5).toLocaleDateString("en-CA");
const laterKey = () => `faii-later-${day()}`;
const readLater = (): string[] => {
  try { return JSON.parse(localStorage.getItem(laterKey()) ?? "[]"); } catch { return []; }
};

/** Shown as one counted row each, reviewed one by one: hundreds of names in a list is the clutter this screen replaces. */
const GROUPS: Partial<Record<QueueType, string>> = {
  draft: "📤 رسائل تنتظر موافقتك",
  followup: "↩️ متابعات حان موعدها",
  next: "🤝 خطوات تالية",
};

export function TodayQueue({ items, onOpen, onDone }: { items: QueueItem[]; onOpen: (leadId: string) => void; onDone: (lead: Lead) => void }) {
  const [later, setLater] = useState<string[]>([]);
  const [picked, setPicked] = useState<{ key?: string; type?: QueueType }>({});
  useEffect(() => setLater(readLater()), []);
  const act = useLeadActions();
  const toast = useToast();
  const open = items.filter((i) => !later.includes(i.key));
  const hero = open.find((i) => i.key === picked.key) ?? open.find((i) => i.type === picked.type) ?? open[0];

  const postpone = (i: QueueItem) => {
    if (i.type === "followup" || i.type === "next") {
      act.update(i.lead.id, { next_action_at: day(1) }).catch((e) => toast.push((e as Error).message, "error"));
    }
    const next = [...readLater(), i.key];
    localStorage.setItem(laterKey(), JSON.stringify(next));
    setLater(next);
  };

  if (!hero) return <p className="p-10 text-center text-muted-foreground">✨ لا شيء ينتظرك الآن.</p>;
  const singles = open.filter((i) => !GROUPS[i.type] && i.key !== hero.key);
  const groups = (Object.keys(GROUPS) as QueueType[]).map((type) => ({ type, n: open.filter((i) => i.type === type).length })).filter((g) => g.n);
  const row = "flex w-full items-center justify-between gap-3 p-3 text-start text-sm hover:bg-muted";
  return (
    <div className="mx-auto w-full max-w-2xl p-4 space-y-3">
      <Hero key={`${hero.key}:${hero.draft?.id ?? ""}`} item={hero} onOpen={onOpen} onLater={() => postpone(hero)} onDone={onDone} />
      {(singles.length > 0 || groups.length > 0) && (
        <div className="rounded-xl border border-border divide-y divide-border">
          {singles.map((i) => (
            <button key={i.key} onClick={() => setPicked({ key: i.key })} className={row}>
              <span className="font-medium">{i.lead.name}</span>
              <span className="shrink-0 text-xs text-muted-foreground">{LABEL[i.type]}</span>
            </button>
          ))}
          {groups.map((g) => (
            <button key={g.type} onClick={() => setPicked({ type: g.type })} className={row}>
              <span>{GROUPS[g.type]}</span>
              <span className="shrink-0 text-xs text-muted-foreground">{g.n} · واحدة واحدة</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Hero({ item, onOpen, onLater, onDone }: { item: QueueItem; onOpen: (id: string) => void; onLater: () => void; onDone: (lead: Lead) => void }) {
  const { lead, draft, type } = item;
  const act = useLeadActions();
  const toast = useToast();
  const { data } = useLead(type === "reply" ? lead.id : null);
  const theirs = data?.msgs.filter((m) => m.direction === "in").at(-1)?.body;
  // Follow the agent / Telegram edits until he types here; only typed text is written back (same rule as Approvals).
  const [body, setBody] = useState(draft?.body ?? "");
  const [subject, setSubject] = useState(draft?.subject ?? "");
  const [touched, setTouched] = useState(false);
  useEffect(() => { if (!touched) { setBody(draft?.body ?? ""); setSubject(draft?.subject ?? ""); } }, [draft?.body, draft?.subject]);
  const decide = (review: "approved" | "rejected") => {
    if (review === "approved" && !body.trim()) return toast.push("الرسالة فارغة", "error");
    act.review(draft!.id, review, touched ? body : undefined, touched ? subject || null : undefined)
      .then(() => toast.push(review === "approved" ? "✅ تمت الموافقة، يرسلها الوكيل" : "❌ رُفضت"), (e) => toast.push((e as Error).message, "error"));
  };
  return (
    <div className="rounded-xl border-2 border-primary p-4 space-y-3">
      <div className="text-xs text-muted-foreground">{LABEL[type]}</div>
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold">{lead.name}</h2>
        <span className="text-xs text-muted-foreground">{KIND_LABEL[lead.kind]}{lead.city ? ` · ${lead.city}` : ""}</span>
      </div>
      {theirs && <p className="max-h-32 overflow-auto whitespace-pre-wrap rounded bg-muted p-2 text-sm">{theirs}</p>}
      {lead.signal && type === "closing" && <p className="text-sm text-amber-600">{lead.signal} — {lead.signal_until}</p>}
      {draft && (
        <>
          <div className="text-xs text-muted-foreground" dir="ltr">{lead.email}</div>
          <input className="w-full rounded border border-border bg-background px-2 py-1.5 text-sm" value={subject} onChange={(e) => { setTouched(true); setSubject(e.target.value); }} />
          <textarea className="w-full rounded border border-border bg-background px-2 py-1.5 text-sm" rows={10} value={body} onChange={(e) => { setTouched(true); setBody(e.target.value); }} />
        </>
      )}
      <div className="flex flex-wrap gap-2 text-sm">
        {draft && <button className="rounded bg-primary px-4 py-2 text-primary-foreground" onClick={() => decide("approved")}>✅ وافق وأرسل</button>}
        <button className={draft ? "rounded border border-border px-3 py-2" : "rounded bg-primary px-4 py-2 text-primary-foreground"} onClick={() => onOpen(lead.id)}>افتح المحادثة</button>
        <button className="rounded border border-border px-3 py-2" onClick={onLater}>لاحقاً</button>
        {(type === "reply" || type === "followup" || type === "next") && <button className="rounded border border-border px-3 py-2" onClick={() => onDone(lead)}>✓ تم</button>}
        {draft && <button className="ms-auto text-xs underline text-muted-foreground" onClick={() => decide("rejected")}>ارفض المسودة</button>}
      </div>
    </div>
  );
}
