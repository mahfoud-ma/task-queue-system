# Task Queue System

![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)
![Docker](https://img.shields.io/badge/docker-ready-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

An async task queue system built with FastAPI, Celery, RabbitMQ, Redis, and PostgreSQL. Demonstrates distributed task processing with real-time status updates via Server-Sent Events (SSE).

**Note:** This is a demonstration project with simulated task processing. See [Implementing Real Tasks](#implementing-real-tasks) for production implementation.

## Architecture

```
┌──────────┐      ┌──────────┐      ┌─────────┐      ┌──────────────┐
│  Client  │─────▶│  FastAPI │─────▶│RabbitMQ │─────▶│Celery Workers│
└──────────┘      └──────────┘      └─────────┘      └──────────────┘
                       │                                      │
                       │                                      │
                       ▼                                      ▼
                  ┌──────────┐                        ┌──────────┐
                  │PostgreSQL│◀───────────────────────│  Redis   │
                  │  (Jobs)  │     (Results)          │(Backend) │
                  └──────────┘                        └──────────┘
```

### Components

- **FastAPI**: Modern, high-performance web framework for building APIs
- **Celery**: Distributed task queue for async job processing
- **RabbitMQ**: Message broker for reliable task distribution
- **Redis**: Backend storage for Celery results and caching
- **PostgreSQL**: Persistent storage for job metadata and history

### Why This Stack?

- **RabbitMQ**: Message persistence, acknowledgments, dead letter queues
- **Celery**: Distributed workers, battle-tested (used by Instagram, Mozilla)
- **PostgreSQL**: ACID compliance, JSONB for flexible schemas
- **FastAPI**: Auto-docs, async performance, modern Python
- **Redis**: Fast result backend, optional caching layer

## Features

- Asynchronous task processing
- Real-time job status updates via Server-Sent Events (SSE)
- Automatic retry logic with exponential backoff
- Multiple worker support for horizontal scaling
- RESTful API with automatic documentation
- Docker-based deployment
- Comprehensive monitoring via RabbitMQ Management UI

## Technical Highlights

**Distributed System Design** - Decoupled services via message queue
**Real-time Communication** - SSE for live updates without polling
**Fault Tolerance** - Automatic retry with exponential backoff
**Horizontal Scalability** - Add workers with one command
**Modern Python Stack** - FastAPI, async/await, type hints
**Production Patterns** - Health checks, error handling, monitoring

### Supported Task Types

**Note:** Tasks are simulated for demonstration. Replace simulation logic in [app/tasks.py](app/tasks.py) with real implementations for production use.

1. **Email Processing** (Simulated)
   - Input: `to`, `subject`
   - Processing time: 2-3 seconds
   - Returns fake message ID and delivery status

2. **Image Resize** (Simulated)
   - Input: `image_url`, `width`, `height`
   - Processing time: 3-5 seconds
   - Returns fake CDN URL and file size

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+ (for local development)

### Installation

1. Clone the repository:
```bash
git clone <https://github.com/mahfoud-ma/task_queue_system>
cd task-queue-system
```

2. Start all services with Docker Compose:
```bash
docker-compose up -d
```

This single command starts all 5 services:
- PostgreSQL database
- Redis cache
- RabbitMQ message broker
- FastAPI application
- Celery workers (2 replicas)

3. Wait for all services to be healthy (usually 10-20 seconds)

4. Verify the services are running:
```bash
docker-compose ps
```

## Usage

### API Endpoints

The API is available at `http://localhost:8000`

### Complete Workflow Example

Here's a complete example showing job creation, status checking, and streaming:

```bash
# 1. Create a job and save the response
RESPONSE=$(curl -s -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"type": "email", "data": {"to": "user@example.com", "subject": "Hello"}}')

echo "$RESPONSE"

# 2. Extract the job ID (requires jq: sudo apt install jq)
JOB_ID=$(echo "$RESPONSE" | jq -r '.id')
echo "Job ID: $JOB_ID"

# 3. Check job status
curl http://localhost:8000/jobs/$JOB_ID

# 4. Stream real-time updates (press Ctrl+C to stop)
curl -N http://localhost:8000/jobs/$JOB_ID/stream
```

**Alternative (without jq):** Simply copy the `id` value from the job creation response and use it directly:

```bash
# Create a job
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"type": "email", "data": {"to": "user@example.com", "subject": "Hello"}}'

# Copy the "id" field from the response, then check status:
curl http://localhost:8000/jobs/PASTE-JOB-ID-HERE
```

### API Endpoint Reference

#### 1. Submit a Job

**Email Job:**
```bash
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "type": "email",
    "data": {
      "to": "user@example.com",
      "subject": "Hello World"
    }
  }'
```

**Image Resize Job:**
```bash
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "type": "image_resize",
    "data": {
      "image_url": "https://upload.wikimedia.org/wikipedia/commons/9/99/Black_square.jpg",
      "width": 800,
      "height": 600
    }
  }'
```

Response:
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "type": "email",
  "status": "PENDING",
  "input_data": {
    "to": "user@example.com",
    "subject": "Hello World"
  },
  "result": null,
  "error_message": null,
  "retry_count": 0,
  "created_at": "2025-10-27T10:00:00",
  "updated_at": "2025-10-27T10:00:00",
  "celery_task_id": "abc123..."
}
```

**Note:** Result fields contain simulated data. URLs like `http://fake-cdn.com/...` are not real. See [Implementing Real Tasks](#implementing-real-tasks) for production implementation.

#### 2. Check Job Status

Replace `{job_id}` with the actual UUID returned from job creation:

```bash
# Example with actual job ID
curl http://localhost:8000/jobs/0077a1e5-9c6a-4def-aec3-aa96eaa7ece3
```

**Note:** Copy the `id` field from the job creation response above.

#### 3. List Jobs

```bash
# List all jobs
curl http://localhost:8000/jobs

# Filter by status
curl http://localhost:8000/jobs?status=COMPLETED

# Filter by type
curl http://localhost:8000/jobs?job_type=email

# Pagination
curl http://localhost:8000/jobs?limit=20&offset=0
```

#### 4. Real-Time Status Updates (SSE)

**Traditional polling** = "Are we there yet?" every 2 seconds
**SSE** = Server tells you when it arrives

Replace `{job_id}` with the actual UUID from a created job:

```bash
# Example: Stream status updates for a specific job
curl -N http://localhost:8000/jobs/0077a1e5-9c6a-4def-aec3-aa96eaa7ece3/stream
```

Stream output:
```
event: status
data: {"id": "...", "status": "PROCESSING", ...}

event: status
data: {"id": "...", "status": "COMPLETED", "result": {...}}

event: close
data: {"message": "Job finished"}
```

The connection stays open and the server pushes updates as they happen. No need to repeatedly poll the API!

### API Documentation

Interactive API documentation is automatically generated and available at:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Monitoring

**RabbitMQ Management UI**: http://localhost:15672
- Username: `guest`
- Password: `guest`

This UI provides:
- Queue status and message rates
- Connection monitoring
- Real-time metrics

## Screenshots

### Interactive API Documentation
![Swagger UI](screenshots/swagger-ui.png)

### RabbitMQ Management Console
![RabbitMQ UI](screenshots/rabbitmq.png)

### Load Testing
![Load Test](screenshots/load-test.png)

### Real-Time Streaming (SSE)
![SSE Stream](screenshots/sse-stream.png)

## Load Testing

A load testing script is included to test the system's performance:

```bash
# Install requests library if testing outside Docker
pip install requests

# Submit 1000 email jobs
python scripts/load_test.py -n 1000 -t email

# Submit 500 image resize jobs with 20 concurrent requests
python scripts/load_test.py -n 500 -t image_resize -c 20

# Verbose output
python scripts/load_test.py -n 100 -v
```

Options:
- `-n, --num-jobs`: Number of jobs to submit (default: 100)
- `-t, --type`: Job type - `email` or `image_resize` (default: email)
- `-c, --concurrent`: Concurrent requests (default: 10)
- `-v, --verbose`: Detailed output

**Example output:**
```
============================================================
Task Queue System - Load Test
============================================================
Jobs to submit: 1000
Job type: email
Concurrent requests: 10
============================================================

Submitting jobs...

============================================================
Submission Results:
============================================================
Total jobs: 1000
Successful: 1000
Failed: 0
Time taken: 5.23 seconds
Submission rate: 191.2 jobs/sec
============================================================

Checking status of sample jobs...
  Job 57aba075-8cba-466e-a25a-4061ded877fc: PROCESSING
  Job 90611782-679c-4bae-8319-9c56f95126e4: PROCESSING
  Job d2f5caf1-5cb8-4ccf-87f6-796de81c72cc: COMPLETED

Load test completed!

View all jobs at: http://localhost:8000/jobs
RabbitMQ Management UI: http://localhost:15672
API Documentation: http://localhost:8000/docs
```

## Development

### Local Development Setup

1. Copy environment variables:
```bash
cp .env.example .env
```

2. Start infrastructure services only:
```bash
docker-compose up postgres redis rabbitmq -d
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

4. Run the API locally:
```bash
uvicorn app.main:app --reload
```

5. Run Celery worker locally:
```bash
celery -A app.celery_app worker --loglevel=info
```

### Project Structure

```
task-queue-system/
├── app/
│   ├── __init__.py
│   ├── main.py               # FastAPI application & endpoints
│   ├── tasks.py              # Celery task definitions
│   ├── schemas.py            # Pydantic validation schemas
│   ├── models.py             # SQLAlchemy database models
│   ├── database.py           # Database configuration
│   └── celery_app.py         # Celery configuration
├── scripts/
│   ├── init_db.py            # Database initialization script
│   └── load_test.py          # Performance testing script
├── screenshots/              
│   ├── swagger-ui.png
│   ├── rabbitmq.png
│   ├── load-test.png
│   └── sse-stream.png
├── .env.example              # Environment variables template
├── .gitignore
├── ARCHITECTURE.md           # Technical documentation
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## Technical Documentation

For detailed technical information, see [ARCHITECTURE.md](ARCHITECTURE.md):
- Database schema and indexes
- Environment configuration
- Implementing real task processing (email, image resize)
- Horizontal scaling and task routing
- Troubleshooting and error handling
- Performance tuning tips
- Lessons learned and technical insights (not that important, just a note to self)


## Performance Benchmarks

**Test Environment:**
- CPU: Intel Core i7-14700K @ 3.80GHz
- RAM: 16GB
- Workers: 2 replicas, concurrency=2 each
- OS: Linux (Docker)

**Job Submission:**
- 1000 jobs in ~5 seconds (~200 jobs/sec)
- Zero message loss

**Job Processing:**
- Email: 2-3 seconds each
- Image resize: 3-5 seconds each
- Success rate: ~90% (with simulated failures)

**Resource Usage:**
- Worker memory: ~150-200MB each
- RabbitMQ: ~50-100MB
- PostgreSQL: ~30-50MB
- Total footprint: ~400-600MB

**Scalability:**
- Linear scaling with worker count
- 2 workers = ~20-30 jobs/min
- 5 workers = ~50-75 jobs/min

## Future Enhancements to be Worked on Soon

- Replace simulated tasks with real implementations (see [ARCHITECTURE.md](ARCHITECTURE.md))
- JWT authentication
- Task cancellation endpoint
- Priority queues
- Task scheduling (cron-like)
- Web dashboard
- Metrics export (Prometheus)
- Webhook notifications

## License

MIT


## Support

For issues and questions, please open an issue on the GitHub repository.

