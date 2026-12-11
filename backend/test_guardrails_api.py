import ast
with open("app/api/guardrails.py") as f:
    ast.parse(f.read())
print("Syntax OK")
