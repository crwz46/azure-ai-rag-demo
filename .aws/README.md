# AWS Deployment — RAG Studio

Production-grade, one-command AWS deployment for RAG Studio:
**CloudFormation** provisions everything; **GitHub Actions** (OIDC) deploys on push to `main`.

## Architecture

```
        GitHub Actions
        (push to main)
             │ OIDC (sts:AssumeRoleWithWebIdentity, no long-lived keys)
             ▼
┌───────────────────────── AWS ─────────────────────────┐
│  IAM OIDC Provider + Deploy Role                      │
│        │                                             │
│        ▼                                             │
│  ECR ──► push image ──► ECS Service (Fargate)        │
│                           │ task: api :8000          │
│        ┌──────────────────┤                          │
│        ▼                  ▼                          │
│   ALB (port 80)      ChromaDB (persisted on EFS)     │
│   /health check          ▲                           │
│                          └─ EFS /ragdata             │
│                                                      │
│  api container ──OLLAMA_HOST:11434──► external Ollama│
└──────────────────────────────────────────────────────┘
```

One container per task: FastAPI serves the React build (`frontend/dist`) and the REST/SSE API.
ChromaDB data lives on EFS so documents survive task restarts.

## What the stack creates (CloudFormation)

| Resource | Name (default) | Purpose |
|---|---|---|
| VPC + 2 public subnets + IGW + routes | `rag-studio-*` | Isolated, internet-routed network |
| ALB + target group + listener | `rag-studio-alb` / `rag-studio-tg` | Entry point, health check `GET /health` on :8000 |
| ECS cluster + Fargate service + task | `rag-studio` | Runs `api` container (1 vCPU / 2 GiB) |
| ECR repository | `rag-studio` | Hosts built images (scan on push, keep 5) |
| EFS filesystem + access point | `rag-studio-efs` → `/ragdata` | Persistent ChromaDB storage |
| CloudWatch log group | `/ecs/rag-studio` | Container logs (7-day retention) |
| IAM execution + task roles | `rag-studio-ecs-*` | ECR pull, logs, EFS mount |
| GitHub OIDC provider | `github-actions-oidc` | Trust GitHub Actions (aud `sts.amazonaws.com`) |
| GitHub deploy role | `rag-studio-github-deploy-role` | ECR/ECS/PassRole, scoped to `repo:crwz46/azure-ai-rag-demo:ref:refs/heads/main` |

## Prerequisites

1. **AWS CLI** installed + configured: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html
   ```powershell
   aws configure                # or: aws configure sso
   aws sts get-caller-identity  # verify it works
   ```
2. **GitHub CLI** installed + authenticated:
   ```powershell
   gh auth login
   gh auth status -hst github.com
   ```
3. An **Ollama host** reachable from your VPC (see below).

## One-time setup

```powershell
# from the repo root
powershell -ExecutionPolicy Bypass -File .aws\bootstrap.ps1 -Region ap-southeast-1
```

Optional parameters: `-StackName` (default `rag-studio`), `-Repo` (default `crwz46/azure-ai-rag-demo`),
`-OllamaHost` (skip the interactive prompt).

### What it does

1. Preflight-checks `aws`, `gh`, template file, GitHub auth.
2. `aws cloudformation deploy` — creates the whole stack (idempotent; re-running updates in place).
3. Waits for `CREATE_COMPLETE`.
4. Reads outputs (role ARN, account ID, EFS ID, ALB DNS, ECR URI).
5. Sets 4 GitHub Actions secrets on your repo: `AWS_ROLE_ARN`, `AWS_ACCOUNT_ID`, `OLLAMA_HOST`, `EFS_ID`.
6. Prints the app URL and next steps.

## OLLAMA_HOST — pick your Ollama

The API container needs an Ollama server for LLM + embeddings. Options:

- **GPU EC2 instance (recommended):** `g4dn.xlarge` (1×T4, 16 GiB) with Ollama installed and
  listening on `0.0.0.0:11434`. Give the instance a public IP and open port 11434 to your VPC CIDR,
  then use that IP as `OLLAMA_HOST`.
- **Another ECS service / external host:** any IP/DNS reachable from the ECS subnets on port 11434.
- **Local tunnel (dev only):** if your home machine runs Ollama, you could expose it — not recommended for production.

The workflow and task definition set `OLLAMA_HOST=http://<host>:11434`.

## Deploy trigger

- Push to `main` → workflow `.github/workflows/deploy-ecs.yml` runs: OIDC auth → build → push to ECR →
  register task definition (sed-injected image, region, EFS, OLLAMA_HOST) → `UpdateService` with stability wait.
- Manual run: GitHub → Actions → **Deploy to AWS ECS** → *Run workflow*.
- Missing secrets → the workflow fails early with a clear message pointing here.

## Verify

```powershell
# health check (should return JSON with "status": "ok" and document count)
Invoke-RestMethod "http://<alb-dns>/health"
```

- Open `http://<alb-dns>` → the React app.
- `http://<alb-dns>/docs` → Swagger UI.
- Logs: AWS Console → CloudWatch → Log groups → `/ecs/rag-studio`.

## Updating infra

```powershell
aws cloudformation deploy --stack-name rag-studio `
  --template-file .aws\cloudformation\rag-studio-stack.yml `
  --capabilities CAPABILITY_IAM --region ap-southeast-1
```

CloudFormation diffs and updates only what changed (service rolls out a new deployment).

## Costs (approximate, ap-southeast-1, on-demand)

| Item | ~$ / month |
|---|---|
| ALB (0.025/h + LCU) | $18–25 |
| ECS Fargate 1 vCPU / 2 GiB (on-demand) | $30–40 |
| EFS (bursting, small) | $2–4 |
| EC2 `g4dn.xlarge` for Ollama | $250+ |
| NAT (not used — tasks use public IPs) | $0 |

Stop/delete the stack when unused to avoid bills (see teardown). GPU instance is the dominant cost.

## Teardown

```powershell
powershell -ExecutionPolicy Bypass -File .aws\destroy.ps1 -Region ap-southeast-1
```

Deletes the stack **including EFS data and ECR images**. Optionally remove secrets:

```powershell
gh secret delete AWS_ROLE_ARN --repo crwz46/azure-ai-rag-demo
gh secret delete AWS_ACCOUNT_ID --repo crwz46/azure-ai-rag-demo
gh secret delete OLLAMA_HOST --repo crwz46/azure-ai-rag-demo
gh secret delete EFS_ID --repo crwz46/azure-ai-rag-demo
```

## Troubleshooting

**Workflow fails: "Credentials could not be loaded"**
AWS infra not created yet, or secrets missing → run `bootstrap.ps1`, re-check `gh secret list --repo crwz46/azure-ai-rag-demo`.

**"InvalidIdentityToken" / OIDC thumbprint errors**
The template pins both current GitHub OIDC thumbprints
(`6938fd4d98bab03faadb97b34396831e3780aea1`, `1c58a3a8518e8759bf075b76b750d4f2df264fcd`).
Verify with: `aws iam list-open-id-connect-providers` and
`aws iam get-open-id-connect-provider --open-id-connect-provider-arn <arn> --region <region>`.

**Health check failing (tasks unhealthy)**
`OLLAMA_HOST` unreachable or the container failed to pull → check ECS → service → Events and
CloudWatch `/ecs/rag-studio` logs. The app still serves `/health` even without Ollama; verify Ollama
is reachable from inside the task (SSH via ECS Exec or `aws ecs execute-command`).

**Image pull failing after stack creation**
The initial task references an empty ECR repo by design — the first workflow run uploads the first image.

## Files

| File | Purpose |
|---|---|
| `.aws/cloudformation/rag-studio-stack.yml` | The whole infrastructure (single template) |
| `.aws/bootstrap.ps1` | Create stack + set GitHub secrets |
| `.aws/destroy.ps1` | Delete the stack |
| `.aws/task-definition.json` | ECS task template rendered by the workflow (placeholders: `IMAGE_PLACEHOLDER`, `AWS_REGION_PLACEHOLDER`, `OLLAMA_HOST_PLACEHOLDER`, `EFS_ID_PLACEHOLDER`, `ACCOUNT_ID`) |
| `.aws/validate.py` | Static template validator (no AWS CLI needed): `python .aws\validate.py` |
| `.github/workflows/deploy-ecs.yml` | CI/CD: OIDC → ECR → ECS |
| `Dockerfile` | Multi-stage: node build → slim Python runtime |
| `docker-compose.yml` | Local run (no GPU required) |
