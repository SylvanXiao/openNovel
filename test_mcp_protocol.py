# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')

from src.core.mcp_protocol import get_mcp_server, MCPRequest

print("=== MCP标准化接入测试 ===")

server = get_mcp_server()

# 列出所有工具
print("\n=== 可用工具 ===")
tools = server.list_tools()
for t in tools:
    print(f"• {t['display_name']} ({t['name']})")
    print(f"  分类: {t['category']}")
    print(f"  描述: {t['description']}")

# 按分类列出
print("\n=== 按分类列出 ===")
for cat in ["writing", "checking", "generation"]:
    cat_tools = server.list_tools(cat)
    print(f"\n{cat} ({len(cat_tools)}个):")
    for t in cat_tools:
        print(f"  - {t['display_name']}")

# 测试调用（模拟）
print("\n=== 工具参数定义示例 ===")
sensitive_tool = server.get_tool("sensitive_check")
if sensitive_tool:
    print(f"\n敏感词检查参数:")
    for p in sensitive_tool.parameters:
        required = "必填" if p.get("required") else "可选"
        print(f"  • {p['name']} ({p['type']}) - {required}: {p['description']}")
