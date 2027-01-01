# Policy Lookup

## Vercel

Use the repository root as Root Directory and the Other framework preset. Let vercel.json
control the build and output directory. The build installs web/package-lock.json before
running Next.js and copies the two browser parser scripts into web/out. Commit the new
Python function, scripts, model data, configs and requirements with the frontend.
Keep Vercel system environment variables enabled. For a custom domain set PUBLIC_ORIGIN
to its exact HTTPS origin without a trailing path. Test /healthz and a sample lookup
on the deployment URL. The local evaluation archive under public/ is excluded.
The file picker accepts up to 10 MB. On Vercel the browser compresses large requests and can reduce supported documents and images. Files that still exceed the 4 MB transfer budget require a smaller export. English OCR uses the bundled language data through PyMuPDF. Large libraries remain subject to host request and response limits.

### Function size

The root requirements.txt is for Vercel inference only. Keep the pinned packages flat.
The full training dependencies live in ml/requirements.txt. Do not copy scikit-learn,
NumPy or SciPy into the serverless runtime. After changing ml/topics.txt or training
features, run python ml/fit_ranking.py with the full dependencies installed and commit
the regenerated ml/rank_weights.json. Inference uses this export plus ml/router.json, ml/intent_terms.json
and app/js/intent-weights.js. Test in a fresh Python 3.12 environment with only
requirements.txt installed and POLICY_COMPACT=1 using python -B -m unittest discover -s ml.
The Vercel adapter sets this flag automatically. Local and Docker runs use the full scikit-learn matcher by default.

## Docker

Use a Docker host that runs Python and Tesseract. Set PUBLIC_ORIGIN to the exact public HTTPS origin with no path. Set PORT to the host service port (default 3000). Use the Dockerfile in this folder.

Example for a host with an HTTPS reverse proxy on the same machine, replacing the example hostname before use.

```sh
docker build -t policy-lookup .
docker run --name policy-lookup --restart unless-stopped --read-only --tmpfs /tmp:rw,noexec,nosuid,size=64m --memory=2g --cpus=2 --pids-limit=128 -p 127.0.0.1:3000:3000 -e PUBLIC_ORIGIN=https://lookup.example.org policy-lookup
```

Route that HTTPS origin to port 3000, preserving the public Host header. The health endpoint is /healthz. This build does not provide TLS. For managed hosting, configure HTTPS and port routing on the platform. Without PUBLIC_ORIGIN the service listens on loopback for local testing. Use the default port 3000 for local testing.

## Before opening public traffic

- Disable request and response body capture, disk buffering of uploads, analytics, and persistent access logs at your gateway and hosting provider. Check provider retention for IP addresses and other metadata. The app cannot control these services.
- Set gateway rate limits, upload limits (12,000,000 bytes per request) and a processing timeout. Limit the container's resources. Treat public uploads as untrusted. Run the service unprivileged, with no shared volume or secrets. Review the image and dependencies before launch.
- Test an upload from the real HTTPS origin and check a fresh session after reload. Download the extension from that same origin. Each extension package targets the host it came from.
- The Windows build and production server were tested locally. The Linux Docker image and real public HTTPS host still require verification.

## Data handling

No login, user database, cookies, saved case history or persistent library are required. The browser sends case files to Python for reading and extracted policies for analysis and matching. The current tab keeps results in memory. Refreshing clears them. OCR uses Tesseract through pipes. The app does not save submitted content or train on it. The earlier prototype's pre-existing browser data is not read or deleted. Clipboard contents remain under the user's control.

Browser tools transfer selected content by message. The bookmark may open a new tab with a new library. The extension uses an existing Policy Lookup tab when available. Some pages restrict browser scripts. Select one case before invoking a tool.

## Verify locally

Use Python 3.12 and Tesseract with English data. Install ml/requirements.txt in an isolated environment. Run npm --prefix web ci and npm run build to create web/out. Start with python ml/desk.py and open http://localhost:3000. Run python -m unittest discover -s ml and node tests/lookup-live.js with the server running. The sample policies are fictional. Use actual reviewed policies before responding to customers.
