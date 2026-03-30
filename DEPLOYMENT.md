# Act API Deployment Guide

## Quick Start

### Local Development
```bash
# 1. Clone and setup
cd /workspace/act-api

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
python run.py --workers 1

# 4. Test the API
curl http://localhost:8022/health
```

### Docker Deployment
```bash
# Build the image
docker build -t act-api .

# Run the container
docker run -p 8022:8022 \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v act-sandboxes:/tmp/sandboxes \
  -v act-cache:/root/.cache/act \
  -e PORT=8022 \
  act-api
```

### Docker Compose
```bash
docker-compose up -d
```

## Coolify Deployment

### Configuration
1. Import the `coolify.json` configuration file into Coolify
2. Set the following environment variables:
   - `PORT`: 8022
   - `SANDBOX_TTL_SECONDS`: 3600 (1 hour)
   - `MAX_WORKFLOW_TIMEOUT`: 600 (10 minutes)
   - `GITHUB_TOKEN`: (Optional) For private repositories

### Volumes
- `/var/run/docker.sock`: Required for act to run Docker containers
- `act-sandboxes`: Persistent storage for sandbox directories
- `act-cache`: Cache for act to speed up repeated workflow executions

### Domain Configuration
- Domain: `act.anyapp.cfd`
- Port: 8022
- Protocol: HTTP/HTTPS (configure SSL in Coolify)

## API Endpoints

### `POST /run-workflow`
Run a GitHub Actions workflow using act.

**Request:**
```json
{
  "repo_url": "https://github.com/owner/repo",
  "workflow_file": ".github/workflows/test.yml",
  "inputs": {
    "input1": "value1",
    "input2": "value2"
  },
  "github_token": "ghp_...",
  "timeout": 120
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
  "status": "running|completed|failed|cancelled",
  "running": true,
  "logs": ["Log line 1", "Log line 2"],
  "exit_code": 0,
  "start_time": "2026-03-30T18:44:40.264057",
  "end_time": "2026-03-30T18:44:41.343538",
  "error": null
}
```

### `GET /health`
Health check endpoint.

### `GET /sandboxes`
List all active sandboxes.

## Security Considerations

1. **Network Isolation**: Workflows run with `--network none` to prevent network access
2. **Sandbox Isolation**: Each workflow runs in its own directory under `/tmp/sandboxes/`
3. **Input Validation**: All inputs are validated, URLs are checked for validity
4. **TTL Cleanup**: Sandboxes are automatically cleaned up after configurable TTL
5. **Token Security**: GitHub tokens are only used for cloning, not stored

## Limitations

1. **Multi-process State**: The current implementation uses in-memory state tracking, which doesn't work across multiple worker processes. Use `--workers 1` for now.
2. **Docker Dependency**: Requires Docker daemon access to run workflows
3. **Resource Limits**: No built-in resource limiting (CPU/memory)

## Production Recommendations

1. **Use a Database**: Replace in-memory sandbox tracking with Redis or PostgreSQL
2. **Add Authentication**: Implement API key authentication
3. **Add Rate Limiting**: Prevent abuse
4. **Add Monitoring**: Integrate with Prometheus/Grafana
5. **Use HTTPS**: Always use SSL/TLS in production
6. **Backup Volumes**: Regularly backup the `act-cache` volume for performance

## Troubleshooting

### Common Issues

1. **"Cannot connect to Docker daemon"**: Ensure Docker is running and the socket is mounted
2. **"Workflow file not found"**: Check the workflow file path in the repository
3. **"Git clone failed"**: Check repository URL and GitHub token (for private repos)
4. **"Sandbox not found"**: Sandbox may have been cleaned up (check TTL) or the server was restarted

### Logs
- Application logs: Check container logs in Coolify
- Act logs: Available in sandbox directory logs
- Docker logs: Check Docker daemon logs for container issues