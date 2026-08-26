"""创建供智能体调用的独立 RAG 工具。"""

from __future__ import annotations

from typing import Annotated, Any

from SAGE.core.llm import LLM
from SAGE.rag.loader import DocumentLoader
from SAGE.rag.pipeline import RAGPipeline

from .base import Tool


def create_rag_tools(
    pipeline: RAGPipeline,
    loader: DocumentLoader,
    retrieval_llm: LLM | None = None,
    answer_llm: LLM | None = None,
) -> list[Tool]:
    """创建五个基础工具，并按配置增加问答工具。"""

    def rag_add_text(
        content: Annotated[str, "需要加入知识库的文本内容。"],
        document_id: Annotated[str | None, "指定的文档ID。"] = None,
        source: Annotated[str | None, "文本的来源。"] = None,
        metadata: Annotated[
            dict[str, Any] | None,
            "文本的附加信息。",
        ] = None,
    ) -> dict[str, Any]:
        """把文本分块并加入知识库。"""

        chunks = pipeline.add_text(
            text=content,
            document_id=document_id,
            source=source,
            metadata=metadata,
        )
        return {
            "document_id": chunks[0].document_id,
            "chunk_count": len(chunks),
        }

    def rag_add_file(
        file_path: Annotated[str, "需要加入知识库的本地文件路径。"],
    ) -> dict[str, Any]:
        """读取本地文件并加入知识库。"""

        document = loader.load(file_path)
        chunks = pipeline.add_document(document)
        return {
            "document_id": document.id,
            "modality": document.metadata["modality"],
            "chunk_count": len(chunks),
        }

    def rag_search(
        query: Annotated[str, "需要检索的问题。"],
        limit: Annotated[int, "最多返回的分块数量。"] = 5,
        min_score: Annotated[
            float | None,
            "检索结果允许的最低相似度分数。",
        ] = None,
        enable_mqe: Annotated[bool, "是否启用多查询扩展。"] = False,
        mqe_expansions: Annotated[int, "需要生成的扩展查询数量。"] = 2,
        enable_hyde: Annotated[bool, "是否启用假设文档检索。"] = False,
        candidate_pool_multiplier: Annotated[
            int,
            "候选结果池相对于最终返回数量的倍数。",
        ] = 4,
    ) -> dict[str, Any]:
        """检索与问题相关的文档分块。"""

        results = pipeline.search_expanded(
            query=query,
            llm=retrieval_llm,
            enable_mqe=enable_mqe,
            mqe_expansions=mqe_expansions,
            enable_hyde=enable_hyde,
            candidate_pool_multiplier=candidate_pool_multiplier,
            limit=limit,
            min_score=min_score,
        )
        items = []
        for chunk, score in results:
            item = chunk.to_dict()
            item["score"] = score
            items.append(item)
        return {
            "count": len(items),
            "items": items,
        }

    def rag_remove_document(
        document_id: Annotated[str, "需要删除的文档ID。"],
    ) -> dict[str, int]:
        """删除指定文档的全部分块。"""

        removed_count = pipeline.remove_document(document_id)
        return {"removed_chunk_count": removed_count}

    def rag_stats() -> dict[str, Any]:
        """取得知识库的集合名称和分块数量。"""

        return pipeline.get_stats()

    def rag_answer(
        question: Annotated[str, "需要根据知识库回答的问题。"],
        limit: Annotated[int, "回答时最多使用的分块数量。"] = 5,
        min_score: Annotated[
            float | None,
            "检索结果允许的最低相似度分数。",
        ] = None,
        enable_mqe: Annotated[bool, "是否启用多查询扩展。"] = False,
        mqe_expansions: Annotated[int, "需要生成的扩展查询数量。"] = 2,
        enable_hyde: Annotated[bool, "是否启用假设文档检索。"] = False,
        candidate_pool_multiplier: Annotated[
            int,
            "候选结果池相对于最终返回数量的倍数。",
        ] = 4,
    ) -> dict[str, Any]:
        """检索知识库，并让回答模型根据检索资料作答。"""

        results = pipeline.search_expanded(
            query=question,
            llm=retrieval_llm,
            enable_mqe=enable_mqe,
            mqe_expansions=mqe_expansions,
            enable_hyde=enable_hyde,
            candidate_pool_multiplier=candidate_pool_multiplier,
            limit=limit,
            min_score=min_score,
        )
        if not results:
            return {
                "answer": "知识库中没有找到足够的相关资料。",
                "sources": [],
            }

        materials = []
        sources = []
        for index, (chunk, score) in enumerate(results, 1):
            source = chunk.metadata.get("source")
            heading = chunk.heading_path
            material_lines = [f"[资料{index}]"]
            if source:
                material_lines.append(f"来源：{source}")
            if heading:
                material_lines.append(f"标题：{heading}")
            material_lines.append(f"内容：{chunk.content}")
            materials.append("\n".join(material_lines))
            sources.append(
                {
                    "index": index,
                    "document_id": chunk.document_id,
                    "chunk_id": chunk.id,
                    "source": source,
                    "heading_path": heading,
                    "score": score,
                }
            )

        response = answer_llm.complete(
            [
                {
                    "role": "system",
                    "content": (
                        "只能根据提供的资料回答问题。"
                        "资料不足时明确说明，不要补充未经资料支持的内容。"
                        "引用内容时使用[资料1]这样的编号标明来源。"
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"问题：{question.strip()}\n\n"
                        "资料：\n"
                        + "\n\n".join(materials)
                    ),
                },
            ]
        )
        answer = response.text.strip()
        if not answer:
            raise RuntimeError("RAG answer model returned no answer.")
        return {
            "answer": answer,
            "sources": sources,
        }

    tools = [
        Tool.from_function(
            name="rag_add_text",
            description="把一段文本加入 RAG 知识库。",
            function=rag_add_text,
        ),
        Tool.from_function(
            name="rag_add_file",
            description="读取本地文本或多模态文件并加入 RAG 知识库。",
            function=rag_add_file,
        ),
        Tool.from_function(
            name="rag_search",
            description="检索与问题相关的知识库文档分块。",
            function=rag_search,
        ),
        Tool.from_function(
            name="rag_remove_document",
            description="删除指定文档的全部知识库分块。",
            function=rag_remove_document,
        ),
        Tool.from_function(
            name="rag_stats",
            description="取得 RAG 知识库的统计信息。",
            function=rag_stats,
        ),
    ]
    if answer_llm is not None:
        tools.insert(
            3,
            Tool.from_function(
                name="rag_answer",
                description="检索知识库并根据相关资料回答问题。",
                function=rag_answer,
            ),
        )
    return tools
