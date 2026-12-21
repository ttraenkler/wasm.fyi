# Contributor CI submissions

Contributors apply through Glorp's [CI submission access issue form](https://github.com/wasm-fyi/glorp/issues/new?template=ci-submission.yml) and use its [copy-paste workflow](https://github.com/wasm-fyi/glorp/blob/main/docs/CI-SUBMISSIONS.md).

The reusable workflow uploads only when called with `publish: wasm.fyi`. The default `publish: none` keeps the signed report in GitHub Actions artifacts and does not require allowlist approval.

In the [dashboard](https://wasm.fyi/dashboard), enter the applicant's public GitHub repository in **CI submission allowlist** and choose **Approve**. Check that the requester maintains the repository before granting access. Each entry is scoped to the repository name and immutable GitHub repository ID. **Revoke** blocks new uploads. Previously issued receipts remain accessible.

## Enable intake

Install GitHub CLI with `gh attestation verify` on the service's PATH. Generate a trust root from a trusted administrator session and install it where the server can read it.

```sh
gh attestation trusted-root > trusted_root.jsonl
```

Set these environment variables on the wasm.fyi service and restart it with the new release. The dashboard must be configured.

```sh
WASMFYI_CI_RESULTS_DIR=/var/lib/wasmfyi-ci-results
WASMFYI_CI_TRUSTED_ROOT=/etc/wasmfyi/trusted_root.jsonl
```

Create a service-owned storage directory outside the website and benchmark dataset directories. Keep the trust root administrator-controlled and refresh it as GitHub's trust materials rotate. Route `/api/v1/ci-results` to the Go service with a request limit of at least 16 MiB and an upstream timeout of at least 90 seconds. Intake stays disabled until the results directory is configured.

A verified upload returns a SHA-256 receipt URL. Uploading the same signed report again gets the same URL. The receipt endpoint returns the exact signed report bytes (base64) and the detached bundle. Receipt storage is capped at 2 GiB per service directory. Contributor reports are stored separately from the official benchmark dataset.
