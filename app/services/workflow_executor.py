import os
import subprocess
import shlex
import tempfile
import time
import threading
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import urlparse
import re

import git
from ..models import WorkflowStatus
from ..utils.sandbox import SandboxManager

logger = logging.getLogger(__name__)


class WorkflowExecutor:
    """Executes GitHub Actions workflows using act"""
    
    def __init__(self, sandbox_manager: SandboxManager, act_path: str = "/workspace/act/bin/act"):
        """
        Initialize workflow executor.
        
        Args:
            sandbox_manager: Sandbox manager instance
            act_path: Path to act binary
        """
        self.sandbox_manager = sandbox_manager
        self.act_path = Path(act_path)
        
        # Validate act exists
        if not self.act_path.exists():
            raise FileNotFoundError(f"act binary not found at {act_path}")
        
        # Test act version
        try:
            result = subprocess.run([str(self.act_path), "--version"], 
                                  capture_output=True, text=True, timeout=5)
            logger.info(f"Using act: {result.stdout.strip()}")
        except Exception as e:
            logger.error(f"Failed to test act: {e}")
    
    def validate_repo_url(self, repo_url: str) -> bool:
        """
        Validate GitHub repository URL.
        
        Args:
            repo_url: Repository URL
            
        Returns:
            True if valid, False otherwise
        """
        try:
            parsed = urlparse(repo_url)
            
            # Check if it's a GitHub URL
            if parsed.netloc not in ["github.com", "www.github.com"]:
                return False
            
            # Check path format
            path_parts = parsed.path.strip("/").split("/")
            if len(path_parts) < 2:
                return False
            
            # Basic regex validation
            repo_pattern = r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$"
            repo_name = "/".join(path_parts[:2])
            
            return bool(re.match(repo_pattern, repo_name))
        except Exception:
            return False
    
    def clone_repository(self, repo_url: str, sandbox_id: str, 
                        github_token: Optional[str] = None) -> Tuple[bool, str]:
        """
        Clone repository to sandbox.
        
        Args:
            repo_url: Repository URL
            sandbox_id: Sandbox identifier
            github_token: GitHub token for private repos
            
        Returns:
            Tuple of (success, message)
        """
        sandbox_path = self.sandbox_manager.get_sandbox_path(sandbox_id)
        if not sandbox_path:
            return False, "Sandbox not found"
        
        repo_path = sandbox_path / "repo"
        
        try:
            # Update sandbox status
            self.sandbox_manager.update_sandbox_status(
                sandbox_id, WorkflowStatus.RUNNING,
                logs=[f"Cloning repository: {repo_url}"]
            )
            
            # Prepare URL with token if provided
            clone_url = repo_url
            if github_token:
                if repo_url.startswith("https://"):
                    clone_url = repo_url.replace("https://", f"https://{github_token}@")
                elif repo_url.startswith("git@"):
                    # For SSH URLs, token is not used
                    pass
            
            # Clone repository
            logger.info(f"Cloning {repo_url} to {repo_path}")
            
            git.Repo.clone_from(clone_url, repo_path, depth=1)
            
            self.sandbox_manager.update_sandbox_status(
                sandbox_id, WorkflowStatus.RUNNING,
                logs=["Repository cloned successfully"]
            )
            
            return True, "Repository cloned successfully"
            
        except git.exc.GitCommandError as e:
            error_msg = f"Git clone failed: {str(e)}"
            logger.error(error_msg)
            self.sandbox_manager.update_sandbox_status(
                sandbox_id, WorkflowStatus.FAILED,
                error=error_msg
            )
            return False, error_msg
        except Exception as e:
            error_msg = f"Unexpected error during clone: {str(e)}"
            logger.error(error_msg)
            self.sandbox_manager.update_sandbox_status(
                sandbox_id, WorkflowStatus.FAILED,
                error=error_msg
            )
            return False, error_msg
    
    def execute_workflow(self, sandbox_id: str, workflow_file: str,
                        inputs: Optional[Dict[str, Any]] = None,
                        timeout: int = 300) -> Tuple[bool, str, List[str]]:
        """
        Execute workflow using act.
        
        Args:
            sandbox_id: Sandbox identifier
            workflow_file: Path to workflow file
            inputs: Workflow inputs
            timeout: Execution timeout in seconds
            
        Returns:
            Tuple of (success, message, logs)
        """
        sandbox_path = self.sandbox_manager.get_sandbox_path(sandbox_id)
        if not sandbox_path:
            return False, "Sandbox not found", []
        
        repo_path = sandbox_path / "repo"
        workflow_path = repo_path / workflow_file
        
        # Check if workflow file exists
        if not workflow_path.exists():
            error_msg = f"Workflow file not found: {workflow_file}"
            self.sandbox_manager.update_sandbox_status(
                sandbox_id, WorkflowStatus.FAILED,
                error=error_msg
            )
            return False, error_msg, []
        
        # Build act command
        cmd = [str(self.act_path)]
        
        # Add workflow file
        cmd.extend(["-W", str(workflow_path)])
        
        # Add inputs if provided
        if inputs:
            for key, value in inputs.items():
                cmd.extend(["-e", f"{key}={value}"])
        
        # Add container network isolation
        cmd.extend(["--network", "none"])
        
        # Add bind mount for current directory
        cmd.extend(["--bind"])
        
        # Run in repo directory
        cmd.extend(["-C", str(repo_path)])
        
        logs = []
        
        def run_act():
            """Run act command and capture output"""
            try:
                self.sandbox_manager.update_sandbox_status(
                    sandbox_id, WorkflowStatus.RUNNING,
                    logs=["Starting workflow execution..."]
                )
                
                logger.info(f"Running act command: {' '.join(cmd)}")
                
                process = subprocess.Popen(
                    cmd,
                    cwd=str(repo_path),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    universal_newlines=True
                )
                
                # Store process in sandbox manager
                self.sandbox_manager.set_sandbox_process(sandbox_id, process)
                
                # Read output line by line
                for line in iter(process.stdout.readline, ''):
                    if line:
                        log_line = line.strip()
                        logs.append(log_line)
                        logger.debug(f"act output: {log_line}")
                        
                        # Update sandbox logs periodically
                        if len(logs) % 10 == 0:
                            self.sandbox_manager.update_sandbox_status(
                                sandbox_id, WorkflowStatus.RUNNING,
                                logs=logs[-10:]
                            )
                
                process.wait()
                exit_code = process.returncode
                
                # Final log update
                self.sandbox_manager.update_sandbox_status(
                    sandbox_id, 
                    WorkflowStatus.COMPLETED if exit_code == 0 else WorkflowStatus.FAILED,
                    logs=logs[-20:] if logs else [],
                    exit_code=exit_code
                )
                
                success = exit_code == 0
                message = "Workflow completed successfully" if success else f"Workflow failed with exit code {exit_code}"
                
                return success, message, logs
                
            except subprocess.TimeoutExpired:
                error_msg = f"Workflow execution timed out after {timeout} seconds"
                logger.error(error_msg)
                self.sandbox_manager.update_sandbox_status(
                    sandbox_id, WorkflowStatus.FAILED,
                    error=error_msg,
                    logs=logs
                )
                return False, error_msg, logs
                
            except Exception as e:
                error_msg = f"Unexpected error during workflow execution: {str(e)}"
                logger.error(error_msg)
                self.sandbox_manager.update_sandbox_status(
                    sandbox_id, WorkflowStatus.FAILED,
                    error=error_msg,
                    logs=logs
                )
                return False, error_msg, logs
        
        # Run in a thread with timeout
        result = [None, None, None]
        
        def run_with_timeout():
            result[0], result[1], result[2] = run_act()
        
        thread = threading.Thread(target=run_with_timeout)
        thread.start()
        thread.join(timeout=timeout)
        
        if thread.is_alive():
            # Timeout occurred
            error_msg = f"Workflow execution timed out after {timeout} seconds"
            logger.error(error_msg)
            
            # Try to kill the process
            sandbox_info = self.sandbox_manager.get_sandbox_info(sandbox_id)
            if sandbox_info and sandbox_info.get("process"):
                try:
                    sandbox_info["process"].terminate()
                    time.sleep(2)
                    if sandbox_info["process"].poll() is None:
                        sandbox_info["process"].kill()
                except Exception:
                    pass
            
            self.sandbox_manager.update_sandbox_status(
                sandbox_id, WorkflowStatus.FAILED,
                error=error_msg,
                logs=logs
            )
            return False, error_msg, logs
        
        return result[0], result[1], result[2] or []