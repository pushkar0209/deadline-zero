"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StudentShell } from "@/components/student-shell";
import {
  askCareerAssistant,
  fetchStudentProfile,
  getStoredToken,
  setStoredToken,
} from "@/lib/api";

const QUICK_PROMPTS = [
  "Which internships match my profile?",
  "Which hackathons can I participate in?",
  "What opportunities have deadlines this week?",
  "What skills should I learn for AI/ML internships?",
];

export default function CareerAssistantPage() {
  const router = useRouter();
  const [userName, setUserName] = useState("Student");
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<
    Array<{ role: string; content: string; source_links?: Array<{ title: string; url: string }> }>
  >([]);
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    fetchStudentProfile(token).then((p) => setUserName(p.full_name)).catch(() => {});
  }, [router]);

  async function sendQuestion(text: string) {
    const token = getStoredToken();
    if (!token || !text.trim()) return;
    setAsking(true);
    try {
      const reply = await askCareerAssistant(token, {
        question: text.trim(),
        conversation_id: conversationId,
      });
      setConversationId(reply.conversation_id);
      setMessages(reply.messages);
      setQuestion("");
    } finally {
      setAsking(false);
    }
  }

  return (
    <StudentShell
      title="AI Career Assistant"
      breadcrumb="AI Assistant"
      userName={userName}
      onLogout={() => {
        setStoredToken(null);
        router.push("/login");
      }}
    >
      <div className="mb-4 flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            className="outline-button"
            onClick={() => sendQuestion(prompt)}
          >
            {prompt}
          </button>
        ))}
      </div>

      <div className="stat-card mb-4 space-y-3 min-h-[260px]">
        {messages.length === 0 ? (
          <p className="text-xs text-[var(--muted)]">
            Ask a question about internships, hackathons, scholarships, deadlines, skills, or
            resume preparation. Answers are grounded in your actual profile and active opportunity
            records.
          </p>
        ) : (
          messages.map((msg, idx) => (
            <div
              key={idx}
              className={`rounded-lg border border-[var(--line)] p-3 text-xs ${
                msg.role === "user" ? "bg-[var(--surface-alt)] font-semibold" : ""
              }`}
            >
              <div className="mb-1 text-[10px] font-bold uppercase text-[var(--muted)]">
                {msg.role}
              </div>
              <pre className="whitespace-pre-wrap font-sans">{msg.content}</pre>
              {msg.source_links && msg.source_links.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-3">
                  {msg.source_links.map((lnk) => (
                    <a
                      key={lnk.url}
                      href={lnk.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-[var(--purple)] underline"
                    >
                      {lnk.title}
                    </a>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(question);
        }}
        className="flex gap-2"
      >
        <input
          className="flex-1 rounded-lg border border-[var(--line)] px-3 py-2 text-xs"
          placeholder="Ask about matching opportunities, deadlines, or skills..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button type="submit" disabled={asking || !question.trim()} className="primary-button">
          {asking ? "Thinking..." : "Ask Assistant"}
        </button>
      </form>
    </StudentShell>
  );
}
