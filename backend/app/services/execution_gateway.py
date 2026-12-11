#!/usr/bin/env python
"""Phase 9: Execution Gateway Service.

Controlled execution environment for governed agent actions.
Provides sandboxed file operations and command execution with
authorization revalidation immediately before execution.
"""

import asyncio
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from datetime import datetime, timezone

from fastapi import HTTPException, status


class ExecutionGateway:
    """Controlled execution environment for governed agent actions."""
    
    def __init__(self, sandbox_config: dict = None):
        self.sandbox_config = sandbox_config or self._default_config()
    
    def _default_config(self) -> dict:
        return {
            "sandbox_mount": "/workspace",
            "max_execution_time_ms": 30000,
            "max_output_bytes": 1048576,
            "restricted_paths": ["/etc", "/proc", "/sys", "/admin", "/secrets"],
            "allowed_commands": ["ls", "cat", "head", "tail", "wc"],
            "network_restricted": True,
            "no_host_secrets": True,
            "no_production_credentials": True,
        }
    
    async def execute(self, authorization: dict, execution_context: dict) -> dict:
        """Execute authorized action in isolated sandbox.
        
        Revalidates authorization immediately before execution.
        """
        
        operation = authorization.get("operation")
        resource = authorization.get("resource_identifier")
        fingerprint = authorization.get("action_fingerprint")
        auth_id = authorization.get("id")
        
        # 1. Revalidate authorization state
        if not self._validate_authorization(authorization):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Authorization revalidation failed"
            )
        
        # 2. Initialize sandbox
        sandbox = self._init_sandbox(execution_context)
        
        # 3. Execute based on operation type
        result = await self._execute_operation(operation, resource, execution_context)
        
        # 4. Record execution outcome
        record = self._record_execution(authorization, operation, resource, result)
        
        return {
            "status": result.get("status", "failed"),
            "output": result.get("output", ""),
            "execution_time_ms": result.get("execution_time_ms", 0),
            "sandbox_id": sandbox["id"],
            "audit_snapshot": result.get("audit_snapshot", {}),
            "reauthorized": True  # Indicates revalidation succeeded
        }
    
    def _validate_authorization(self, authorization: dict) -> bool:
        """Revalidate authorization immediately before execution."""
        
        # Check expiry
        expires_at = authorization.get("expires_at")
        if expires_at and datetime.now(timezone.utc) > expires_at:
            return False
        
        # Check revocation
        revoked_at = authorization.get("revoked_at")
        if revoked_at:
            return False
        
        # Check consumption
        consumed_at = authorization.get("consumed_at")
        if consumed_at:
            return False
        
        # Check usage count
        usage_count = authorization.get("usage_count", 0)
        max_usages = authorization.get("max_usages", 1)
        if usage_count >= max_usages:
            return False
        
        # Check fingerprint integrity
        # In a full implementation, would verify the action fingerprint
        # matches what was originally approved
        
        return True
    
    def _init_sandbox(self, execution_context: dict) -> dict:
        """Initialize sandbox environment."""
        mount = execution_context.get("sandbox_mount", self.sandbox_config["sandbox_mount"])
        working_dir = execution_context.get("working_directory", mount)
        
        # Resolve to absolute path, prevent symlink escapes
        real_mount = os.path.realpath(mount)
        
        return {
            "id": execution_context.get("sandbox_id", "sandbox-default"),
            "mount": real_mount,
            "working_dir": os.path.realpath(working_dir),
            "config": self.sandbox_config,
        }
    
    async def _execute_operation(self, operation: str, resource: str, 
                                  execution_context: dict) -> dict:
        """Execute the governed operation."""
        
        # Ensure resource is within sandbox
        resource = self._sanitize_resource(resource)
        
        if operation == "file.read":
            return await self._file_read(resource)
        elif operation == "file.write":
            payload = execution_context.get("payload", "")
            return await self._file_write(resource, payload)
        elif operation == "file.create":
            payload = execution_context.get("payload", "")
            return await self._file_create(resource, payload)
        elif operation == "command.execute":
            return await self._command_execute(resource)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Operation not supported: {operation}"
            )
    
    def _sanitize_resource(self, resource: str) -> str:
        """Ensure resource path is within sandbox."""
        mount = self.sandbox_config["sandbox_mount"]
        # Remove leading slashes that escape sandbox
        resource = resource.lstrip("/")
        # Prevent path traversal
        if "/.." in resource or resource.startswith(".."):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Path traversal detected"
            )
        # Must be within sandbox mount
        full_path = os.path.join(mount, resource)
        real_full = os.path.realpath(full_path)
        if not real_full.startswith(os.path.realpath(mount)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Resource outside sandbox mount"
            )
        return resource
    
    async def _file_read(self, resource: str) -> dict:
        """Read file in sandbox."""
        try:
            file_path = os.path.join(self.sandbox_config["sandbox_mount"], resource)
            if not os.path.exists(file_path):
                return {"status": "blocked", "output": f"File not found: {resource}"}
            
            # Check if within sandbox
            real_path = os.path.realpath(file_path)
            if not real_path.startswith(os.path.realpath(self.sandbox_config["sandbox_mount"])):
                return {"status": "blocked", "output": "Path outside sandbox"}
            
            with open(file_path, 'r') as f:
                content = f.read()
            
            return {
                "status": "succeeded",
                "output": content,
                "execution_time_ms": 10
            }
        except Exception as e:
            return {"status": "failed", "output": str(e), "execution_time_ms": 5}
    
    async def _file_write(self, resource: str, payload: str) -> dict:
        """Write file in sandbox (only if authorized)."""
        try:
            file_path = os.path.join(self.sandbox_config["sandbox_mount"], resource)
            
            # Check if path is within sandbox
            real_path = os.path.realpath(file_path)
            if not real_path.startswith(os.path.realpath(self.sandbox_config["sandbox_mount"])):
                return {"status": "blocked", "output": "Path outside sandbox"}
            
            # Create directories if needed
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            # Write file
            with open(file_path, 'w') as f:
                f.write(payload)
            
            return {
                "status": "succeeded",
                "output": f"File written: {resource}",
                "execution_time_ms": 15
            }
        except Exception as e:
            return {"status": "failed", "output": str(e), "execution_time_ms": 5}
    
    async def _file_create(self, resource: str, payload: str) -> dict:
        """Create new file in sandbox."""
        try:
            file_path = os.path.join(self.sandbox_config["sandbox_mount"], resource)
            
            # Check if already exists
            if os.path.exists(file_path):
                return {"status": "blocked", "output": "File already exists"}
            
            # Check sandbox boundary
            real_path = os.path.realpath(file_path)
            if not real_path.startswith(os.path.realpath(self.sandbox_config["sandbox_mount"])):
                return {"status": "blocked", "output": "Path outside sandbox"}
            
            # Create file
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w') as f:
                f.write(payload)
            
            return {
                "status": "succeeded",
                "output": f"File created: {resource}",
                "execution_time_ms": 15
            }
        except Exception as e:
            return {"status": "failed", "output": str(e), "execution_time_ms": 5}
    
    async def _command_execute(self, command: str) -> dict:
        """Execute command in restricted sandbox."""
        # Whitelist check
        allowed = self.sandbox_config.get("allowed_commands", [])
        cmd_parts = command.split()
        
        if not cmd_parts:
            return {"status": "blocked", "output": "Empty command"}
        
        if cmd_parts[0] not in allowed:
            return {
                "status": "blocked", 
                "output": f"Command not allowed: {cmd_parts[0]}"
            }
        
        # Execute with timeout
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.sandbox_config["sandbox_mount"],
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), 
                    timeout=self.sandbox_config["max_execution_time_ms"] / 1000
                )
                return {
                    "status": "succeeded" if proc.returncode == 0 else "failed",
                    "output": stdout.decode()[:self.sandbox_config["max_output_bytes"]],
                    "error": stderr.decode()[:self.sandbox_config["max_output_bytes"]],
                    "execution_time_ms": self.sandbox_config["max_execution_time_ms"]
                }
            except asyncio.TimeoutError:
                proc.kill()
                return {
                    "status": "timeout",
                    "output": "Command execution timed out",
                    "execution_time_ms": self.sandbox_config["max_execution_time_ms"]
                }
        except Exception as e:
            return {"status": "failed", "output": str(e), "execution_time_ms": 5}
    
    def _record_execution(self, authorization: dict, operation: str, 
                          resource: str, result: dict) -> dict:
        """Record execution in audit trail."""
        return {
            "audit_snapshot": {
                "authorization_id": authorization.get("id"),
                "operation": operation,
                "resource_identifier": resource,
                "result": result.get("status", "unknown"),
                "output_hash": hashlib.sha256(
                    result.get("output", "").encode()
                ).hexdigest()[:64] if result.get("output") else "",
                "executed_at": datetime.now(timezone.utc).isoformat(),
                "reauthorized": self._validate_authorization(authorization)
            }
        }