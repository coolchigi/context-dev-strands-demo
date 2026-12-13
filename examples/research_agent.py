"""A Strands research agent that searches and reads the web through Context.dev.

    python examples/research_agent.py "What changed in the OpenTelemetry GenAI semantic conventions?"

Traces print to the console. Set OTEL_EXPORTER_OTLP_ENDPOINT to send them to a collector too.
"""

from __future__ import annotations

import argparse
import logging
import os

from strands import Agent
from strands.models import BedrockModel
from strands.telemetry import StrandsTelemetry

from contextdev_strands import web_scrape, web_search

SYSTEM_PROMPT = (
    "You answer questions with fresh information from the web. "
    "Search first, read the one or two best pages, then answer briefly and list the URLs you used."
)


def setup_tracing() -> None:
    telemetry = StrandsTelemetry()
    telemetry.setup_console_exporter()
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        telemetry.setup_otlp_exporter()


def build_agent() -> Agent:
    # Credentials come from the standard AWS chain (AWS_PROFILE, SSO, an IAM role...),
    # never from code. BEDROCK_MODEL_ID picks a model you have access to; leave it unset
    # to use the Strands default.
    model_kwargs = {}
    if model_id := os.environ.get("BEDROCK_MODEL_ID"):
        model_kwargs["model_id"] = model_id
    model = BedrockModel(region_name=os.environ.get("AWS_REGION"), **model_kwargs)
    return Agent(
        model=model,
        tools=[web_search, web_scrape],
        system_prompt=SYSTEM_PROMPT,
        trace_attributes={"service.name": os.environ.get("OTEL_SERVICE_NAME", "contextdev-strands-demo")},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("question", nargs="*", help="What to ask the agent")
    args = parser.parse_args()

    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "WARNING"))
    setup_tracing()
    question = " ".join(args.question) or "What is Context.dev and what can its API do?"
    build_agent()(question)


if __name__ == "__main__":
    main()
