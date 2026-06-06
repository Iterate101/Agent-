# Project Instructions

这是一个笔试项目：从零实现最小可用 Agent。

硬性要求：
- 不使用 LangChain Agent、OpenAI Agents SDK、AutoGen、CrewAI、OpenHands、LlamaIndex Agent 等现成 Agent 框架。
- 可以使用 OpenAI Python SDK 调用真实 LLM API。
- Agent runtime 必须自己实现，包括：
  - session 加载与保存
  - 主循环
  - 工具选择
  - 工具执行
  - 工具结果回填
  - max_steps 限制
  - 异常处理
  - trace 日志
- 至少实现 4 个工具：
  - calculator
  - mock_search
  - todo
  - weather
- 支持跨轮次继续执行：
  - 第一轮创建任务并保存状态
  - 第二轮用户询问进度时，基于同一 session 恢复任务状态
- 所有代码需要有 pytest 测试。
- README 必须说明：
  - 运行方式
  - 系统设计
  - memory 召回时机
  - trace 查看方式
  - demo 对话