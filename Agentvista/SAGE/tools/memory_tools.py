"""创建供智能体调用的独立记忆工具。"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any, Literal

from SAGE.memory.base import MemoryType

from .base import Tool


if TYPE_CHECKING:
    from SAGE.memory.manager import MemoryManager


ForgetStrategy = Literal[
    "importance_based",
    "time_based",
    "capacity_based",
]


def _require_text(value: str, parameter_name: str) -> str:
    """检查必需的文本参数，并返回去除首尾空白后的内容。"""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{parameter_name} cannot be empty.")
    return value.strip()


def _validate_importance(value: float, parameter_name: str) -> None:
    """检查重要性参数是否位于0到1之间。"""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{parameter_name} must be a number.")
    if not 0 <= value <= 1:
        raise ValueError(f"{parameter_name} must be between 0 and 1.")


def _validate_positive_integer(value: int, parameter_name: str) -> None:
    """检查参数是否为正整数。"""

    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{parameter_name} must be a positive integer.")


def create_memory_tools(memory_manager: MemoryManager) -> list[Tool]:
    """创建九个独立工具，并把实际操作转交给记忆管理器。"""

    def memory_add(
        content: Annotated[str, "需要保存的记忆内容。"],
        memory_type: Annotated[MemoryType, "记忆所属的类型。"] = "working",
        importance: Annotated[float, "记忆重要性，取值范围为0到1。"] = 0.5,
        metadata: Annotated[dict[str, Any] | None, "记忆的附加信息。"] = None,
        file_path: Annotated[str | None, "感知记忆关联的文件路径。"] = None,
        modality: Annotated[str | None, "感知记忆的媒体类型。"] = None,
    ) -> dict[str, Any]:
        """添加一条记忆。"""

        content = _require_text(content, "content")
        _validate_importance(importance, "importance")
        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("metadata must be a dictionary.")

        normalized_metadata = dict(metadata or {})
        if file_path is not None:
            normalized_metadata["file_path"] = _require_text(
                file_path,
                "file_path",
            )
        if modality is not None:
            normalized_metadata["modality"] = _require_text(
                modality,
                "modality",
            )

        memory_id = memory_manager.add_memory(
            content=content,
            memory_type=memory_type,
            importance=importance,
            metadata=normalized_metadata,
        )
        return {"memory_id": memory_id}

    def memory_search(
        query: Annotated[str, "用于检索相关记忆的查询文本。"],
        memory_types: Annotated[
            list[MemoryType] | None,
            "需要检索的记忆类型；不填写时检索全部类型。",
        ] = None,
        limit: Annotated[int, "最多返回的记忆数量。"] = 5,
        min_importance: Annotated[
            float,
            "检索结果允许的最低重要性。",
        ] = 0.1,
    ) -> dict[str, Any]:
        """检索与查询相关的记忆。"""

        query = _require_text(query, "query")
        _validate_positive_integer(limit, "limit")
        _validate_importance(min_importance, "min_importance")
        memories = memory_manager.retrieve_memories(
            query=query,
            memory_types=memory_types,
            limit=limit,
            min_importance=min_importance,
        )
        items = [memory.to_dict() for memory in memories]
        return {
            "count": len(items),
            "items": items,
        }

    def memory_summary(
        memory_types: Annotated[
            list[MemoryType] | None,
            "需要汇总的记忆类型；不填写时汇总全部类型。",
        ] = None,
        limit: Annotated[int, "摘要中最多包含的记忆数量。"] = 10,
    ) -> Any:
        """取得记忆摘要。"""

        _validate_positive_integer(limit, "limit")
        return memory_manager.get_summary(
            memory_types=memory_types,
            limit=limit,
        )

    def memory_stats() -> Any:
        """取得四种记忆的统计信息。"""

        return memory_manager.get_stats()

    def memory_update(
        memory_id: Annotated[str, "需要更新的记忆ID。"],
        content: Annotated[str | None, "更新后的记忆内容。"] = None,
        importance: Annotated[float | None, "更新后的记忆重要性。"] = None,
        metadata: Annotated[
            dict[str, Any] | None,
            "更新后的附加信息。",
        ] = None,
    ) -> dict[str, bool]:
        """更新一条已有记忆。"""

        memory_id = _require_text(memory_id, "memory_id")
        if content is None and importance is None and metadata is None:
            raise ValueError("at least one memory field must be provided.")
        if content is not None:
            content = _require_text(content, "content")
        if importance is not None:
            _validate_importance(importance, "importance")
        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("metadata must be a dictionary.")

        updated = memory_manager.update_memory(
            memory_id=memory_id,
            content=content,
            importance=importance,
            metadata=metadata,
        )
        return {"updated": updated}

    def memory_remove(
        memory_id: Annotated[str, "需要删除的记忆ID。"],
    ) -> dict[str, bool]:
        """删除一条指定记忆。"""

        memory_id = _require_text(memory_id, "memory_id")
        removed = memory_manager.remove_memory(memory_id)
        return {"removed": removed}

    def memory_forget(
        strategy: Annotated[
            ForgetStrategy,
            "使用的遗忘策略。",
        ] = "importance_based",
        threshold: Annotated[
            float,
            "重要性阈值；容量策略下表示删除比例。",
        ] = 0.1,
        max_age_days: Annotated[int, "时间遗忘允许的最大天数。"] = 30,
    ) -> dict[str, int]:
        """按照指定策略遗忘记忆。"""

        _validate_importance(threshold, "threshold")
        _validate_positive_integer(max_age_days, "max_age_days")
        forgotten_count = memory_manager.forget_memories(
            strategy=strategy,
            threshold=threshold,
            max_age_days=max_age_days,
        )
        return {"forgotten_count": forgotten_count}

    def memory_consolidate(
        from_type: Annotated[
            MemoryType,
            "需要整合的来源记忆类型。",
        ] = "working",
        to_type: Annotated[
            MemoryType,
            "记忆整合后的目标类型。",
        ] = "episodic",
        importance_threshold: Annotated[
            float,
            "允许进行整合的最低重要性。",
        ] = 0.7,
    ) -> dict[str, int]:
        """把重要记忆从一种类型整合到另一种类型。"""

        _validate_importance(
            importance_threshold,
            "importance_threshold",
        )
        consolidated_count = memory_manager.consolidate_memories(
            from_type=from_type,
            to_type=to_type,
            importance_threshold=importance_threshold,
        )
        return {"consolidated_count": consolidated_count}

    def memory_clear_all() -> dict[str, int]:
        """清空当前管理器中的全部记忆。"""

        cleared_count = memory_manager.clear_all()
        return {"cleared_count": cleared_count}

    return [
        Tool.from_function(
            name="memory_add",
            description="添加一条工作、情景、语义或感知记忆。",
            function=memory_add,
        ),
        Tool.from_function(
            name="memory_search",
            description="检索与查询相关的记忆。",
            function=memory_search,
        ),
        Tool.from_function(
            name="memory_summary",
            description="取得当前记忆的简要汇总。",
            function=memory_summary,
        ),
        Tool.from_function(
            name="memory_stats",
            description="取得四种记忆的数量等统计信息。",
            function=memory_stats,
        ),
        Tool.from_function(
            name="memory_update",
            description="更新指定记忆的内容、重要性或附加信息。",
            function=memory_update,
        ),
        Tool.from_function(
            name="memory_remove",
            description="删除一条指定记忆。",
            function=memory_remove,
        ),
        Tool.from_function(
            name="memory_forget",
            description="按照重要性、时间或容量策略遗忘记忆。",
            function=memory_forget,
        ),
        Tool.from_function(
            name="memory_consolidate",
            description="把重要的短期记忆整合为长期记忆。",
            function=memory_consolidate,
        ),
        Tool.from_function(
            name="memory_clear_all",
            description="清空当前管理器中的全部记忆。",
            function=memory_clear_all,
        ),
    ]
