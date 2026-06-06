import ToolTraceItem from "./ToolTraceItem";
import type { TraceEvent } from "../types";

interface TracePanelProps {
  trace: TraceEvent[];
}

export default function TracePanel({ trace }: TracePanelProps) {
  return (
    <aside className="trace-panel" aria-label="执行轨迹">
      <div className="panel-title">执行轨迹</div>
      <div className="trace-list">
        {trace.length === 0 ? (
          <div className="empty-state">暂无 trace。</div>
        ) : (
          trace.map((item, index) => (
            <ToolTraceItem key={`${item.event}-${index}`} trace={item} index={index} />
          ))
        )}
      </div>
    </aside>
  );
}
