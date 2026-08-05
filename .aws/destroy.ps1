<#
.SYNOPSIS
  Tears down the RAG Studio CloudFormation stack.

.DESCRIPTION
  Deletes the VPC, ALB, ECS cluster/service, ECR repository, EFS filesystem
  (and its data), CloudWatch log group, and the GitHub OIDC provider + roles.

  ECR images and EFS data are destroyed with the stack.

.EXAMPLE
  .\destroy.ps1
  .\destroy.ps1 -Region ap-southeast-1 -StackName rag-studio
#>
[CmdletBinding()]
param(
  [string]$Region = "ap-southeast-1",
  [string]$StackName = "rag-studio"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command "aws" -ErrorAction SilentlyContinue)) {
  throw "AWS CLI not found. Install it first: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html"
}

$confirm = Read-Host "Delete stack '$StackName' in $Region? ALL EFS data and ECR images will be lost. (type YES to continue)"
if ($confirm -ne "YES") {
  Write-Host "Aborted."
  exit 0
}

Write-Host "==> Deleting stack '$StackName' (this can take several minutes)" -ForegroundColor Cyan
aws cloudformation delete-stack --stack-name $StackName --region $Region
if ($LASTEXITCODE -ne 0) { throw "delete-stack failed." }

Write-Host "==> Waiting for DELETE_COMPLETE" -ForegroundColor Cyan
aws cloudformation wait stack-delete-complete --stack-name $StackName --region $Region
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host ""
Write-Host "Stack deleted." -ForegroundColor Green
Write-Host "Optional cleanup: remove GitHub secrets with:" -ForegroundColor Yellow
Write-Host "  gh secret delete AWS_ROLE_ARN --repo crwz46/azure-ai-rag-demo"
Write-Host "  gh secret delete AWS_ACCOUNT_ID --repo crwz46/azure-ai-rag-demo"
Write-Host "  gh secret delete OLLAMA_HOST --repo crwz46/azure-ai-rag-demo"
Write-Host "  gh secret delete EFS_ID --repo crwz46/azure-ai-rag-demo"
