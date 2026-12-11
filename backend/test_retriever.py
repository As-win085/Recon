import ast
with open("app/knowledge/retriever.py") as f:
    ast.parse(f.read())
print("Syntax OK")
