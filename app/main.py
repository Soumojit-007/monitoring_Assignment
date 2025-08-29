from fastapi import FastAPI, HTTPException, Request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response
import time
import random
import asyncio
import logging
import atexit

from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, Resource

import uvicorn

# ---------------- Logging ----------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("fastapi-service")

# ---------------- Tracing ----------------
resource = Resource(attributes={SERVICE_NAME: "fastapi-service"})
provider = TracerProvider(resource=resource)
otlp_exporter = OTLPSpanExporter(endpoint="http://localhost:4317", insecure=True)
span_processor = BatchSpanProcessor(otlp_exporter)
provider.add_span_processor(span_processor)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

# Graceful shutdown for tracer
atexit.register(lambda: provider.shutdown())

# ---------------- FastAPI App ----------------
app = FastAPI(title="Monitoring Demo Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)

# ---------------- Prometheus Metrics ----------------
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"]
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"]
)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)

    duration = time.time() - start_time
    endpoint = request.scope.get("path", request.url.path)

    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=endpoint,
        status=response.status_code
    ).inc()

    REQUEST_LATENCY.labels(
        method=request.method,
        endpoint=endpoint
    ).observe(duration)

    # Skip noisy /metrics requests
    if endpoint != "/metrics":
        logger.info(
            f"{request.method} {endpoint} - "
            f"Status: {response.status_code} - "
            f"Duration: {duration:.3f}s"
        )

    return response


@app.get("/")
async def root():
    """Root endpoint"""
    with tracer.start_as_current_span("root_endpoint"):
        logger.info("Root endpoint accessed")
        return {"message": "Hello World", "service": "fastapi-monitoring-demo"}


@app.get("/api/hello")
async def hello():
    """Hello endpoint with simulated processing"""
    with tracer.start_as_current_span("hello_endpoint") as span:
        processing_time = random.uniform(0.1, 0.5)
        await asyncio.sleep(processing_time)  # ✅ non-blocking sleep
        span.set_attribute("processing_time", processing_time)
        logger.info(f"Hello endpoint processed in {processing_time:.3f}s")
        return {
            "message": "Hello from FastAPI!",
            "processing_time": processing_time,
            "timestamp": time.time()
        }


@app.get("/api/error")
async def error_endpoint():
    """Endpoint that randomly returns errors"""
    with tracer.start_as_current_span("error_endpoint") as span:
        if random.random() < 0.3:  # 30% chance of error
            exc = HTTPException(status_code=500, detail="Random server error")
            span.record_exception(exc)
            logger.error("Random error occurred in error endpoint")
            raise exc

        logger.info("Error endpoint accessed successfully")
        return {"message": "No error this time!", "random": random.random()}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health")
async def health():
    """Health check endpoint"""
    with tracer.start_as_current_span("health_check"):
        logger.info("Health check requested")
        return {"status": "healthy", "service": "fastapi-monitoring-demo"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
