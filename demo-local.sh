#!/usr/bin/env bash
# Run Taaza on AWS tooling with no AWS account:
#   Corretto (AWS's OpenJDK build) -> DynamoDB Local (AWS's local DynamoDB)
#   -> the Lambda handler, driven by API Gateway-shaped events -> the web app.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-4173}"
DDB_PORT="${DDB_PORT:-8000}"
DDB_DIR="${DDB_DIR:-$HOME/dynamodb-local}"
JAVA="${JAVA:-$HOME/jdk/bin/java}"

if [ ! -x "$JAVA" ]; then
  JAVA="$(command -v java || true)"
fi
if [ ! -x "$JAVA" ]; then
  echo "No Java found. Install Amazon Corretto 21 and set JAVA=/path/to/java" >&2
  exit 1
fi
if [ ! -f "$DDB_DIR/DynamoDBLocal.jar" ]; then
  echo "DynamoDB Local not found at $DDB_DIR. Download it from https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html" >&2
  exit 1
fi

cleanup() {
  [ -n "${DDB_PID:-}" ] && kill "$DDB_PID" 2>/dev/null || true
  [ -n "${APP_PID:-}" ] && kill "$APP_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting DynamoDB Local on port $DDB_PORT ($("$JAVA" -version 2>&1 | head -1))"
(cd "$DDB_DIR" && "$JAVA" -Djava.library.path=./DynamoDBLocal_lib -jar DynamoDBLocal.jar -inMemory -port "$DDB_PORT") &
DDB_PID=$!

for _ in $(seq 1 30); do
  if curl -s -o /dev/null "http://127.0.0.1:$DDB_PORT/"; then break; fi
  sleep 0.5
done

export TAAZA_DDB_ENDPOINT="http://127.0.0.1:$DDB_PORT"
export TAAZA_TABLE="${TAAZA_TABLE:-taaza}"
export TAAZA_AWS_REGION="${TAAZA_AWS_REGION:-us-east-1}"
export TAAZA_BEDROCK=off
export AWS_ACCESS_KEY_ID=local AWS_SECRET_ACCESS_KEY=local

python3 - <<'PY'
import os
import boto3
client = boto3.client("dynamodb", endpoint_url=os.environ["TAAZA_DDB_ENDPOINT"],
                      region_name=os.environ["TAAZA_AWS_REGION"],
                      aws_access_key_id="local", aws_secret_access_key="local")
name = os.environ["TAAZA_TABLE"]
try:
    client.describe_table(TableName=name)
    print(f"DynamoDB Local: table {name} already there")
except client.exceptions.ResourceNotFoundException:
    client.create_table(
        TableName=name,
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        BillingMode="PAY_PER_REQUEST",
    )
    print(f"DynamoDB Local: created table {name}")
PY

echo "Starting Taaza through the Lambda handler on port $PORT"
PORT="$PORT" python3 -m src.lambda_local &
APP_PID=$!
sleep 2

echo
echo "Taaza is up: http://127.0.0.1:$PORT"
echo "Load the samples:  curl -s -X POST http://127.0.0.1:$PORT/api/samples | head -c 200"
echo "Press Ctrl-C to stop."
wait "$APP_PID"
