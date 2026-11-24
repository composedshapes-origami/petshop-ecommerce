"""Call one of the backend's job endpoints from a Render Cron Job (D34, D36, R25).

Render's free plan has no background worker, so cron jobs POST
`/api/v1/jobs/<name>` on the backend's public https URL with JOBS_SECRET. The
private network can't be used: the backend sends plain-http requests a 308
to https (D39).

    python deploy/render/run_job.py data-retention

Env: BACKEND_URL (https://<backend>.onrender.com), JOBS_SECRET (copied from the
backend by render.yaml). Standard library only, so the cron needs no build.
Exits non-zero on failure, so Render marks the run failed and can alert.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

ATTEMPTS = 3
WAIT_SECONDS = 30


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].replace("-", "").isalnum():
        print("usage: run_job.py <job-name>", file=sys.stderr)
        return 2
    base = os.environ.get("BACKEND_URL", "").rstrip("/")
    secret = os.environ.get("JOBS_SECRET", "")
    if not base.startswith("https://") or not secret:
        print("BACKEND_URL (https) and JOBS_SECRET must be set", file=sys.stderr)
        return 2
    url = f"{base}/api/v1/jobs/{sys.argv[1]}"
    for attempt in range(1, ATTEMPTS + 1):
        request = urllib.request.Request(  # noqa: S310 (https only, checked above)
            url, method="POST", headers={"Authorization": f"Bearer {secret}"}
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                body = json.loads(response.read() or b"null")
                print(f"{sys.argv[1]}: {json.dumps(body)}")
                return 0
        except urllib.error.HTTPError as exc:
            print(f"attempt {attempt}: HTTP {exc.code} {exc.read()[:300]!r}", file=sys.stderr)
            if exc.code in (401, 403, 404, 422):
                return 1  # won't fix itself by retrying
        except (urllib.error.URLError, TimeoutError) as exc:
            print(f"attempt {attempt}: {exc}", file=sys.stderr)
        if attempt < ATTEMPTS:
            time.sleep(WAIT_SECONDS)
    return 1


if __name__ == "__main__":
    sys.exit(main())
