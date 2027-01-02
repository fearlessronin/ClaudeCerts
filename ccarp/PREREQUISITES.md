# Project prerequisites

Everything you need before running the CCAR-P labs live. Offline runs and the tests need only Python and the install step.

## Which labs need what

| Need | Labs |
|------|------|
| Python 3.11+ and the install step | all (offline runs and tests) |
| `ANTHROPIC_API_KEY` in `.env` | 1.1 (Anthropic API surface), and every later lab (they use the Anthropic API) |
| AWS account with Bedrock access, and an AWS profile | 1.1 only (Bedrock surface) |

## 1. Python and packages

From the repo root, with Python 3.11 or later:

```
python -m pip install -r ccarp/requirements.txt
python -m pytest -q ccarp
```

The requirements include `botocore[crt]`. The AWS `login` sign-in needs it, and the first install may not report that clearly.

## 2. Anthropic API key

1. Create a key in the Anthropic Console.
2. Copy `.env.example` to `.env` in the repo root, then add the key:

   ```
   ANTHROPIC_API_KEY=your-key-here
   ```

`.env` is gitignored. Never paste the key into a file you commit, and never into a chat.

## 3. AWS account for Bedrock (Lab 1.1 only)

Bedrock runs Claude through your AWS account. Keys stay in your AWS profile, not in `.env` or this repo.

1. **Install the AWS CLI (v2).** On Windows: `winget install Amazon.AWSCLI`. Open a new terminal afterwards.
2. **Use an IAM user, not the root account.** Sign in to the console as root only to create the IAM user and set up billing. Give the IAM user Bedrock access (for example, the `AmazonBedrockFullAccess` managed policy for this study account). Use the IAM user for all lab work.
3. **Submit the Anthropic use-case form.** Bedrock blocks Claude models until the form is approved. In the Bedrock console, find the model access or use-case form. If the current console doesn't show it, try the legacy console. Approval arrives by email and can take a while. Until it arrives, calls fail with a 404 that says the use-case details were not submitted.
4. **Sign in and create a profile.** Use the sign-in method the CLI offers:

   ```
   aws login --profile <your-profile-name>
   ```

   Then check the identity:

   ```
   aws sts get-caller-identity --profile <your-profile-name>
   ```

   The ARN should end in `:user/<iam-user-name>`. If it ends in `:root`, sign in as the IAM user instead.
5. **Set the profile and region** in `.env` (these are not secrets):

   ```
   AWS_PROFILE=<your-profile-name>
   AWS_REGION=us-east-2
   ```

6. **Check the model is reachable.** Haiku 4.5 is available through the US inference profile `us.anthropic.claude-haiku-4-5-20251001-v1:0`. Haiku 4.5 was present in us-east-1, us-east-2 and us-west-2 when checked. On this account, Haiku 5.5 and Opus 5.5 return 403 on Bedrock, so use Haiku 4.5 only on Bedrock. The Anthropic API is a separate surface: Haiku 5.5 runs there (see Lab 1.1 and Lab 2.1).

## 4. Known issues

- **404 "Model use case details have not been submitted":** the use-case form is not approved yet. Wait for the approval email, then retry.
- **Intermittent failures right after approval:** some calls failed for a while after approval and then worked. Retry the run.
- **Region confusion:** the model ID and the region must match. The `us.` profile routes within US regions, so it works from us-east-2.
- **Cost:** live runs stop at $0.50 per run by default (`--budget-usd`).

## Where to record what you learn

Add your notes to [NOTES.md](NOTES.md), in the lab's "Broke" section.
