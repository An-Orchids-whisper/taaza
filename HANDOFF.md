# What Kartik has to do himself

The code is finished and tested. Two things need his accounts, and no agent can
do them for him.

## 1. The public repository (about 5 minutes)

The repository already exists as a git repo with 12 commits, all dated 17
December 2026, inside the event window. It just needs a home.

1. On github.com: **New repository**, name `taaza`, **Public**, do not add a
   README or licence (the repo already has them).
2. On his machine, in the folder that contains this repo:

```bash
git remote add origin https://github.com/<his-username>/taaza.git
git push -u origin main
```

That keeps the commit history, which is what the rules ask for. If he would
rather not use a terminal, the GitHub web "upload files" page takes the folder
contents in one commit, but the history collapses to one commit.

## 2. The AWS deployment (about 20 minutes, mostly waiting for the account)

1. Create an AWS account at aws.amazon.com. It needs his email, a phone number
   for the OTP, and a card for identity checks. New accounts get free credits.
2. In the console, open **CloudShell** (the `>_` icon, top right).
3. Push the repo first, then in CloudShell:

```bash
git clone https://github.com/<his-username>/taaza.git
cd taaza
./deploy.sh
```

`deploy.sh` installs the SAM CLI if it is missing, creates the DynamoDB table,
the S3 bucket, the Lambda function and the API, and prints the live URL.

Bedrock: the app asks for a Claude model. If model access is not enabled, the
deployment still works and the app still gives verdicts, on rules alone - only
the one-line summary and the prose supersession go quiet. To enable it: Bedrock
console, **Model access**, request Claude 3.5 Haiku in the same region.

## 3. The demo video (about 40 minutes)

`docs/demo-script.md` is a timed shot list for a video under three minutes. It
must be uploaded to YouTube from his own channel, set to public or unlisted, and
checked in a signed-out browser before the form is submitted.

## 4. The submission form

The form takes the repo URL, the YouTube URL and the writeup (`docs/writeup.md`).
His WeMakeDevs login is already in the vault, so this part can be done for him
once the two URLs exist.

## What is already done

- 18 tests passing, no network, no AWS
- The app runs locally: `python3 -m src.app --port 4173 --seed`
- The SAM template and `deploy.sh`
- The writeup, with the AI tools listed as the rules require
- The demo shot list
