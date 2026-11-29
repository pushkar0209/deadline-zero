"use client";

import { useEffect, useState } from "react";
import { fetchApiHealth } from "@/lib/api";

type ConnectionState = "checking" | "connected" | "offline";

export function ApiStatusPill() {
  const [state, setState] = useState<ConnectionState>("checking");
  const [detail, setDetail] = useState<string>("Checking backend API");

  useEffect(() => {
    const controller = new AbortController();

    fetchApiHealth(controller.signal)
      .then((data) => {
        if (data.status === "ok") {
          setState("connected");
          setDetail(`${data.service} (${data.environment ?? "development"})`);
        } else {
          setState("offline");
          setDetail("Unexpected API health status");
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        setState("offline");
        setDetail(error instanceof Error ? error.message : "Backend API unreachable");
      });

    return () => controller.abort();
  }, []);

  const dotColor =
    state === "connected" ? "#35b68b" : state === "checking" ? "#e39b45" : "#d9534f";
  const ringColor =
    state === "connected" ? "#e6f6f0" : state === "checking" ? "#fff4e5" : "#fdecea";
  const label =
    state === "connected"
      ? "API connected"
      : state === "checking"
        ? "Checking API..."
        : "API offline";

  return (
    <div className="system-status" title={detail} data-api-state={state}>
      <span style={{ background: dotColor, boxShadow: `0 0 0 3px ${ringColor}` }} />
      {label}
    </div>
  );
}
