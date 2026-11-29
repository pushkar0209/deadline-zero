"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  fetchMe,
  getStoredOrgId,
  getStoredToken,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  NotificationData,
  setStoredOrgId,
} from "@/lib/api";

export default function NotificationsPage() {
  const [token, setToken] = useState<string | null>(null);
  const [orgId, setOrgId] = useState<string | null>(null);
  const [notifications, setNotifications] = useState<NotificationData[]>([]);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadNotifications = useCallback(
    async (authToken: string, targetOrgId: string, onlyUnread: boolean) => {
      const rows = await listNotifications(authToken, targetOrgId, onlyUnread);
      setNotifications(rows);
    },
    [],
  );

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
        if (active) await loadNotifications(storedToken, active, false);
      } catch (err: unknown) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load notifications");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [loadNotifications]);

  async function handleFilter(onlyUnread: boolean) {
    setUnreadOnly(onlyUnread);
    if (!token || !orgId) return;
    await loadNotifications(token, orgId, onlyUnread);
  }

  async function handleMarkRead(id: string) {
    if (!token || !orgId) return;
    try {
      await markNotificationRead(token, orgId, id);
      await loadNotifications(token, orgId, unreadOnly);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to mark read");
    }
  }

  async function handleMarkAllRead() {
    if (!token || !orgId) return;
    try {
      await markAllNotificationsRead(token, orgId);
      await loadNotifications(token, orgId, unreadOnly);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to mark all read");
    }
  }

  if (loading) {
    return (
      <main className="min-h-screen flex items-center justify-center bg-[#f7f8fb] text-xs text-[#748097]">
        Loading Notifications...
      </main>
    );
  }

  if (!token || !orgId) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6 bg-[#f7f8fb]">
        <div className="max-w-md w-full bg-white border border-[#e8ebf1] rounded-xl p-7 text-center">
          <h1 className="text-lg font-bold text-[#1b2943] mb-2">
            Notifications require sign-in
          </h1>
          <Link href="/login" className="primary-button inline-flex mt-3">
            Sign in
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#f7f8fb] p-6 md:p-10">
      <div className="max-w-4xl mx-auto space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-white border border-[#e8ebf1] rounded-xl px-5 py-4">
          <div>
            <div className="text-[10px] font-bold tracking-widest text-[#929caf]">
              ALERTS &amp; DEADLINES
            </div>
            <h1 className="text-lg font-bold text-[#1b2943]">In-App Notifications</h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => handleFilter(!unreadOnly)}
              className="outline-button h-8 cursor-pointer"
            >
              {unreadOnly ? "Show all" : "Unread only"}
            </button>
            <button
              type="button"
              onClick={handleMarkAllRead}
              className="outline-button h-8 cursor-pointer"
            >
              Mark all read
            </button>
            <Link href="/" className="outline-button h-8">
              Overview
            </Link>
          </div>
        </header>

        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
            {error}
          </div>
        )}

        <div className="bg-white border border-[#e8ebf1] rounded-xl p-5 space-y-3">
          {notifications.length === 0 ? (
            <p className="text-xs text-[#748097]">No notifications to display.</p>
          ) : (
            notifications.map((n) => (
              <div
                key={n.id}
                className={`border rounded-lg px-4 py-3 text-xs flex items-center justify-between gap-3 ${
                  n.is_read ? "border-[#e8ebf1] bg-white" : "border-[#d8d3ff] bg-[#fbfaff]"
                }`}
              >
                <div>
                  <div className="text-[10px] font-bold uppercase text-[#929caf]">
                    {n.notification_type.replaceAll("_", " ")}
                  </div>
                  <div className="font-semibold text-[#1b2943] mt-0.5">{n.title}</div>
                  <div className="text-[#748097] mt-0.5">{n.message}</div>
                </div>
                {!n.is_read && (
                  <button
                    onClick={() => handleMarkRead(n.id)}
                    className="outline-button h-8 cursor-pointer"
                  >
                    Mark read
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </main>
  );
}
