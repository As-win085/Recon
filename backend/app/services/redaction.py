"""Centralized redaction service for sensitive information.

Provides structured redaction of secrets, credentials, tokens, and other
sensitive data from logs, audit records, API responses, and dashboard outputs.

Redaction happens at the point of output, ensuring sensitive values are
never persisted or transmitted in plaintext.
"""

import re
from typing import Any, Dict, List, Optional, Union


# Patterns for common sensitive values
SENSITIVE_PATTERNS = [
    # API keys (various formats)
    (r"sk-live-[a-zA-Z0-9]{24,}", "API key (Stripe-like)"),
    (r"sk_test-[a-zA-Z0-9]{24,}", "API key (Stripe test)"),
    (r"pk_live-[a-zA-Z0-9]{24,}", "API key (Stripe publishable)"),
    (r"pk_test-[a-zA-Z0-9]{24,}", "API key (Stripe test publishable)"),
    (r"sk_[a-zA-Z0-9]{32,}", "Generic API key"),
    # JWT tokens
    (r"authorization\s+Bearer\s+[a-zA-Z0-9._-]+", "Bearer token"),
    (r"eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+", "JWT token"),
    # Database URLs
    # Matches postgresql+driver://username:password@host/db or
    # postgresql+driver://username@host/db (optional password)
    (r"postgresql\\+[\w]+://[^:@]+(:[^/@]+)?@[^/@]+", "Database connection string"),
    (r"mysql\\+[\w]+://[^:@]+(:[^/@]+)?@[^/@]+", "MySQL connection string"),
    (r"postgres\\+[\w]+://[^:@]+(:[^/@]+)?@[^/@]+", "Postgres connection string"),
    # Refresh tokens
    (r"refresh_[a-zA-Z0-9/+=]{20,}", "Refresh token"),
    # Passwords
    (r"password\s*=[^&\s]+", "Password in query"),
    # Credit card-like numbers
    (r"\d{16}|\d{15}|\d{13,19}", "Potential card number"),
    # Private keys (shortened detection)
    (r"-----BEGIN (RSA |EC |OPEN )?PRIVATE KEY-----", "Private key"),
    # Cloud credentials
    (r"AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY", "AWS credentials"),
    (r"GCP_[A-Z_]+=[a-zA-Z0-9/+=]+", "GCP credentials"),
    # Cookie values
    (r"set-cookie:[^;]+(?:;\\s*[a-zA-Z-]+=[^;]+)?", "Set-Cookie header"),
]


class RedactionService:
    """Centralized service for redacting sensitive information."""
    
    # Allowlisted fields that can safely be logged
    SAFE_FIELDS = {
        'execution_id', 'request_id', 'organization_id', 'agent_id',
        'workspace_id', 'repository_id', 'operation', 'status',
        'duration_ms', 'decision', 'timestamp', 'correlation_id',
        'parent_id', 'child_ids', 'count', 'total', 'page',
        'offset', 'limit', 'filter', 'sort', 'path',
    }
    
    # Fields that should always be redacted
    ALWAYS_REDACT = {
        'authorization_token', 'credential', 'api_key', 'password',
        'secret', 'token', 'hash', 'connection_string',
        'private_key', 'refresh_token',
    }
    
    def redact_value(self, value: Any) -> Any:
        """Redact sensitive values from a single value."""
        if value is None:
            return None
        
        if isinstance(value, bool):
            return value
        
        if isinstance(value, (int, float)):
            return value
        
        if isinstance(value, str):
            return self._redact_string(value)
        
        return value
    
    def _redact_string(self, s: str) -> str:
        """Redact sensitive patterns from a string."""
        result = s
        for pattern, description in SENSITIVE_PATTERNS:
            result = re.sub(pattern, '[REDACTED]', result, flags=re.IGNORECASE)
        return result
    
    def redact_dict(self, d: Dict[str, Any], path: str = '') -> Dict[str, Any]:
        """Redact sensitive values in a dictionary recursively.
        
        Handles nested dicts and lists. Keys in ALWAYS_REDACT are always redacted.
        """
        if not isinstance(d, dict):
            return d
        
        result = {}
        for key, value in d.items():
            # Always redact sensitive keys
            key_lower = key.lower()
            if key_lower in self.ALWAYS_REDACT:
                result[key] = '[REDACTED]'
            elif key_lower in self.SAFE_FIELDS:
                result[key] = self.redact_value(value)
            else:
                result[key] = self.redact_dict(value, f'{path}.{key}') if isinstance(value, dict) else self.redact_value(value)
        
        return result
    
    def redact_list(self, lst: List[Any]) -> List[Any]:
        """Redact sensitive values in a list recursively."""
        result = []
        for item in lst:
            if isinstance(item, dict):
                result.append(self.redact_dict(item))
            elif isinstance(item, list):
                result.append(self.redact_list(item))
            else:
                result.append(self.redact_value(item))
        return result
    
    def redact(self, data: Any) -> Any:
        """Main entry point for redaction.
        
        Recursively redacts sensitive data in dicts, lists, and strings.
        """
        if isinstance(data, dict):
            return self.redact_dict(data)
        elif isinstance(data, list):
            return self.redact_list(data)
        elif isinstance(data, str):
            return self._redact_string(data)
        return data
    
    def filter_log_record(self, record: dict) -> dict:
        """Filter a log record, redacting sensitive fields."""
        return self.redact_dict(record)
    
    def safe_execution_metadata(self, metadata: dict) -> dict:
        """Create a safe metadata dict for execution logs, redacting secrets."""
        safe_keys = {
            'execution_id', 'agent_id', 'organization_id', 'workspace_id',
            'repository_id', 'operation', 'status', 'duration_ms',
            'decision', 'timestamp', 'correlation_id',
        }
        result = {}
        for key, value in (metadata or {}).items():
            if key in safe_keys:
                result[key] = self.redact_value(value)
        return result


# Global redaction instance
redaction = RedactionService()


def redact_sensitive_values(data: Any) -> Any:
    """Convenience function to redact sensitive values."""
    return redaction.redact(data)


def filter_log_record(record: dict) -> dict:
    """Convenience function to filter a log record."""
    return redaction.filter_log_record(record)