"""实现上下文信息的汇集、筛选、组织和压缩。"""

from __future__ import annotations

import re
from datetime import datetime
from math import exp
from typing import TYPE_CHECKING

from SAGE.context.base import ContextConfig, ContextPacket, estimate_tokens
from SAGE.core.message import Message


if TYPE_CHECKING:
    from SAGE.memory.manager import MemoryManager
    from SAGE.rag.pipeline import RAGPipeline


_MEMORY_LIMIT = 10  # 最多汇集的记忆数量
_MIN_MEMORY_IMPORTANCE = 0.3  # 记忆允许的最低重要性
_RAG_LIMIT = 5  # 最多汇集的RAG分块数量
_MIN_RAG_SCORE = 0.3  # RAG结果允许的最低相似度
_HISTORY_LIMIT = 5  # 最多保留的最近对话数量


class ContextBuilder:
    """从多种信息来源构建符合Token预算的结构化上下文。"""

    def __init__(
        self,
        memory_manager: MemoryManager | None = None,
        rag_pipeline: RAGPipeline | None = None,
        config: ContextConfig | None = None,
    ) -> None:
        """初始化上下文构建器使用的记忆、RAG和配置。

        Args:
            memory_manager: 提供相关记忆的管理器。
            rag_pipeline: 提供相关文档分块的检索管道。
            config: 控制Token预算和信息评分的配置。
        """

        self.memory_manager = memory_manager  # 记忆信息来源
        self.rag_pipeline = rag_pipeline  # RAG资料来源
        self.config = config if config is not None else ContextConfig()

    def build(
        self,
        user_query: str,
        conversation_history: list[Message] | None = None,
        system_instructions: str | None = None,
        custom_packets: list[ContextPacket] | None = None,
    ) -> str:
        """汇集相关信息并生成发送给大模型的结构化上下文。

        Args:
            user_query: 当前需要处理的用户问题。
            conversation_history: 当前会话中已经产生的消息。
            system_instructions: 模型必须遵守的系统指令。
            custom_packets: 调用方临时加入的其他上下文信息。

        Returns:
            经过汇集、筛选、组织和压缩的上下文字符串。
        """

        # 汇集各个来源的候选信息。
        packets = self._gather(
            user_query=user_query,
            conversation_history=conversation_history,
            system_instructions=system_instructions,
            custom_packets=custom_packets,
        )

        # 为任务描述和结构标签预留部分Token。
        available_tokens = max(
            1,
            int(
                self.config.max_tokens
                * (1 - self.config.reserve_ratio)
            ),
        )

        # 在候选信息中选择预算内的高价值内容。
        selected_packets = self._select(
            packets=packets,
            user_query=user_query,
            available_tokens=available_tokens,
        )

        # 将选中的信息组织成固定分区。
        context = self._structure(
            selected_packets=selected_packets,
            user_query=user_query,
        )

        # 启用压缩时保证最终上下文不超过总预算。
        if self.config.enable_compression:
            context = self._compress(
                context,
                self.config.max_tokens,
            )

        return context

    def _gather(
        self,
        user_query: str,
        conversation_history: list[Message] | None = None,
        system_instructions: str | None = None,
        custom_packets: list[ContextPacket] | None = None,
    ) -> list[ContextPacket]:
        """汇集系统指令、记忆、RAG、对话和自定义信息包。

        Args:
            user_query: 当前需要处理的用户问题。
            conversation_history: 当前会话中已经产生的消息。
            system_instructions: 模型必须遵守的系统指令。
            custom_packets: 调用方临时加入的其他上下文信息。
        """

        if not isinstance(user_query, str) or not user_query.strip():
            raise ValueError("context user_query cannot be empty.")

        normalized_query = user_query.strip()
        packets: list[ContextPacket] = []

        # 添加系统指令，并标记为最高相关性。
        if system_instructions is not None:
            if (
                not isinstance(system_instructions, str)
                or not system_instructions.strip()
            ):
                raise ValueError("system_instructions cannot be empty.")
            instruction = system_instructions.strip()
            packets.append(
                ContextPacket(
                    content=instruction,  # 系统指令内容
                    timestamp=datetime.now(),  # 本次构建时间
                    token_count=estimate_tokens(instruction),  # Token占用
                    relevance_score=1.0,  # Select阶段优先保留系统指令
                    metadata={"type": "system_instruction"},  # 来源类型
                )
            )

        # 从记忆系统检索与当前问题相关的记忆。
        if self.memory_manager is not None:
            memories = self.memory_manager.retrieve_memories(
                query=normalized_query,
                limit=_MEMORY_LIMIT,
                min_importance=_MIN_MEMORY_IMPORTANCE,
            )
            for memory in memories:
                packets.append(
                    ContextPacket(
                        content=memory.content,  # 记忆内容
                        timestamp=memory.updated_at,  # 记忆最后更新时间
                        token_count=estimate_tokens(memory.content),  # Token占用
                        relevance_score=0.5,  # Select阶段再计算相关性
                        metadata={
                            "type": "memory",  # 来源类型
                            "memory_id": memory.id,  # 原始记忆ID
                            "memory_type": memory.memory_type,  # 记忆类别
                            "importance": memory.importance,  # 记忆重要性
                        },
                    )
                )

        # 从RAG知识库检索与当前问题相关的文档分块。
        if self.rag_pipeline is not None:
            rag_results = self.rag_pipeline.search(
                normalized_query,
                limit=_RAG_LIMIT,
                min_score=_MIN_RAG_SCORE,
            )
            for chunk, score in rag_results:
                normalized_score = max(0.0, min(1.0, float(score)))
                packets.append(
                    ContextPacket(
                        content=chunk.content,  # 文档分块内容
                        timestamp=datetime.now(),  # 本次检索时间
                        token_count=estimate_tokens(chunk.content),  # Token占用
                        relevance_score=normalized_score,  # 向量相似度分数
                        metadata={
                            "type": "rag_result",  # 来源类型
                            "document_id": chunk.document_id,  # 原始文档ID
                            "chunk_id": chunk.id,  # 原始分块ID
                            "source": chunk.metadata.get("source"),  # 文档来源
                            "score": float(score),  # 原始相似度分数
                        },
                    )
                )

        # 添加最近的对话历史作为会话背景。
        if conversation_history is not None:
            if not isinstance(conversation_history, list) or not all(
                isinstance(message, Message)
                for message in conversation_history
            ):
                raise TypeError("conversation_history must contain Messages.")
            for message in conversation_history[-_HISTORY_LIMIT:]:
                message_text = self._message_text(message)
                if not message_text:
                    continue
                content = f"{message.role}: {message_text}"
                packets.append(
                    ContextPacket(
                        content=content,  # 带角色名称的消息文字
                        timestamp=message.timestamp,  # 消息产生时间
                        token_count=estimate_tokens(content),  # Token占用
                        relevance_score=0.6,  # 对话历史的初始相关性
                        metadata={
                            "type": "conversation_history",  # 来源类型
                            "role": message.role,  # 消息角色
                        },
                    )
                )

        # 添加调用方提供的自定义信息包。
        if custom_packets is not None:
            if not isinstance(custom_packets, list) or not all(
                isinstance(packet, ContextPacket)
                for packet in custom_packets
            ):
                raise TypeError("custom_packets must contain ContextPackets.")
            packets.extend(custom_packets)

        return packets

    def _select(
        self,
        packets: list[ContextPacket],
        user_query: str,
        available_tokens: int,
    ) -> list[ContextPacket]:
        """按照相关性、新近性和Token预算选择信息包。

        Args:
            packets: Gather阶段汇集的候选信息包。
            user_query: 当前需要处理的用户问题。
            available_tokens: Select阶段允许使用的Token数量。
        """

        # 分离始终保留的系统指令和需要评分的普通信息。
        system_packets = [
            packet
            for packet in packets
            if packet.metadata.get("type") == "system_instruction"
        ]
        other_packets = [
            packet
            for packet in packets
            if packet.metadata.get("type") != "system_instruction"
        ]

        # 系统指令优先占用Token预算。
        system_tokens = sum(packet.token_count for packet in system_packets)
        remaining_tokens = available_tokens - system_tokens
        if remaining_tokens <= 0:
            return system_packets

        # 计算普通信息的相关性、新近性和综合分数。
        scored_packets: list[tuple[float, ContextPacket]] = []
        for packet in other_packets:
            relevance_score = packet.relevance_score
            if packet.metadata.get("type") == "memory":
                relevance_score = self._calculate_relevance(
                    packet.content,
                    user_query,
                )
            if relevance_score < self.config.min_relevance:
                continue

            recency_score = self._calculate_recency(packet.timestamp)
            combined_score = (
                self.config.relevance_weight * relevance_score
                + self.config.recency_weight * recency_score
            )
            scored_packets.append((combined_score, packet))

        # 综合分数越高的信息越先选择。
        scored_packets.sort(key=lambda item: item[0], reverse=True)

        # 在Token预算内贪心选择，过大的信息包不会阻断后续选择。
        selected = system_packets.copy()
        current_tokens = system_tokens
        for _, packet in scored_packets:
            if current_tokens + packet.token_count > available_tokens:
                continue
            selected.append(packet)
            current_tokens += packet.token_count

        return selected

    def _structure(
        self,
        selected_packets: list[ContextPacket],
        user_query: str,
    ) -> str:
        """将选中的信息包组织成结构化的上下文模板。

        Args:
            selected_packets: Select阶段保留的信息包。
            user_query: 当前需要处理的用户问题。

        Returns:
            按用途分区后的上下文字符串。
        """

        # 根据信息用途准备不同分区。
        system_instructions: list[str] = []
        evidence: list[str] = []
        context: list[str] = []

        # 将信息包放入对应分区。
        for packet in selected_packets:
            packet_type = packet.metadata.get("type")
            if packet_type == "system_instruction":
                system_instructions.append(packet.content)
            elif packet_type == "rag_result":
                evidence.append(packet.content)
            else:
                context.append(packet.content)

        # 按固定顺序组织上下文。
        sections: list[str] = []
        if system_instructions:
            sections.append(
                "[Role & Policies]\n" + "\n".join(system_instructions)
            )

        sections.append(f"[Task]\n{user_query}")

        # 将可作为回答依据的信息集中放入证据分区。
        if evidence:
            sections.append("[Evidence]\n" + "\n---\n".join(evidence))

        # 将记忆、对话和补充信息放入背景分区。
        if context:
            sections.append("[Context]\n" + "\n".join(context))

        return "\n\n".join(sections)

    def _compress(self, context: str, max_tokens: int) -> str:
        """压缩超过Token限制的结构化上下文。

        Args:
            context: Structure阶段生成的上下文字符串。
            max_tokens: 压缩结果允许使用的最大Token数量。

        Returns:
            不超过Token限制的上下文字符串。
        """

        current_tokens = estimate_tokens(context)
        if current_tokens <= max_tokens:
            return context

        sections = context.split("\n\n")
        compressed_sections: list[str] = []
        min_partial_tokens = 50  # 避免保留过短且难以理解的文本残片
        compression_notice = "\n[... 内容已压缩 ...]"

        # 按原有顺序处理各个上下文分区。
        for section in sections:
            candidate = "\n\n".join([*compressed_sections, section])

            # 当前分区能够放入预算时完整保留。
            if estimate_tokens(candidate) <= max_tokens:
                compressed_sections.append(section)
                continue

            previous_context = "\n\n".join(compressed_sections)
            section_prefix = (
                f"{previous_context}\n\n" if previous_context else ""
            )

            # 扣除已有分区和压缩提示占用的Token。
            fixed_tokens = estimate_tokens(
                section_prefix + compression_notice
            )
            remaining_tokens = max_tokens - fixed_tokens

            # 剩余空间足够时保留当前分区的一部分。
            if remaining_tokens > min_partial_tokens:
                truncated = self._truncate_text(
                    section,
                    remaining_tokens,
                )
                return section_prefix + truncated + compression_notice

            # 剩余空间过小时不保留无意义的文本片段。
            return previous_context

        return "\n\n".join(compressed_sections)

    def _truncate_text(self, text: str, max_tokens: int) -> str:
        """截取不超过指定Token数量的文本。

        Args:
            text: 需要截取的原始文本。
            max_tokens: 截取结果允许使用的最大Token数量。

        Returns:
            不超过Token限制的文本前缀。
        """

        if estimate_tokens(text) <= max_tokens:
            return text

        left = 0
        right = len(text)

        # 查找不超过Token预算的最长文本前缀。
        while left < right:
            middle = (left + right + 1) // 2
            if estimate_tokens(text[:middle]) <= max_tokens:
                left = middle
            else:
                right = middle - 1

        return text[:left].rstrip()

    @staticmethod
    def _calculate_relevance(content: str, query: str) -> float:
        """估算信息与当前问题的匹配程度，用于筛选和排序。"""

        content_terms = set(
            re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9_]+", content.lower())
        )
        query_terms = set(
            re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9_]+", query.lower())
        )
        if not query_terms:
            return 0.0

        union = content_terms | query_terms
        return len(content_terms & query_terms) / len(union) if union else 0.0

    @staticmethod
    def _calculate_recency(timestamp: datetime) -> float:
        """估算信息的新近程度，越新的信息得分越高。"""

        now = datetime.now(timestamp.tzinfo)
        age_hours = max(0.0, (now - timestamp).total_seconds() / 3600)
        score = exp(-0.1 * age_hours / 24)
        return max(0.1, min(1.0, score))

    @staticmethod
    def _message_text(message: Message) -> str:
        """提取消息中可用于上下文的文字内容。"""

        if isinstance(message.content, str):
            return message.content.strip()

        text_parts = [
            item["text"].strip()
            for item in message.content
            if item.get("type") == "text"
            and isinstance(item.get("text"), str)
            and item["text"].strip()
        ]
        return "\n".join(text_parts)
