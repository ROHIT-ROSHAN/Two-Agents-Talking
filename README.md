# Two Agents Talking

Two AI agents, Alice and Bob, debate a topic you choose. A judge model grades each reply and can switch an agent to a more capable model when a reply misses the brief. You can run the debate from the command line or watch it live in a web UI.

Models run on Amazon Bedrock through the [Strands Agents](https://strandsagents.com) SDK.

## Features

- **Two debating agents** with editable personas (defaults: an optimistic technologist and a thoughtful skeptic).
- **Live streaming** of each turn to the web UI over Server-Sent Events.
- **LLM judge** that checks each reply for relevance, length, and format. If a reply fails, the agent moves up to a stronger model, up to a set limit.
- **Shared memory** that agents can `recall` and `remember` across conversations, stored in a JSON file.
- **CLI and web app** that share the same conversation logic.

## Project layout

```
.
├── backend/                  Python API and conversation logic (FastAPI)
│   ├── server.py             App entry point (uvicorn server:app)
│   ├── views.py              HTTP routes
│   ├── schemas.py            Request validation
│   ├── Two Agents Talking.py Command-line runner
│   ├── constants/            All constants and model IDs
│   ├── services/             Agents, conversation, judge, memory, settings
│   ├── utils/                Logging and SSE helpers
│   └── requirements.txt      Python dependencies
├── ui/                       React + Vite front end
│   ├── src/                  App.jsx, api.js, styles
│   └── package.json
├── deploy/ecs/               ECS task definition and IAM policy
├── docs/AWS_DEPLOYMENT_GUIDE.md  Step-by-step AWS deployment
├── Dockerfile                Two-stage build (UI, then backend)
└── .dockerignore
```

## Prerequisites

- Python 3.12
- Node.js 20 or newer (for the web UI)
- An AWS account with Bedrock model access enabled in `us-east-1` for the models listed in `backend/constants/constants.py`
- AWS credentials available to the app (see [Configuration](#configuration))

## Setup

### 1. Install the backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create `backend/config.ini`

This file is git-ignored. Create it yourself:

```ini
[aws]
; Leave these blank to use the standard AWS credential chain
; (aws configure, environment variables, or AWS_PROFILE).
access_key_id =
secret_access_key =
session_token =

[bedrock]
region = us-east-1
max_tokens = 1024

[conversation]
topic = Will AI make human creativity more or less valuable?
turns = 6

[judge]
max_switches = 2
```

Any value can be overridden with an environment variable named `APP_<SECTION>_<KEY>`, for example `APP_BEDROCK_REGION`.

**Do not put AWS keys in `config.ini` if the folder is shared or synced.** Prefer `aws configure` or an AWS profile.

### 3. Install the UI (only for the web app)

```bash
cd ui
npm install
```

## Running

### Command line

From the `backend` folder:

```bash
python "Two Agents Talking.py"
python "Two Agents Talking.py" "Is time travel possible?" 8
```

The first argument is the topic and the second is the number of turns. Both are optional and fall back to `config.ini`.

### Web app (development)

Run the backend and the Vite dev server in two terminals:

```bash
# terminal 1, from backend/
uvicorn server:app --reload --port 8000

# terminal 2, from ui/
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` requests to port 8000, so the backend must be running first.

### Web app (production build)

Build the UI once, then serve it from the backend:

```bash
cd ui && npm run build
cd ../backend && uvicorn server:app --port 8000
```

FastAPI serves `ui/dist` at http://localhost:8000 when that folder exists.

### Docker

```bash
docker build -t two-agents-talking .
docker run -p 8000:8000 -e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e APP_BEDROCK_REGION=us-east-1 two-agents-talking
```

The Dockerfile builds the UI and the backend into one image. `config.ini` and `memory.json` are excluded from the image by `.dockerignore`, so pass credentials as environment variables or use an IAM role.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check (used by the load balancer) |
| GET | `/api/config` | Default topic, turns, personas, and model IDs |
| POST | `/api/conversation` | Starts a debate and streams `turn`, `evaluation`, `error`, and `done` events |

## Deployment

The app runs on AWS ECS (Fargate). See `docs/AWS_DEPLOYMENT_GUIDE.md` for the full steps: creating the ECR repository, IAM roles, the task definition in `deploy/ecs/`, and the service.

## Changing models

Models are set in `backend/constants/constants.py`, not in `config.ini`:

- `ALICE_MODEL_ID` and `BOB_MODEL_ID` set the starting models.
- `ALLOWED_MODELS` lists the models the judge may switch to, cheapest first.
- `JUDGE_MODEL_ID` sets the judge (empty means the last model in the list).

Any Bedrock model that supports the Converse API and is enabled in your region will work. Redeploy after changing these.

## Security notes

- `backend/config.ini`, `backend/memory.json`, and `.env` files are git-ignored. Keep them out of commits.
- Rotate any AWS access key that has been stored in a file or shared.
- The task role in `deploy/ecs/task-role-policy.json` grants only `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`, on all resources (`"Resource": "*"`). Narrow the resource to specific model ARNs if you want a tighter policy.
