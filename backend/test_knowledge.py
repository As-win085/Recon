import ast
with open("app/api/knowledge.py") as f:
    ast.parse(f.read())
print("Syntax OK")
