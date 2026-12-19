# What Kartik has to do himself

The code is finished, tested, and running on AWS's own local tooling. Two things
need his accounts, and no agent can do them for him. **He does not need an AWS
account** - the submission form's deployed-link field is optional.

## 1. The public repository (5 minutes)

The repository already exists here as a git repo with 15 commits, all dated
17-19 December 2026, inside the event window. It needs a public home.

1. On github.com: **New repository**, name `taaza`, **Public**, and do not add a
   README or a licence - the repo already has both.
2. In the folder that contains this repo, with his GitHub username filled in:

```bash
git remote add origin https://github.com/<his-username>/taaza.git
git push -u origin main
```

That keeps the commit history, which the form asks for by name: "Make sure it's
public, and that it has a proper README and a commit history so judges can see
how the project came together."

If he would rather not use a terminal, the GitHub web "upload files" page takes
the folder contents in one commit, but the history collapses to a single commit
and that is a weaker entry.

## 2. The demo video (40 minutes, one take)

`docs/demo-script.md` is a timed shot list for a video under three minutes. It
needs:

- the app running: `./demo-local.sh`, then http://127.0.0.1:4173
- one free terminal for `sam validate` and `sam build`
- a screen recorder, and a quiet room

Upload to YouTube as public or unlisted, and open the link in a signed-out
browser before submitting.

## 3. What is already done

- 18 tests passing, no network, no AWS account
- The app runs locally on AWS tooling: Corretto 21, DynamoDB Local, the Lambda
  handler driven by API Gateway events (`./demo-local.sh`)
- `sam validate` passes and `sam build` produces the Lambda artifact
- The SAM template for the managed deployment (`template.yaml`, `deploy.sh`)
- The writeup, with the AI tools listed as the rules require
  (`docs/writeup.md`)
- The submission form itself, which can be filled in once the repo and video
  URLs exist

## 4. If he ever does want it deployed

An AWS account is not needed for this entry. If he wants a live URL anyway:
create the account, open CloudShell, clone the repo, run `./deploy.sh`. It
creates DynamoDB, S3, Lambda and the API, and prints the URL. The deployed link
field on the form can be filled in afterwards, before the deadline.
