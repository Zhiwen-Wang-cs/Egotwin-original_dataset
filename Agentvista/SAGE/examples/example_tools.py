"""演示如何定义、注册和执行一个 SAGE 工具。"""

from SAGE.tools.base import Tool
from SAGE.tools.registry import ToolRegistry


def calculate_total(price: float, quantity: int) -> float:
    """计算指定数量商品的总价。"""

    return price * quantity


def main() -> None:
    """创建工具，将其注册后执行一次。"""

    tool = Tool(
        name="calculate_total",
        description="计算指定数量商品的总价。",
        parameters={
            "type": "object",
            "properties": {
                "price": {
                    "type": "number",
                    "description": "单件商品的价格。",
                },
                "quantity": {
                    "type": "integer",
                    "description": "购买数量。",
                },
            },
            "required": ["price", "quantity"],
        },
        function=calculate_total,
    )

    registry = ToolRegistry()
    registry.register(tool)

    print("工具定义：", registry.get_definitions())
    print(
        "执行结果：",
        registry.execute(
            "calculate_total",
            {"price": 12.5, "quantity": 3},
        ),
    )


if __name__ == "__main__":
    main()
