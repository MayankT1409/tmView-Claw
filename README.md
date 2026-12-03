# TMview Live Data Bridge

A serverless Python API that retrieves live trademark search results from TMview and exposes them through AWS API Gateway and AWS Lambda.

> **Status:** Deployed and manually tested on AWS in `ap-south-1`. The `/health` endpoint returned `status: ok`; `/search?q=nike&page=1` and page 2 returned 30 records each in the tests performed on 3 December 2026. These are test observations, not an uptime guarantee.

## Features

- `GET /search?q=<term>&page=<n>` retrieves trademark data from TMview on each request.
- `GET /health` reports service status and the outbound proxy exit IP.
- Normalizes TMview records into the response fields required by the take-home brief.
- Routes outbound requests through configured HTTP proxies.
- Randomizes proxy selection per invocation and retries once with another proxy for eligible failures. It does not retry an upstream HTTP 429 response.
- Reads the deployed proxy list from AWS Systems Manager Parameter Store as a `SecureString`.
- Returns an ISO-8601 UTC fetch timestamp with search results.

## Architecture

```text
Client
  |
  v
Amazon API Gateway (HTTP API)
  |
  v
AWS Lambda (Python 3.12)
  |-- app.py       Request routing, validation, proxy retry
  |-- tmview.py    TMview request and response normalization
  |-- proxy.py     Proxy loading, session creation, egress IP lookup
  |
  v
Configured proxy --> TMview API
                 \-> api.ipify.org (egress IP check)
```

## API

Set the deployed API base URL before running the examples:

```powershell
$base = "https://YOUR_API_ID.execute-api.ap-south-1.amazonaws.com"
```

### Health check

```http
GET /health
```

Example response:

```json
{
  "status": "ok",
  "egress_ip": "YOUR_PROXY_EXIT_IP"
}
```

The egress IP is obtained by calling `https://api.ipify.org` through the same proxy session used for the request.

### Trademark search

```http
GET /search?q=nike&page=1
```

- `q`: required search term, 1–100 characters.
- `page`: optional positive page number; defaults to `1`. The implementation currently permits pages 1–100.
- TMview page size: 30 records.

Example response shape (values are illustrative):

```json
{
  "query": "nike",
  "page": 1,
  "total_results": 15990,
  "count": 30,
  "results": [
    {
      "name": "NIKE",
      "office": "CR",
      "status": "Registered",
      "application_number": "2002-000163",
      "nice_classes": [25, 35],
      "applicant": "NIKE INNOVATE C.V.",
      "application_date": "2002-01-10",
      "st13": "CR500002002000163",
      "source_url": "https://www.tmdsviewcdc/trademark/data/CR500002002000163"
    }
  ],
  "egress_ip": "YOUR_PROXY_EXIT_IP",
  "fetched_live_at": "2026-12-03T15:11:06.244788+00:00"
}
```

The `total_results`, records, and timestamp change with the live TMview response and are not fixed values. The example is only to illustrate the JSON structure.

PowerShell examples:

```powershell
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/search?q=nike&page=1"
Invoke-RestMethod "$base/search?q=nike&page=2"
```

## How the TMview integration works

The integration sends a `POST` request to:

```text
https://www.tmdn.org/tmview/api/search/results?translate=true
```

It sends a JSON body containing the requested page, page size, search criteria, search term, and requested trademark fields. The request includes JSON content headers, the TMview origin and referer, and a browser-style user agent. The implementation does not configure a login, account, or authentication bypass.

The response's `tradeMarks` entries are normalized into `name`, `office`, `status`, `application_number`, `nice_classes`, `applicant`, `application_date`, `st13`, and `source_url`.

## Configuration

### AWS deployment configuration

The SAM template is `template.yaml` and defines:

- Lambda runtime: Python 3.12
- Lambda handler: `app.handler`
- API Gateway HTTP API routes: `/search` and `/health`
- Lambda environment variable: `PROXY_PARAM_NAME`
- IAM policy: read access to the configured SSM parameter

The current `samconfig.toml` deployment settings use stack `tmview-live-bridge`, region `ap-south-1`, and parameter override `ProxyParamName="tmview-proxies"`.

### Proxy configuration in AWS

Create an AWS Systems Manager Parameter Store parameter in the same region as the stack:

- Name: `tmview-proxies`
- Type: `SecureString`
- Value: comma-separated proxy entries

The code accepts either `http://username:password@host:port` entries or `host:port:username:password` entries. Use the format supplied by your proxy provider. Do not commit real proxy credentials to source control.

### Local proxy configuration

For local execution, set `PROXY_LIST` in your local environment. `.env.example` documents the expected format, but the application code reads environment variables directly; it does not load `.env` files itself.

Example PowerShell session variable (use your own proxy value; do not commit it):

```powershell
$env:PROXY_LIST = "host:port:username:password"
```

When `PROXY_PARAM_NAME` is set, `proxy.py` loads the value from SSM with decryption. Otherwise, it uses `PROXY_LIST`.

## Run locally

Requirements:

- Python 3.12
- AWS credentials and permission to read the SSM parameter if testing with SSM
- A working proxy configuration

Install dependencies:

```powershell
py -3.12 -m pip install -r src/requirements.txt
```

The repository includes helper scripts under `scripts/` for local/proxy investigation. Review each script and provide its required environment configuration before running it. The Lambda handler is designed for API Gateway events; local helper scripts are not a substitute for deployed endpoint testing.

## Build and deploy with AWS SAM

Install and configure the AWS CLI and AWS SAM CLI. Configure credentials for an IAM identity with the permissions required to create/update the SAM CloudFormation stack, Lambda, API Gateway, IAM execution role/policies, and related deployment resources.

From the repository root (the directory containing `template.yaml`):

```powershell
sam build
sam deploy --guided --config-file samconfig.toml
```

Use the existing stack name and region in `samconfig.toml`. When prompted, confirm the deployment changeset. After deployment, retrieve the API URL with:

```powershell
aws cloudformation describe-stacks `
  --stack-name tmview-live-bridge `
  --region ap-south-1 `
  --query "Stacks[0].Outputs" `
  --output table
```

## Repository layout

```text
.
├── scripts/
│   ├── check_pool.py
│   ├── local.py
│   └── prob.py
├── src/
│   ├── app.py
│   ├── proxy.py
│   ├── requirements.txt
│   └── tmview.py
├── .env.example
├── .gitignore
├── samconfig.toml
└── template.yaml
```

Generated files such as `.aws-sam/`, Python bytecode, virtual environments, and real `.env` files should be excluded from Git. Do not commit actual proxy credentials, AWS access keys, or other secrets.

## Current limitations and follow-up work

- The proxy list is cached in the Lambda execution environment after its first load; the selected proxy is randomized for each invocation, with at most one retry on a different proxy. This is not a guarantee that every consecutive request will use a different exit IP.
- Proxy rotation evidence should be documented using observed egress IPs, while noting that repeated IPs can occur.
- TMview may rate-limit or change its response format. The current handler returns a generic `502` for upstream failures; the current outer error handler also maps an upstream `429` to `502`, even though the retry logic avoids retrying a `429`. This can be improved by explicitly preserving the upstream status.
- Some non-Latin applicant names were observed rendering with incorrect character decoding in test output. This should be investigated and corrected before treating multilingual output as fully verified.
- The service depends on TMview and the configured proxy provider being available. It uses a small bounded retry and does not cache trademark search results.

## Responsible use

Use public TMview data only, make requests conservatively, respect rate limits, and avoid unnecessary repeated testing. Do not use the service to bypass authentication or access controls. Keep proxy credentials and AWS credentials secret.
