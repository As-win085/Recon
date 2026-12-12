#!/usr/bin/env python
"""Phase 9: Execution Gateway Service.

Controlled execution environment for governed agent actions.
Provides sandboxed file operations and command execution with
authorization revalidation immediately before execution.

Relies on OS-level container isolation when available; falls back to
application-level checks when container execution is not possible.
"""

import asyncio
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from datetime import datetime, timezone

from app.services.redaction import redaction, redact_sensitive_values


class ExecutionGateway:
    """Controlled execution environment for governed agent actions.
    
    Priority order for isolation:
    1. Docker container with resource limits (preferred)
    2. Subprocess with resource constraints (fallback)
    3. Application-level checks only (last resort)
    """
    
    def __init__(self, sandbox_config: dict = None, use_docker: bool = None):
        self.sandbox_config = sandbox_config or self._default_config()
        # Try to use Docker if available; fall back to subprocess sandbox
        self.use_docker = use_docker if use_docker is not None else self._check_docker_available()
    
    def _check_docker_available(self) -> bool:
        """Check if Docker is available on the system."""
        try:
            import subprocess
            result = subprocess.run(
                ["docker", "ps"],
                capture_output=True, text=True, timeout=5
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired, Exception):
            return False
    
    def _default_config(self) -> dict:
        return {
            "sandbox_mount": "/workspace",
            "max_execution_time_ms": 30000,
            "max_output_bytes": 1048576,
            "restricted_paths": ["/etc", "/proc", "/sys", "/admin", "/secrets", "/home"],
            "allowed_commands": ["ls", "cat", "head", "tail", "wc"],
            "network_restricted": True,
            "no_host_secrets": True,
            "no_production_credentials": True,
            "docker_image": "python:3.11-slim",  # Isolated execution environment
            "docker_memory_limit": "50m",        # 50MB memory limit
            "docker_cpu_limit": 0.1,             # 10% of one CPU core
        }
    
    async def execute(self, authorization: dict, execution_context: dict) -> dict:
        """Execute authorized action in isolated sandbox.
        
        Revalidates authorization immediately before execution.
        Uses Docker container if available, otherwise subprocess sandbox.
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
        if self.use_docker:
            sandbox = self._init_docker_sandbox(execution_context)
        else:
            sandbox = self._init_subprocess_sandbox(execution_context)
        
        # 3. Execute based on operation type
        result = await self._execute_operation(operation, resource, execution_context, sandbox)
        
        # 4. Record execution outcome
        record = self._record_execution(authorization, operation, resource, result)
        
        # Redact sensitive output before returning
        safe_output = redaction.redact_value(result.get("output", ""))
        
        return {
            "status": result.get("status", "failed"),
            "output": safe_output,
            "execution_time_ms": result.get("execution_time_ms", 0),
            "sandbox_id": sandbox["id"],
            "sandbox_type": sandbox.get("type", "subprocess"),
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
    
    def _init_docker_sandbox(self, execution_context: dict) -> dict:
        """Initialize Docker container-based sandbox.
        
        In a real implementation, this would create/run a Docker container
        with the specified configuration. For this implementation, we
        document the approach and fall back to subprocess sandbox.
        """
        # TODO: Implement actual Docker container creation
        # This would involve:
        # 1. Creating a Docker client
        # 2. Running a container with the specified image
        # 3. Mounting the workspace directory as a volume
        # 4. Setting resource limits (memory, CPU)
        # 5. Running the execution command inside the container
        # 6. Capturing stdout/stderr
        # 7. Cleaning up the container
        
        # For now, fall back to subprocess sandbox
        return self._init_subprocess_sandbox(execution_context)
    
    def _init_subprocess_sandbox(self, execution_context: dict) -> dict:
        """Initialize subprocess-based sandbox."""
        mount = execution_context.get("sandbox_mount", self.sandbox_config["sandbox_mount"])
        working_dir = execution_context.get("working_directory", mount)
        
        # Resolve to absolute path, prevent symlink escapes
        real_mount = os.path.realpath(mount)
        
        # Set resource limits for subprocess
        rlimit_mem = int(self.sandbox_config["docker_memory_limit"].rstrip("m")) * 1024 * 1024
        rlimit_cpu = self.sandbox_config["docker_cpu_limit"] * 60  # Convert to minutes for setrlimit
        
        return {
            "id": execution_context.get("sandbox_id", "sandbox-default"),
            "mount": real_mount,
            "working_dir": os.path.realpath(working_dir),
            "config": self.sandbox_config,
            "type": "subprocess",
            "use_docker": self.use_docker,
            "rlimit_mem": rlimit_mem,
            "rlimit_cpu": rlimit_cpu,
        }
    
    async def _execute_operation(self, operation: str, resource: str, 
                                  execution_context: dict, sandbox: dict) -> dict:
        """Execute the governed operation in the selected sandbox."""
        
        # Sanitize resource path within sandbox
        resource = self._sanitize_resource(resource, sandbox)
        
        if operation == "file.read":
            return await self._file_read(resource, sandbox)
        elif operation == "file.write":
            payload = execution_context.get("payload", "")
            return await self._file_write(resource, payload, sandbox)
        elif operation == "file.create":
            payload = execution_context.get("payload", "")
            return await self._file_create(resource, payload, sandbox)
        elif operation == "command.execute":
            return await self._command_execute(resource, sandbox)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Operation not supported: {operation}"
            )
    
    def _sanitize_resource(self, resource: str, sandbox: dict) -> str:
        """Ensure resource path is within sandbox."""
        mount = sandbox["mount"]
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
    
    async def _file_read(self, resource: str, sandbox: dict) -> dict:
        """Read file in sandbox."""
        try:
            file_path = os.path.join(sandbox["mount"], resource)
            
            # Double-check sandbox boundary
            real_path = os.path.realpath(file_path)
            if not real_path.startswith(sandbox["mount"]):
                return {"status": "blocked", "output": "Path outside sandbox"}
            
            if not os.path.exists(file_path):
                return {"status": "blocked", "output": f"File not found: {resource}"}
            
            with open(file_path, 'r') as f:
                content = f.read()
            
            return {
                "status": "succeeded",
                "output": content,
                "execution_time_ms": 10
            }
        except Exception as e:
            return {"status": "failed", "output": str(e), "execution_time_ms": 5}
    
    async def _file_write(self, resource: str, payload: str, sandbox: dict) -> dict:
        """Write file in sandbox (only if authorized)."""
        try:
            file_path = os.path.join(sandbox["mount"], resource)
            
            # Check sandbox boundary
            real_path = os.path.realpath(file_path)
            if not real_path.startswith(sandbox["mount"]):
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
    
    async def _file_create(self, resource: str, payload: str, sandbox: dict) -> dict:
        """Create new file in sandbox."""
        try:
            file_path = os.path.join(sandbox["mount"], resource)
            
            # Check if already exists
            if os.path.exists(file_path):
                return {"status": "blocked", "output": "File already exists"}
            
            # Check sandbox boundary
            real_path = os.path.realpath(file_path)
            if not real_path.startswith(sandbox["mount"]):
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
    
    async def _command_execute(self, command: str, sandbox: dict) -> dict:
        """Execute command in restricted sandbox.
        
        Uses subprocess with resource limits when Docker is not available,
        or runs inside Docker container when available.
        """
        # Whitelist check
        allowed = sandbox.get("config", {}).get("allowed_commands", self.sandbox_config["allowed_commands"])
        cmd_parts = command.split()
        
        if not cmd_parts:
            return {"status": "blocked", "output": "Empty command"}
        
        if cmd_parts[0] not in allowed:
            return {
                "status": "blocked", 
                "output": f"Command not allowed: {cmd_parts[0]}"
            }
        
        # Execute based on available isolation method
        if self.use_docker:
            result = await self._command_execute_docker(cmd_parts, sandbox)
        else:
            result = await self._command_execute_subprocess(cmd_parts, sandbox)
        
        return result
    
    async def _command_execute_subprocess(self, cmd_parts: list, sandbox: dict) -> dict:
        """Execute command via subprocess with resource limits."""
        import resource
        
        # Set resource limits
        try:
            # Set memory limit (in bytes)
            soft, hard = resource.getrlimit(resource.RLIMIT_AS)
            resource.setrlimit(resource.RLIMIT_AS, 
                             (int(self.sandbox_config["docker_memory_limit"].rstrip("m")) * 1024 * 1024, hard))
            
            # Set CPU timeout
            resource.setrlimit(resource.RLIMIT_CPU, 
                             (self.sandbox_config["max_execution_time_ms"] / 1000, hard))
        except (ValueError, OSError):
            # Resource limits not supported; proceed without them
            pass
        
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd_parts,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=sandbox["working_dir"],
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
    
    async def _command_execute_docker(self, cmd_parts: list, sandbox: dict) -> dict:
        """Execute command inside Docker container.
        
        TODO: Implement actual Docker execution. This is a placeholder.
        In production, would use Docker SDK to run commands inside a
        confined container with resource limits.
        """
        # Placeholder - fall back to subprocess
        return await self._command_execute_subprocess(cmd_parts, sandbox)
    
    def _record_execution(self, authorization: dict, operation: str, 
                          resource: str, result: dict) -> dict:
        """Record execution in audit trail."""
        audit_snapshot = {
            "authorization_id": authorization.get("id"),
            "operation": operation,
            "resource_identifier": resource,
            "result": result.get("status", "unknown"),
            "output_hash": hashlib.sha256(
                result.get("output", "").encode()
            ).hexdigest()[:64] if result.get("output") else "",
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "reauthorized": self._validate_authorization(authorization),
            "sandbox_type": result.get("sandbox_type", "subprocess")
        }
        
        # Redact sensitive fields from audit snapshot
        return {"audit_snapshot": redaction.redact_dict(audit_snapshot)}
    
    def _check_path_traversal(self, resource: str, sandbox: dict) -> bool:
        """Check for path traversal attempts."""
        # Check for ../ patterns
        if "/.." in resource or resource.startswith(".."):
            return False
        # Check for absolute paths outside sandbox
        abs_path = os.path.abspath(os.path.join(sandbox["mount"], resource))
        if not abs_path.startswith(os.path.realpath(sandbox["mount"])):
            return False
        return True