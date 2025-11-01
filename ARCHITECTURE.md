# Technical Documentation

Detailed technical implementation guide for the Task Queue System.

## Table of Contents

- [Database Schema](#database-schema)
- [Configuration](#configuration)
- [Implementing Real Tasks](#implementing-real-tasks)
- [Scaling](#scaling)
- [Lessons Learned](#lessons-learned) (not that important, just a note to self)
- [Troubleshooting](#troubleshooting)

## Database Schema

### Jobs Table

```sql
CREATE TABLE jobs (
    id UUID PRIMARY KEY,
    type VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,  -- PENDING, PROCESSING, COMPLETED, FAILED
    input_data JSONB NOT NULL,
    result JSONB,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    celery_task_id VARCHAR(255)
);
```

Indexes:
- `type` - for filtering by job type
- `status` - for filtering by status
- `celery_task_id` - for task lookups

## Configuration

### Environment Variables

```env
# Database
DATABASE_URL=postgresql://taskqueue:taskqueue@postgres:5432/taskqueue

# Redis
REDIS_URL=redis://redis:6379/0

# RabbitMQ
RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/

# Celery
CELERY_BROKER_URL=amqp://guest:guest@rabbitmq:5672/
CELERY_RESULT_BACKEND=redis://redis:6379/0
```

### Celery Configuration

Key settings in [app/celery_app.py](app/celery_app.py):

```python
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,         # 5 minutes hard limit
    task_soft_time_limit=240,    # 4 minutes soft limit
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)
```

## Implementing Real Tasks

This system uses simulated task processing for demonstration. Here's how to implement real functionality:

### 1. Email Processing with SendGrid

Replace simulation in [app/tasks.py](app/tasks.py):

**Current (Simulated):**
```python
# Simulate email processing (2-3 seconds)
processing_time = random.uniform(2, 3)
time.sleep(processing_time)

result = {
    "message_id": str(uuid.uuid4()),
    "sent_at": datetime.utcnow().isoformat(),
    "to": data.get("to"),
    "subject": data.get("subject"),
    "status": "delivered"
}
```

**Real Implementation:**
```python
import sendgrid
from sendgrid.helpers.mail import Mail, Email, To, Content

sg = sendgrid.SendGridAPIClient(api_key=os.environ.get('SENDGRID_API_KEY'))
message = Mail(
    from_email=Email("noreply@yourdomain.com"),
    to_emails=To(data.get("to")),
    subject=data.get("subject"),
    plain_text_content=Content("text/plain", data.get("body", ""))
)
response = sg.send(message)

result = {
    "message_id": response.headers.get('X-Message-Id'),
    "sent_at": datetime.utcnow().isoformat(),
    "to": data.get("to"),
    "subject": data.get("subject"),
    "status": "delivered",
    "status_code": response.status_code
}
```

### 2. Image Processing with Pillow + S3

**Real Implementation:**
```python
from PIL import Image
import boto3
import io
import requests

# Download image
response = requests.get(data.get("image_url"))
img = Image.open(io.BytesIO(response.content))

# Resize image
img_resized = img.resize((data.get("width"), data.get("height")))

# Save to S3
buffer = io.BytesIO()
img_resized.save(buffer, format='JPEG')
buffer.seek(0)

s3 = boto3.client('s3')
key = f"resized/{uuid.uuid4()}.jpg"
s3.upload_fileobj(buffer, 'your-bucket', key)
resized_url = f"https://your-bucket.s3.amazonaws.com/{key}"

result = {
    "resized_url": resized_url,
    "size": f"{buffer.getbuffer().nbytes / 1024 / 1024:.2f}MB",
    "width": data.get("width"),
    "height": data.get("height"),
    "original_url": data.get("image_url"),
    "processed_at": datetime.utcnow().isoformat()
}
```

### 3. Add Dependencies

Update [requirements.txt](requirements.txt):
```
# For email
sendgrid==6.10.0

# For AWS (SES or S3)
boto3==1.28.0

# For image processing
Pillow==10.1.0
requests==2.31.0
```

### 4. Environment Variables

Add to [docker-compose.yml](docker-compose.yml):
```yaml
environment:
  SENDGRID_API_KEY: ${SENDGRID_API_KEY}
  AWS_ACCESS_KEY_ID: ${AWS_ACCESS_KEY_ID}
  AWS_SECRET_ACCESS_KEY: ${AWS_SECRET_ACCESS_KEY}
  S3_BUCKET: your-bucket-name
```

### 5. Testing

```bash
# Rebuild with new dependencies
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# Test with real email
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"type": "email", "data": {"to": "real@email.com", "subject": "Test"}}'
```

## Scaling

### Horizontal Scaling

Scale Celery workers:
```bash
docker-compose up --scale worker=5 -d
```

This creates 5 worker containers, each processing tasks concurrently.

### Task Routing

Tasks can be routed to specific queues. Modify [app/tasks.py](app/tasks.py):

```python
# Route email tasks to 'email' queue
@celery_app.task(bind=True, queue='email')
def process_email(self, job_id: str, data: dict):
    # ...

# Route image tasks to 'image' queue
@celery_app.task(bind=True, queue='image')
def process_image_resize(self, job_id: str, data: dict):
    # ...
```

Start workers for specific queues:
```bash
celery -A app.celery_app worker -Q email --loglevel=info
celery -A app.celery_app worker -Q image --loglevel=info
```

## Lessons Learned (you can skip this part)

### Challenges Solved

**1. SSE Connection Management**
- Challenge: Stale database connections in long-lived SSE streams
- Solution: Create fresh DB session per poll, close in finally block
- Impact: Eliminated connection pool exhaustion

**2. Database Connection Pooling**
- Challenge: Timeout errors after system restarts
- Solution: Enabled `pool_pre_ping=True` to validate connections
- Impact: Graceful recovery from network issues

**3. Docker Service Dependencies**
- Challenge: API starting before PostgreSQL ready
- Solution: Health checks + `depends_on` with `service_healthy` condition
- Impact: Reliable container orchestration

**4. Retry Logic Edge Cases**
- Challenge: Completed jobs showing error messages from failed attempts
- Solution: Explicitly clear `error_message` on successful completion
- Impact: Clean, accurate job status reporting

### What Worked Well

- **Docker Compose** - One command to spin up entire stack
- **FastAPI Auto-docs** - Zero-effort API documentation
- **Celery Retry Mechanisms** - Built-in exponential backoff
- **JSONB Fields** - Flexible job schemas without migrations
- **SSE for Real-time** - Simple, efficient alternative to WebSockets

### Technical Insights

- **Message durability matters**: RabbitMQ persistence prevents job loss during restarts
- **Health checks are critical**: Prevents cascading failures in distributed systems
- **Type hints pay off**: Caught bugs during development, not production
- **Simulated tasks are valuable**: Test infrastructure without external dependencies

## Troubleshooting

### Check Service Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api
docker-compose logs -f worker
```

### Reset Environment

```bash
docker-compose down -v
docker-compose up -d
```

### Connect to PostgreSQL

```bash
docker-compose exec postgres psql -U taskqueue -d taskqueue
```

### Check RabbitMQ Queues

```bash
docker-compose exec rabbitmq rabbitmqctl list_queues
```

### Common Issues

**Database connection timeout:**
- Restart services: `docker-compose restart`
- Check PostgreSQL is healthy: `docker-compose ps`

**Workers not processing:**
- Check RabbitMQ UI: http://localhost:15672
- View worker logs: `docker-compose logs worker`

**Jobs stuck in PENDING:**
- Verify workers are running: `docker-compose ps`
- Check Celery connection to RabbitMQ in logs

## Error Handling

The system includes comprehensive error handling:

1. **Automatic Retries**: Failed tasks retry up to 3 times with exponential backoff
2. **Error Logging**: All errors logged with full stack traces
3. **Graceful Degradation**: Worker failures don't affect other workers
4. **Task Acknowledgment**: Tasks acknowledged only after successful completion

## Performance Tuning

### Worker Concurrency

Adjust worker concurrency in [docker-compose.yml](docker-compose.yml):

```yaml
worker:
  command: celery -A app.celery_app worker --loglevel=info --concurrency=4
```

### Database Connection Pool

Adjust in [app/database.py](app/database.py):

```python
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,        # Increase for more connections
    max_overflow=20,     # Increase for burst traffic
    pool_recycle=3600,
)
```

### RabbitMQ Prefetch

Adjust in [app/celery_app.py](app/celery_app.py):

```python
celery_app.conf.update(
    worker_prefetch_multiplier=4,  # Higher = more tasks buffered per worker
)
```
