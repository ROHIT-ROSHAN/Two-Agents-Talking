# Deploying Two Agents Talking to AWS (ECR + ECS Fargate)

This guide explains what was built, why each piece exists, and how the pieces connect. It is written for someone new to containers and AWS. Read the "Concepts" section first; the rest refers back to it.

Live address at the time of writing (only reachable from the IP allowed by the security group):

```
http://two-agents-alb-912410504.us-east-1.elb.amazonaws.com/
```

Account `875811826296`, region `us-east-1`.

---

## 1. Concepts

### Container
A container is a packaged program together with everything it needs to run: Python, the libraries, and the code. It runs the same way on your laptop and on AWS. Think of it as a sealed box with a fixed set of contents.

### Docker and the Dockerfile
Docker is the tool that builds and runs containers. The `Dockerfile` is the recipe. In this project it has two stages:

1. **Build the UI.** Uses a Node.js image to run `npm run build`, which turns the React code into plain HTML, CSS and JavaScript files in `ui/dist`.
2. **Build the backend.** Uses a Python image, installs `backend/requirements.txt`, copies the backend code, and copies the built UI in.

The result is one image that contains the API and the web page.

### Image
An image is the built, frozen result of the Dockerfile. A container is a running copy of an image. You can build one image and run it many times.

### Registry and ECR
A registry stores images so other machines can download them. **ECR (Elastic Container Registry)** is AWS's registry. A **repository** in ECR holds the versions of one image. Here the repository is `two-agents-talking`.

- **Tag**: a human-friendly name for a version, like `latest`. `latest` is the default and moves when you push.
- **Digest**: a fingerprint of the exact image contents, like `sha256:5b83f6d6...`. The digest never changes for the same contents, so it's the reliable way to check which version is running.

### ECS (Elastic Container Service)
ECS runs containers on AWS and keeps them running. You describe what you want, and ECS makes it happen. Its main objects:

| Object | What it is | In this project |
|---|---|---|
| **Cluster** | A logical group that holds services and tasks | `two-agents` |
| **Task definition** | A blueprint: which image, how much CPU and memory, which ports, which environment variables, which roles, where logs go. It is versioned (`:1`, `:2`, ...). | `two-agents-talking:2` |
| **Task** | One running copy of a task definition | One running container |
| **Service** | Keeps a desired number of tasks running, replaces failed ones, and registers them with a load balancer | `two-agents-service`, desired count 1 |

A new task definition revision doesn't change anything by itself. A service must be told to use it, which is what a deployment does.

### Fargate
Fargate is the ECS mode where AWS manages the servers. You never see or patch an EC2 machine; you only specify CPU and memory per task. The alternative, EC2 launch type, means you manage the machines yourself.

### CPU and memory units
- `512` CPU units is half a vCPU; `1024` is one vCPU.
- `1024` MB is 1 GB of memory.
- The task definition's CPU and memory are for the whole task. Fargate only accepts certain pairs.

### Architecture
`X86_64` (also called amd64) is the common Intel/AMD chip type. `ARM64` is used by Graviton and by Apple Silicon Macs. The image and the task definition must agree. The task definition here says `X86_64`.

### VPC, subnets and availability zones
- **VPC (Virtual Private Cloud)**: your private network inside AWS. This project uses the default VPC `vpc-0767ff510f636a04c`.
- **Subnet**: a range of IP addresses inside the VPC, tied to one availability zone (a data centre). Two subnets in different zones are used so the load balancer survives one zone failing: `subnet-0a2a6b6a63112f892` (us-east-1b) and `subnet-0ae9b6194a5f5da45` (us-east-1a).
- **Public IP (assignPublicIp = ENABLED)**: the task gets a public address so it can pull its image from ECR and call Bedrock without a NAT gateway. This is cheaper but less locked down than private subnets with a NAT gateway.

### Security group
A security group is a firewall attached to a resource. It lists which traffic is allowed in (inbound) and out. Traffic not listed is blocked. Two groups are used here:

- **ALB security group** `sg-00e44ea7b226ac056` (`two-agents-alb-sg`): allows inbound TCP port 80 from `49.37.161.59/32` only, which is your IP. The `/32` means exactly one address.
- **Service security group** `sg-04fc3ff142f32848f`: attached to the task.

### Ports: 80, 443, 8000 (and 8080)
A port is a numbered door on a machine. Traffic for different services uses different ports.

- **80**: the standard unencrypted web port (HTTP). The load balancer listens here, so the URL has no port number in it.
- **443**: the standard encrypted port (HTTPS). Not set up yet; needed before sharing the link widely.
- **8000**: the port the **application** listens on inside the container. Uvicorn is started with `--port 8000` in the Dockerfile. This is the "container port".
- **8080**: a port that AWS's AgentCore Runtime expects. We considered AgentCore earlier, then chose ECS only, so 8080 is not used.
- **5173**: the Vite development server on your laptop. Not used in AWS, because the built UI is served by the backend.

Traffic flow: a browser connects to port 80 on the load balancer, which forwards it to port 8000 on the task.

### Application Load Balancer (ALB)
The load balancer is the public entrance. It has:

- **Listener**: "listen on port X with protocol Y and do Z". Here: port 80, HTTP, forward to the target group. An HTTPS listener on 443 would be added later.
- **Target group**: the list of places traffic can go. Here: IP targets on port 8000, found by ECS as tasks start and stop.
- **Health check**: the load balancer calls `GET /api/health` every few seconds. A target that answers `200` is `healthy`; one that doesn't is removed from rotation. This is why `/api/health` exists in `views.py`.
- **Idle timeout**: how long a connection can sit with no data. Set to 300 seconds, because a debate turn can take a while between streamed events.

### IAM, roles and policies
IAM controls who and what may do what in AWS.

- **Role**: an identity that a service can assume. Roles have no password.
- **Policy**: a list of allowed actions, attached to a role.
- **Execution role** (`ecsTaskExecutionRole`): used by **ECS itself**, to pull the image from ECR and write logs to CloudWatch. It has the managed policy `AmazonECSTaskExecutionRolePolicy`.
- **Task role** (`two-agents-task-role`): used by **your application code** while it runs. It gives the app permission to call Bedrock. It has an inline policy `bedrock-invoke`, which allows `bedrock:InvokeModel` and `bedrock:InvokeModelWithResponseStream`.

The app needs no AWS keys: boto3 finds the task role automatically. That's why the keys in `config.ini` never go into the image or the task definition.

### CloudWatch Logs
Everything the app prints to stdout is sent to CloudWatch Logs. The log group `/ecs/two-agents-talking` collects it, and each task writes to a stream prefixed `app`. The app logs through Python's `logging`, so these logs show each debate, switch and error.

---

## 2. Architecture

```
Browser
   |  HTTP port 80 (only from your IP)
   v
Application Load Balancer  (two-agents-alb)          public subnets, 2 AZs
   |  forwards to target group (two-agents-tg)
   |  health check: GET /api/health on port 8000
   v
Fargate task  (container "app")                      public IP, 512 CPU / 1 GB
   |  uvicorn listens on 0.0.0.0:8000
   |  FastAPI serves /api/* and the built UI at /
   |  calls Bedrock using the task role
   v
Amazon Bedrock (us-east-1)  -- Nova Pro and Gemma models

Image source: ECR repo two-agents-talking  --pulled by ECS via the execution role
Logs:          CloudWatch log group /ecs/two-agents-talking
```

---

## 3. What was built locally (code changes)

These changes were made so the app could run in a container and in production.

| Change | File | Why |
|---|---|---|
| Split code into classes and modules | `backend/services/*`, `views.py`, `schemas.py`, `server.py` | Clear structure, one job per file |
| Logging instead of `print` | `utils/logging_setup.py`, all services | Logs go to stdout, which CloudWatch collects |
| Health route `GET /api/health` | `views.py` | The load balancer checks this to decide if the task is healthy |
| Serve the built UI from FastAPI | `server.py` (`StaticFiles` mount) | One container serves the page and the API, so the browser stays on one address and CORS isn't needed |
| Dockerfile with two stages | `Dockerfile` | Builds the UI and the backend into one image |
| `.dockerignore` | `.dockerignore` | Keeps `config.ini` (with AWS keys), `memory.json`, `venv` and `node_modules` out of the image |
| Optional `config.ini`, environment overrides for non-model settings | `services/settings.py` | The container has no config file; region and similar values can come from the task definition |
| Model IDs moved into code | `constants/constants.py` | Production model changes go through code review and a new image, not a hand-edited setting |
| Automatic fallback and judge switching | `services/conversation_service.py`, `services/judge.py`, `services/model_switcher.py` | A broken model ID is replaced automatically; a poor reply can trigger a switch |

### Building and testing the image locally

```
docker build -t two-agents:local .
docker run -d --name two-agents-test -p 8000:8000 two-agents:local
curl http://localhost:8000/api/health
```

- `docker build` runs the Dockerfile and creates the image `two-agents:local`.
- `docker run -d` starts a container in the background. `-p 8000:8000` maps your laptop's port 8000 to the container's port 8000.
- The test was run with `config.ini` mounted read-only (`-v`), then again without it, to confirm the models come from code.

---

## 4. What was built on AWS, and why

Read this section as "how the setup is put together and how you would rebuild it". Only the ECR repository and the image push were done in this session. The other resources were already in the account when it was checked (see section 5), so the commands below are the equivalent steps, shown so you can understand or recreate them.

### Step 1: Secure the account (not completed)
The AWS access key used by the app is in `config.ini`. Keys in project files can leak. The recommended fix is to rotate the key and use the task role. You chose to keep the key in the codebase for now, so this remains open.

### Step 2: Configure the CLI credentials
The AWS CLI was not installed on the machine, so the work was done with **boto3** (the AWS SDK for Python). The keys from `config.ini` were read in memory by the scripts, which were stored in a temp folder outside the project. Equivalent CLI commands are shown in each step.

Check which account the keys belong to:

```
aws sts get-caller-identity
```

Result: `arn:aws:iam::875811826296:user/rohit-cli-user`.

### Step 3: Create the ECR repository and push the image
Why: ECS can only run images it can pull from a registry; your laptop's image isn't reachable from AWS.

```
aws ecr create-repository --repository-name two-agents-talking --image-scanning-configuration scanOnPush=true --region us-east-1
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin 875811826296.dkr.ecr.us-east-1.amazonaws.com
docker tag two-agents:local 875811826296.dkr.ecr.us-east-1.amazonaws.com/two-agents-talking:latest
docker push 875811826296.dkr.ecr.us-east-1.amazonaws.com/two-agents-talking:latest
```

What each does:
- `create-repository`: makes an empty repository. `scanOnPush` makes AWS scan the image for known vulnerabilities.
- `get-login-password` + `docker login`: gets a temporary password from AWS and logs Docker into the registry.
- `docker tag`: gives the local image the full ECR name.
- `docker push`: uploads the layers.

Result: digest `sha256:5b83f6d6f8b5f446b478201c8a481f61472867f56c1a0b3d34aab8ee60abd053`, pushed 2026-11-16.

### Step 4: IAM roles
Why: the task needs permission to pull the image and write logs (execution role), and the app needs permission to call Bedrock (task role).

- `ecsTaskExecutionRole`: trusts `ecs-tasks.amazonaws.com`, has `AmazonECSTaskExecutionRolePolicy`.
- `two-agents-task-role`: trusts `ecs-tasks.amazonaws.com`, has the inline policy from `deploy/ecs/task-role-policy.json` (named `bedrock-invoke` in the account).

The trust policy says "ECS tasks may assume this role". Without it, the role can't be used.

### Step 5: Log group
```
aws logs create-log-group --log-group-name /ecs/two-agents-talking --region us-east-1
```
Creates the place where container output lands. Without it, the task can't start (the awslogs driver fails).

### Step 6: Task definition
Defined in `deploy/ecs/task-definition.json`, then registered:

```
aws ecs register-task-definition --cli-input-json file://deploy/ecs/task-definition.json --region us-east-1
```

Key fields, explained:

| Field | Value | Meaning |
|---|---|---|
| `family` | `two-agents-talking` | The name; revisions are numbered under it |
| `networkMode` | `awsvpc` | Each task gets its own network interface and IP, which is what Fargate requires |
| `requiresCompatibilities` | `FARGATE` | Run on Fargate |
| `cpu` / `memory` | `512` / `1024` | Half a vCPU and 1 GB |
| `runtimePlatform` | `X86_64`, `LINUX` | Must match the image's architecture |
| `executionRoleArn` | `ecsTaskExecutionRole` | Used by ECS to pull the image and write logs |
| `taskRoleArn` | `two-agents-task-role` | Used by the app to call Bedrock |
| `image` | the ECR `:latest` URI | What to run |
| `portMappings` | `containerPort 8000` | The port the app listens on |
| `environment` | `APP_BEDROCK_REGION=us-east-1` | Non-secret settings; model IDs are in code, not here |
| `logConfiguration` | `awslogs` to `/ecs/two-agents-talking`, prefix `app` | Sends stdout to CloudWatch |

The account has revision `two-agents-talking:2`.

### Step 7: Cluster
```
aws ecs create-cluster --cluster-name two-agents --region us-east-1
```
A named group for the service. Free by itself; you pay for the tasks.

### Step 8: Network and load balancer
- **Application Load Balancer** `two-agents-alb`, internet-facing, in the two subnets above.
- **Security group** `two-agents-alb-sg`: inbound TCP 80 from `49.37.161.59/32` only.
- **Target group** `two-agents-tg`: target type `ip`, protocol HTTP, port 8000, health check path `/api/health`.
- **Listener**: HTTP port 80, default action forward to `two-agents-tg`.

Why an IP target type: Fargate tasks have their own IP addresses (because of `awsvpc`), so the target group registers IPs rather than EC2 instances.

Why the rule is limited to your IP: the app has no login, and every debate costs Bedrock tokens. Opening port 80 to the world would let anyone run up the bill.

### Step 9: Service
```
aws ecs create-service --cluster two-agents --service-name two-agents-service \
  --task-definition two-agents-talking:2 --desired-count 1 --launch-type FARGATE \
  --network-configuration "awsvpcConfiguration={subnets=[subnet-0a2a6b6a63112f892,subnet-0ae9b6194a5f5da45],securityGroups=[sg-04fc3ff142f32848f],assignPublicIp=ENABLED}" \
  --load-balancers "targetGroupArn=<TG_ARN>,containerName=app,containerPort=8000"
```

What it does:
- `desired-count 1`: keep one task running.
- `load-balancers`: registers each new task in the target group, on container `app`, port 8000.
- If a task crashes, the service starts a replacement.

The service reached a steady state, and its deployment completed.

### Step 10: Check it works
- **Target health**: `aws elbv2 describe-target-health --target-group-arn <TG_ARN>` showed `172.31.17.108` on port 8000 as `healthy`.
- **Health route**: `curl http://<ALB_DNS>/api/health` returned `{"status":"ok"}`.
- **UI**: `curl http://<ALB_DNS>/` returned 200 (the page loads in a browser).
- **Image match**: the running task's image digest equals the ECR `latest` digest, so the running code is the code that was pushed.
- **Debate**: a one-message conversation through the public URL streamed a turn from Alice on `amazon.nova-pro-v1:0`.

---

## 5. Who created what

The verification in this session found these already in place. The ECR repository was created in this session. For the rest, the record of who created them is not in this session. Confirm in the console (CloudTrail shows the creator) before you change or delete them.

| Resource | Name | Created in this session? |
|---|---|---|
| ECR repository | `two-agents-talking` | Yes |
| ECS cluster | `two-agents` | No, already existed |
| Task definition | `two-agents-talking:2` | No, already existed |
| ECS service | `two-agents-service` | No, already existed |
| Load balancer | `two-agents-alb` | No, already existed |
| Target group | `two-agents-tg` | No, already existed |
| Security groups | `two-agents-alb-sg`, `sg-04fc3ff142f32848f` | No, already existed |
| IAM roles | `ecsTaskExecutionRole`, `two-agents-task-role` | No, already existed |
| Log group | `/ecs/two-agents-talking` | No, already existed |

---

## 6. Things to fix before sharing the link

1. **Add HTTPS.** Request a certificate in ACM for your domain, add a listener on port 443, and redirect port 80 to it.
2. **Keep access restricted.** The security group allows only `49.37.161.59`. If your IP changes, you'll be locked out. Add authentication (for example Cognito on the listener) before opening it to others.
3. **Rotate the AWS keys** in `config.ini`. They're in a project file.
4. **Memory resets on restart.** `memory.json` lives in `/tmp` inside the container, so new tasks start empty. Store it in S3 or DynamoDB if it must persist.
5. **Thinking text in replies.** Nova returns `<thinking>` blocks, which the UI shows. Strip them in the backend.
6. **Private subnets.** Tasks currently have public IPs. Moving them to private subnets with a NAT gateway is more secure but costs more.

---

## 7. Costs and how to stop them

Charges while running:
- Fargate task (per vCPU and GB per hour)
- Application Load Balancer (per hour, even with no traffic)
- ECR storage (small)
- CloudWatch logs (small)
- Bedrock tokens (per request, the main variable cost)

To pause without deleting: set the service's desired count to 0.

```
aws ecs update-service --cluster two-agents --service two-agents-service --desired-count 0
```

To remove everything, delete in this order (things depend on each other): service, then cluster, then load balancer and target group, then security groups, then roles and log group if no longer needed, then the ECR repository.

---

## 8. Glossary

- **ALB**: Application Load Balancer, the public entry point.
- **ARN**: Amazon Resource Name, a unique ID for an AWS resource.
- **AZ**: availability zone, one data centre within a region.
- **CIDR**: notation for an IP range, such as `49.37.161.59/32` (one address).
- **Digest**: fingerprint of an image's contents.
- **Health check**: the load balancer's periodic test of a target.
- **Image**: packaged, built container contents.
- **Listener**: the load balancer's rule for an incoming port and protocol.
- **Registry**: storage for images (ECR here).
- **Role**: an AWS identity a service can use, without a password.
- **Subnet**: a slice of a VPC tied to one availability zone.
- **Target group**: the set of destinations behind a load balancer.
- **Task**: a running container managed by ECS.
- **Task definition**: the versioned blueprint for a task.
