# Build stage
FROM python:3.12-slim AS builder

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install act
RUN curl -s https://raw.githubusercontent.com/nektos/act/master/install.sh | bash \
    && mv ./bin/act /usr/local/bin/act \
    && chmod +x /usr/local/bin/act

# Create app directory
WORKDIR /app

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Runtime stage
FROM python:3.12-slim

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    git \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

# Copy act from builder
COPY --from=builder /usr/local/bin/act /usr/local/bin/act

# Create non-root user
RUN useradd -m -u 1000 appuser && mkdir -p /tmp/sandboxes && chown -R appuser:appuser /tmp/sandboxes

# Copy Python dependencies
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Set working directory
WORKDIR /app

# Copy application code
COPY . .

# Change ownership
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Create necessary directories
RUN mkdir -p /tmp/sandboxes

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8022/health || exit 1

# Expose port
EXPOSE 8022

# Environment variables
ENV PORT=8022
ENV HOST=0.0.0.0
ENV SANDBOX_BASE_DIR=/tmp/sandboxes
ENV SANDBOX_TTL_SECONDS=3600
ENV ACT_PATH=/usr/local/bin/act
ENV PYTHONPATH=/app

# Start the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8022", "--workers", "4"]