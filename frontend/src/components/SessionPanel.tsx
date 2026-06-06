interface SessionPanelProps {
  sessionId: string;
  isLoading: boolean;
  onSessionChange: (sessionId: string) => void;
  onLoadSession: () => void;
}

export default function SessionPanel({
  sessionId,
  isLoading,
  onSessionChange,
  onLoadSession,
}: SessionPanelProps) {
  return (
    <aside className="session-panel" aria-label="会话">
      <label htmlFor="session-id">会话 ID</label>
      <input
        id="session-id"
        value={sessionId}
        placeholder="demo"
        onChange={(event) => onSessionChange(event.target.value)}
      />
      <button
        className="load-session-button"
        type="button"
        disabled={!sessionId.trim() || isLoading}
        onClick={onLoadSession}
      >
        {isLoading ? "加载中" : "加载会话"}
      </button>
      <div className="session-note">默认：demo</div>
    </aside>
  );
}
