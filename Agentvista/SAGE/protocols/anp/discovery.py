"""提供轻量级 ANP 服务注册和发现。"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ANPService:
    """记录一个可被发现的 Agent 服务。"""

    service_id: str
    service_name: str
    service_type: str
    capabilities: list[str]
    endpoint: str
    metadata: dict[str, Any] = field(default_factory=dict)


class ANPDiscovery:
    """在当前程序中注册和查找 Agent 服务。"""

    def __init__(self) -> None:
        self._services: dict[str, ANPService] = {}

    def register(self, service: ANPService) -> None:
        """注册服务，服务标识重复时拒绝覆盖。"""

        if not isinstance(service, ANPService):
            raise TypeError("only ANPService objects can be registered.")
        if service.service_id in self._services:
            raise ValueError(
                f"ANP service {service.service_id!r} is already registered."
            )

        self._services[service.service_id] = service

    def discover_services(
        self,
        service_type: str | None = None,
        capability: str | None = None,
    ) -> list[ANPService]:
        """按照服务类型和能力筛选已注册服务。"""

        return [
            service
            for service in self._services.values()
            if (
                service_type is None
                or service.service_type == service_type
            )
            and (
                capability is None
                or capability in service.capabilities
            )
        ]

    def list_all_services(self) -> list[ANPService]:
        """返回所有已注册服务。"""

        return list(self._services.values())


def register_service(
    discovery: ANPDiscovery,
    service_id: str,
    service_name: str,
    service_type: str,
    capabilities: list[str],
    endpoint: str,
    metadata: dict[str, Any] | None = None,
) -> ANPService:
    """创建服务信息并注册到发现中心。"""

    service = ANPService(
        service_id=service_id,
        service_name=service_name,
        service_type=service_type,
        capabilities=capabilities.copy(),
        endpoint=endpoint,
        metadata=dict(metadata or {}),
    )
    discovery.register(service)
    return service


def discover_service(
    discovery: ANPDiscovery,
    service_type: str | None = None,
    capability: str | None = None,
) -> list[ANPService]:
    """从发现中心查找符合条件的服务。"""

    return discovery.discover_services(
        service_type=service_type,
        capability=capability,
    )
