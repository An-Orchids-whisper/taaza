# Demo video - shot list (under 3 minutes, one take)

Run `./demo-local.sh` first. It starts DynamoDB Local, creates the table and
serves Taaza through the Lambda handler at http://127.0.0.1:4173. Have two
terminals open: one running the app, one free.

| Time | On screen | Say |
| --- | --- | --- |
| 0:00-0:15 | The notice list, mixed verdicts | "Every campus runs on paper that outlives its own truth. This photo of a circular was true three weeks ago. Nobody can tell which of two documents wins." |
| 0:15-0:35 | Ask: `Is ABV/ACA/2026/097 still valid?` | "Taaza answers from the documents. 097 is dead. It was replaced by 114, and 114 has itself since been amended." |
| 0:35-1:00 | Open 114, then the chain to 121 | "Note the difference: 121 amends 114, it does not replace it. An amended notice is still in force. A replaced one is not. That distinction is the whole product." |
| 1:00-1:15 | The field table with its `from:` lines | "Every field shows the line it came from, so a reader can check the machine instead of trusting it." |
| 1:15-1:35 | Free terminal: `sam validate` then `sam build` | "This is the AWS side. The SAM CLI validates the template and builds the Lambda artifact - the same code that is running in the browser." |
| 1:35-1:55 | Terminal: DynamoDB Local output, then the app's health line, then a scan of the table | "DynamoDB Local, AWS's local build of DynamoDB, running on Amazon Corretto, AWS's JDK, is holding the notices. The app writes through boto3, the same adapter the deployed function uses. No AWS account, and the data is really in the table." |
| 1:55-2:20 | Upload a fresh photo or paste a new circular; it appears with a verdict | "A new notice goes in. Textract reads it when deployed; the same interface runs local OCR here." |
| 2:20-2:40 | Ask: `Is the bus service suspended on 20 December?` | "Cancelled nine days ago. The old notice still says suspended. Taaza knows better." |
| 2:40-2:55 | Template in an editor, or the architecture line in the README | "Deploying it is one command: Lambda, API Gateway, DynamoDB, S3, Textract and Bedrock, from the same template. The verdict stays deterministic either way." |

Rules for the recording: keep it under 3 minutes, upload to YouTube as public or
unlisted, and open the link in a signed-out browser before submitting.
