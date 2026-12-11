import ast
with open("app/assistant/harness.py") as f:
    ast.parse(f.read())
print("Syntax OK")
