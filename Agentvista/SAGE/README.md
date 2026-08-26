# SAGE Agent Framework

[English](README.md) | [简体中文](README_zh.md)

SAGE is a lightweight framework for building model-powered agents and tools. It separates the parts that are commonly repeated in agent projects: API endpoints, model capabilities, provider-specific request formats, generation settings, conversation history, multimodal messages, and Python tools.

With SAGE, an application can focus on what an agent should do. The framework handles how a request is validated, translated, sent to an OpenAI-compatible endpoint, and converted back into a consistent response.

## Quick Start

Run examples from the directory that contains `SAGE/`. The current framework requires Python 3.10 or newer and the OpenAI Python SDK:

```bash
python -m pip install openai
```

Configure an OpenAI-compatible endpoint and create an agent:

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
    system_prompt="You are a concise and helpful assistant.",
)

print(agent.run("What can you help me with?"))
```

## How the Pieces Fit Together

You can think of SAGE as a small set of building blocks:

| Component | Simple analogy | Responsibility |
|---|---|---|
| `EndpointConfig` | Address book | Stores the API URL, key, timeout, and headers. |
| `ModelProfile` | Model capability sheet | Declares supported API modes, parameters, media, and output formats. |
| Adapter | Translator | Converts common SAGE settings into provider-specific request fields. |
| `LLM` | Model gateway | Selects a Profile and Adapter, sends requests, retries temporary failures, and returns `LLMResponse`. |
| `Message` | Message package | Holds text and optional image or video attachments. |
| `Agent` | Agent runtime | Combines an LLM, a system prompt, per-agent settings, and conversation history. |
| `Tool` | Executable skill | Describes a Python function and its JSON-style parameter schema. |
| `ToolRegistry` | Toolbox | Registers, lists, finds, and executes tools. |

A normal model request follows this path:

```text
Application
    │
    ▼
Agent ── stores the system prompt and conversation history
    │
    ▼
LLM ── finds the ModelProfile for the model name
    │
    ▼
Adapter ── validates capabilities and translates request fields
    │
    ▼
Endpoint ── sends the request to an OpenAI-compatible service
    │
    ▼
LLMResponse ── returns text and token usage
```

Tools form a separate path:

```text
ToolRegistry ──► Tool ──► Python function ──► result
```

SAGE intentionally keeps model calls and tool execution separate. A project-specific orchestration layer can decide when a model-generated tool call should be executed.

## Project Structure

```text
SAGE/
├── core/
│   ├── agent.py                 # Agent runtime and conversation history
│   ├── config.py                # Endpoint, generation, output, agent, and retry settings
│   ├── endpoints.py             # Reusable endpoint instances
│   ├── exceptions.py            # Framework exception types
│   ├── llm.py                   # Unified model entry point
│   ├── media.py                 # Local-file and URL image/video inputs
│   ├── message.py               # Text and multimodal messages
│   ├── response.py              # Unified model response
│   ├── adapters/
│   │   ├── base.py              # Adapter interface and capability validation
│   │   ├── openai_compatible.py # Shared OpenAI-compatible implementation
│   │   ├── gpt.py               # GPT parameter mapping
│   │   ├── qwen.py              # Qwen parameter mapping
│   │   ├── deepseek.py          # DeepSeek parameter mapping
│   │   └── registry.py          # Adapter registry
│   └── profiles/
│       ├── base.py              # ModelProfile definition
│       ├── gpt.py               # GPT profiles
│       ├── qwen.py              # Qwen profiles
│       ├── deepseek.py          # DeepSeek profiles
│       └── registry.py          # Model-name-to-Profile registry
├── tools/
│   ├── base.py                  # Tool definition and execution
│   ├── registry.py              # Tool registration and lookup
│   └── web/
│       └── search.py            # Serper.dev Google web search tool
├── examples/
│   ├── example_gpt55.py         # Agent and image-input example
│   ├── example_tools.py         # Tool definition and execution example
│   ├── example_memory.py        # Four-memory-system example
│   ├── example_rag.py           # RAG indexing and retrieval example
│   └── example_web_search.py    # Google web search example
├── README.md                    # English documentation
└── README_zh.md                 # Simplified Chinese documentation
```

The project uses namespace-package-style directories, so `__init__.py` files are not required when the parent directory is on `PYTHONPATH`.

## Endpoint Configuration

An endpoint describes where requests are sent. It is independent of the model name:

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

Do not commit real API keys. Read them from environment variables or another private configuration source.

`SAGE/core/endpoints.py` provides two cached endpoint factories:

| Factory | Environment variables |
|---|---|
| `get_vapi_endpoint()` | `VAPI_API_URL`, `VAPI_API_KEY` |
| `get_silicon_endpoint()` | `SILICON_API_URL`, `SILICON_API_KEY` |

Each factory reads only its own environment variables when first called and reuses the resulting `EndpointConfig`. Configure only the gateway your application uses. For example, VAPI requires:

```bash
export VAPI_API_URL="https://example.com/v1"
export VAPI_API_KEY="<PRIVATE_KEY>"
```

For a custom gateway, creating `EndpointConfig` directly is the simplest option.

## Models, Profiles, and Adapters

The model name passed to `LLM` is looked up in `PROFILE_REGISTRY`. This lookup is explicit, not fuzzy: an unregistered name must be given a `ModelProfile` directly or added to the registry.

```text
model name ──► PROFILE_REGISTRY ──► ModelProfile ──► Adapter
```

Current built-in profiles:

| Model name | API modes | Images | Native video | Output formats |
|---|---|---:|---:|---|
| `gpt-5.5` | Chat Completions, Responses | Yes | No | text, JSON object, JSON schema |
| `gpt-5.6-sol` | Chat Completions | Yes | No | text, JSON object, JSON schema |
| `Qwen/Qwen3.5-397B-A17B` | Chat Completions | Yes | Yes | text |
| `qwen-vl-max` | Chat Completions | Yes | Yes | text |
| `deepseek-v4-pro` | Chat Completions | No | No | text |

These entries describe the routes currently configured by the framework. The actual gateway must also support the declared capabilities.

Select an API mode when constructing `LLM`:

```python
llm = LLM(
    endpoint=endpoint,
    model="gpt-5.5",
    api_mode="responses",
)
```

SAGE rejects an API mode that is not listed by the selected Profile.

## Generation and Output Settings

`GenerationConfig` provides one vocabulary for common model settings:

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

The Adapter sends only fields supported by the selected Profile. Unsupported combinations raise `LLMConfigError` before the request is sent.

Output formats are configured separately:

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

Model defaults belong to `LLM`. A particular Agent can override them with `AgentConfig`:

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

Only non-`None` generation fields override the LLM defaults.

## Messages and Conversation History

Calling `Agent.run()` with text automatically creates a user message, sends the full history, and stores the assistant reply:

```python
agent.run("My name is Alex.")
agent.run("What is my name?")

history = agent.get_history()
agent.clear_history()
```

You can also construct messages directly:

```python
from SAGE.core.message import Message


message = Message(
    role="user",
    content="Summarize this input.",
    metadata={"request_id": "demo-001"},
)

agent.add_message(message)
```

`timestamp` and `metadata` are stored inside the framework but are not included in the model API message returned by `Message.to_dict()`.

## Images and Videos

A local file is read and converted into a Base64 Data URL automatically:

```python
from SAGE.core.message import Message


message = Message(role="user", content="Describe this image.")
message.add_image(
    "images/example.jpg",
    source_type="file",
    detail="high",
)

print(agent.run(message))
```

An online image URL is preserved as a URL:

```python
message = Message(role="user", content="What is shown here?")
message.add_image(
    "https://example.com/image.jpg",
    source_type="url",
)
```

Videos use the same `file` and `url` source types:

```python
message = Message(role="user", content="Summarize this video.")
message.add_video("videos/example.mp4", source_type="file")
```

Media input is checked against the Model Profile before a request is sent. Native video is currently supported only through Chat Completions for profiles that declare `supports_video=True`; Responses API video input is rejected by the current adapter.

## Tools

A `Tool` combines a name, a description, an object-shaped parameter schema, and a Python function:

```python
from SAGE.tools.base import Tool
from SAGE.tools.registry import ToolRegistry


def calculate_total(price: float, quantity: int) -> float:
    return price * quantity


calculate_total_tool = Tool(
    name="calculate_total",
    description="Calculate the total price for a quantity of items.",
    parameters={
        "type": "object",
        "properties": {
            "price": {
                "type": "number",
                "description": "Price of one item.",
            },
            "quantity": {
                "type": "integer",
                "description": "Number of items.",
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

The framework checks the basic tool definition when a `Tool` is created. `Tool.run()` passes the provided arguments to the Python function. It does not yet perform complete runtime JSON Schema validation.

`ToolRegistry` supports:

```python
registry.register(tool)
registry.get("tool_name")
registry.list_tools()
registry.get_definitions()
registry.execute("tool_name", arguments)
registry.unregister("tool_name")
```

Registering a tool does not automatically expose it to a model or execute model-generated calls. That decision belongs to the application orchestration layer.

## Responses and Errors

Every Adapter returns the same response type:

```python
LLMResponse(
    text="model output",
    input_tokens=120,
    output_tokens=40,
)
```

`LLM.complete()` retries temporary timeout, connection, rate-limit, HTTP 408, and server-side failures according to `RetryConfig`. Authentication, permission, invalid configuration, and other non-retryable failures are converted into SAGE exception types.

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

## Adding a Model

Adding a model normally requires these steps:

1. Define a `ModelProfile` under `core/profiles/`.
2. Add the exact model route name to `PROFILE_REGISTRY`.
3. Reuse an existing Adapter when its request fields already match.
4. Otherwise, implement a small Adapter and add it to `ADAPTER_REGISTRY`.
5. Verify the API modes, thinking fields, output formats, and media support declared by the Profile.

Detailed in-repository guidance is available in:

- [`core/profiles/add_model_prompts.md`](core/profiles/add_model_prompts.md)
- [`core/adapters/add_model_prompts.md`](core/adapters/add_model_prompts.md)

An application can also pass a `ModelProfile` directly to `LLM` without adding it to the global Profile registry.

## Current Scope

The current SAGE framework provides reusable low-level building blocks. It already includes:

- endpoint and model configuration;
- explicit model capability profiles;
- GPT, Qwen, and DeepSeek request adapters;
- Chat Completions and Responses API support;
- generation, output, retry, and error handling;
- text, image, and video messages;
- Agent conversation history;
- Python tool definitions and a tool registry.

The following higher-level features are intentionally not part of the current framework yet:

- a built-in planning or multi-agent workflow;
- an automatic model-tool execution loop;
- provider-specific native tool-call schema conversion;
- complete runtime JSON Schema argument validation;
- asynchronous or parallel tool execution;
- persistent conversation storage.

These pieces can be added by an application using the existing Agent, LLM, Message, Tool, and ToolRegistry building blocks.
