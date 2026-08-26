# SAGE 智能体框架

[English](README.md) | [简体中文](README_zh.md)

SAGE 是一个用于构建大模型智能体和工具的轻量框架。它把智能体项目中经常重复的部分拆成了可以组合的模块：API 中转站、模型能力、厂商请求格式、生成配置、对话历史、多模态消息和 Python 工具。

使用 SAGE 时，业务代码可以主要关心“智能体要完成什么任务”。请求校验、参数转换、中转站调用、临时错误重试和统一响应等工作由框架处理。

完整的分层架构、调用时序和扩展边界见 [SAGE 核心架构](ARCHITECTURE_zh.md)。

## 快速开始

请在包含 `SAGE/` 的目录下运行示例。当前框架需要 Python 3.10 或更高版本，以及 OpenAI Python SDK：

```bash
python -m pip install openai
```

配置一个 OpenAI 兼容中转站，然后创建智能体：

```python
import os

from SAGE.core.agent import Agent
from SAGE.core.config import EndpointConfig, GenerationConfig
from SAGE.core.llm import LLM


endpoint = EndpointConfig(
    name="my_gateway",
    base_url=os.environ["SAGE_API_URL"],
    api_key=os.environ["SAGE_API_KEY"],
    timeout=120,
)

llm = LLM(
    endpoint=endpoint,
    model="gpt-5.5",
    default_generation=GenerationConfig(
        max_output_tokens=4096,
        temperature=0,
    ),
)

agent = Agent(
    name="assistant",
    llm=llm,
    system_prompt="你是一个简洁、有帮助的助手。",
)

print(agent.run("你能帮助我做什么？"))
```

## 各个组件是怎样配合的

可以把 SAGE 理解成一组用于搭建智能体的积木：

| 组件 | 简单理解 | 负责什么 |
|---|---|---|
| `EndpointConfig` | 中转站地址簿 | 保存 API 地址、密钥、超时和请求头。 |
| `ModelProfile` | 模型能力说明书 | 声明模型支持的 API、参数、媒体和输出格式。 |
| Adapter | 接口翻译器 | 把 SAGE 的统一配置转换成厂商接口字段。 |
| `LLM` | 统一模型入口 | 选择 Profile 和 Adapter、发送请求、重试临时错误并返回 `LLMResponse`。 |
| `Message` | 消息包裹 | 保存文本以及可选的图片和视频附件。 |
| `Agent` | 智能体运行主体 | 组合模型、系统提示词、单个智能体配置和对话历史。 |
| `Tool` | 一个可执行能力 | 描述一个 Python 函数及其 JSON 风格参数结构。 |
| `ToolRegistry` | 工具箱 | 注册、列出、查找和执行工具。 |

一次普通模型请求会经过下面的路径：

```text
应用代码
    │
    ▼
Agent ── 保存系统提示词和对话历史
    │
    ▼
LLM ── 根据模型名查找 ModelProfile
    │
    ▼
Adapter ── 检查模型能力并转换请求字段
    │
    ▼
Endpoint ── 向 OpenAI 兼容服务发送请求
    │
    ▼
LLMResponse ── 返回文本和 Token 用量
```

工具走的是另一条独立路径：

```text
ToolRegistry ──► Tool ──► Python 函数 ──► 执行结果
```

SAGE 有意把模型调用和工具执行分开。具体项目可以在自己的编排层中决定什么时候执行模型生成的工具调用。

## 项目结构

```text
SAGE/
├── core/
│   ├── agent.py                 # Agent 运行和对话历史
│   ├── config.py                # 中转站、生成、输出、Agent 和重试配置
│   ├── endpoints.py             # 可复用的中转站配置实例
│   ├── exceptions.py            # 框架异常类型
│   ├── llm.py                   # 统一模型入口
│   ├── media.py                 # 本地文件和 URL 图片/视频输入
│   ├── message.py               # 文本和多模态消息
│   ├── response.py              # 统一模型响应
│   ├── adapters/
│   │   ├── base.py              # Adapter 接口和模型能力校验
│   │   ├── openai_compatible.py # OpenAI 兼容接口公共实现
│   │   ├── gpt.py               # GPT 参数转换
│   │   ├── qwen.py              # Qwen 参数转换
│   │   ├── deepseek.py          # DeepSeek 参数转换
│   │   └── registry.py          # Adapter 注册表
│   └── profiles/
│       ├── base.py              # ModelProfile 定义
│       ├── gpt.py               # GPT Profile
│       ├── qwen.py              # Qwen Profile
│       ├── deepseek.py          # DeepSeek Profile
│       └── registry.py          # 模型名到 Profile 的注册表
├── tools/
│   ├── base.py                  # Tool 定义和执行
│   ├── registry.py              # 工具注册和查找
│   └── web/
│       └── search.py            # Serper.dev Google 联网搜索工具
├── examples/
│   ├── example_gpt55.py         # Agent 和图片输入示例
│   ├── example_tools.py         # 工具定义和执行示例
│   ├── example_memory.py        # 四种记忆的组装和使用示例
│   ├── example_rag.py           # RAG 索引和检索示例
│   └── example_web_search.py    # Google 联网搜索示例
├── README.md                    # 英文文档
└── README_zh.md                 # 简体中文文档
```

项目使用命名空间包形式组织目录。当父目录已经位于 `PYTHONPATH` 中时，不要求存在 `__init__.py`。

## 配置中转站

Endpoint 表示请求要发送到哪里，它和模型名称相互独立：

```python
from SAGE.core.config import EndpointConfig


endpoint = EndpointConfig(
    name="company_gateway",
    base_url="https://api.example.com/v1",
    api_key="your-private-key",
    protocol="openai_compatible",
    timeout=120,
    headers={"X-Project": "demo"},
)
```

不要把真实 API 密钥提交到代码仓库。应当从环境变量或其他私有配置来源读取。

`SAGE/core/endpoints.py` 提供两个带缓存的 Endpoint 工厂函数：

| 工厂函数 | 环境变量 |
|---|---|
| `get_vapi_endpoint()` | `VAPI_API_URL`、`VAPI_API_KEY` |
| `get_silicon_endpoint()` | `SILICON_API_URL`、`SILICON_API_KEY` |

每个工厂函数仅在第一次调用时读取自身所需的环境变量，之后复用同一个 `EndpointConfig`。只需配置应用实际使用的网关。例如，VAPI 需要：

```bash
export VAPI_API_URL="https://example.com/v1"
export VAPI_API_KEY="<PRIVATE_KEY>"
```

如果使用自定义网关，直接创建 `EndpointConfig` 是最简单的方式。

## 模型、Profile 和 Adapter

`LLM` 会使用传入的模型名查询 `PROFILE_REGISTRY`。这里使用的是明确匹配，而不是模糊猜测：没有注册的模型名必须显式传入 `ModelProfile`，或者先加入注册表。

```text
模型名 ──► PROFILE_REGISTRY ──► ModelProfile ──► Adapter
```

当前内置的 Profile：

| 模型名 | API 模式 | 图片 | 原生视频 | 输出格式 |
|---|---|---:|---:|---|
| `gpt-5.5` | Chat Completions、Responses | 支持 | 不支持 | 文本、JSON 对象、JSON Schema |
| `gpt-5.6-sol` | Chat Completions | 支持 | 不支持 | 文本、JSON 对象、JSON Schema |
| `Qwen/Qwen3.5-397B-A17B` | Chat Completions | 支持 | 支持 | 文本 |
| `qwen-vl-max` | Chat Completions | 支持 | 支持 | 文本 |
| `deepseek-v4-pro` | Chat Completions | 不支持 | 不支持 | 文本 |

这些配置描述的是当前框架使用的模型路由，实际中转站也必须支持 Profile 声明的能力。

创建 `LLM` 时可以选择 API 模式：

```python
llm = LLM(
    endpoint=endpoint,
    model="gpt-5.5",
    api_mode="responses",
)
```

如果所选 Profile 不支持这个 API 模式，SAGE 会直接拒绝该配置。

## 生成配置和输出格式

`GenerationConfig` 使用统一字段表示常见模型参数：

```python
from SAGE.core.config import GenerationConfig


generation = GenerationConfig(
    max_output_tokens=4096,
    temperature=0,
    top_p=0.9,
    seed=42,
    stop=["END"],
    reasoning_effort="medium",
)
```

Adapter 只会发送所选 Profile 支持的字段。不支持的配置组合会在发送请求前抛出 `LLMConfigError`。

输出格式单独配置：

```python
from SAGE.core.config import OutputConfig


text_output = OutputConfig(format="text")
json_output = OutputConfig(format="json_object")
schema_output = OutputConfig(
    format="json_schema",
    schema={
        "type": "object",
        "properties": {"answer": {"type": "string"}},
        "required": ["answer"],
        "additionalProperties": False,
    },
)
```

模型的默认配置放在 `LLM` 中，某个 Agent 可以通过 `AgentConfig` 覆盖它：

```python
from SAGE.core.config import AgentConfig, GenerationConfig, OutputConfig


agent = Agent(
    name="deterministic-agent",
    llm=llm,
    config=AgentConfig(
        generation=GenerationConfig(
            max_output_tokens=1024,
            temperature=0,
        ),
        output=OutputConfig(format="text"),
    ),
)
```

只有不为 `None` 的生成字段会覆盖 LLM 默认值。

## 消息和对话历史

使用文本调用 `Agent.run()` 时，Agent 会自动创建用户消息、发送完整历史并保存模型回复：

```python
agent.run("我的名字是 Alex。")
agent.run("我的名字是什么？")

history = agent.get_history()
agent.clear_history()
```

也可以直接创建消息：

```python
from SAGE.core.message import Message


message = Message(
    role="user",
    content="请总结这段内容。",
    metadata={"request_id": "demo-001"},
)

agent.add_message(message)
```

`timestamp` 和 `metadata` 会保存在框架内部，但不会包含在 `Message.to_dict()` 生成的模型 API 消息中。

## 图片和视频

本地文件会被自动读取并转换成 Base64 Data URL：

```python
from SAGE.core.message import Message


message = Message(role="user", content="请描述这张图片。")
message.add_image(
    "images/example.jpg",
    source_type="file",
    detail="high",
)

print(agent.run(message))
```

在线图片会保留为 URL：

```python
message = Message(role="user", content="这张图片里有什么？")
message.add_image(
    "https://example.com/image.jpg",
    source_type="url",
)
```

视频同样支持 `file` 和 `url` 两种来源：

```python
message = Message(role="user", content="请总结这个视频。")
message.add_video("videos/example.mp4", source_type="file")
```

发送请求前，框架会根据 Model Profile 检查媒体能力。目前原生视频只支持声明了 `supports_video=True` 的 Chat Completions Profile；当前 Adapter 会拒绝 Responses API 的视频输入。

## 工具

一个 `Tool` 由名称、描述、对象形式的参数结构和 Python 函数组成：

```python
from SAGE.tools.base import Tool
from SAGE.tools.registry import ToolRegistry


def calculate_total(price: float, quantity: int) -> float:
    return price * quantity


calculate_total_tool = Tool(
    name="calculate_total",
    description="计算指定数量商品的总价。",
    parameters={
        "type": "object",
        "properties": {
            "price": {
                "type": "number",
                "description": "单件商品的价格。",
            },
            "quantity": {
                "type": "integer",
                "description": "商品数量。",
            },
        },
        "required": ["price", "quantity"],
    },
    function=calculate_total,
)

registry = ToolRegistry()
registry.register(calculate_total_tool)

print(registry.get_definitions())
print(
    registry.execute(
        "calculate_total",
        {"price": 12.5, "quantity": 3},
    )
)
```

创建 `Tool` 时，框架会检查工具定义的基础结构。`Tool.run()` 会把传入参数交给 Python 函数，但目前不会执行完整的 JSON Schema 运行时校验。

`ToolRegistry` 支持：

```python
registry.register(tool)
registry.get("tool_name")
registry.list_tools()
registry.get_definitions()
registry.execute("tool_name", arguments)
registry.unregister("tool_name")
```

注册工具不会自动把工具发送给模型，也不会自动执行模型生成的工具调用。这部分应当由应用的编排层决定。

## 响应和异常

所有 Adapter 最终都会返回相同的响应类型：

```python
LLMResponse(
    text="模型输出",
    input_tokens=120,
    output_tokens=40,
)
```

`LLM.complete()` 会根据 `RetryConfig` 重试临时超时、连接失败、限流、HTTP 408 和服务器错误。鉴权失败、权限错误、无效配置和其他不可重试错误会转换成 SAGE 自己的异常类型。

```python
from SAGE.core.config import RetryConfig


retry = RetryConfig(
    max_attempts=3,
    initial_delay=1,
    multiplier=2,
    max_delay=30,
    jitter=True,
)
```

## 添加新模型

接入新模型通常需要以下步骤：

1. 在 `core/profiles/` 下定义 `ModelProfile`。
2. 把准确的模型路由名称加入 `PROFILE_REGISTRY`。
3. 如果请求字段与现有模型一致，直接复用已有 Adapter。
4. 如果存在厂商专属字段，实现一个小型 Adapter 并加入 `ADAPTER_REGISTRY`。
5. 检查 Profile 声明的 API 模式、思考字段、输出格式和媒体能力。

仓库内已有更具体的接入说明：

- [`core/profiles/add_model_prompts.md`](core/profiles/add_model_prompts.md)
- [`core/adapters/add_model_prompts.md`](core/adapters/add_model_prompts.md)

应用也可以直接向 `LLM` 传入一个 `ModelProfile`，不必加入全局注册表。

## 当前范围

当前 SAGE 提供的是可以复用的底层框架积木，已经包括：

- 中转站和模型配置；
- 明确的模型能力 Profile；
- GPT、Qwen 和 DeepSeek 请求 Adapter；
- Chat Completions 和 Responses API；
- 生成、输出、重试和异常处理；
- 文本、图片和视频消息；
- Agent 对话历史；
- Python 工具定义和工具注册表。

下面这些上层能力目前还没有内置到 SAGE 框架中：

- 内置规划流程或多智能体工作流；
- 模型与工具之间的自动执行循环；
- 厂商原生工具调用 Schema 转换；
- 完整的 JSON Schema 参数运行时校验；
- 异步或并行工具执行；
- 对话历史持久化。

具体应用可以使用已有的 Agent、LLM、Message、Tool 和 ToolRegistry 继续组装这些能力。
