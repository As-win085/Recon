import ast
with open("app/guardrails/policy_matcher.py") as f:
    ast.parse(f.read())
print("Syntax OK")
