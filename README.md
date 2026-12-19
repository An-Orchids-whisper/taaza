# Taaza

A notice that knows when it is old.

Someone in the class group shares a photo of a circular: the college office is
closed from 22 December. Three weeks later a student opens the same photo and
still believes it. Taaza takes the circular, reads it, works out what it
supersedes, and answers the only question that matters: **is this still valid,
and what replaced it?**

## What it does

- **Reads the document.** A PDF or a photo goes in. Amazon Textract pulls the
  text out; locally, `pdftotext` and Tesseract do the same job.
- **Extracts the fields that decide validity.** Notice number, issuing
  authority, date, subject, what it applies from, what it is valid until, and
  which earlier documents it supersedes. Every field carries the snippet it
  came from, so you can check the machine instead of trusting it.
- **Builds the supersession graph.** Circular 114 replaces 097. Circular 121
  amends 114. Notice 118 cancels 105. The graph is built from what the
  documents themselves say, not from dates alone.
- **Answers.** "No. ABV/ACA/2026/097 is no longer valid. It was replaced on
  12 December 2026 by No. ABV/ACA/2026/114 (Revision of winter break working
  hours). That circular has itself since been amended, by No. ABV/ACA/2026/121."
- **Keeps a share link.** The class rep shares a link instead of a photo. The
  link always shows the current answer, because the answer is computed from
  the file at the moment it is opened.

Four verdicts, and the difference between them is the point: **still valid**,
**valid as amended**, **no longer valid** (replaced or cancelled), and
**expired**. A notice that was amended is not dead; a notice that was replaced
is.

## Run it locally, on AWS tooling

Two ways, both with no AWS account and no cloud spend.

**The demo way - AWS's own local stack:**

```bash
./demo-local.sh          # Corretto + DynamoDB Local + the Lambda handler
# open http://127.0.0.1:4173
```

This starts DynamoDB Local (AWS's local build of DynamoDB) on Amazon Corretto
(AWS's OpenJDK), creates the table, and serves the app through
`src/lambda_handler.py` - the function API Gateway calls in the cloud - by
turning each HTTP request into an API Gateway v2 event. The storage adapter is
the same boto3 code the deployed function uses; the only difference is the
endpoint URL.

**The quick way - SQLite and local OCR:**

```bash
python3 -m src.app --port 4173 --seed
# open http://127.0.0.1:4173
```

`--seed` loads six sample college notices with a real supersession chain. Try:

- `Is ABV/ACA/2026/097 still valid?`
- `Is the bus service suspended on 20 December?`
- `what are the library timings?`

Local OCR needs `pdftotext` and `tesseract` on the machine; both are standard
packages. Bedrock is skipped automatically when no AWS region is configured.

## Deploy to AWS

```bash
sam validate
sam build
sam deploy --guided     # or ./deploy.sh, which does it in one go
```

`template.yaml` creates the DynamoDB table, the S3 bucket for originals, the
Lambda function, and an API Gateway HTTP API that serves both the API and the
static page. The stack prints the live URL as `TaazaUrl`.

The deployed function uses Textract for OCR, DynamoDB for the notice file, S3
for the uploaded originals, Bedrock to summarise a notice and to catch
supersession written in prose, and CloudWatch for logs. None of that managed
path has been exercised against a real account yet; the local demo above is what
actually ran.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Eighteen tests, no network, no AWS. They cover the extraction rules (including
the abbreviation trap in "Circular No. 114"), every verdict type, the
amended-versus-replaced distinction, the API, and the sample corpus.

## How it decides

```
document -> text (Textract / pdftotext / Tesseract)
         -> fields (rule engine, always)
         -> fields (Bedrock, only where the rules were silent)
         -> supersession graph (from the documents' own words)
         -> verdict (dates + graph, never a model)
```

The model never decides whether a notice is valid. It reads and summarises;
the verdict comes from the graph and the dates, so the same document always
gets the same answer.

## Known limits

- Supersession is only as good as what the documents say. If a circular
  replaces another without naming it, Taaza will not guess.
- Multi-page PDFs need Textract's asynchronous API; the deployed version reads
  single-page PDFs and photographs. Locally, multi-page PDFs work through
  `pdftotext`.
- The demo file is small enough that the deployed version scans the table.
  At real volume the supersession lookups move to a GSI.
- OCR on a photographed circular is only as good as the photograph.

MIT licensed.
