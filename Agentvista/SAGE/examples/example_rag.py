"""演示 SAGE RAG 的文档添加、检索、问答和清理流程。"""

from dataclasses import replace
from pathlib import Path

from SAGE.core.config import GenerationConfig
from SAGE.core.endpoints import get_vapi_endpoint
from SAGE.core.llm import LLM
from SAGE.memory.config import EmbeddingConfig, QdrantConfig
from SAGE.memory.embedding import EmbeddingClient
from SAGE.rag.loader import DocumentLoader
from SAGE.rag.pipeline import RAGPipeline
from SAGE.tools.rag_tools import create_rag_tools
from SAGE.tools.registry import ToolRegistry


def main() -> None:
    """运行一次完整 RAG 示例，并在结束时删除示例文档。"""

    embedding_config = EmbeddingConfig.from_env()
    qdrant_config = replace(
        QdrantConfig.from_env(),
        collection_name="sage_rag_example",
        vector_size=embedding_config.dimensions,
    )
    endpoint = get_vapi_endpoint()
    retrieval_llm = LLM(
        endpoint=endpoint,
        model="gpt-5.5",
        default_generation=GenerationConfig(
            max_output_tokens=512,
            temperature=0,
        ),
    )
    answer_llm = LLM(
        endpoint=endpoint,
        model="gpt-5.5",
        default_generation=GenerationConfig(
            max_output_tokens=1024,
            temperature=0,
        ),
    )
    loader = DocumentLoader(vision_llm=answer_llm)
    pipeline = RAGPipeline(
        embedder=EmbeddingClient(embedding_config),
        qdrant_config=qdrant_config,
    )
    registry = ToolRegistry()
    for tool in create_rag_tools(
        pipeline,
        loader,
        retrieval_llm=retrieval_llm,
        answer_llm=answer_llm,
    ):
        registry.register(tool)

    document_id = None
    try:
        readme_path = Path(__file__).resolve().parents[1] / "README_zh.md"
        added = registry.execute(
            "rag_add_file",
            {"file_path": str(readme_path)},
        )
        document_id = added["document_id"]
        print("已注册工具：", registry.list_tools())
        print("文档添加结果：", added)

        question = (
            "SAGE 中 EndpointConfig、ModelProfile、Adapter 和 LLM "
            "分别负责什么？"
        )
        search_result = registry.execute(
            "rag_search",
            {
                "query": question,
                "limit": 3,
            },
        )
        print("基础检索数量：", search_result["count"])
        if search_result["items"]:
            print("最相关分块：", search_result["items"][0]["content"])

        answer_result = registry.execute(
            "rag_answer",
            {
                "question": question,
                "enable_mqe": True,
                "enable_hyde": True,
                "limit": 5,
            },
        )
        print("问答结果：", answer_result["answer"])
        print("资料来源：")
        for source in answer_result["sources"]:
            location = source["source"] or source["document_id"]
            heading = source["heading_path"] or "无标题"
            print(
                f"  [资料{source['index']}] {location} / {heading} "
                f"(score={source['score']:.4f})"
            )
    finally:
        try:
            if document_id is not None:
                removed = registry.execute(
                    "rag_remove_document",
                    {"document_id": document_id},
                )
                print("示例数据清理结果：", removed)
        finally:
            pipeline.close()


if __name__ == "__main__":
    main()
