"""Test script to verify migration setup."""
import sys
import os

# Add backend to path
sys.path.insert(0, r"C:\Users\ASWIN\Documents\New folder\Recon\backend")

# Import settings
from app.config import Settings
settings = Settings()
print("Database URL:", settings.database_url)

# Import models
from app.models import Base
from app.models.knowledge import KnowledgeDocument, KnowledgeChunk
from app.models.audit import GuardrailAuditLog

print("Models imported successfully")
print("KnowledgeDocument has organization_id:", hasattr(KnowledgeDocument, 'organization_id'))
print("KnowledgeChunk has organization_id:", hasattr(KnowledgeChunk, 'organization_id'))
print("GuardrailAuditLog has organization_id:", hasattr(GuardrailAuditLog, 'organization_id'))

# Check Base.metadata has the right tables
print("\nTables in Base.metadata:")
for table in sorted(Base.metadata.tables.keys()):
    print(f"  - {table}")
