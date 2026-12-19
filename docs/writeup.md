# Taaza - a notice that knows when it is old

## The problem

Every campus runs on paper that outlives its own truth. A circular goes out in
the class group: the office is closed from 22 December, transcripts must be
applied for before 15:30. A week later a second circular revises the timings.
The first photo is still there, still scrolled to, still believed.

By the time a student finds out they were reading a dead notice, they have
already made the trip. The same thing happens in offices, housing societies and
government departments, where a superseded order can sit on a notice board for
months.

The information is not missing. It is dated, and nobody can tell which of two
documents wins.

## What Taaza does

Upload a circular or an office order, as a PDF or a photograph. Taaza:

1. reads the text from the page;
2. extracts the fields that decide validity - notice number, issuing
   authority, date, subject, effective date, expiry, and which earlier
   documents it supersedes or amends;
3. builds a supersession graph across everything on file;
4. answers whether that notice is still valid, and what replaced it.

The answer is one of four verdicts, and the distinctions are the product:
still valid, valid as amended, no longer valid (replaced or cancelled), or
expired. An amended notice is not dead. A replaced one is.

Every extracted field shows the snippet it came from, so a reader can check the
machine rather than trust it. Each notice has a share link, so a class rep can
send a link instead of a photo, and the link always shows the current answer.

## Where AWS fits

Taaza is built to run on AWS in two ways, and both use the same code.

**AWS open source, running locally** - this is what the demo shows, with no AWS
account and no cloud spend:

| Tool | What it does in Taaza |
| --- | --- |
| AWS SAM CLI | Validates the template and builds the Lambda deployment artifact (`sam validate`, `sam build`) |
| Amazon Corretto 21 | AWS's own OpenJDK build; runs DynamoDB Local |
| DynamoDB Local | AWS's local build of DynamoDB; holds the notice file and the supersession edges for the demo |
| boto3 (AWS SDK) | The same storage adapter talks to DynamoDB Local and to the managed service; one endpoint URL is the only difference |

**AWS managed services** - what `template.yaml` deploys into an account, with
no code changes:

| Service | What it does |
| --- | --- |
| AWS Lambda | Runs the API and serves the page |
| Amazon API Gateway (HTTP API) | The public endpoint |
| Amazon DynamoDB | The notice file and its supersession edges |
| Amazon S3 | Keeps the uploaded original next to the parsed record |
| Amazon Textract | Reads the text out of an uploaded PDF or photograph |
| Amazon Bedrock | Writes the one-line summary and catches supersession written in prose the rules miss |
| Amazon CloudWatch | Logs, from the Lambda runtime |

The interesting part is the division of labour. Textract does the reading that
rules cannot do. Bedrock does the comprehension that patterns cannot do - "the
circular of 28 November stands modified to that extent" is a replacement edge
written as a sentence. But **the verdict itself never comes from a model**. It
comes from the supersession graph and the dates, both deterministic. A tool
that tells someone their permit expired has to give the same answer twice.

The local demo runs requests through `src/lambda_handler.py` - the function API
Gateway calls in the cloud - by turning each HTTP request into an API Gateway
HTTP API v2 event. The code path in the video is the code path in the
deployment.

**What we did not do, plainly:** nothing was deployed to an AWS account during
these four days, so Textract, S3, Bedrock and the managed table are written and
in the template but have not been exercised against real AWS. The demo shows
what actually ran.

## What was built during the hackathon

The repository was created on 17 December 2026, after the event opened, and
every commit in it is dated inside the event window. Nothing was written before
the clock started.

- Rule-based field extraction for Indian official documents, with evidence for
  every field (`src/extract.py`)
- Date parsing across the three formats these documents actually use
  (`src/dates_in.py`)
- The supersession graph and the four verdicts (`src/validity.py`)
- SQLite and DynamoDB storage behind one interface, including DynamoDB Local
  (`src/store.py`)
- Textract and local OCR behind one interface (`src/ocr.py`)
- Bedrock enrichment with validation, and a hard fallback (`src/llm.py`)
- The HTTP API, the local server, and the Lambda handler (`src/api.py`,
  `src/app.py`, `src/lambda_handler.py`, `src/lambda_local.py`)
- The web interface (`web/`)
- The SAM template, the deploy script and the local AWS demo (`template.yaml`,
  `deploy.sh`, `demo-local.sh`)
- Eighteen tests (`tests/`)

## AI tools used

This is disclosed because the rules require it, and because it is true.

- **Claude, through an AI agent (Instinct)**, wrote the code in this
  repository: the extraction rules, the validity engine, the API, the
  interface, the tests and this writeup. Kartik set the idea, the scope and the
  AWS approach, reviewed the work, and is responsible for it.
- **Amazon Bedrock (Claude 3.5 Haiku)** is used by the application at runtime,
  when it is deployed, to summarise a notice and to find supersession stated in
  prose. It never decides a verdict.
- No other AI coding tools were used.

## What is not finished

- Nothing has run against real AWS. The managed path is written and templated,
  not proven.
- Multi-page PDFs need Textract's asynchronous API in the deployed version;
  locally they work through `pdftotext`.
- Supersession is only as good as the documents. If a circular replaces another
  without naming it, Taaza will not guess, and says so.
- The supersession lookup scans the table. Fine for a campus, wrong for a
  country; a GSI keyed on the referenced document is the next step.
