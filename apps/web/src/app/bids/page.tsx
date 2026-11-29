"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  BidProjectData,
  createBid,
  createBidTask,
  CredentialData,
  deleteBid,
  deleteBidTask,
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  listBids,
  listCredentials,
  listMembers,
  MemberResponse,
  setStoredOrgId,
  updateBid,
  updateBidTask,
} from "@/lib/api";

const BID_STATUSES = [
  "new",
  "under_review",
  "qualified",
  "not_qualified",
  "bid_approved",
  "in_preparation",
  "submitted",
  "won",
  "lost",
  "withdrawn",
];

export default function BidsPage() {
  const [token, setToken] = useState<string | null>(null);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [bids, setBids] = useState<BidProjectData[]>([]);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [credentials, setCredentials] = useState<CredentialData[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [newBidTitle, setNewBidTitle] = useState("");
  const [newBidDeadline, setNewBidDeadline] = useState("");
  const [notesDrafts, setNotesDrafts] = useState<Record<string, string>>({});
  const [taskInputs, setTaskInputs] = useState<Record<string, string>>({});
  const [taskAssignees, setTaskAssignees] = useState<Record<string, string>>({});
  const [taskCredentials, setTaskCredentials] = useState<Record<string, string>>({});

  const loadWorkspaceData = useCallback(async (authToken: string, targetOrgId: string) => {
    const [bidList, memberList, credList] = await Promise.all([
      listBids(authToken, targetOrgId),
      listMembers(authToken, targetOrgId),
      listCredentials(authToken, targetOrgId),
    ]);
    setBids(bidList);
    setMembers(memberList);
    setCredentials(credList);
    const notesMap: Record<string, string> = {};
    for (const b of bidList) {
      notesMap[b.id] = b.notes ?? "";
    }
    setNotesDrafts(notesMap);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function init() {
      const storedToken = getStoredToken();
      if (!storedToken) {
        if (!cancelled) setLoading(false);
        return;
      }
      try {
        const me = await fetchMe(storedToken);
        if (cancelled) return;
        setToken(storedToken);
        const preferred = getStoredOrgId();
        const active =
          me.memberships.find((m) => m.organization_id === preferred)?.organization_id ??
          me.memberships[0]?.organization_id ??
          null;
        setOrgId(active);
        setStoredOrgId(active);
        if (active) await loadWorkspaceData(storedToken, active);
      } catch (err: unknown) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load bids");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [loadWorkspaceData]);

  async function handleCreateBid(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !orgId || !newBidTitle.trim()) return;
    setError(null);
    setMessage(null);
    try {
      await createBid(token, orgId, {
        title: newBidTitle.trim(),
        submission_deadline: newBidDeadline ? new Date(newBidDeadline).toISOString() : undefined,
      });
      setNewBidTitle("");
      setNewBidDeadline("");
      await loadWorkspaceData(token, orgId);
      setMessage("Created bid project.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create bid project");
    }
  }

  async function handleUpdateBid(
    bidId: string,
    patch: { decision?: string; status?: string; notes?: string },
  ) {
    if (!token || !orgId) return;
    setError(null);
    try {
      await updateBid(token, orgId, bidId, patch);
      await loadWorkspaceData(token, orgId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update bid");
    }
  }

  async function handleDeleteBid(bidId: string) {
    if (!token || !orgId) return;
    setError(null);
    try {
      await deleteBid(token, orgId, bidId);
      await loadWorkspaceData(token, orgId);
      setMessage("Deleted bid project.");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete bid project");
    }
  }

  async function handleAddTask(bidId: string, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const title = taskInputs[bidId]?.trim();
    if (!token || !orgId || !title) return;
    setError(null);
    try {
      await createBidTask(token, orgId, bidId, {
        title,
        assignee_user_id: taskAssignees[bidId] || undefined,
        credential_id: taskCredentials[bidId] || undefined,
      });
      setTaskInputs((prev) => ({ ...prev, [bidId]: "" }));
      await loadWorkspaceData(token, orgId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to add task");
    }
  }

  async function handleTaskStatusChange(
    bidId: string,
    taskId: string,
    status: "todo" | "in_progress" | "done",
  ) {
    if (!token || !orgId) return;
    try {
      await updateBidTask(token, orgId, bidId, taskId, { status });
      await loadWorkspaceData(token, orgId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to update task");
    }
  }

  async function handleDeleteTask(bidId: string, taskId: string) {
    if (!token || !orgId) return;
    try {
      await deleteBidTask(token, orgId, bidId, taskId);
      await loadWorkspaceData(token, orgId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete task");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Bid Workspace...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">Bid Workspace requires sign-in</h1>
          <p className="text-xs text-[#748097] mb-5">
            Sign in to manage bid/no-bid decisions, compliance checklists, and submissions.
          </p>
          <Link href="/login" className="primary-button inline-flex">
            Sign in
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#f7f8fb] p-6 md:p-10">
      <div className="max-w-5xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-white border border-[#e8ebf1] rounded-xl px-5 py-4">
          <div>
            <div className="text-[10px] font-bold tracking-widest text-[#929caf]">
              BID WORKSPACE · COMPLIANCE &amp; PIPELINE
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">
              Bid Decisions, Checklists &amp; Submission Tracking
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/" className="outline-button">
              Overview
            </Link>
            <Link href="/radar" className="outline-button">
              Opportunity radar
            </Link>
            <Link href="/vault" className="outline-button">
              Credential vault
            </Link>
          </div>
        </header>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}
        {message && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
            {message}
          </div>
        )}

        <form
          onSubmit={handleCreateBid}
          className="bg-white border border-[#e8ebf1] rounded-xl p-5 flex flex-wrap gap-3"
        >
          <input
            type="text"
            required
            value={newBidTitle}
            onChange={(e) => setNewBidTitle(e.target.value)}
            placeholder="New bid project title (e.g. TSCHE Campus ERP Bid)"
            className="flex-1 min-w-[220px] h-9 px-3 rounded-lg border border-[#e8ebf1] text-xs"
          />
          <input
            type="datetime-local"
            title="Submission deadline"
            value={newBidDeadline}
            onChange={(e) => setNewBidDeadline(e.target.value)}
            className="h-9 px-2.5 rounded-lg border border-[#e8ebf1] text-xs"
          />
          <button type="submit" className="primary-button h-9 cursor-pointer">
            Create bid project
          </button>
        </form>

        <div className="space-y-4">
          {bids.length === 0 ? (
            <div className="bg-white border border-[#e8ebf1] rounded-xl p-6 text-xs text-[#748097]">
              No bid projects created yet.
            </div>
          ) : (
            bids.map((bid) => (
              <article
                key={bid.id}
                className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-bold text-[#1b2943]">{bid.title}</h2>
                    {bid.submission_deadline && (
                      <div className="text-[11px] text-[#748097]">
                        Deadline: {new Date(bid.submission_deadline).toLocaleString("en-IN")}
                      </div>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <select
                      value={bid.decision}
                      onChange={(e) => handleUpdateBid(bid.id, { decision: e.target.value })}
                      className="h-8 px-2 rounded-md border border-[#e8ebf1] bg-white"
                    >
                      <option value="pending">Decision: Pending</option>
                      <option value="bid">Decision: Bid</option>
                      <option value="no_bid">Decision: No-Bid</option>
                    </select>
                    <select
                      value={bid.status}
                      onChange={(e) => handleUpdateBid(bid.id, { status: e.target.value })}
                      className="h-8 px-2 rounded-md border border-[#e8ebf1] bg-white"
                    >
                      {BID_STATUSES.map((st) => (
                        <option key={st} value={st}>
                          {st.replace("_", " ")}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => handleDeleteBid(bid.id)}
                      className="outline-button h-8 px-2.5 text-red-700 cursor-pointer"
                    >
                      Delete
                    </button>
                  </div>
                </div>

                <div className="flex gap-2">
                  <input
                    type="text"
                    value={notesDrafts[bid.id] ?? ""}
                    onChange={(e) =>
                      setNotesDrafts((prev) => ({ ...prev, [bid.id]: e.target.value }))
                    }
                    placeholder="Bid notes & strategy..."
                    className="flex-1 h-8 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      handleUpdateBid(bid.id, { notes: notesDrafts[bid.id] ?? "" })
                    }
                    className="outline-button h-8 cursor-pointer"
                  >
                    Save notes
                  </button>
                </div>

                <div className="space-y-2">
                  {bid.tasks.map((t) => {
                    const assignee = members.find((m) => m.user_id === t.assignee_user_id);
                    const cred = credentials.find((c) => c.id === t.credential_id);
                    return (
                      <div
                        key={t.id}
                        className="flex flex-wrap items-center justify-between gap-2 text-xs border border-[#e8ebf1] rounded-lg px-3 py-2"
                      >
                        <div>
                          <span className={t.status === "done" ? "line-through text-[#929bad]" : "text-[#1b2943] font-medium"}>
                            {t.title}
                          </span>
                          {(assignee || cred) && (
                            <div className="text-[11px] text-[#748097]">
                              {assignee ? `Assigned: ${assignee.full_name}` : ""}
                              {assignee && cred ? " · " : ""}
                              {cred ? `Credential: ${cred.title}` : ""}
                            </div>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <select
                            value={t.status}
                            onChange={(e) =>
                              handleTaskStatusChange(
                                bid.id,
                                t.id,
                                e.target.value as "todo" | "in_progress" | "done",
                              )
                            }
                            className="h-7 px-2 rounded border border-[#e8ebf1] text-[11px] bg-white"
                          >
                            <option value="todo">To do</option>
                            <option value="in_progress">In progress</option>
                            <option value="done">Done</option>
                          </select>
                          <button
                            type="button"
                            onClick={() => handleDeleteTask(bid.id, t.id)}
                            className="outline-button h-7 px-2 text-[10px] text-red-700 cursor-pointer"
                          >
                            Remove
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <form onSubmit={(e) => handleAddTask(bid.id, e)} className="flex flex-wrap gap-2">
                  <input
                    type="text"
                    value={taskInputs[bid.id] ?? ""}
                    onChange={(e) =>
                      setTaskInputs((prev) => ({ ...prev, [bid.id]: e.target.value }))
                    }
                    placeholder="Add compliance task..."
                    className="flex-1 min-w-[180px] h-8 px-3 rounded-lg border border-[#e8ebf1] text-xs"
                  />
                  <select
                    value={taskAssignees[bid.id] ?? ""}
                    onChange={(e) =>
                      setTaskAssignees((prev) => ({ ...prev, [bid.id]: e.target.value }))
                    }
                    className="h-8 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    <option value="">Unassigned</option>
                    {members.map((m) => (
                      <option key={m.user_id} value={m.user_id}>
                        {m.full_name}
                      </option>
                    ))}
                  </select>
                  <select
                    value={taskCredentials[bid.id] ?? ""}
                    onChange={(e) =>
                      setTaskCredentials((prev) => ({ ...prev, [bid.id]: e.target.value }))
                    }
                    className="h-8 px-2 rounded-lg border border-[#e8ebf1] text-xs bg-white"
                  >
                    <option value="">Link credential (optional)</option>
                    {credentials.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.title}
                      </option>
                    ))}
                  </select>
                  <button type="submit" className="outline-button h-8 cursor-pointer">
                    Add task
                  </button>
                </form>
              </article>
            ))
          )}
        </div>
      </div>
    </main>
  );
}
