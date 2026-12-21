# Today screen redesign (approved 2026-12-21)

## Intent
The site is hard to use because important things and rarely used things sit side by side. The first screen must answer one question: "what do I do now?" The fix is placement and access, not removing features.

## Goals
- One "Today" screen: items needing a decision, ordered by importance, with the action next to each item.
- The top item is large and actionable in place (draft text, send / edit / later). After acting, the next one takes its place.
- Everything else one click away in a side menu.
- A reply sent directly from Gmail closes the item by itself.

## Non-goals / anti-goals
- No feature is removed. No database schema change. Nothing is sent without approval.
- Not a failure mode: a prettier page that still needs three clicks to answer a reply.

## Approaches
1. Restyle the current tabs: cheapest, does not solve access.
2. **Priority queue home + side menu (picked):** reuses the existing data hooks and LeadPanel/Approvals components.
3. Rebuild as a new app: most freedom, most risk, no benefit.

## Design
Order of the queue: agent stopped (banner) > replies waiting > opportunities closing within 7 days > drafts awaiting approval > follow-ups due > next steps.

Layout (RTL):
- Side menu: Today (with count), Conversations, Search; then a muted group "when free": New leads, Opportunities, Nas Irbid, Numbers, Settings. Collapses to a top row on phones.
- Red banner when the agent is offline (how to start it).
- Hero card: who, their last message, the pending draft (editable), Approve / Edit / Later. Without a draft: open the lead panel.
- Below: compact rows for the rest; drafts are reviewed one at a time in the hero card.
- "Later" hides the item until tomorrow (next_action_at), never deletes.

## Gmail sync (agent)
On each inbox check, for leads with needs_reply: if Gmail Sent holds a message to that address newer than their last inbound message, record it as an outbound message, set needs_reply false, and reject pending reply drafts for that lead.

## Left to the builder
Component split, styling details within the existing Tailwind theme.
