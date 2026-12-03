# TMview Live Data Bridge

A Python API that retrieves trademark search results from TMview and serves them through AWS API Gateway and AWS Lambda.

## API Endpoints

### `GET /search?q=<term>&page=<n>`

Searches TMview for a trademark. The `q` parameter is required and `page` is optional (default: `1`). The API returns the total number of matches, up to 30 records per page, the proxy exit IP, and the fetch time.

Example:

```text
/search?q=nike&page=1
```

Each result includes the trademark name, office, status, application number, NICE classes, applicant, application date, ST13 identifier, and source URL.

### `GET /health`

Checks the service and returns the outbound proxy IP.

Example response:

```json
{
  "status": "ok",
  "egress_ip": "YOUR_PROXY_EXIT_IP"
}
```

## How It Works

The service sends a POST request to TMview's search API for each search request. It formats the returned trademark records and sends them back as JSON. Outbound requests use the configured proxy list.

The application has three main modules:

- `app.py` – handles API requests and responses.
- `tmview.py` – sends search requests to TMview and formats the results.
- `proxy.py` – loads proxy settings and checks the proxy exit IP.

## Configuration

The deployed Lambda function reads its proxy list from AWS Systems Manager Parameter Store.

Create a `SecureString` parameter named `tmview-proxies` in the same AWS region as the Lambda function. Add the proxy entries in the format supported by `proxy.py`. Do not commit proxy credentials or AWS keys to this repository.

For local testing, configure the `PROXY_LIST` environment variable as described in `.env.example`.

## Build and Deploy

Requirements: Python 3.12, AWS CLI, and AWS SAM CLI.

From the project directory, run:

```powershell
sam build
sam deploy --guided --config-file samconfig.toml
```

The current SAM configuration deploys the stack `tmview-live-bridge` in `ap-south-1`.

To view the API Gateway URL:

```powershell
aws cloudformation describe-stacks --stack-name tmview-live-bridge --region ap-south-1 --query "Stacks[0].Outputs" --output table
```

## Project Structure

```text
.
├── scripts/       # Local testing and proxy checks
├── src/
│   ├── app.py
│   ├── tmview.py
│   ├── proxy.py
│   └── requirements.txt
├── .env.example
├── .gitignore
├── samconfig.toml
└── template.yaml
```

## Notes

- Search results are fetched live; trademark results are not stored as fixtures.
- TMview or the proxy provider may be unavailable or apply rate limits. Keep requests low and respect TMview's usage limits.
- Proxy selection is randomized, but consecutive requests may use the same exit IP.
- Some non-Latin applicant names appeared incorrectly encoded during testing and may need further investigation.
