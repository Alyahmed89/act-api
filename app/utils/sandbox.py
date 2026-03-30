import os
import shutil
import uuid
import tempfile
import time
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import psutil
import logging

from ..models import WorkflowStatus

logger = logging.getLogger(__name__)


class SandboxManager:
    """Manages sandbox directories for workflow execution"""
    
    def __init__(self, base_dir: str = "/tmp/sandboxes", ttl_seconds: int = 3600):
        """
        Initialize sandbox manager.
        
        Args:
            base_dir: Base directory for sandboxes
            ttl_seconds: Time-to-live for sandboxes in seconds
        """
        self.base_dir = Path(base_dir)
        self.ttl_seconds = ttl_seconds
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # Track active sandboxes
        self.sandboxes: Dict[str, Dict[str, Any]] = {}
        
        # Start cleanup thread
        self._cleanup_old_sandboxes()
    
    def create_sandbox(self) -> str:
        """
        Create a new sandbox directory.
        
        Returns:
            sandbox_id: Unique identifier for the sandbox
        """
        sandbox_id = str(uuid.uuid4())
        sandbox_path = self.base_dir / sandbox_id
        sandbox_path.mkdir(parents=True, exist_ok=True)
        
        self.sandboxes[sandbox_id] = {
            "path": str(sandbox_path),
            "created_at": datetime.now(),
            "last_accessed": datetime.now(),
            "status": WorkflowStatus.PENDING,
            "process": None,
            "logs": [],
            "exit_code": None,
            "start_time": None,
            "end_time": None,
            "error": None
        }
        
        logger.info(f"Created sandbox {sandbox_id} at {sandbox_path}")
        return sandbox_id
    
    def get_sandbox_path(self, sandbox_id: str) -> Optional[Path]:
        """
        Get the path to a sandbox directory.
        
        Args:
            sandbox_id: Sandbox identifier
            
        Returns:
            Path to sandbox directory or None if not found
        """
        if sandbox_id not in self.sandboxes:
            return None
        
        sandbox_info = self.sandboxes[sandbox_id]
        sandbox_info["last_accessed"] = datetime.now()
        return Path(sandbox_info["path"])
    
    def update_sandbox_status(self, sandbox_id: str, status: WorkflowStatus, 
                             logs: Optional[list] = None, exit_code: Optional[int] = None,
                             error: Optional[str] = None):
        """
        Update sandbox status and logs.
        
        Args:
            sandbox_id: Sandbox identifier
            status: New workflow status
            logs: Additional logs to append
            exit_code: Exit code if completed
            error: Error message if failed
        """
        if sandbox_id not in self.sandboxes:
            return
        
        sandbox_info = self.sandboxes[sandbox_id]
        sandbox_info["status"] = status
        sandbox_info["last_accessed"] = datetime.now()
        
        if logs:
            sandbox_info["logs"].extend(logs)
        
        if exit_code is not None:
            sandbox_info["exit_code"] = exit_code
        
        if error:
            sandbox_info["error"] = error
        
        if status == WorkflowStatus.RUNNING and not sandbox_info["start_time"]:
            sandbox_info["start_time"] = datetime.now()
        elif status in [WorkflowStatus.COMPLETED, WorkflowStatus.FAILED, WorkflowStatus.CANCELLED]:
            sandbox_info["end_time"] = datetime.now()
    
    def set_sandbox_process(self, sandbox_id: str, process):
        """
        Set the process for a sandbox.
        
        Args:
            sandbox_id: Sandbox identifier
            process: Process object
        """
        if sandbox_id in self.sandboxes:
            self.sandboxes[sandbox_id]["process"] = process
    
    def get_sandbox_info(self, sandbox_id: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a sandbox.
        
        Args:
            sandbox_id: Sandbox identifier
            
        Returns:
            Sandbox information or None if not found
        """
        if sandbox_id not in self.sandboxes:
            return None
        
        sandbox_info = self.sandboxes[sandbox_id].copy()
        sandbox_info["last_accessed"] = datetime.now()
        return sandbox_info
    
    def cleanup_sandbox(self, sandbox_id: str):
        """
        Clean up a sandbox directory and remove from tracking.
        
        Args:
            sandbox_id: Sandbox identifier
        """
        if sandbox_id not in self.sandboxes:
            return
        
        sandbox_info = self.sandboxes[sandbox_id]
        sandbox_path = Path(sandbox_info["path"])
        
        # Kill any running process
        process = sandbox_info.get("process")
        if process:
            try:
                if psutil.pid_exists(process.pid):
                    parent = psutil.Process(process.pid)
                    for child in parent.children(recursive=True):
                        child.kill()
                    parent.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        # Remove directory
        try:
            if sandbox_path.exists():
                shutil.rmtree(sandbox_path)
                logger.info(f"Cleaned up sandbox {sandbox_id} at {sandbox_path}")
        except Exception as e:
            logger.error(f"Failed to cleanup sandbox {sandbox_id}: {e}")
        
        # Remove from tracking
        del self.sandboxes[sandbox_id]
    
    def _cleanup_old_sandboxes(self):
        """Clean up sandboxes older than TTL"""
        now = datetime.now()
        sandboxes_to_cleanup = []
        
        for sandbox_id, sandbox_info in self.sandboxes.items():
            last_accessed = sandbox_info["last_accessed"]
            age = now - last_accessed
            
            if age.total_seconds() > self.ttl_seconds:
                sandboxes_to_cleanup.append(sandbox_id)
        
        for sandbox_id in sandboxes_to_cleanup:
            self.cleanup_sandbox(sandbox_id)
    
    def list_sandboxes(self) -> list:
        """
        List all active sandboxes.
        
        Returns:
            List of sandbox information
        """
        self._cleanup_old_sandboxes()
        return [
            {
                "sandbox_id": sandbox_id,
                "path": info["path"],
                "created_at": info["created_at"],
                "last_accessed": info["last_accessed"],
                "status": info["status"]
            }
            for sandbox_id, info in self.sandboxes.items()
        ]