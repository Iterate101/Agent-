# 录屏说明

建议录屏时长 5-8 分钟。主线使用 Web UI 演示，CLI 只作为备选验证方式。

## 录屏前准备

1. 不要在录屏中暴露真实 `DASHSCOPE_API_KEY`。推荐使用本机/当前终端环境变量；如果需要展示 `.env`，请先打码 API Key。
2. 确认依赖安装完成：

   ```powershell
   pip install -r requirements.txt
   cd frontend
   npm install
   cd ..
   ```

3. 运行自动化测试：

   ```powershell
   python -m pytest
   cd frontend
   npm run build
   cd ..
   ```

4. 简要展示依赖文件，说明没有引入 LangChain、OpenAI Agents SDK、AutoGen、CrewAI、OpenHands、LlamaIndex Agent 等现成 Agent 框架。

## 启动服务

打开两个终端。

终端 1 启动后端：

```powershell
uvicorn mini_agent.web_app:app --reload --port 8000
```

终端 2 启动前端：

```powershell
cd frontend
npm run dev
```

浏览器打开：

```text
http://127.0.0.1:5173
```

可以先访问后端健康检查：

```text
http://127.0.0.1:8000/api/health
```

## Web UI 演示脚本

### 1. 说明系统边界

在浏览器中展示页面顶部 `Mini Agent Runtime`。

说明：

- 左侧只维护 `session_id`，默认 `demo`。
- 中间只展示用户 / 助手消息。
- 右侧只展示后端返回的 trace。
- 前端不实现 Agent 判断逻辑，不 mock LLM。
- Agent 判断、工具调用、工具结果回填、max_steps、异常处理和 session memory 都在后端 `AgentRuntime` 完成。

### 2. 第一轮：创建任务并查资料

左侧 session 保持 `demo`。

在聊天框输入：

```text
创建一个任务：调研 Agent runtime，并先查一下相关资料
```

发送后重点展示：

- 中间出现 user 消息和 assistant 最终回答。
- assistant 返回任务 ID，例如 `todo-1`。
- assistant 返回当前状态，例如 `pending`。
- 右侧 trace 中出现 `mock_search` 工具调用。
- 右侧 trace 中出现 `todo` 工具调用，参数里 `action` 为 `create`。
- 工具结果中可以看到创建出的 todo/task。

### 3. 第二轮：继续同一个 session

保持左侧 session 仍为 `demo`。

在聊天框输入：

```text
继续刚才的任务，告诉我当前进度
```

发送后重点展示：

- 后端从同一个 `demo` session 恢复上一轮的 todo/task。
- 右侧 trace 中出现 `todo` 工具调用，参数里 `action` 为 `get`。
- assistant 回答基于已有 `todo-1` 状态继续说明当前进度。
- 说明这不是把第二轮当成全新问题，而是依赖后端 JSON session memory。

### 4. 切换 session 验证隔离

把左侧 session 改成一个新值，例如：

```text
demo-new
```

点击 `加载会话`。

重点展示：

- 如果后端没有这个 session，会提示未找到。
- 再切回 `demo` 并点击 `加载会话`，页面从后端读取已有 `messages` 和 `traces`。
- 说明跨轮次历史来自后端 session 文件，不来自前端本地推断。

### 5. 展示持久化文件

在终端打开 session 文件：

```powershell
Get-Content .mini_agent_sessions\demo.json
```

重点展示字段：

- `messages`
- `todos` / `tasks`
- `traces`
- `updated_at`

说明通义千问 Chat Completions API 是无状态接口，多轮状态由本项目自己维护。

## 可选 CLI 备份演示

如果浏览器录制不方便，可以用 CLI 复现同样流程：

```powershell
python -m mini_agent.cli --session demo "创建一个任务：调研 Agent runtime，并先查一下相关资料"
python -m mini_agent.cli --session demo "继续刚才的任务，告诉我当前进度"
```

CLI 输出同样包含：

- `Final Answer`
- `Step Trace`
- `Tool Calls`

## 真实 LLM 说明

如果录屏时使用真实阿里云百炼 / 通义千问 API，请展示环境变量名称，但不要展示完整 Key：

```powershell
$env:DASHSCOPE_API_KEY="***"
$env:QWEN_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:QWEN_MODEL="qwen-plus"
```

项目代码通过 `os.getenv` 读取本地环境变量；`.env` 只是可选辅助方式，不是必须。

如果没有配置 `DASHSCOPE_API_KEY`，Web UI/CLI 会返回 LLM 配置错误并记录 trace，不会启用本地 deterministic fallback，也不会伪造工具调用。录屏演示真实模型能力时必须配置阿里云百炼 API Key。
