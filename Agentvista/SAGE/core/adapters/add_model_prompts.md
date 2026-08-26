# 新增或调整模型 Adapter 指南

只有现有 Adapter 无法表达新模型的真实请求或响应格式时，才执行本指南。

## 1. 先选择最小改动方式

按以下顺序判断：

1. **只有模型能力不同**：只新增 Profile，不修改 Adapter。
2. **同系列新增一种字段映射**：小范围修改现有 Adapter。
3. **请求或响应结构完全不同**：新增 Adapter，并注册到 `adapters/registry.py`。

不要为每个模型版本创建一个 Adapter。Adapter 面向请求格式系列，Profile 面向具体模型版本。

## 2. 现有 Adapter 的职责

- `OpenAICompatibleAdapter`：客户端创建、公共参数、媒体格式转换、Chat/Responses 调用、文本和 Token 解析。
- `GPTAdapter`：`reasoning_effort` 以及 Responses 的 `reasoning.effort`。
- `QwenAdapter`：`extra_body.enable_thinking`。
- `DeepSeekAdapter`：`extra_body.thinking.type` 和 `extra_body.reasoning_effort`。

如果公共层已经支持所需行为，直接复用，不要重复实现客户端、重试或响应解析。

公共层会将框架内部的 `image`、`video` 内容转换为 Chat Completions 的
`image_url`、`video_url`，并将图片转换为 Responses 的 `input_image`。新模型沿用这些
格式时不修改专属 Adapter；只有真实接口使用不同图片或视频字段时，才进行最小范围调整。

## 3. 微调现有 Adapter

只在对应 Adapter 的 `build_request()` 中加入该系列确实需要的转换：

```python
class ExistingAdapter(OpenAICompatibleAdapter):
    """转换该模型系列的专属字段。"""

    def build_request(...):
        request = self._build_common_request(...)

        # 这里只添加该模型系列独有的字段映射。
        if generation.thinking is not None:
            request["extra_body"] = {
                "new_thinking_field": generation.thinking,
            }

        self._merge_adapter_options(request, generation.adapter_options)
        return request
```

先构建公共字段，再添加模型字段，最后合并 `adapter_options`。不得允许 `adapter_options` 覆盖 `model、messages、input`。

## 4. 新增 Adapter

当新模型无法复用现有请求格式时：

1. 在当前目录新增模型系列文件，例如 `new_family.py`。
2. 优先继承 `OpenAICompatibleAdapter`；只有协议不兼容时才直接继承 `BaseAdapter`。
3. 实现当前模型真正需要的方法，不增加未使用的扩展点。
4. 在 `adapters/registry.py` 中注册 Adapter。
5. 在对应 Profile 中填写相同的 `adapter` 名称。
6. 在 `profiles/registry.py` 中注册模型路由名和对应 Profile。

注册示例：

```python
from .new_family import NewFamilyAdapter

ADAPTER_REGISTRY = {
    "gpt": GPTAdapter,
    "qwen": QwenAdapter,
    "deepseek": DeepSeekAdapter,
    "new_family": NewFamilyAdapter,
}
```

Profile 示例：

```python
NEW_MODEL_PROFILE = ModelProfile(
    name="new-model-version",
    adapter="new_family",
    # 其余能力字段按真实接口填写。
)
```

Profile 注册示例：

```python
from .new_family import NEW_MODEL_PROFILE

PROFILE_REGISTRY = {
    # 保留已有注册项。
    "gateway-model-route": NEW_MODEL_PROFILE,
}
```

使用新增模型时按需获取当前网关端点，不要在 `endpoints.py` 中新增导入时立即创建的全局端点对象：

```python
from SAGE.core.endpoints import get_vapi_endpoint
from SAGE.core.llm import LLM

llm = LLM(
    endpoint=get_vapi_endpoint(),
    model="gateway-model-route",
    api_mode="chat_completions",
)
```

新增其他网关时同样提供带缓存的 `get_<gateway>_endpoint()` 函数，使环境变量只在该网关实际被使用时读取。

两个注册表的职责不同：

- `adapters/registry.py`：Adapter 名称到 Adapter 类的映射。
- `profiles/registry.py`：模型路由名到 Profile 实例的映射。

## 5. 完成前检查

新增或调整 Adapter 后，使用不联网的临时断言检查：

- 公共字段是否转换为真实字段。
- 思考开关和思考强度是否位于正确层级。
- Chat Completions 和 Responses 是否使用正确输入字段。
- 图片和视频是否转换成当前 API 要求的字段结构。
- Profile 不支持的图片或视频是否在发送前被拒绝。
- 文本和 Token 是否能转换为 `LLMResponse`。
- 不支持的公共字段是否被 Profile 校验拒绝。
- Profile 的 `adapter` 是否存在于 `ADAPTER_REGISTRY`。
- 模型路由名是否能从 `PROFILE_REGISTRY` 精确解析到对应 Profile。

不要加入基于名称片段的模糊检测。模型路由只通过 `PROFILE_REGISTRY` 的显式键精确匹配。不要修改 EgoLink 的业务配置或无关 Adapter。
