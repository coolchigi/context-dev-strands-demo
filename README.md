# contextdev-strands

[Context.dev](https://www.context.dev) web search and scrape tools for [Strands Agents](https://strandsagents.com), with OpenTelemetry tracing on every call.

- `web_search`: search the web and get back titles, URLs and descriptions
- `web_scrape`: read a page and get back its content as Markdown

Strands already traces each tool call with an `execute_tool <name>` span. These tools add a `context_dev <operation>` span inside it for the HTTP request to Context.dev. So a trace shows what the agent looked up, how long it took, whether Context.dev's cache answered, and what it cost in credits.

```
invoke_agent
└── execute_event_loop_cycle
    ├── chat                              (the model decides to search)
    └── execute_tool web_search           (made by Strands)
        └── context_dev web_search        (made by this package)
```

## Setup

You need Python 3.10 or newer and an AWS account.

### 1. Install

```bash
git clone <this repo> && cd contextdev-strands
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

### 2. Context.dev (optional)

Search and scrape work without an API key. Keyless calls are rate limited and free, so you can skip this step to try the demo.

For a key, sign up at [context.dev/signup](https://www.context.dev/signup). The free plan has 1,000 credits a month and needs no card. Then either:

- **Local development:** set `CONTEXT_DEV_API_KEY` in your `.env`.
- **On AWS:** store the key in Secrets Manager and set `CONTEXT_DEV_API_KEY_SECRET_ID` to the secret's name or ARN. The key then never sits in code, a `.env` file or a container image.

  ```bash
  aws secretsmanager create-secret --name contextdev/api-key --secret-string '{"api_key":"YOUR_KEY"}'
  ```

If both are set, `CONTEXT_DEV_API_KEY` wins.

### 3. AWS credentials

The example agent uses Amazon Bedrock as its model. Credentials come from the standard AWS credential chain, so nothing is hard-coded. For local work, IAM Identity Center (SSO) is the safest option because its credentials are short-lived:

```bash
aws configure sso          # once
aws sso login --profile your-profile
export AWS_PROFILE=your-profile
```

See [Configuring IAM Identity Center authentication with the AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html).

### 4. Bedrock model access

Set `AWS_REGION`, and set `BEDROCK_MODEL_ID` to a model or inference profile ID you can use in that region. If you leave `BEDROCK_MODEL_ID` blank, Strands uses its default model ([Strands model providers](https://strandsagents.com/docs/user-guide/sdk/model-providers/)).

Many Bedrock models are available by default, but some need extra steps first, such as an AWS Marketplace subscription or a first-time use form. See [Request access to models](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html).

### 5. IAM permissions

[`iam/bedrock-invoke-policy.json`](iam/bedrock-invoke-policy.json) is a least-privilege policy for the role or user that runs the agent. It allows invoking one model through one inference profile, plus reading the Context.dev secret if you use Secrets Manager. Replace `REGION`, `ACCOUNT_ID`, `INFERENCE_PROFILE_ID` and `FOUNDATION_MODEL_ID`. It follows [AWS's inference profile policy examples](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-prereq.html).

### 6. Run it

```bash
set -a && source .env && set +a
python examples/research_agent.py "What changed in the OpenTelemetry GenAI semantic conventions?"
```

Traces print to the console. To see them in a UI, start Jaeger locally ([Jaeger getting started](https://www.jaegertracing.io/docs/latest/getting-started/)):

```bash
docker run --rm --name jaeger -p 16686:16686 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
python examples/research_agent.py "..."
```

Then open http://localhost:16686 and look for the `contextdev-strands-demo` service.

## What's on each Context.dev span

| Attribute | What it tells you |
|---|---|
| `http.response.status_code` | The HTTP status Context.dev returned |
| `context_dev.request_id` | The request ID to quote if you contact Context.dev support |
| `context_dev.cache.status` | `hit` or `miss` |
| `context_dev.keyless` | `true` when no API key was sent |
| `context_dev.credits.consumed`, `context_dev.credits.remaining` | Credits used and left (only when you send an API key) |
| `context_dev.rate_limit.remaining` | Requests left in the current window |
| `context_dev.results.count` | How many search results came back |
| `context_dev.markdown.chars` | How long the scraped page was |
| `error.type` | Context.dev's error code, such as `KEYLESS_LIMIT_REACHED` |

Latency is the span's own duration. Rate limits (429) and server errors (5xx) are retried up to `CONTEXT_DEV_MAX_RETRIES` times (default 2), and `Retry-After` is respected.

## Use the tools in your own agent

```python
from strands import Agent
from contextdev_strands import web_search, web_scrape

agent = Agent(tools=[web_search, web_scrape])
agent("Find the Context.dev pricing page and tell me what the free plan includes")
```

To use your own settings, build a client and hand it to the tools:

```python
from contextdev_strands import ContextDevClient, Settings, set_default_client

set_default_client(ContextDevClient(Settings(api_key="...", timeout_seconds=30)))
```

## Project layout

```
src/contextdev_strands/
    config.py       Settings from environment variables, API key from env or Secrets Manager
    client.py       ContextDevClient: HTTP calls, retries, one span per call
    telemetry.py    Span attribute names and the code that fills them in
    tools.py        The Strands tools: web_search and web_scrape
    exceptions.py   ContextDevError
examples/research_agent.py   A runnable Strands agent
iam/bedrock-invoke-policy.json   Least-privilege IAM policy template
tests/          Unit tests, plus an agent-loop test that checks how spans nest
```

## Development

```bash
ruff check . && ruff format --check .
mypy
pytest
```

The tests need no network, no AWS account and no Context.dev key. The agent test runs a real Strands agent loop with a scripted stand-in model. CI runs all of this on Python 3.10 to 3.13.
