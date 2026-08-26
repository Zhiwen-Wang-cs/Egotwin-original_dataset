"""演示如何组装并使用完整的 SAGE 记忆系统。"""

from pathlib import Path

from SAGE.core.config import GenerationConfig
from SAGE.core.endpoints import get_vapi_endpoint
from SAGE.core.llm import LLM
from SAGE.memory.config import (
    EmbeddingConfig,
    Neo4jConfig,
    QdrantConfig,
    SQLiteConfig,
)
from SAGE.memory.embedding import EmbeddingClient
from SAGE.memory.extraction import GraphExtractor
from SAGE.memory.manager import MemoryManager
from SAGE.memory.storage.document_store import SQLiteDocumentStore
from SAGE.memory.storage.neo4j_store import Neo4jGraphStore
from SAGE.memory.storage.qdrant_store import QdrantVectorStore
from SAGE.memory.types.episodic import EpisodicMemory
from SAGE.memory.types.perceptual import PerceptualMemory
from SAGE.memory.types.semantic import SemanticMemory
from SAGE.memory.types.working import WorkingMemory
from SAGE.tools.memory_tools import create_memory_tools
from SAGE.tools.registry import ToolRegistry


def main() -> None:
    """组装四种记忆，并分别写入一条示例数据。"""

    user_id = "memory-example-user"
    session_id = "memory-example-session"

    embedding_config = EmbeddingConfig.from_env()
    qdrant_config = QdrantConfig.from_env()
    if embedding_config.dimensions != qdrant_config.vector_size:
        raise ValueError(
            "embedding dimensions must match Qdrant vector size."
        )

    embedder = EmbeddingClient(embedding_config)
    document_store = SQLiteDocumentStore(
        SQLiteConfig(database_path=Path("data/sage_memory.db"))
    )
    vector_store = QdrantVectorStore(qdrant_config)

    try:
        graph_store = Neo4jGraphStore(Neo4jConfig.from_env())
        try:
            graph_store.ensure_schema()
            llm = LLM(
                endpoint=get_vapi_endpoint(),
                model="gpt-5.5",
                default_generation=GenerationConfig(
                    max_output_tokens=1024,
                    temperature=0,
                ),
            )

            manager = MemoryManager(
                user_id=user_id,
                session_id=session_id,
                memories={
                    "working": WorkingMemory(user_id),
                    "episodic": EpisodicMemory(
                        user_id,
                        document_store,
                        vector_store,
                        embedder,
                    ),
                    "semantic": SemanticMemory(
                        user_id,
                        graph_store,
                        vector_store,
                        embedder,
                        GraphExtractor(llm),
                    ),
                    "perceptual": PerceptualMemory(
                        user_id,
                        document_store,
                        vector_store,
                        embedder,
                    ),
                },
            )

            registry = ToolRegistry()
            for tool in create_memory_tools(manager):
                registry.register(tool)

            image_path = (
                Path(__file__).resolve().parents[2]
                / "egolink_track2_GML-MM-Group/processed/frame_select_boxed/"
                "kitchen2/task13/request_001/"
                "selected_original_001_frame_0017s.jpg"
            )
            memory_inputs = [
                {
                    "content": "当前任务需要优先检查登录按钮。",
                    "memory_type": "working",
                    "importance": 0.8,
                },
                {
                    "content": "智能体在登录页右上角找到了登录按钮。",
                    "memory_type": "episodic",
                    "importance": 0.8,
                },
                {
                    "content": "用户偏好将登录按钮显示为深色主题。",
                    "memory_type": "semantic",
                    "importance": 0.9,
                },
                {
                    "content": "截图中的登录按钮位于页面右上角。",
                    "memory_type": "perceptual",
                    "importance": 0.7,
                    "modality": "image",
                    "file_path": str(image_path),
                },
            ]
            added = []
            for arguments in memory_inputs:
                result = registry.execute("memory_add", arguments)
                added.append(
                    {
                        "memory_type": arguments["memory_type"],
                        **result,
                    }
                )

            result = registry.execute(
                "memory_search",
                {
                    "query": "登录按钮",
                    "memory_types": [
                        "working",
                        "episodic",
                        "semantic",
                        "perceptual",
                    ],
                    "limit": 8,
                },
            )

            print("已注册工具：", registry.list_tools())
            print("四种记忆新增结果：", added)
            print("检索结果：", result)
            print("记忆统计：", registry.execute("memory_stats", {}))
            print("工作记忆会随程序结束消失，其余三种记忆已持久化。")
        finally:
            graph_store.close()
    finally:
        vector_store.close()


if __name__ == "__main__":
    main()
