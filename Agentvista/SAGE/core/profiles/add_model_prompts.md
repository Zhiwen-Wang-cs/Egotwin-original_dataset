# 新增模型 Profile 指南

当需要支持一个新模型版本时，先执行本指南。不要先修改 Adapter。

## 1. 判断是否只需要新增 Profile

如果新模型与现有模型使用相同的请求和响应格式，只需要新增 Profile。

例如：

- `gpt-5.6-sol` 与 `gpt-5.5` 都使用 GPT 字段格式，可以共用 `GPTAdapter`。
- 同一 Qwen 系列的新版本仍使用 `extra_body.enable_thinking`，可以共用 `QwenAdapter`。

只有字段结构发生变化时，才按照 `adapters/add_model_prompts.md` 微调或新增 Adapter。

## 2. 收集模型的真实接口信息

以实际网关文档或已验证请求为准，确认：

1. 网关中使用的模型名称。
2. 支持 `chat_completions`、`responses` 中的哪些模式。
3. 最大输出 Token 的真实字段名称。
4. 思考开关和思考强度的真实字段。
5. 是否支持 `temperature、top_p、seed`。
6. 是否支持图片输入。
7. 是否支持原生视频输入。
8. 是否支持 `text、json_object、json_schema`。

不要根据模型系列名称猜测能力。Profile 的 `name` 是模型版本说明，调用时传入的 `model` 才是网关路由名。

`supports_image` 和 `supports_video` 只表示模型及当前网关路由是否允许对应输入，
不描述请求字段使用 `image_url`、`video_url` 还是 `input_image`；具体格式由 Adapter 转换。

## 3. 在对应模型系列文件中新增常量

例如在 `gpt.py` 中新增：

```python
NEW_MODEL_PROFILE = ModelProfile(
    name="new-model-version",  # 此 Profile 描述的具体模型版本。
    adapter="gpt",  # 复用的 Adapter 名称。
    supported_api_modes={"chat_completions"},  # 模型支持的 API 模式。
    output_token_fields={
        "chat_completions": "max_tokens",
    },  # 公共 max_output_tokens 到真实字段的映射。
    thinking_styles={
        "chat_completions": "reasoning_effort",
    },  # 思考参数的真实格式。
    supported_reasoning_efforts={"low", "medium", "high"},  # 支持的强度。
    supported_output_formats={"text"},  # 已确认支持的输出格式。
    supports_temperature=True,  # 是否支持 temperature。
    supports_top_p=True,  # 是否支持 top_p。
    supports_seed=False,  # 是否支持 seed。
    supports_image=False,  # 是否支持图片消息。
    supports_video=False,  # 是否支持原生视频消息。
)
```

每个参数必须保留中文注释。一个具体模型版本对应一个 Profile，不把多个版本的差异藏进同一个 Profile。

## 4. 检查 Adapter 是否匹配

确认 `adapter` 字段已经存在于 `adapters/registry.py`，并且对应 Adapter 能处理：

- `output_token_fields` 中声明的字段。
- `thinking_styles` 中声明的思考格式。
- Profile 开放的输出格式。
- `supports_image` 和 `supports_video` 设为 `True` 后，Adapter 能否生成接口要求的图片或视频字段。

如果不匹配，不要在 Profile 中伪造字段，转到 Adapter 指南处理。

## 5. 注册模型路由名

在 `profiles/registry.py` 中导入新增的 Profile，并将网关实际接收的模型路由名注册到 `PROFILE_REGISTRY`：

```python
from .new_family import NEW_MODEL_PROFILE

PROFILE_REGISTRY = {
    # 保留已有注册项。
    "gateway-model-route": NEW_MODEL_PROFILE,
}
```

注册表只进行精确匹配，不根据模型名称中的 `gpt`、`qwen` 或 `deepseek` 等片段猜测 Profile。Profile 的标准名称与网关路由名不同时，以调用时传入的 `model` 为键；同一个 Profile 有多个网关别名时，分别注册每个别名。

## 6. 调用方式

路由名已经注册时，`LLM` 自动选择对应 Profile：

```python
from SAGE.core.endpoints import get_vapi_endpoint
from SAGE.core.llm import LLM

llm = LLM(
    endpoint=get_vapi_endpoint(),
    model="gateway-model-route",
    api_mode="chat_completions",
)
```

使用尚未注册的临时路由名时，也可以显式传入 Profile：

```python
llm = LLM(
    endpoint=get_vapi_endpoint(),
    model="temporary-gateway-route",
    profile=NEW_MODEL_PROFILE,
    api_mode="chat_completions",
)
```

显式传入的 Profile 优先于注册表。
端点通过带缓存的 `get_<gateway>_endpoint()` 函数按需创建；不要新增导入时立即读取所有网关环境变量的全局端点对象。

## 7. 完成前检查

新增完成后，至少进行以下不联网检查：

- `PROFILE_REGISTRY["gateway-model-route"]` 指向新增的 Profile。
- 不传 `profile` 时，`LLM` 能根据路由名选择正确的 Profile 和 Adapter。
- 公共配置能够构造出符合真实接口的请求字段。

不要为了新增一个 Profile 修改无关模型或现有业务代码。
