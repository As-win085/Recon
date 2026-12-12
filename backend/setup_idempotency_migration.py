#!/usr/bin/env python
"""Setup idempotency key migration."""
import sys
sys.path.insert(0, '/c/Users/ASWIN/Documents/New folder/Recon/backend')

from alembic import command
from alembic.config import Config

config = Config('/c/Users/ASWIN/Documents/New folder/Recon/backend/alembic/alembic.ini')
command.revision(config, 'Add idempotency key', autogenerate=True)