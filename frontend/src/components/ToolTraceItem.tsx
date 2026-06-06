import type { TraceEvent } from "../types";

interface ToolTraceItemProps {
  trace: TraceEvent;
  index: number;
}

export default function ToolTraceItem({ trace, index }: ToolTraceItemProps) {
  const payload = trace.payload ?? {};
  const result = payload.result;
  const actionType = inferActionType(trace.event);
  const error = payload.error ?? result?.error ?? null;

  return (
    <article className="trace-item">
      <div className="trace-row">
        <span>步骤</span>
        <strong>{trace.step ?? index}</strong>
      </div>
      <div className="trace-row">
        <span>动作类型</span>
        <strong>{actionType}</strong>
      </div>
      <div className="trace-row">
        <span>工具名称</span>
        <code>{String(payload.tool ?? result?.name ?? "-")}</code>
      </div>
      <div className="trace-block">
        <span>参数</span>
        <pre>{formatValue(payload.args ?? {})}</pre>
      </div>
      <div className="trace-block">
        <span>结果</span>
        <pre>{formatValue(result ?? payload.answer ?? payload.raw_action ?? {})}</pre>
      </div>
      <div className="trace-block">
        <span>错误</span>
        <pre>{formatValue(error ?? "-")}</pre>
      </div>
    </article>
  );
}

function inferActionType(event: string): string {
  if (event === "tool_executed" || event === "tool_missing") {
    return "工具调用";
  }
  if (event === "final_answer") {
    return "最终回答";
  }
  return EVENT_LABELS[event] ?? event;
}

const EVENT_LABELS: Record<string, string> = {
  session_loaded: "加载 session",
  user_message_appended: "追加用户消息",
  memory_recalled: "召回 memory",
  llm_action_received: "收到模型动作",
  final_rejected: "拒绝过早 final",
  max_steps_reached: "达到最大步数",
  error: "异常",
};

function formatValue(value: unknown): string {
  if (typeof value === "string") {
    return value;
  }
  return JSON.stringify(value, null, 2);
}
