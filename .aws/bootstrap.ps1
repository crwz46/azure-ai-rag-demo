<#
.SYNOPSIS
  One-command AWS provisioning for RAG Studio + GitHub Actions secrets setup.

.DESCRIPTION
  Creates the full infrastructure stack (VPC, ALB, ECS Fargate, ECR, EFS,
  CloudWatch, GitHub OIDC provider + deploy role) in your AWS account, then
  stores the values GitHub Actions needs as repository secrets.

  Requirements:
    - AWS CLI installed, configured, and logged in (aws configure / sso)
    - GitHub CLI installed and authenticated (gh auth login)
    - Docker not required for this script

.EXAMPLE
  .\bootstrap.ps1
  .\bootstrap.ps1 -Region us-east-1 -Repo crwz46/azure-ai-rag-demo
#>
[CmdletBinding()]
param(
  [string]$Region = "ap-southeast-1",
  [string]$StackName = "rag-studio",
  [string]$Repo = "crwz46/azure-ai-rag-demo",
  [string]$TemplateFile = (Join-Path $PSScriptRoot "cloudformation\rag-studio-stack.yml"),
  [string]$OllamaHost = ""
)

$ErrorActionPreference = "Stop"

function Assert-Command {
  param([string]$Name, [string]$InstallHint)
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    throw "Command '$Name' not found. $InstallHint"
  }
}

function Get-StackOutput {
  param([string]$StackName, [string]$Region, [string]$Key)
  $json = aws cloudformation describe-stacks --stack-name $StackName --region $Region `
    --query "Stacks[0].Outputs[?OutputKey=='$Key'].OutputValue" --output json 2>&1
  if ($LASTEXITCODE -ne 0) { throw "describe-stacks failed: $json" }
  $arr = $json | ConvertFrom-Json
  if ($arr -is [array] -and $arr.Count -gt 0) { return [string]$arr[0] }
  throw "Output '$Key' not found on stack '$StackName'"
}

# ---------- Preflight ----------
Write-Host "==> Preflight checks" -ForegroundColor Cyan
Assert-Command "aws" "Install the AWS CLI: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
Assert-Command "gh"  "Install the GitHub CLI: https://cli.github.com/"
Assert-Command "git" "Install Git: https://git-scm.com/"

if (-not (Test-Path $TemplateFile)) {
  throw "Template not found: $TemplateFile"
}

if (-not (gh auth status -hst github.com 2>&1 | Select-String "Logged in")) {
  throw "Not logged in to GitHub. Run 'gh auth login' first."
}
Write-Host "    gh OK (github.com)" -ForegroundColor Green

# ---------- OLLAMA_HOST ----------
if ([string]::IsNullOrWhiteSpace($OllamaHost)) {
  Write-Host ""
  Write-Host "OLLAMA_HOST: address of your Ollama server (HTTP base)." -ForegroundColor Yellow
  Write-Host "  - If Ollama already runs on another machine/EC2, give its IP or DNS (e.g. 12.34.56.78)."
  Write-Host "  - If you have none yet, provision an Ollama host first, then re-run this script."
  $OllamaHost = Read-Host "Ollama host (IP or DNS, no scheme/port)"
}
$OllamaHost = $OllamaHost.Trim()
$OllamaHost = $OllamaHost -replace '^https?://', '' -replace ':11434$', ''
if ([string]::IsNullOrWhiteSpace($OllamaHost)) {
  throw "OLLAMA_HOST cannot be empty. Re-run with -OllamaHost <ip-or-dns>."
}

# ---------- Deploy CloudFormation ----------
Write-Host ""
Write-Host "==> Deploying CloudFormation stack '$StackName' in $Region (first run ~5-8 min)" -ForegroundColor Cyan
aws cloudformation deploy `
  --stack-name $StackName `
  --template-file $TemplateFile `
  --capabilities CAPABILITY_IAM `
  --region $Region
if ($LASTEXITCODE -ne 0) { throw "CloudFormation deploy failed." }

Write-Host "==> Waiting for stack to become CREATE_COMPLETE" -ForegroundColor Cyan
aws cloudformation wait stack-create-complete --stack-name $StackName --region $Region
if ($LASTEXITCODE -ne 0) {
  Write-Host "Stack did not finish. Check the AWS console (CloudFormation) for errors." -ForegroundColor Red
  exit 1
}

Write-Host "==> Reading stack outputs" -ForegroundColor Cyan
$roleArn    = Get-StackOutput -StackName $StackName -Region $Region -Key "GitHubDeployRoleArn"
$accountId  = Get-StackOutput -StackName $StackName -Region $Region -Key "AccountId"
$efsId      = Get-StackOutput -StackName $StackName -Region $Region -Key "EfsFileSystemId"
$albDns     = Get-StackOutput -StackName $StackName -Region $Region -Key "AlbDnsName"
$ecrUri     = Get-StackOutput -StackName $StackName -Region $Region -Key "EcrRepositoryUri"

# ---------- GitHub secrets ----------
Write-Host ""
Write-Host "==> Setting GitHub Actions secrets on '$Repo'" -ForegroundColor Cyan
$secrets = @{
  "AWS_ROLE_ARN"     = $roleArn
  "AWS_ACCOUNT_ID"   = $accountId
  "OLLAMA_HOST"      = $OllamaHost
  "EFS_ID"           = $efsId
}
foreach ($k in $secrets.Keys) {
  Write-Host "    Setting $k ..." -NoNewline
  $val = $secrets[$k]
  gh secret set $k --body $val --repo $Repo
  if ($LASTEXITCODE -ne 0) { throw "Failed to set secret $k" }
  Write-Host " done" -ForegroundColor Green
}

# ---------- Summary ----------
Write-Host ""
Write-Host "=============================================================" -ForegroundColor Cyan
Write-Host "  DEPLOYMENT READY" -ForegroundColor Green
Write-Host "=============================================================" -ForegroundColor Cyan
Write-Host "  App URL    : http://$albDns"
Write-Host "  ECR repo   : $ecrUri"
Write-Host "  EFS id     : $efsId"
Write-Host "  Deploy role: $roleArn"
Write-Host "  OLLAMA_HOST: $OllamaHost"
Write-Host ""
Write-Host "  Next: push to 'main' (or run the workflow manually)." -ForegroundColor Yellow
Write-Host "  Note: EFS data lives in the VPC; ECS tasks reach Ollama via"
Write-Host "        $OllamaHost:11434 - ensure that host is reachable from the VPC." -ForegroundColor Yellow
