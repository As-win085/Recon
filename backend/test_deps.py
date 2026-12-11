import ast
with open("app/core/dependencies.py") as f:
    ast.parse(f.read())
print("Syntax OK")