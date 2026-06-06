import { FormEvent, KeyboardEvent, useState } from "react";
import MessageBubble from "./MessageBubble";
import type { ChatMessage } from "../types";

interface ChatWindowProps {
  messages: ChatMessage[];
  isLoading: boolean;
  canSend: boolean;
  error: string | null;
  onSend: (message: string) => void;
}

export default function ChatWindow({
  messages,
  isLoading,
  canSend,
  error,
  onSend,
}: ChatWindowProps) {
  const [draft, setDraft] = useState("");

  function submit() {
    const value = draft.trim();
    if (!value || !canSend) {
      return;
    }
    onSend(value);
    setDraft("");
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submit();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <section className="chat-panel" aria-label="聊天窗口">
      <div className="messages">
        {messages.length === 0 ? (
          <div className="empty-state">输入一条消息，开始基于 session 的 Agent 对话。</div>
        ) : (
          messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))
        )}
        {isLoading && <div className="loading-line">发送中...</div>}
      </div>
      {error && <div className="error-banner">{error}</div>}
      <form className="composer" onSubmit={handleSubmit}>
        <textarea
          value={draft}
          rows={3}
          placeholder="输入消息，按 Enter 发送"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <button type="submit" disabled={!canSend || !draft.trim()}>
          发送
        </button>
      </form>
    </section>
  );
}
