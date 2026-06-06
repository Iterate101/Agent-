# mini-agent

这是一个从零实现最小可用 Agent 的笔试项目，目标是自己实现 Agent runtime，而不是依赖现成 Agent 框架。

当前已实现工具系统、JSON session memory、`AgentRuntime.run_turn()` 主循环，以及阿里云百炼 / 通义千问 OpenAI-compatible Chat Completions 适配层。

通义千问 Chat Completions API 是无状态接口，不会替项目保存历史对话、todo/task 或工具 trace；本项目自己维护多轮 session，每轮通过 `session_id` 从本地 JSON session 文件恢复 `messages`、`todos/tasks`、`traces` 和 `updated_at`，再把完整上下文传给通义千问。

## 运行方式

1. 创建并激活 Python 3.11 虚拟环境。
2. 安装依赖：

   ```bash
   pip install -r requirements.txt
   ```

3. 配置本地环境变量。

   PowerShell 当前终端临时生效：

   ```powershell
   $env:DASHSCOPE_API_KEY="你的阿里云百炼 API Key"
   $env:QWEN_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
   $env:QWEN_MODEL="qwen-plus"
   ```

   `QWEN_BASE_URL` 和 `QWEN_MODEL` 有默认值；真实调用只必须设置 `DASHSCOPE_API_KEY`。

   如需长期保存到 Windows 用户环境变量：

   ```powershell
   setx DASHSCOPE_API_KEY "你的阿里云百炼 API Key"
   setx QWEN_BASE_URL "https://dashscope.aliyuncs.com/compatible-mode/v1"
   setx QWEN_MODEL "qwen-plus"
   ```

   使用 `setx` 后需要新开终端生效。

   `.env` 文件仍可作为本地开发备用方式，但本机环境变量优先：

   ```powershell
   Copy-Item .env.example .env
   ```

   ```text
   DASHSCOPE_API_KEY=你的阿里云百炼 API Key
   QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
   QWEN_MODEL=qwen-plus
   ```

4. 运行测试：

   ```bash
   pytest
   ```

5. Agent CLI 入口：

   ```bash
   python -m mini_agent.cli --session demo "帮我查天气并创建 todo"
   ```

   CLI 会输出三段内容：`Final Answer`、`Step Trace`、`Tool Calls`。
   如果没有设置 `DASHSCOPE_API_KEY`，系统会返回 LLM 配置错误并记录 trace；不会启用本地 LLM fallback，也不会调用 OpenAI 官方服务。

6. FastAPI 后端启动方式：

   ```bash
   uvicorn mini_agent.web_app:app --reload --host 127.0.0.1 --port 8000
   ```

   后端只是 API 层，会调用现有 `AgentRuntime`，不改动 Agent 主流程。

   如果 Windows 报 `[WinError 10013]`，通常是当前端口被系统保留或权限策略拦截，可以换一个端口，例如：

   ```bash
   uvicorn mini_agent.web_app:app --reload --host 127.0.0.1 --port 8010
   ```

7. React 前端运行方式：

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

   前端默认调用 `POST http://localhost:8000/api/chat`。请先启动 FastAPI 后端。
   如果后端改用 `8010` 端口，请在 `frontend/.env.local` 中写入：

   ```text
   VITE_API_BASE_URL=http://localhost:8010
   ```

## 系统设计

模块划分：

- `mini_agent.runtime`: `AgentRuntime.run_turn()` 主循环，负责 max_steps 控制、JSON action 解析、工具执行、工具结果回填和异常处理。
- `mini_agent.agent`: `MiniAgent` 门面，封装 runtime。
- `mini_agent.session`: session 加载与保存，支持跨轮次恢复任务状态。
- `mini_agent.llm`: 使用 `openai` Python SDK 作为兼容客户端，调用阿里云百炼通义千问 OpenAI-compatible Chat Completions 接口；不使用 OpenAI 官方服务，不依赖模型内置 tool calling。
- `mini_agent.tools`: 工具注册表和工具接口，至少包含 calculator、mock_search、todo、weather。
- `mini_agent.memory`: memory 召回策略和写入策略。
- `mini_agent.trace`: trace 事件结构。
- `mini_agent.types`: 共享类型定义。
- `mini_agent.web_app`: FastAPI API 层，只负责 HTTP 请求/响应、CORS、session 查询，并调用现有 `MiniAgent`。

## Web 前端

前端位于 `frontend/`，使用 Vite、React、TypeScript 和普通 CSS。

- 顶部显示 `Mini Agent Runtime`。
- 左侧维护 `session_id` 输入框，默认 `demo`。
- 用户可以修改 `session_id`，并通过中文按钮 `加载会话` 从后端读取已有 session 历史。
- 中间聊天窗口展示用户 / 助手消息，支持回车发送和 loading 状态。
- 右侧展示后端返回 trace，界面字段使用中文：步骤、动作类型、工具名称、参数、结果、错误。
- 前端可见文案使用中文，工具名和 JSON 内容保留原始值，方便录屏核对真实工具调用。
- 前端只调用后端接口，不实现 Agent 判断逻辑，不 mock LLM。

Web UI 系统设计：

- 浏览器只维护 UI 状态：当前输入框内容、当前可见消息、loading、错误提示和最近一次 trace。
- 发送消息时，前端只调用 `POST http://localhost:8000/api/chat`，请求体包含 `session_id` 和用户输入。
- Agent 判断、工具选择、工具执行、工具结果回填、max_steps、异常处理和 session memory 都在后端 `AgentRuntime` 中完成。
- 切换或加载已有 session 时，前端调用 `GET /api/session/{session_id}` 展示后端保存的 `messages` 和 `traces`。
- 跨轮次继续执行依赖后端 JSON session memory；前端不会自行推断“刚才的任务”或补造工具结果。

## Web API

启动后默认监听 `http://127.0.0.1:8000`。

- `GET /api/health`: 健康检查。
- `POST /api/chat`: 调用现有 AgentRuntime 运行一轮对话。
- `GET /api/session/{session_id}`: 查看 session JSON。
- `GET /api/sessions`: 查看已保存 session 列表。
- `GET /api/trace/{session_id}`: 查看指定 session 的 trace。

`POST /api/chat` 请求示例：

```json
{
  "session_id": "demo",
  "message": "计算 23 * 19"
}
```

响应示例：

```json
{
  "session_id": "demo",
  "answer": "...",
  "trace": []
}
```

CORS 允许 `localhost` / `127.0.0.1` 本地前端访问。

## LLM 配置

本项目真实 LLM API 固定为阿里云百炼 / 通义千问 OpenAI-compatible Chat Completions 接口。可以使用 `openai` Python SDK 作为兼容客户端，但不会调用 OpenAI 官方 API。

环境变量：

- `DASHSCOPE_API_KEY`: 阿里云百炼 API Key，真实调用必填。
- `QWEN_BASE_URL`: 默认 `https://dashscope.aliyuncs.com/compatible-mode/v1`。
- `QWEN_MODEL`: 默认 `qwen-plus`。

代码通过 `os.getenv` 读取本地环境变量；`.env` 只作为可选辅助加载方式，且不会覆盖当前终端或系统中已经存在的环境变量。

代码会拒绝非 DashScope 域名的 `QWEN_BASE_URL`，避免误连 OpenAI 官方服务或其他非题目要求的服务。

## memory 召回时机

在每轮用户输入进入主循环后、调用 LLM 选择工具前，根据 `session_id` 和当前用户消息召回相关 memory。

初步策略：

- 先加载 session 中已有的历史消息、todo 状态和 pending tool calls。
- 再根据当前用户输入召回相关 memory。
- 最后把召回结果作为上下文注入本轮 prompt。

## trace 查看方式

当前 trace 会随 session 一起保存到 `.mini_agent_sessions/<session_id>.json` 的 `traces` 字段。

`traces` 数组中每条对象记录一个事件，例如：

- `session_loaded`
- `memory_recalled`
- `llm_action_received`
- `final_rejected`
- `tool_missing`
- `tool_executed`
- `final_answer`
- `max_steps_reached`
- `error`

查看方式：

```powershell
Get-Content .mini_agent_sessions\demo.json
```

## LLM action 协议

system prompt 强制模型只输出 JSON action。允许的形态只有：

```json
{"type":"final","answer":"..."}
```

```json
{"type":"tool_call","tool":"calculator","args":{"expression":"1+1"}}
```

`AgentRuntime` 会解析 JSON action 并执行本地工具。模型输出如果带 Markdown code fence 或前后解释文本，`llm.py` 会尝试提取和修复第一个 JSON object；仍无法解析时，runtime 会记录 `error` trace，并返回可读的安全终止答案。

## demo 对话

可复现跨轮次命令：

```powershell
python -m mini_agent.cli --session demo "创建一个任务：调研 Agent runtime，并先查一下相关资料"
python -m mini_agent.cli --session demo "继续刚才的任务，告诉我当前进度"
```

第一轮必须在已配置真实 `DASHSCOPE_API_KEY` 的情况下运行，完整经过 AgentRuntime 主循环和通义千问 JSON action 决策：

- 调用 `mock_search`
- 调用 `todo.create`
- 返回任务 ID，例如 `todo-1`
- 返回当前状态，例如 `pending`

第二轮会加载同一个 `demo` session：

- 恢复上一轮保存的 todo/task 状态
- 调用 `todo.get`
- 基于已有 `todo-1` 状态继续回答
- 不把第二轮当成全新问题

输出会包含最终回答、每一步 trace，以及本轮执行过的工具调用摘要。

注意：本项目不提供本地 deterministic fallback。未配置 `DASHSCOPE_API_KEY` 时，Web UI/CLI 会返回 LLM 配置错误，不会伪造工具调用。

## 录屏与记录

- 录屏说明：[docs/RECORDING_GUIDE.md](docs/RECORDING_GUIDE.md)
- AI Prompt 与问题解决记录：[docs/AI_PROMPTS_AND_SOLUTIONS.md](docs/AI_PROMPTS_AND_SOLUTIONS.md)

预期跨轮次示例：

```text
User: 帮我创建一个任务：明天出门前看北京天气，如果下雨提醒我带伞。
Agent: 已创建任务，并保存到 session demo。

User: 刚才那个任务进展如何？
Agent: 我从 session demo 恢复了状态。当前任务仍在等待天气检查，todo 状态为 pending。
```

## 禁止依赖

本项目不得引入 LangChain Agent、OpenAI Agents SDK、AutoGen、CrewAI、OpenHands、LlamaIndex Agent 等现成 Agent 框架。
