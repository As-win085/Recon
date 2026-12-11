#!/usr/bin/env python
import sys
import os
sys.path.insert(0, r'C:\Users\ASWIN\Documents\New folder\Recon/backend')

from alembic.config import Config
from alembic import command

try:
    c = Config('alembic/alembic.ini')
    print('Script location:', c.get_main_option('script_location'))
    print('Current head:', command.head(c))
    print('Current version:', command.current(c))
    print('Heads:', command.heads(c))
except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()