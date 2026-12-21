# Today Screen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native, in one session). Steps use checkbox syntax.

**Goal:** One priority-ordered "Today" screen with a side menu, and answered conversations that close themselves.

**Architecture:** A pure queue builder in `src/lib/todayQueue.ts`, a `TodayQueue` component that renders its first item large and the rest as rows, and a small invariant check in the PC agent.

**Tech Stack:** React, TanStack Query/Router, Tailwind (existing theme), Python agent.

**Spec:** `docs/superpowers/specs/2026-12-21-today-screen-design.md`

## Global Constraints
- No feature removed, no database schema change, no new dependency, nothing sent without approval.
- Arabic, RTL. Order: agent stopped (banner) > reply > closing opportunity (7 days) > draft > follow-up > next step.

## Review Focus
- Lead with needs_reply AND a pending draft: one item (reply, carrying the draft), never two.
- Empty queue: a friendly empty state, no crash.
- Draft being edited while the 20s poll refreshes: typed text survives.
- Phone width: side menu becomes a top row, hero buttons stay reachable.
- They wrote again after his answer: stays open.

### Task 1: Queue builder
**Files:** Create `src/lib/todayQueue.ts`, `src/lib/todayQueue.test.ts`
**Produces:** `type QueueItem = { key: string; type: "reply"|"closing"|"draft"|"followup"|"next"; lead: Lead; draft?: Approval }`;
`buildQueue(i: { reply: Lead[]; closing: Lead[]; approvals: Approval[]; followup: Lead[]; nextStep: Lead[] }): QueueItem[]`
- [ ] Failing test (`node --test`): order is reply, closing, draft, followup, next; a lead in `reply` with a `pending` approval yields one `reply` item with `draft` set; only `review === "pending"` approvals become drafts; empty input gives `[]`.
- [ ] Implement; run test until it passes; commit.

### Task 2: Screen and side menu
**Files:** Create `src/components/TodayQueue.tsx`; modify `src/routes/_authenticated/index.tsx`
**Consumes:** `buildQueue`, `useLeadActions().review/update`, `useLead(id)` for the last inbound message.
**Produces:** `TodayQueue({ items, onOpen }: { items: QueueItem[]; onOpen: (leadId: string) => void })`
- [ ] Hero card: type label, name, their last inbound message (replies), editable subject and body when `draft`, buttons وافق / افتح / لاحقاً. "لاحقاً" hides the item until tomorrow: leads → `next_action_at` for followup/next; for other types keep a per-day list in `localStorage` (`faii-later-YYYY-MM-DD`).
- [ ] Rows for the remaining items; clicking a row promotes it to the hero.
- [ ] Side menu (اليوم with count, المحادثات, search; muted group: الجدد، الفرص، ناس إربد، الأرقام، المسودات، الإعدادات، أدوات), top row on phones; red banner when the agent is offline.
- [ ] `npm run build` passes; commit.

### Task 3: Answered conversations close themselves
**Files:** Modify `tools/agent/agent.py`; create `tools/agent/test_settle.py`
**Produces:** `answered(last_in: str | None, last_out: str | None) -> bool` (ISO timestamps) and `settle_answered()` called after `check_sent` in the main loop.
- [ ] Failing test: `answered("2026-12-16T11:00:00+00:00", "2026-12-16T15:00:00+00:00") is True`; reversed is False; either side None is False.
- [ ] Implement: for each lead with `needs_reply`, compare newest inbound `created_at` with newest non-draft outbound `created_at`; when answered, set `needs_reply` False and reject its `pending`/`write` drafts with note `أُلغيت: أجبتَ بنفسك`.
- [ ] Run test; commit; restart the agent.
