"""演示终端探索、结构化笔记和上下文构建的协同流程。"""

from pathlib import Path
from tempfile import TemporaryDirectory

from SAGE.context.base import ContextConfig
from SAGE.context.builder import ContextBuilder
from SAGE.core.message import Message
from SAGE.notes.context import notes_to_context_packets
from SAGE.notes.manager import NoteManager
from SAGE.tools.note_tools import create_note_tools
from SAGE.tools.registry import ToolRegistry
from SAGE.tools.terminal import TerminalTool


def main() -> None:
    """探索SAGE代码、记录发现，并生成发送给模型的上下文。"""

    sage_root = Path(__file__).resolve().parents[1]

    with TemporaryDirectory() as notes_directory:
        note_manager = NoteManager(notes_directory)
        registry = ToolRegistry()
        registry.register(TerminalTool(workspace=sage_root))
        for tool in create_note_tools(note_manager):
            registry.register(tool)

        files = registry.execute(
            "terminal",
            {
                "command": (
                    "find context notes tools -name '*.py' -type f "
                    "| sort | head -n 10"
                ),
            },
        )
        location = registry.execute(
            "terminal",
            {
                "command": (
                    "grep -n -A 2 'class ContextBuilder' "
                    "context/builder.py"
                ),
            },
        )

        note = registry.execute(
            "note_create",
            {
                "title": "ContextBuilder位置",
                "content": (
                    "通过TerminalTool找到定义：\n\n"
                    f"```text\n{location['stdout'].strip()}\n```"
                ),
                "note_type": "reference",
                "tags": ["context", "codebase"],
            },
        )
        search_result = registry.execute(
            "note_search",
            {
                "query": "ContextBuilder",
                "limit": 5,
            },
        )

        note_packets = notes_to_context_packets(search_result["items"])
        builder = ContextBuilder(
            config=ContextConfig(
                max_tokens=500,
                reserve_ratio=0.2,
            )
        )
        context = builder.build(
            user_query="ContextBuilder在哪里定义，它负责什么？",
            conversation_history=[
                Message(
                    role="user",
                    content="请先探索SAGE中的上下文相关代码。",
                )
            ],
            system_instructions="根据已经找到的代码信息回答，不要猜测。",
            custom_packets=note_packets,
        )

        print("已注册工具：", registry.list_tools())
        print("\n发现的Python文件：")
        print(files["stdout"].strip())
        print("\n创建的笔记：", note)
        print("\n最终结构化上下文：")
        print(context)


if __name__ == "__main__":
    main()
