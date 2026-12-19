# Submission form answers, ready to paste

Filled against the live form at wemakedevs.org/aws/winter/submit on 19 Dec 2026.
Fields marked PENDING need a link from Kartik.

## Part 1 - Team details

- Team leader's WeMakeDevs username: `kartikpal` (the handle in the vault; confirm on the page before submitting)
- Team leader's GitHub: PENDING (his username, once the repo exists)
- Team leader's LinkedIn: https://linkedin.com/in/kartik-pal-iiitm
- Members 2-4: none, solo entry
- Resume: optional, only matters for the Amazon fast track. Kartik-Pal-Resume-v2.pdf exists in his Gmail if he wants it; it needs a public link, which is his call.

## Part 2 - Project details

**Project title**
Taaza - a notice that knows when it is old

**GitHub link to project**
PENDING

**Deployed link to project**
Leave blank. The field is optional and nothing was deployed.

**YouTube video demo link**
PENDING

**What does your project do?**

Every campus runs on paper that outlives its own truth. A circular says the
office is closed from 22 December; a week later a second circular revises it;
the first photo is still in the class group, still believed. Taaza takes a
circular or an office order as a PDF or a photo, reads it, extracts the fields
that decide validity - notice number, authority, date, effective date, expiry,
and what it supersedes or amends - and builds a supersession graph across
everything on file. It then answers the only question that matters: is this
still valid, and what replaced it. The verdict is one of four, and the
differences are the point: still valid, valid as amended, no longer valid
(replaced or cancelled), or expired. An amended notice is still in force; a
replaced one is not. Every extracted field shows the line it came from, and each
notice has a share link, so a class rep sends a link instead of a photo and the
link is always current.

**How did you use AWS in your project?**

AWS open source, which is what the demo runs: the **AWS SAM CLI** validates the
template and builds the Lambda deployment artifact; **Amazon Corretto 21**,
AWS's OpenJDK build, runs **DynamoDB Local**; and **boto3**, the AWS SDK, is the
storage adapter. The same adapter talks to DynamoDB Local and to the managed
table - one endpoint URL is the whole difference. Requests are served through
`src/lambda_handler.py`, the function API Gateway calls in the cloud, by
converting each HTTP request into an API Gateway HTTP API v2 event, so the code
path in the demo is the code path in the deployment.

AWS services, in the template: **Lambda** and **API Gateway** serve the app,
**DynamoDB** holds the notices and the supersession edges, **S3** keeps the
uploaded original, **Textract** reads the page, **Bedrock** writes the one-line
summary and catches supersession written in prose, and **CloudWatch** holds the
logs. The verdict itself never comes from a model: it comes from the graph and
the dates, so the same document always gets the same answer. Nothing was
deployed to an account during the event, so the managed services are templated
and written but not proven.

**Team leader's contributions**

Solo entry. Kartik chose the problem and the AWS approach, set the scope to
something one person could finish in four days, and reviewed every part of the
build. He is responsible for the submission.

## Part 3 - Feedback

**What did you not like about the AWS services you used?**

SAM CLI: `sam build` for a Python function needs a Python interpreter matching
the declared runtime on the machine, and says so only as a validation error;
`sam local invoke` needs Docker, which is not obvious from the quickstart. A
clearer preflight check would save the confusion. DynamoDB Local: it needs a
JRE 17 or newer and fails with a class-version error that does not name the
requirement. boto3: pointing the client at DynamoDB Local still requires
credentials to be present even though the local server accepts any; a documented
placeholder convention would help.

**What did you like about the AWS services you used?**

SAM CLI's `sam validate` caught template mistakes early and the build output is
readable, so packaging a Lambda by hand is unnecessary. DynamoDB Local behaved
identically to the real API for everything Taaza does - same expressions, same
errors - which made it possible to build against real DynamoDB semantics with no
account and no spend. Corretto was a drop-in JDK with no setup. boto3's
`endpoint_url` meant the storage adapter needed no test double: the same code
ran locally and would run against the managed table unchanged.
