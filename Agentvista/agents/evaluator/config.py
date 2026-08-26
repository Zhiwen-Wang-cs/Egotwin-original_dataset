"""AgentVista 评测智能体使用的模型和生成配置。"""

from SAGE.core.config import AgentConfig, GenerationConfig, OutputConfig
from SAGE.core.endpoints import get_xjy_endpoint
from SAGE.core.llm import LLM


EVALUATION_SCHEMA = {
    "type": "object",
    "properties": {
        "action_judgments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "prediction_index": {"type": "integer", "minimum": 0},
                    "success": {"type": "boolean"},
                    "reason": {"type": "string", "minLength": 1},
                },
                "required": [
                    "prediction_index",
                    "success",
                    "reason",
                ],
                "additionalProperties": False,
            },
        },
        "task_completed": {"type": "boolean"},
        "task_reason": {"type": "string", "minLength": 1},
    },
    "required": ["action_judgments", "task_completed", "task_reason"],
    "additionalProperties": False,
}


EVALUATOR_LLM = LLM(
    endpoint=get_xjy_endpoint(),
    model="gpt-5.6-sol",
    api_mode="chat_completions",
)


EVALUATOR_CONFIG = AgentConfig(
    generation=GenerationConfig(
        max_output_tokens=32768,
        temperature=0,
        reasoning_effort="medium",
    ),
    output=OutputConfig(
        format="json_schema",
        schema=EVALUATION_SCHEMA,
    ),
)
