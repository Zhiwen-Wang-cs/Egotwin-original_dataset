"""记录 ANP 网络中的 Agent 节点和连接关系。"""

from pyvis.network import Network as PyVisNetwork


class ANPNetwork:
    """管理 Agent 节点、连接关系和网络图显示。"""

    def __init__(self, network_id: str) -> None:
        """创建一个空的 Agent 网络。"""

        self.network_id = network_id
        self._nodes: dict[str, str] = {}
        self._connections: dict[str, set[str]] = {}

    def add_node(
        self,
        service_id: str,
        endpoint: str,
    ) -> None:
        """添加 Agent 及其服务地址。"""

        if service_id in self._nodes:
            raise ValueError(
                f"ANP node {service_id!r} already exists."
            )

        self._nodes[service_id] = endpoint
        self._connections[service_id] = set()

    def connect_nodes(
        self,
        first_service_id: str,
        second_service_id: str,
    ) -> None:
        """在两个已注册 Agent 之间建立双向连接。"""

        if first_service_id == second_service_id:
            raise ValueError("ANP node cannot connect to itself.")

        for service_id in (
            first_service_id,
            second_service_id,
        ):
            if service_id not in self._nodes:
                raise KeyError(
                    f"ANP node {service_id!r} does not exist."
                )

        self._connections[first_service_id].add(
            second_service_id
        )
        self._connections[second_service_id].add(
            first_service_id
        )

    def get_neighbors(
        self,
        service_id: str,
    ) -> list[str]:
        """返回与指定 Agent 直接连接的 Agent 标识。"""

        if service_id not in self._nodes:
            raise KeyError(
                f"ANP node {service_id!r} does not exist."
            )

        return sorted(self._connections[service_id])

    def get_network_stats(self) -> dict[str, int | str]:
        """返回网络的节点数量和连接数量。"""

        # 每条双向连接会被两个节点分别记录，因此需要除以 2。
        connection_count = sum(
            len(neighbors)
            for neighbors in self._connections.values()
        ) // 2

        return {
            "network_id": self.network_id,
            "total_nodes": len(self._nodes),
            "total_connections": connection_count,
        }

    def save_html(self, file_path: str) -> str:
        """将 Agent 连接关系保存为可交互的 HTML 网络图。"""

        graph = PyVisNetwork(
            height="750px",              # 图形显示区域的高度
            width="100%",                # 占满浏览器页面宽度
            bgcolor="#0f172a",           # 页面背景颜色
            font_color="#e2e8f0",        # 节点文字颜色
            directed=False,              # 使用无箭头的双向连接
            cdn_resources="in_line",     # 将依赖写入 HTML，支持离线查看
        )

        # 把网络中保存的每个 Agent 添加到可视化图中。
        for service_id, endpoint in self._nodes.items():
            graph.add_node(
                service_id,                    # 节点唯一标识
                label=service_id,              # 图中显示的节点名称
                title=f"服务地址：{endpoint}",  # 鼠标悬停显示的内容
                color="#4f46e5",               # 节点颜色
            )

        # 双向连接只绘制一次，避免出现两条重叠连线。
        for first_service_id, neighbors in self._connections.items():
            for second_service_id in neighbors:
                if first_service_id < second_service_id:
                    graph.add_edge(
                        first_service_id,
                        second_service_id,
                        color="#64748b",  # 连线颜色
                        width=2,          # 连线粗细
                    )

        # 使用圆形节点、平滑连线和力导向布局改善显示效果。
        graph.set_options(
            """
            {
              "nodes": {
                "shape": "dot",
                "size": 24,
                "font": {
                  "size": 16
                }
              },
              "edges": {
                "smooth": true
              },
              "physics": {
                "solver": "forceAtlas2Based",
                "stabilization": {
                  "iterations": 150
                }
              }
            }
            """
        )

        graph.write_html(
            file_path,
            notebook=False,      # 生成普通网页而不是 Notebook 输出
            open_browser=False,  # 服务器环境中不自动打开浏览器
        )
        return file_path
