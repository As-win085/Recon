import ast
with open("mcp_server/server.py") as f:
    ast.parse(f.read())
print("Syntax OK")
