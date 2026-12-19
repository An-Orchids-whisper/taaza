#!/usr/bin/env bash
# Deploy Taaza to AWS. Run this in AWS CloudShell, in the repo root.
# Prerequisites: an AWS account, and this repo pushed somewhere CloudShell can clone.
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"

echo "Region: $REGION"
echo "Account: $(aws sts get-caller-identity --query Account --output text)"

if ! command -v sam >/dev/null 2>&1; then
  echo "Installing the AWS SAM CLI (one time, about a minute)..."
  python3 -m pip install --user --quiet aws-sam-cli
  export PATH="$HOME/.local/bin:$PATH"
fi

sam build
sam deploy \
  --stack-name taaza \
  --region "$REGION" \
  --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --no-confirm-changeset \
  --parameter-overrides "BedrockModelId=anthropic.claude-3-5-haiku-20241022-v1:0"

URL=$(aws cloudformation describe-stacks --stack-name taaza --region "$REGION" \
  --query "Stacks[0].Outputs[?OutputKey=='TaazaUrl'].OutputValue" --output text)
echo
echo "Taaza is live at: $URL"
echo "Open it, then load the sample notices and ask: Is ABV/ACA/2026/097 still valid?"
