
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from app.api.routes import router


resource = Resource.create({
    "service.name": "ai-sre-agent",
    "service.version": "1.0.0",
    "deployment.environment": "dev",
})

provider = TracerProvider(resource=resource)

otlp_exporter = OTLPSpanExporter(
    endpoint="http://otel-collector.observability.svc.cluster.local:4317",
    insecure=True,
)

provider.add_span_processor(
    BatchSpanProcessor(otlp_exporter)
)

trace.set_tracer_provider(provider)


app = FastAPI(
    title="AI SRE Agent",
    description="AI-powered infrastructure incident investigation",
    version="1.0.0",
)

app.include_router(router)

FastAPIInstrumentor.instrument_app(app)

