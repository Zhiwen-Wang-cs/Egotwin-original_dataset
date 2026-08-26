"""把 ANP 服务发现功能转换成 SAGE 工具。"""

from dataclasses import asdict
from typing import Annotated, Any

from SAGE.protocols.anp.discovery import ANPDiscovery

from .base import Tool


def create_anp_discovery_tool(
    discovery: ANPDiscovery,
) -> Tool:
    """创建一个查询 ANP 服务的 SAGE 工具。"""

    def anp_discover_services(
        service_type: Annotated[
            str | None,
            "需要查找的服务类型，例如 nlp 或 vision。",
        ] = None,
        capability: Annotated[
            str | None,
            "服务必须具备的能力，例如 translation。",
        ] = None,
    ) -> dict[str, Any]:
        """按照服务类型和能力查找 Agent。"""

        services = discovery.discover_services(
            service_type=service_type,
            capability=capability,
        )
        items = [
            asdict(service)
            for service in services
        ]

        return {
            "count": len(items),
            "items": items,
        }

    return Tool.from_function(
        name="anp_discover_services",
        description="按照服务类型和能力查找可用的 Agent 服务。",
        function=anp_discover_services,
    )
