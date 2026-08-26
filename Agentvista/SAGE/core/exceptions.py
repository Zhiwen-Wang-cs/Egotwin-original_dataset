"""SAGE 大模型调用层对外暴露的异常。"""


class LLMError(Exception):
    """所有大模型调用异常的基类。"""


class LLMConfigError(LLMError):
    """端点、Profile 或请求配置不正确。"""


class LLMTimeoutError(LLMError):
    """模型请求超时。"""


class LLMAuthenticationError(LLMError):
    """端点拒绝了提供的凭证或权限。"""


class LLMRateLimitError(LLMError):
    """端点对请求进行了限流。"""


class LLMRequestError(LLMError):
    """模型请求由于其他原因失败。"""
