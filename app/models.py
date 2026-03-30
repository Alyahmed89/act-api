from pydantic import BaseModel, HttpUrl, Field
from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime
from enum import Enum


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunWorkflowRequest(BaseModel):
    repo_url: str = Field(..., description="GitHub repository URL")
    workflow_file: str = Field(..., description="Path to workflow file (e.g., .github/workflows/test.yml)")
    inputs: Optional[Dict[str, Any]] = Field(default=None, description="Workflow inputs")
    github_token: Optional[str] = Field(default=None, description="GitHub token for private repos")
    timeout: Optional[int] = Field(default=300, description="Execution timeout in seconds")


class RunWorkflowResponse(BaseModel):
    sandbox_id: str = Field(..., description="Unique identifier for the sandbox")
    success: bool = Field(..., description="Whether workflow execution started successfully")
    message: str = Field(..., description="Status message")
    logs: Optional[List[str]] = Field(default=None, description="Initial logs if any")


class WorkflowStatusResponse(BaseModel):
    sandbox_id: str = Field(..., description="Unique identifier for the sandbox")
    status: WorkflowStatus = Field(..., description="Current workflow status")
    running: bool = Field(..., description="Whether workflow is currently running")
    logs: List[str] = Field(default_factory=list, description="Execution logs")
    exit_code: Optional[int] = Field(default=None, description="Exit code if completed")
    start_time: Optional[datetime] = Field(default=None, description="When execution started")
    end_time: Optional[datetime] = Field(default=None, description="When execution ended")
    error: Optional[str] = Field(default=None, description="Error message if failed")


class SandboxInfo(BaseModel):
    sandbox_id: str = Field(..., description="Unique identifier for the sandbox")
    repo_url: str = Field(..., description="GitHub repository URL")
    workflow_file: str = Field(..., description="Path to workflow file")
    created_at: datetime = Field(..., description="When sandbox was created")
    last_accessed: datetime = Field(..., description="When sandbox was last accessed")
    status: WorkflowStatus = Field(..., description="Current workflow status")