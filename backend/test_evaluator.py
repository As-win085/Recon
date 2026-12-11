import ast
with open("app/guardrails/evaluator.py") as f:
    ast.parse(f.read())
print("Syntax OK")
