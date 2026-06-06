import { useMemo, useState } from "react";
import { loadSession, sendChat } from "./api";
import ChatWindow from "./components/ChatWindow";
import SessionPanel from "./components/SessionPanel";
import TracePanel from "./components/TracePanel";
import type { ChatMessage, SessionMessage, TraceEvent } from "./types";

function createMessage(role: ChatMessage["role"], content: string): ChatMessage {
  return {
    id: `${role}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    role,
    content,
  };
}

function messageFromSession(message: SessionMessage, index: number): ChatMessage | null {
  if (message.role !== "user" && message.role !== "assistant") {
    return null;
  }
  return {
    id: `session-${index}-${message.role}`,
    role: message.role,
    content: message.content,
  };
}

export default function App() {
  const [sessionId, setSessionId] = useState("demo");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [trace, setTrace] = useState<TraceEvent[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isSessionLoading, setIsSessionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canSend = useMemo(() => sessionId.trim().length > 0 && !isLoading, [
    sessionId,
    isLoading,
  ]);

  async function handleSend(content: string) {
    const trimmedMessage = content.trim();
    const trimmedSession = sessionId.trim();
    if (!trimmedMessage || !trimmedSession || isLoading) {
      return;
    }

    setError(null);
    setIsLoading(true);
    setMessages((current) => [...current, createMessage("user", trimmedMessage)]);

    try {
      const response = await sendChat({
        session_id: trimmedSession,
        message: trimmedMessage,
      });
      setTrace(response.trace);
      setMessages((current) => [
        ...current,
        createMessage("assistant", response.answer),
      ]);
    } catch (err) {
      const message = err instanceof Error ? err.message : "请求失败";
      setError(message);
      setMessages((current) => [
        ...current,
        createMessage("assistant", `请求失败：${message}`),
      ]);
    } finally {
      setIsLoading(false);
    }
  }

  function handleSessionChange(nextSessionId: string) {
    setSessionId(nextSessionId);
    setMessages([]);
    setTrace([]);
    setError(null);
  }

  async function handleLoadSession() {
    const trimmedSession = sessionId.trim();
    if (!trimmedSession || isSessionLoading) {
      return;
    }

    setError(null);
    setIsSessionLoading(true);
    try {
      const session = await loadSession(trimmedSession);
      if (!session) {
        setMessages([]);
        setTrace([]);
        setError(`后端未找到会话 "${trimmedSession}"。`);
        return;
      }

      setMessages(
        session.messages
          .map((message, index) => messageFromSession(message, index))
          .filter((message): message is ChatMessage => message !== null),
      );
      setTrace(session.traces ?? []);
    } catch (err) {
      const message = err instanceof Error ? err.message : "请求失败";
      setError(message);
    } finally {
      setIsSessionLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>Mini Agent Runtime</h1>
      </header>
      <main className="app-layout">
        <SessionPanel
          sessionId={sessionId}
          isLoading={isSessionLoading}
          onSessionChange={handleSessionChange}
          onLoadSession={handleLoadSession}
        />
        <ChatWindow
          messages={messages}
          isLoading={isLoading}
          canSend={canSend}
          error={error}
          onSend={handleSend}
        />
        <TracePanel trace={trace} />
      </main>
    </div>
  );
}
