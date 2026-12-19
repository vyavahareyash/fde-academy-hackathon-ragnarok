# Deploying the assistant

The assistant runs on an **AWS Lightsail container service** built from the repo's [Dockerfile](../Dockerfile). Why Lightsail and why Sydney: [DECISIONS.md, Decision 11](../DECISIONS.md).

| | |
|---|---|
| Service | `ragnarok` |
| Region | `ap-southeast-2` (Sydney). Our AWS organisation blocks Lightsail in the Indian regions. |
| Size | `small` (2 GB of RAM), 1 instance |
| Port | 8000. The health check uses `/docs`, because the app has no `/` route. |
| Live URL | https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com |

Run every command from the repo root.

## One-time setup

```bash
brew install awscli aws/tap/lightsailctl
aws login --region ap-southeast-2
aws configure set region ap-southeast-2
```

`aws login` credentials don't reach `lightsailctl`, the helper that uploads images. Without this profile, every push fails with `no EC2 IMDS role found`. The profile hands `lightsailctl` temporary credentials from your login and stores no keys:

```bash
aws configure set credential_process "aws configure export-credentials --profile default --format process" --profile lsctl
aws configure set region ap-southeast-2 --profile lsctl
aws sts get-caller-identity --profile lsctl   # should print your account
```

`--profile default` names the profile `aws login` signed in to (use its name if you logged in under another one). Without it, the export can read a different profile, for example the one `AWS_PROFILE` points to. The push then fails with "refreshed credentials are still expired" even right after a fresh login.

Docker Desktop must be running.

## Redeploy after a code change

### 1. Build
```bash
docker build --platform linux/amd64 -t ragnarok .
```
- `--platform linux/amd64` is needed because a Mac builds ARM images, which Lightsail can't run.
- The build copies the working tree, uncommitted changes included. To ship exactly a commit, build from a clean checkout of it.
- `app/.env` is never copied into the image ([.dockerignore](../.dockerignore)).

### 2. Test locally (optional)
```bash
docker run --rm -p 8000:8000 --env-file app/.env ragnarok
```
Open http://127.0.0.1:8000/docs.

### 3. Push the image
```bash
aws lightsail push-container-image --region ap-southeast-2 --service-name ragnarok --label app --image ragnarok --profile lsctl
```
The last line prints the image name, for example `Refer to this image as ":ragnarok.app.20"`. Each push gets the next number, and step 4 picks the newest one by itself. To list them all:
```bash
aws lightsail get-container-images --region ap-southeast-2 --service-name ragnarok --query 'containerImages[].image'
```

### 4. Deploy
The deploy picks the most recently pushed image and reads the keys from `app/.env` into a temporary file, without printing them. To roll back, set `IMAGE` to an older name from the list in step 3 instead.

```bash
IMAGE=$(aws lightsail get-container-images --region ap-southeast-2 --service-name ragnarok \
  --query 'sort_by(containerImages, &createdAt)[-1].image' --output text)
python3 - "$IMAGE" <<'EOF'
import json, sys
env = dict(l.strip().split("=", 1) for l in open("app/.env") if "=" in l and not l.lstrip().startswith("#"))
keys = {k: env[k] for k in ("GROQ_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "EXPERIENTIALLABS_API_KEY") if k in env}
json.dump({"ragnarok": {"image": sys.argv[1], "ports": {"8000": "HTTP"}, "environment": keys}},
          open("/tmp/containers.json", "w"))
print("image", sys.argv[1], "| keys included:", list(keys))
EOF

aws lightsail create-container-service-deployment --region ap-southeast-2 --service-name ragnarok \
  --containers file:///tmp/containers.json \
  --public-endpoint '{"containerName":"ragnarok","containerPort":8000,"healthCheck":{"path":"/docs","intervalSeconds":30,"timeoutSeconds":10,"unhealthyThreshold":5}}'
rm /tmp/containers.json
```

Check that the "keys included" line lists every key you expect. Each deployment replaces all the environment variables of the one before. A key that isn't in `app/.env` when you deploy is removed from the live service.

### 5. Wait, then check
```bash
aws lightsail get-container-services --region ap-southeast-2 --service-name ragnarok --query 'containerServices[0].[state,url]'
```
- It takes about 5–10 minutes. While the new version starts, the old one keeps serving, and the state shows `DEPLOYING`.
- When the state is back to `RUNNING`, check that `<url>/docs` loads.
- If the deployment fails, Lightsail keeps the previous version running. Read the logs:
```bash
aws lightsail get-container-log --region ap-southeast-2 --service-name ragnarok --container-name ragnarok
```

### 6. Score the live URL and record it
```bash
.venv/bin/python tools/runner.py --url https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com/ask \
  --questions scenarios/questions.jsonl --out answers.jsonl
.venv/bin/python tools/score.py --scorecard SCORECARD.md
```
- In PROGRESS.md, update "Last deploy" with the image name and commit.
- Add the run to EVALUATION.md.
- Commit, with the score in the message.
- This run uses the same free model quota as the live service.

## Update a secret (API keys)

The keys live only in two places: `app/.env` on your machine and the environment of the live deployment. They are never in git or in the image. In Lightsail, a key is part of a deployment, so changing one means a new deployment of the image that's already running. No rebuild is needed.

1. **Get a new key** from the provider's console: Groq, OpenRouter or Google AI Studio.
2. **Edit `app/.env`**. Replace the value, or add the line, for example `GROQ_API_KEY=...`. Keep every other key in the file, because step 4 sends only what's in it. Never paste a key into a chat, an issue or a commit.
3. **Find the image that's running now:**
   ```bash
   aws lightsail get-container-services --region ap-southeast-2 --service-name ragnarok \
     --query 'containerServices[0].currentDeployment.containers.ragnarok.image' --output text
   ```
4. **Redeploy that image.** Run step 4 of [Redeploy after a code change](#redeploy-after-a-code-change) with `IMAGE` set to the name from step 3.
5. **Wait for `RUNNING`**, then send one test question:
   ```bash
   curl -s -X POST https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com/ask \
     -H 'Content-Type: application/json' \
     -d '{"question":"How soon must an own-damage claim be intimated?","user":{"id":"ST-003","role":"claims_executive"}}'
   ```
6. **Revoke the old key** at the provider, only after the new deployment answers. If you revoke it first, the service runs without that model until the deploy finishes.

**Removing a provider:** delete its line from `app/.env` and redeploy. The fallback chain skips a model whose key is missing.

**Who can see the keys:** anyone with Lightsail access to this AWS account can read a deployment's environment variables in the console or through the API. Treat account access as access to the keys.

### Other environment variables
You don't normally set these. To override one, add it to the `keys` dict in the step 4 script.

| Variable | Default | What it does |
|---|---|---|
| `LLM_CHAIN` | set in the [Dockerfile](../Dockerfile) | The model fallback chain, as `base_url\|model\|KEY_NAME` entries separated by commas |
| `PORT` | 8000 | The port the app listens on. Must match `containerPort` in step 4. |
| `DATA_DIR` | `data/` | The folder of LaneSure documents and the database |
| `TODAY` | 2026-12-18 | The date the assistant treats as today |

## Roll back
Redeploy an earlier image with step 4. `get-container-images` lists them. No rebuild is needed.

## Shut down
The service is billed monthly while it exists. After judging, delete it:
```bash
aws lightsail delete-container-service --region ap-southeast-2 --service-name ragnarok
```

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Could not connect to the endpoint URL: https://lightsail.ap-south-2...` | Lightsail doesn't run in `ap-south-2` | Use `--region ap-southeast-2`, or leave out `--region` once the default is set |
| `AccessDeniedException ... explicit deny in a service control policy` | The organisation blocks that region | Use `ap-southeast-2` |
| `no EC2 IMDS role found` on push | `lightsailctl` can't read `aws login` credentials | Add `--profile lsctl` (see one-time setup) |
| `refers to non-existent image` | The image name doesn't match a pushed one | Run `get-container-images` and use the exact name it lists |
| `ExpiredToken`, or a credentials error after a while | The `aws login` session has expired | Run `aws login --region ap-southeast-2` again |
| `AccessDeniedException ... arn:aws:lightsail:ap-south-1 ... explicit deny in a service control policy` | The command went to your default region, which isn't `ap-southeast-2` (often after a fresh `aws login`) | Add `--region ap-southeast-2` (every command above has it), or `aws configure set region ap-southeast-2` |
| `Credentials were refreshed, but the refreshed credentials are still expired` with `--profile lsctl` | The login session expired, or `lsctl` exports from a different profile than the one you logged in to | Run `aws sts get-caller-identity`. If it fails, run `aws login --region ap-southeast-2`. If it works, set `lsctl`'s `credential_process` with `--profile default` (see one-time setup) |

## Voice (D9)
`/voice` reads answers aloud with Ollama's Phonon model when the app runs on an Apple Silicon Mac with `ollama pull phonon` (set `TTS_URL` / `TTS_MODEL` to change it). Phonon has no Linux build, so the deployed container answers `/speak` with 503 and the page falls back to the browser's best English voice. Record the D9 demo locally for the better voice.

To hear Phonon on the **deployed** link, the browser asks Ollama on your own Mac directly. Allow the site's origin once, then quit and reopen Ollama:
```bash
launchctl setenv OLLAMA_ORIGINS "https://ragnarok.533bc4bx10x1e.ap-southeast-2.cs.amazonlightsail.com"
```
Use Chrome or Edge (Safari blocks an https page from calling http://localhost), and allow "local network access" if the browser asks.
