#!/usr/bin/env python3
"""Setup alembic.ini configuration file."""

import os

ini_path = r"C:\Users\ASWIN\Documents\New folder\Recon\backend\alembic\alembic.ini"

content = """[alembic]
script_location = .

[loggers]
keys = root

[handlers]
keys = console

[formatters]
keys = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s:%(lineno)s][%(threadName)s%(created)s] %(message)s

[logger_root]
level = INFO
handlers = console

[logger_alembic.runtime.migrations]
level = INFO
handlers = console
formatter = generic
"""

with open(ini_path, "w", encoding="utf-8") as f:
    f.write(content)

print(f"Created {ini_path}")
