import { test } from "node:test";
import assert from "node:assert/strict";
import { buildQueue } from "./todayQueue.ts";

const L = (id: string) => ({ id }) as any;
const A = (id: string, lead: string, review = "pending") => ({ id, lead_id: lead, review, leads: L(lead) }) as any;
const empty = { reply: [], closing: [], approvals: [], followup: [], nextStep: [] };

test("order: reply, closing, draft, followup, next", () => {
  const q = buildQueue({ reply: [L("r")], closing: [L("c")], approvals: [A("d1", "d")], followup: [L("f")], nextStep: [L("n")] });
  assert.deepEqual(q.map((x) => x.type), ["reply", "closing", "draft", "followup", "next"]);
});
test("a reply with a pending draft is one item carrying the draft", () => {
  const q = buildQueue({ ...empty, reply: [L("r")], approvals: [A("d1", "r")] });
  assert.equal(q.length, 1);
  assert.equal(q[0].type, "reply");
  assert.equal(q[0].draft?.id, "d1");
});
test("only pending approvals become drafts", () => {
  assert.equal(buildQueue({ ...empty, approvals: [A("1", "a", "approved"), A("2", "b", "write"), A("3", "c", "failed")] }).length, 0);
});
test("empty input", () => assert.deepEqual(buildQueue(empty), []));
test("an approved reply leaves the queue", () => {
  assert.equal(buildQueue({ ...empty, reply: [L("r")], approvals: [A("d1", "r", "approved")] }).length, 0);
});
