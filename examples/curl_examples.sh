#!/bin/bash
# Example curl commands for Act API

API_BASE="http://localhost:8022"
# For production: API_BASE="https://act.anyapp.cfd"

echo "=== Act API Examples ==="
echo

# 1. Health check
echo "1. Health check:"
curl -s "$API_BASE/health" | jq .
echo

# 2. Run a workflow
echo "2. Run a workflow:"
curl -s -X POST "$API_BASE/run-workflow" \
  -H "Content-Type: application/json" \
  -d '{
    "repo_url": "https://github.com/actions/hello-world-javascript-action",
    "workflow_file": ".github/workflows/example-workflow.yml",
    "inputs": {
      "who-to-greet": "GitHub Actions API"
    },
    "timeout": 120
  }' | jq .
echo

# 3. Check workflow status (replace SANDBOX_ID with actual ID from step 2)
echo "3. Check workflow status:"
echo "Replace SANDBOX_ID with the sandbox_id from step 2"
echo "curl -s \"$API_BASE/workflow-status/SANDBOX_ID\" | jq ."
echo

# 4. List active sandboxes
echo "4. List active sandboxes:"
curl -s "$API_BASE/sandboxes" | jq .
echo

# 5. Run workflow with GitHub token (for private repos)
echo "5. Run workflow with GitHub token:"
echo "curl -s -X POST \"$API_BASE/run-workflow\" \\"
echo "  -H \"Content-Type: application/json\" \\"
echo "  -d '{"
echo "    \"repo_url\": \"https://github.com/your-org/private-repo\","
echo "    \"workflow_file\": \".github/workflows/deploy.yml\","
echo "    \"github_token\": \"\$GITHUB_TOKEN\","
echo "    \"timeout\": 300"
echo "  }' | jq ."