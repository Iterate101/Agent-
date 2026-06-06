import type { ChatMessage } from "../types";

interface MessageBubbleProps {
  message: ChatMessage;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
  return (
    <article className={`message-bubble ${message.role}`}>
      <div className="message-role">{roleLabel(message.role)}</div>
      <p>{message.content}</p>
    </article>
  );
}

function roleLabel(role: ChatMessage["role"]): string {
  if (role === "user") {
    return "用户";
  }
  return "助手";
}
