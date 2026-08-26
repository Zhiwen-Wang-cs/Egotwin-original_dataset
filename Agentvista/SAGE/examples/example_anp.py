"""演示 ANP 服务发现、网络连接和可视化。"""

from pathlib import Path

from SAGE.protocols.anp.discovery import (
    ANPDiscovery,
    register_service,
)
from SAGE.protocols.anp.network import ANPNetwork
from SAGE.tools.anp_tools import create_anp_discovery_tool
from SAGE.tools.registry import ToolRegistry


def main() -> None:
    """注册 Agent，查找能力并生成交互式网络图。"""

    discovery = ANPDiscovery()

    # 这些地址只作为服务注册信息，本示例不会发送 HTTP 请求。
    register_service(
        discovery=discovery,
        service_id="researcher",
        service_name="研究员 Agent",
        service_type="research",
        capabilities=["web_search", "analysis"],
        endpoint="http://127.0.0.1:8001",
        metadata={"load": 0.2},
    )
    register_service(
        discovery=discovery,
        service_id="writer",
        service_name="写作 Agent",
        service_type="content",
        capabilities=["writing"],
        endpoint="http://127.0.0.1:8002",
        metadata={"load": 0.3},
    )
    register_service(
        discovery=discovery,
        service_id="reviewer",
        service_name="审核 Agent",
        service_type="review",
        capabilities=["review"],
        endpoint="http://127.0.0.1:8003",
        metadata={"load": 0.1},
    )

    registry = ToolRegistry()
    registry.register(
        create_anp_discovery_tool(discovery)
    )

    result = registry.execute(
        "anp_discover_services",
        {
            "capability": "analysis",
        },
    )

    network = ANPNetwork(
        network_id="content_team"
    )
    for service in discovery.list_all_services():
        network.add_node(
            service.service_id,
            service.endpoint,
        )

    network.connect_nodes(
        "researcher",
        "writer",
    )
    network.connect_nodes(
        "writer",
        "reviewer",
    )

    stats = network.get_network_stats()

    # 固定保存到 AndroTMem/data，避免运行目录影响输出位置。
    project_root = Path(__file__).resolve().parents[2]
    output_path = (
        project_root
        / "data"
        / "anp_network.html"
    )
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    network.save_html(str(output_path))

    print("已注册工具：", registry.list_tools())
    print("具备 analysis 能力的 Agent：")
    for service in result["items"]:
        print(
            f"- {service['service_name']} "
            f"({service['service_id']})"
        )

    print("网络 ID：", stats["network_id"])
    print("节点数量：", stats["total_nodes"])
    print("连接数量：", stats["total_connections"])
    print("网络图位置：", output_path)


if __name__ == "__main__":
    main()
