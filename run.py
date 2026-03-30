#!/usr/bin/env python3
"""
Startup script for Act API
"""

import os
import sys
import uvicorn
import argparse

def main():
    parser = argparse.ArgumentParser(description="Start Act API server")
    parser.add_argument("--host", default=os.getenv("HOST", "0.0.0.0"), help="Host to bind to")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "8022")), help="Port to bind to")
    parser.add_argument("--workers", type=int, default=int(os.getenv("WORKERS", "1")), help="Number of worker processes")
    parser.add_argument("--reload", action="store_true", default=os.getenv("RELOAD", "false").lower() == "true", help="Enable auto-reload")
    
    args = parser.parse_args()
    
    # Add current directory to Python path
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    
    print(f"Starting Act API on {args.host}:{args.port}")
    print(f"Workers: {args.workers}, Reload: {args.reload}")
    
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        workers=args.workers if not args.reload else 1,
        reload=args.reload,
        log_level="info"
    )

if __name__ == "__main__":
    main()