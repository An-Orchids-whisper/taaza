# Demo video - shot list (under 3 minutes)

Record at 1280x720 or larger, browser at 100% zoom, sample notices already
loaded (`python3 -m src.app --port 4173 --seed` or the live URL).

| Time | On screen | Say |
| --- | --- | --- |
| 0:00-0:15 | The notice list with mixed verdicts | "Every campus runs on paper that outlives its own truth. This photo of a circular was true three weeks ago. Nobody can tell which of two documents wins." |
| 0:15-0:35 | Ask: `Is ABV/ACA/2026/097 still valid?` | "Taaza answers from the documents, not from a guess. 097 is dead. It was replaced by 114, and 114 has itself since been amended." |
| 0:35-1:00 | Click through to 114, then 121; show the chain | "Note the difference: 121 amends 114, it does not replace it. An amended notice is still in force. A replaced one is not. That distinction is the whole product." |
| 1:00-1:20 | Show the fields with their `from:` evidence | "Every field shows the line it came from, so a reader can check the machine instead of trusting it." |
| 1:20-1:45 | Upload a fresh photo of a circular (drag and drop) | "A photo goes in. Textract reads it in the deployed version; here the same code path runs on local OCR." |
| 1:45-2:10 | Ask: `Is the bus service suspended on 20 December?` | "The suspension was cancelled nine days ago. The old notice still exists, and still says suspended. Taaza knows better." |
| 2:10-2:35 | AWS console: Lambda, DynamoDB table, S3 originals, Textract call in CloudWatch | "On AWS: Textract reads the page, DynamoDB holds the file and the supersession edges, S3 keeps the original, Bedrock writes the one-line summary. The verdict itself is deterministic, so the same document always gets the same answer." |
| 2:35-2:50 | Back to the app, copy share link | "The class rep shares a link, not a photo. The link is always current." |

Do not narrate the code. Show the answer changing.

Before uploading: check the video opens in a signed-out browser window.
