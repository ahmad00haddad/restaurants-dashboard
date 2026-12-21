/** The Today screen's single list: what needs Ahmad now, most important first, each client once. */
import type { Lead } from "./leads";
import type { Approval } from "../hooks/useLeads";

export type QueueType = "reply" | "closing" | "draft" | "followup" | "next";
export type QueueItem = { key: string; type: QueueType; lead: Lead; draft?: Approval };

export function buildQueue(i: { reply: Lead[]; closing: Lead[]; approvals: Approval[]; followup: Lead[]; nextStep: Lead[] }): QueueItem[] {
  const pending = i.approvals.filter((a) => a.review === "pending");
  const draftOf = new Map(pending.map((a) => [a.lead_id, a]));
  const seen = new Set<string>();
  const out: QueueItem[] = [];
  const add = (type: QueueType, lead: Lead) => {
    if (seen.has(lead.id)) return;
    seen.add(lead.id);
    out.push({ key: `${type}:${lead.id}`, type, lead, draft: draftOf.get(lead.id) });
  };
  // An approved answer is on its way: the lead still says needs_reply until the agent sends it.
  const answering = new Set(i.approvals.filter((a) => a.review === "approved").map((a) => a.lead_id));
  i.reply.forEach((l) => { if (!answering.has(l.id)) add("reply", l); });
  i.closing.forEach((l) => add("closing", l));
  pending.forEach((a) => add("draft", a.leads));
  i.followup.forEach((l) => add("followup", l));
  i.nextStep.forEach((l) => add("next", l));
  return out;
}
