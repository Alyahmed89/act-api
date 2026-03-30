import os
import logging
from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from .models import (
    RunWorkflowRequest, RunWorkflowResponse, 
    WorkflowStatusResponse, WorkflowStatus
)
from .utils.sandbox import SandboxManager
from .services.workflow_executor import WorkflowExecutor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global instances
sandbox_manager = None
workflow_executor = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for FastAPI app"""
    global sandbox_manager, workflow_executor
    
    # Startup
    logger.info("Starting Act API Service...")
    
    # Initialize sandbox manager
    sandbox_base_dir = os.getenv("SANDBOX_BASE_DIR", "/tmp/sandboxes")
    sandbox_ttl = int(os.getenv("SANDBOX_TTL_SECONDS", "3600"))
    sandbox_manager = SandboxManager(
        base_dir=sandbox_base_dir,
        ttl_seconds=sandbox_ttl
    )
    
    # Initialize workflow executor
    act_path = os.getenv("ACT_PATH", "/workspace/act/bin/act")
    workflow_executor = WorkflowExecutor(
        sandbox_manager=sandbox_manager,
        act_path=act_path
    )
    
    logger.info(f"Act API Service started. Sandbox base: {sandbox_base_dir}, TTL: {sandbox_ttl}s")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Act API Service...")
    # Cleanup will be handled by sandbox manager TTL


# Create FastAPI app
app = FastAPI(
    title="GitHub Actions Workflow API",
    description="API for running GitHub Actions workflows using act",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint with service information"""
    return {
        "service": "GitHub Actions Workflow API",
        "version": "1.0.0",
        "endpoints": {
            "POST /run-workflow": "Run a GitHub Actions workflow",
            "GET /workflow-status/{sandbox_id}": "Get workflow execution status",
            "GET /health": "Health check endpoint"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "act-api",
        "sandboxes_active": len(sandbox_manager.list_sandboxes()) if sandbox_manager else 0
    }


@app.post("/run-workflow", response_model=RunWorkflowResponse)
async def run_workflow(request: RunWorkflowRequest, background_tasks: BackgroundTasks):
    """
    Run a GitHub Actions workflow in a sandbox.
    
    - **repo_url**: GitHub repository URL (e.g., https://github.com/owner/repo)
    - **workflow_file**: Path to workflow file (e.g., .github/workflows/test.yml)
    - **inputs**: Optional workflow inputs
    - **github_token**: Optional GitHub token for private repositories
    - **timeout**: Optional execution timeout in seconds (default: 300)
    """
    if not sandbox_manager or not workflow_executor:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    # Validate repository URL
    if not workflow_executor.validate_repo_url(request.repo_url):
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid repository URL: {request.repo_url}. Must be a valid GitHub URL."
        )
    
    # Create sandbox
    sandbox_id = sandbox_manager.create_sandbox()
    
    # Update sandbox with request info
    sandbox_info = sandbox_manager.get_sandbox_info(sandbox_id)
    if sandbox_info:
        sandbox_info.update({
            "repo_url": request.repo_url,
            "workflow_file": request.workflow_file,
            "inputs": request.inputs
        })
    
    # Start workflow execution in background
    background_tasks.add_task(
        execute_workflow_background,
        sandbox_id,
        request.repo_url,
        request.workflow_file,
        request.inputs,
        request.github_token,
        request.timeout
    )
    
    return RunWorkflowResponse(
        sandbox_id=sandbox_id,
        success=True,
        message="Workflow execution started",
        logs=["Sandbox created", "Workflow execution queued"]
    )


async def execute_workflow_background(sandbox_id: str, repo_url: str, 
                                     workflow_file: str, inputs: Dict[str, Any],
                                     github_token: Optional[str], timeout: int):
    """Background task to execute workflow"""
    try:
        # Clone repository
        success, message = workflow_executor.clone_repository(
            repo_url, sandbox_id, github_token
        )
        
        if not success:
            logger.error(f"Failed to clone repository for sandbox {sandbox_id}: {message}")
            return
        
        # Execute workflow
        success, message, logs = workflow_executor.execute_workflow(
            sandbox_id, workflow_file, inputs, timeout
        )
        
        logger.info(f"Workflow execution completed for sandbox {sandbox_id}: {message}")
        
    except Exception as e:
        logger.error(f"Error in background task for sandbox {sandbox_id}: {str(e)}")
        sandbox_manager.update_sandbox_status(
            sandbox_id, WorkflowStatus.FAILED,
            error=f"Background execution error: {str(e)}"
        )


@app.get("/workflow-status/{sandbox_id}", response_model=WorkflowStatusResponse)
async def get_workflow_status(sandbox_id: str):
    """
    Get the status of a workflow execution.
    
    - **sandbox_id**: Sandbox identifier returned from /run-workflow
    """
    if not sandbox_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    sandbox_info = sandbox_manager.get_sandbox_info(sandbox_id)
    if not sandbox_info:
        raise HTTPException(status_code=404, detail=f"Sandbox not found: {sandbox_id}")
    
    return WorkflowStatusResponse(
        sandbox_id=sandbox_id,
        status=sandbox_info["status"],
        running=sandbox_info["status"] == WorkflowStatus.RUNNING,
        logs=sandbox_info.get("logs", []),
        exit_code=sandbox_info.get("exit_code"),
        start_time=sandbox_info.get("start_time"),
        end_time=sandbox_info.get("end_time"),
        error=sandbox_info.get("error")
    )


@app.get("/sandboxes")
async def list_sandboxes():
    """List all active sandboxes (for debugging/admin)"""
    if not sandbox_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    return {
        "sandboxes": sandbox_manager.list_sandboxes(),
        "count": len(sandbox_manager.list_sandboxes())
    }


@app.delete("/sandbox/{sandbox_id}")
async def cleanup_sandbox(sandbox_id: str):
    """Clean up a sandbox (for debugging/admin)"""
    if not sandbox_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    sandbox_manager.cleanup_sandbox(sandbox_id)
    return {"message": f"Sandbox {sandbox_id} cleaned up"}