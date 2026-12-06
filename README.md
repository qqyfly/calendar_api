# Cal.com API v2 Gemini Chatbot

基于 **Google Gemini (`google-genai`)** 与 **Cal.com API v2** 的 Python 对话式日程管理 Chatbot（第一版：聚焦通过自然语言准确调用 Cal.com API v2 暴露的核心接口）。

## 功能与覆盖的 Cal.com API v2 接口

通过 Gemini Function Calling 自动调用以下 Cal.com API v2 核心端点，并按接口规范自动注入对应的 `cal-api-version` 请求头：

- **Profile**：`GET /v2/me`
- **Schedules**：`GET/POST /v2/schedules`、`GET /v2/schedules/default`、`GET/PATCH/DELETE /v2/schedules/{scheduleId}`
- **Event Types**：`GET/POST /v2/event-types`、`GET/PATCH/DELETE /v2/event-types/{eventTypeId}`
- **Slots & Reservations**：`GET /v2/slots`、`POST /v2/slots/reservations`、`GET/DELETE /v2/slots/reservations/{uid}`
- **Bookings**：`GET/POST /v2/bookings`、`GET /v2/bookings/{bookingUid}`、`POST .../reschedule|cancel|confirm|decline`
- **Calendars & OOO**：`GET /v2/calendars`、`GET /v2/calendars/busy-times`、`GET/POST /v2/me/ooo`、`DELETE /v2/me/ooo/{oooId}`

默认时区：`Europe/Helsinki`。

## 目录结构

```text
calendar_api/
├── .gitignore
├── .python-version            # 本地 pyenv 虚拟环境 (calendar_api)
├── LICENSE
├── README.md
├── config.example.yaml        # 配置文件模板
├── config.yaml                # 本地真实配置文件（已在 .gitignore 忽略）
├── pyproject.toml             # 项目元数据、依赖、pytest/ruff 配置
├── main.py                    # 快捷入口 (`python main.py`)
├── src/
│   └── calendar_api/
│       ├── __init__.py
│       ├── config.py          # YAML 配置加载与 Pydantic 校验
│       ├── calcom_client.py   # Cal.com API v2 HTTP 客户端
│       ├── tools.py           # 暴露给 Gemini 的工具函数集合
│       ├── agent.py           # Gemini 多轮对话与工具编排
│       └── cli.py             # 终端交互式 CLI 与 API 调用调试追踪
└── tests/
    ├── test_config.py
    ├── test_calcom_client.py
    ├── test_tools.py
    └── test_agent.py
```

## 环境准备（本地 pyenv 虚拟环境）

本项目使用项目根目录的本地 pyenv 虚拟环境（`.python-version` 指定为 `calendar_api`）：

```bash
# 如在其他机器首次克隆，先创建并绑定本地 pyenv 环境
pyenv virtualenv 3.13.16 calendar_api
pyenv local calendar_api

# 安装项目及开发依赖
pip install -e ".[dev]"
```

> 提示：如果你的 shell 中全局设置了 `PYENV_VERSION` 环境变量，运行前可先执行 `unset PYENV_VERSION` 使 `.python-version` 生效。

## 配置 API Key

1. 复制模板（如本地尚未存在 `config.yaml`）：
   ```bash
   cp config.example.yaml config.yaml
   ```
2. 编辑 `config.yaml`，填入真实的 API Key：
   - `gemini.api_key`：在 [Google AI Studio](https://aistudio.google.com/) 创建的 Gemini API Key（Google AI Pro 订阅用户可在 AI Studio 领取每月赠送的 API credits）。
   - `calcom.api_key`：在 Cal.com Dashboard (`Settings -> Developer -> API keys`) 生成的 API v2 Key（前缀通常为 `cal_live_`）。

```yaml
gemini:
  api_key: "YOUR_GEMINI_API_KEY"
  model: "gemini-4-hydrogen"
  temperature: 0.2
  max_tool_calls_per_turn: 10

calcom:
  api_key: "cal_live_YOUR_CALCOM_API_KEY"
  base_url: "https://api.cal.com/v2"
  timeout_seconds: 20.0

app:
  default_timezone: "Europe/Helsinki"
  debug: true
```

## 运行 Chatbot

```bash
# 方式一：通过 main.py 启动
python main.py

# 方式二：通过已安装的 CLI 命令启动
cal-chat

# 可选参数：指定配置文件、切换模型或关闭 debug 输出
cal-chat --config config.yaml --model gemini-4-hydrogen --no-debug
```

交互内置命令：
- `/tools`：查看当前暴露给 Gemini 的全部 Cal.com API v2 工具
- `/debug`：实时开关 Cal.com API 请求/响应调试日志
- `/reset`：清空对话上下文并刷新系统时间
- `/help`：显示帮助
- `/exit`：退出

## 运行测试与代码检查

```bash
pytest
ruff check src tests main.py
```
