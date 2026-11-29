# Gmail MCP Server

Multi-account Gmail MCP server with OAuth authentication and Gmail tools.

## Quick Start

1. Install dependencies:
```bash
uv sync
```

2. Create local environment file:
```bash
cp .env.example .env
```
On Windows PowerShell:
```powershell
Copy-Item .env.example .env
```

3. Put your Google OAuth credentials in `.env`:
```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GMAIL_MCP_ENABLE_WRITE_TOOLS=false
```

4. Run the server:
```bash
uv run gmail-mcp
```

No need to run `$env:GOOGLE_CLIENT_ID=...` every time. The server auto-loads `.env`.

## First-Time Account Setup

Authenticate one or more Gmail accounts:
```bash
uv run gmail-mcp-cli add your-email@gmail.com
```

List accounts:
```bash
uv run gmail-mcp-cli list
```

Remove an account:
```bash
uv run gmail-mcp-cli remove your-email@gmail.com
```

## MCP Tools Included

- `list_accounts`
- `add_account`
- `remove_account`
- `search_emails`
- `search_all_accounts`
- `account_health`
- `weekly_pipeline_report`
- `read_email`
- `send_email`
- `get_labels`
- `archive_email`
- `mark_as_read`
- `mark_as_unread`

Write tools (`send_email`, `archive_email`, `mark_as_read`, `mark_as_unread`) are disabled by default.
Set `GMAIL_MCP_ENABLE_WRITE_TOOLS=true` in `.env` and re-authenticate accounts only if you need Claude to modify mailboxes.

## Owner Reporting

Ask Claude:

```text
Use weekly_pipeline_report for the last 7 days across all accounts. Summarize interviews, vendor replies, tests, screenings, project replies, rejections, and urgent follow-ups. Give me counts and important emails with account, sender, subject, date, and next action.
```

For a custom search across every connected Gmail:

```text
Use search_all_accounts with query 'interview newer_than:7d' across all accounts.
```

## Notes

- Token DB is stored at: `~/.gmail-mcp-tokens.db`
- OAuth tokens are encrypted before storage using a local key at `~/.gmail-mcp-token-key`
- Optional OAuth JSON fallback path: `~/.gmail-mcp-oauth.json`
- For local OAuth browser flow, running directly on your machine is easier than Docker.
