# GitHub Actions Workflow API

A Coolify-ready API service for running GitHub Actions workflows using [act](https://github.com/nektos/act). This service allows you to execute GitHub Actions workflows in isolated sandboxes and retrieve their execution status and logs.

## Features

- 🚀 **Run GitHub Actions workflows** via API
- 🏝️ **Isolated sandboxes** for each execution
- 🔒 **Security-first** design with URL validation and isolation
- 🐳 **Dockerized** for easy deployment
- 📊 **Real-time status** and log retrieval
- ⚡ **FastAPI** backend for high performance
- 🎯 **Coolify-ready** deployment configuration

## API Endpoints

### `POST /run-workflow`
Run a GitHub Actions workflow in a sandbox.

**Request:**
```json
{
  "repo_url": "https://github.com/owner/repo",
  "workflow_file": ".github/workflows/test.yml",
  "inputs": {
    "parameter1": "value1",
    "parameter2": "value2"
  },
  "github_token": "ghp_...",  // Optional for private repos
  "timeout": 300  // Optional, default: 300 seconds
}
```

**Response:**
```json
{
  "sandbox_id": "uuid-here",
  "success": true,
  "message": "Workflow execution started",
  "logs": ["Sandbox created", "Workflow execution queued"]
}
```

### `GET /workflow-status/{sandbox_id}`
Get the status of a workflow execution.

**Response:**
```json
{
  "sandbox_id": "uuid-here",
  "status": "running",
  "running": true,
  "logs": ["Cloning repository...", "Starting workflow execution..."],
  "exit_code": null,
  "start_time": "2024-01-01T12:00:00",
  "end_time": null,
  "error": null
}
```

### `GET /health`
Health check endpoint.

### `GET /`
Service information and available endpoints.

## Quick Start

### Local Development

1. **Clone and setup:**
```bash
git clone <repository-url>
cd act-api
cp .env.example .env
# Edit .env with your configuration
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Install act:**
```bash
curl -s https://raw.githubusercontent.com/nektos/act/master/install.sh | bash
sudo mv ./bin/act /usr/local/bin/
```

4. **Run the server:**
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8022 --reload
```

### Docker Deployment

1. **Build and run:**
```bash
docker build -t act-api .
docker run -p 8022:8022 -v /var/run/docker.sock:/var/run/docker.sock act-api
```

2. **Using docker-compose:**
```bash
docker-compose up -d
```

### Coolify Deployment

1. **Connect your repository** to Coolify
2. **Configure environment variables** in Coolify dashboard:
   - `PORT`: 8022
   - `HOST`: 0.0.0.0
   - `SANDBOX_BASE_DIR`: /tmp/sandboxes
   - `SANDBOX_TTL_SECONDS`: 3600
   - `ACT_PATH`: /usr/local/bin/act

3. **Add volumes** in Coolify:
   - `/var/run/docker.sock` (for Docker-in-Docker)
   - `/tmp/sandboxes` (for sandbox isolation)

4. **Deploy** using the Dockerfile

## Example Usage

### Using curl

```bash
# Run a workflow
curl -X POST http://localhost:8022/run-workflow \
  -H "Content-Type: application/json" \
  -d '{
    "repo_url": "https://github.com/actions/hello-world-javascript-action",
    "workflow_file": ".github/workflows/test.yml",
    "inputs": {
      "who-to-greet": "GitHub Actions"
    }
  }'

# Check status
curl http://localhost:8022/workflow-status/{sandbox_id}

# Health check
curl http://localhost:8022/health
```

### Using Python

```python
import requests
import time

# Run workflow
response = requests.post("http://localhost:8022/run-workflow", json={
    "repo_url": "https://github.com/actions/hello-world-javascript-action",
    "workflow_file": ".github/workflows/test.yml",
    "inputs": {"who-to-greet": "GitHub Actions"}
})
sandbox_id = response.json()["sandbox_id"]

# Poll for status
while True:
    status_response = requests.get(f"http://localhost:8022/workflow-status/{sandbox_id}")
    status = status_response.json()
    
    if status["status"] in ["completed", "failed", "cancelled"]:
        print(f"Workflow {status['status']} with exit code: {status.get('exit_code')}")
        print("Logs:", "\n".join(status["logs"]))
        break
    
    time.sleep(2)
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | 8022 | Server port |
| `HOST` | 0.0.0.0 | Server host |
| `SANDBOX_BASE_DIR` | /tmp/sandboxes | Base directory for sandboxes |
| `SANDBOX_TTL_SECONDS` | 3600 | Time-to-live for sandboxes |
| `ACT_PATH` | /usr/local/bin/act | Path to act binary |
| `MAX_WORKFLOW_TIMEOUT` | 600 | Maximum workflow timeout |
| `LOG_LEVEL` | INFO | Logging level |

### Security Considerations

1. **URL Validation**: All repository URLs are validated to ensure they're valid GitHub URLs
2. **Sandbox Isolation**: Each workflow runs in an isolated directory
3. **Network Isolation**: Containers run with `--container-network none`
4. **Time Limits**: Configurable timeouts prevent runaway processes
5. **Automatic Cleanup**: Sandboxes are automatically cleaned up after TTL

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   FastAPI App   │───▶│  Sandbox Manager │───▶│  /tmp/sandboxes  │
│     (Port 8022) │    │   (Isolation)    │    │   (File System)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  API Endpoints  │    │ Workflow Executor│    │   Git + Act     │
│  - /run-workflow│    │  (Background)    │    │   Execution     │
│  - /status      │    │                  │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Limitations

1. **Docker-in-Docker**: Requires Docker socket access
2. **Resource Intensive**: Each workflow runs in its own container
3. **Network Access**: Workflows have limited network access by default
4. **Private Repos**: Require GitHub token for authentication

## Troubleshooting

### Common Issues

1. **"act not found"**: Ensure act is installed and in PATH
2. **"Docker socket not accessible"**: Mount `/var/run/docker.sock` in Docker
3. **"Permission denied"**: Run with appropriate permissions or use non-root user
4. **"Workflow timeout"**: Increase timeout value or optimize workflow

### Logs

Check application logs:
```bash
# Docker logs
docker logs <container_id>

# Application logs
tail -f /var/log/act-api.log
```

## License

MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request