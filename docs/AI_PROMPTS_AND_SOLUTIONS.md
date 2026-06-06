# AI Prompt 与问题解决记录

## 题目 Prompt

从零实现一个最小可用 Agent：

- 支持多轮对话和 session 维护。
- 不直接依赖现成 Agent 框架完成主流程。
- 核心 runtime 自己实现。
- 支持接收输入、判断回答或工具调用、执行工具、读取工具结果、继续直到最终答案。
- 至少 3 个工具。
- 支持最大步数限制、异常处理、工具调用 trace、跨轮次继续执行。
- 使用真实 LLM API，且真实 LLM API 为阿里云百炼 / 通义千问。

## Runtime 设计 Prompt

模型必须只输出 JSON action：

```json
{"type":"final","answer":"..."}
```

```json
{"type":"tool_call","tool":"calculator","args":{"expression":"1+1"}}
```

本项目不使用模型内置 tool calling。`AgentRuntime` 负责解析 JSON action、校验工具、执行工具、把工具结果写回 messages，并进入下一步循环。

## 问题解决记录

1. 工具调用安全性：
   `calculator` 不使用任意 `eval`，改用 Python AST allowlist，仅允许数字、括号和简单数学运算。

2. 多轮状态：
   通义千问 Chat Completions API 本身是无状态接口，因此 session 由本项目保存为 JSON 文件。每轮先 `load_session`，再追加用户消息、召回 memory、调用 LLM，最后 `save_session`。

3. 工具结果回填：
   工具返回统一 `ToolResult`，runtime 将其序列化为 `tool` message，下一次 LLM 调用可读取上一步工具结果。

4. 模型输出不稳定：
   `llm.py` 对模型输出做 JSON 解析和轻量修复，支持剥离 Markdown code fence、提取第一个 JSON object。仍无法解析时抛出 `LLMActionError`，runtime 记录 `error` trace 并返回可读错误。

5. 防止误用 OpenAI 官方服务：
   代码使用 `openai` Python SDK 作为兼容客户端，但 `QWEN_BASE_URL` 被限制为 `https://dashscope.aliyuncs.com/compatible-mode/v1` 所在的 DashScope 域名。

6. 真实模型约束：
   项目不提供本地 deterministic fallback。没有 `DASHSCOPE_API_KEY` 时，runtime 会记录 `LLMConfigurationError` 并返回可读错误；录屏演示真实模型能力时必须配置阿里云百炼 API Key。
