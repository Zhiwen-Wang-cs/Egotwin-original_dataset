"""通过 SAGE Agent 向 GPT-5.5 发送图片消息的最小示例。"""

from pathlib import Path

from SAGE.core.agent import Agent
from SAGE.core.config import GenerationConfig, OutputConfig
from SAGE.core.endpoints import get_xyw_endpoint
from SAGE.core.llm import LLM
from SAGE.core.message import Message


def main() -> None:
    llm = LLM(
        endpoint=get_xyw_endpoint(),
        model="gpt-5.5",
        default_generation=GenerationConfig(
            max_output_tokens=4096,
            temperature=0,
            reasoning_effort="medium",
        ),
        default_output=OutputConfig(format="text"),
    )

    agent = Agent(
        name="image-analyst",
        llm=llm,
        system_prompt="你是一个图片分析助手。",
    )

    image_path = (
        Path(__file__).resolve().parents[2]
        / "egolink_track2_GML-MM-Group/processed/frame_select_boxed/"
        "kitchen2/task13/request_001/selected_original_001_frame_0017s.jpg"
    )
    message = Message(role="user", content="请描述这张图片。")
    message.add_image(str(image_path), source_type="file")

    response_text = agent.run(message)
    print(response_text)


if __name__ == "__main__":
    main()
