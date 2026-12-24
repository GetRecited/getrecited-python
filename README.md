# GetRecited Python SDK

The official client and command-line tool for the [GetRecited](https://getrecited.com) read API. It reads AI search visibility data from Python: how often ChatGPT, Claude, Perplexity, Gemini, and Google AI Overviews mention your brand, which sources they cite, and which AI crawlers visit your site.

- No dependencies beyond the standard library.
- Runs on Python 3.10 or later.
- Only reads. The one exception is `run_agent_readiness`, which checks your site again and saves the result.

## Install

```sh
pip install git+https://github.com/GetRecited/getrecited-python
```

The package is not on PyPI yet.

## Quick start

An administrator creates an API key in GetRecited under Settings → Developer. Keep it in an environment variable or a secret store. [Pricing](https://getrecited.com/pricing) shows which plans include API access.

```python
import os
from getrecited import GetRecited

client = GetRecited(os.environ["GETRECITED_API_KEY"])

brands = client.brands()["data"]
visibility = client.visibility(brands[0]["id"], days=30)
print(visibility["data"])
```

Use the `id` of a tracked brand as `workspace_brand_id`. Its `brand_id` is a public registry ID and is not accepted.

## Methods

| Method | Returns |
| --- | --- |
| `describe()` | The API version and the scopes of your key |
| `brands()` | Tracked brands |
| `visibility(workspace_brand_id, days=30)` | Daily visibility with confidence intervals and sample counts |
| `scans(limit=20, cursor=None)` | Recent scans, page by page |
| `sources(workspace_brand_id, days=30, limit=20)` | Domains that AI answers cite |
| `reports(limit=20)`, `report(report_id)` | Saved reports |
| `ai_crawlers(workspace_brand_id, days=30, purpose=None, bot=None, vendor=None, source=None)` | AI crawler visits from your connected logs |
| `crawler_trends(workspace_brand_id, weeks=8)` | Weekly crawler trends |
| `robots_audit(workspace_brand_id)` | What your robots.txt allows each AI crawler to do |
| `agent_readiness(workspace_brand_id)` | The last agent readiness result |
| `run_agent_readiness(workspace_brand_id)` | A new readiness check. Needs the `run:readiness` scope |
| `verify_signature(url, headers, method="GET")` | Whether a Web Bot Auth signature verifies |

## Errors

A failed request raises `GetRecitedError` with `status`, `code`, `request_id`, and `retry_after`. On a 429, wait `retry_after` seconds. The client never follows redirects, so your key cannot reach another host.

## Command line

Every command prints JSON.

```sh
export GETRECITED_API_KEY="your key"
getrecited brands
getrecited --help
```

The [JavaScript SDK](https://github.com/GetRecited/getrecited-js) installs a command with the same name, so choose one per environment.

## Related

- [API documentation](https://getrecited.com/developers) and [OpenAPI document](https://getrecited.com/openapi.json)
- [MCP servers and agent skills](https://github.com/GetRecited/getrecited-mcp)
- [Awesome AI Search Visibility](https://github.com/GetRecited/awesome-ai-search-visibility)

## License

[MIT](LICENSE)
