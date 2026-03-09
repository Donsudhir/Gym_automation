/**
 * Chat Test Page — test the AI chatbot directly from the dashboard.
 *
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 * This lets gym owners:
 *   - Test how the chatbot responds to messages
 *   - See exactly what prospects experience
 *   - Make sure gym info is correct before going live
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 */
"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { isLoggedIn, getMyTenant } from "@/lib/api";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

interface Message {
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  actions?: any[];
  state?: string;
}

export default function ChatPage() {
  const router = useRouter();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [tenantSlug, setTenantSlug] = useState("");
  const [sessionId] = useState(`dash_${Date.now()}`);
  const chatEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isLoggedIn()) {
      router.push("/login");
      return;
    }
    // Load tenant slug for chat endpoint
    getMyTenant()
      .then((t) => setTenantSlug(t.slug))
      .catch(console.error);
  }, [router]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim() || !tenantSlug || loading) return;

    const userMsg: Message = {
      role: "user",
      content: input.trim(),
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/chat/${tenantSlug}/message`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: userMsg.content,
          session_id: sessionId,
          sender_name: "Dashboard Test",
        }),
      });
      const data = await res.json();

      const aiMsg: Message = {
        role: "assistant",
        content: data.reply || "...",
        timestamp: new Date().toISOString(),
        actions: data.actions_taken,
        state: data.state,
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Error: Could not reach the chatbot.",
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-3xl mx-auto">
      <div className="mb-4">
        <h1 className="text-2xl font-bold">AI Chatbot Test</h1>
        <p className="text-[var(--text-muted)] text-sm">
          Chat as a prospect would. Test your gym's AI receptionist.
        </p>
      </div>

      {/* Chat Container */}
      <div className="bg-[var(--card)] border border-[var(--border)] rounded-xl flex flex-col h-[65vh]">
        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 && (
            <div className="text-center text-[var(--text-muted)] py-12">
              <p className="text-lg mb-1">💬 Start chatting</p>
              <p className="text-sm">
                Try: "Hi, what are your timings?" or "I want to lose weight"
              </p>
            </div>
          )}

          {messages.map((msg, i) => (
            <div
              key={i}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] rounded-xl px-4 py-2.5 text-sm ${
                  msg.role === "user"
                    ? "bg-[var(--primary)] text-white"
                    : "bg-[var(--bg)] border border-[var(--border)]"
                }`}
              >
                <p className="whitespace-pre-wrap">{msg.content}</p>

                {/* Show tool actions for AI messages */}
                {msg.actions && msg.actions.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    {msg.actions.map((a: any, j: number) => (
                      <p key={j} className="text-xs opacity-70">
                        🔧 {a.tool}: {a.result}
                      </p>
                    ))}
                  </div>
                )}

                {/* Show state */}
                {msg.state && (
                  <p className="text-xs opacity-50 mt-1">State: {msg.state}</p>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="bg-[var(--bg)] border border-[var(--border)] rounded-xl px-4 py-2.5 text-sm text-[var(--text-muted)]">
                Typing...
              </div>
            </div>
          )}

          <div ref={chatEndRef} />
        </div>

        {/* Input */}
        <form
          onSubmit={sendMessage}
          className="border-t border-[var(--border)] p-3 flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type a message..."
            disabled={loading || !tenantSlug}
            className="flex-1 px-3 py-2 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-4 py-2 rounded-lg bg-[var(--primary)] text-white text-sm hover:bg-[var(--primary-hover)] disabled:opacity-50"
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
