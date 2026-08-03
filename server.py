"""Gmail MCP Server - Multi-account Gmail access for Claude."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from mcp.server.fastmcp import FastMCP
import db, auth, gmail_client

mcp = FastMCP("gmail-multi")

REPORT_CATEGORIES = {
    "interviews": '{interview "meeting invitation" "schedule a call" availability calendar}',
    "vendor_replies": '{vendor supplier recruiter "client requirement" "job requirement"}',
    "tests": '{test assessment assignment "coding challenge" "technical screening"}',
    "screenings": '{screening prescreen "pre-screen" "phone screen" "initial call"}',
    "project_replies": '{project contract opportunity requirement "next step"}',
    "rejections": '{unfortunately rejected "not moving forward" "not selected"}',
    "urgent_followups": '{urgent ASAP "as soon as possible" follow-up "follow up"}',
}

def _account_list(accounts):
    if not accounts or accounts.lower() == "all":
        return db.list_accounts()
    return [account.strip() for account in accounts.split(",") if account.strip()]

def _format_messages(messages):
    if not messages:
        return "No emails found."

    result = f"Found {len(messages)} emails:\n\n"
    for msg in messages:
        result += (
            f"Account: {msg.get('account', '')}\n"
            f"ID: {msg['id']}\n"
            f"Thread: {msg.get('thread_id', '')}\n"
            f"Subject: {msg['subject']}\n"
            f"From: {msg['from']}\n"
            f"Date: {msg['date']}\n"
            f"Preview: {msg['snippet']}...\n" + "-"*40 + "\n"
        )
    return result

def _search_one_account(account, query, max_results):
    creds = auth.get_credentials(account)
    if not creds:
        return [], f"Account {account} not authenticated."
    messages = gmail_client.search_messages(creds, query, max_results)
    for message in messages:
        message["account"] = account
    return messages, None

@mcp.tool()
def list_accounts() -> str:
    """List all authenticated Gmail accounts."""
    accounts = db.list_accounts()
    if not accounts:
        return "No accounts authenticated. Use add_account() to add one."
    return "Authenticated accounts:\n" + "\n".join(f"- {a}" for a in accounts)

@mcp.tool()
def add_account(email: str) -> str:
    """Add and authenticate a new Gmail account. Opens browser for Google sign-in."""
    try:
        auth.authenticate_account(email)
        return f"Successfully authenticated {email}"
    except Exception as e:
        return f"Authentication failed: {str(e)}"

@mcp.tool()
def remove_account(email: str) -> str:
    """Remove an authenticated account."""
    if db.remove_account(email):
        return f"Removed {email}"
    return f"Account {email} not found"

@mcp.tool()
def search_emails(account: str, query: str, max_results: int = 50) -> str:
    """Search emails in a Gmail account. Use Gmail search syntax like 'is:unread', 'from:someone@example.com'."""
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated. Use add_account() first."
    try:
        messages = gmail_client.search_messages(creds, query, max_results)
        if not messages:
            return f"No emails found matching: {query}"
        for message in messages:
            message["account"] = account
        return _format_messages(messages)
    except Exception as e:
        return f"Error searching emails: {str(e)}"

@mcp.tool()
def search_all_accounts(query: str, accounts: str = "all", max_results_per_account: int = 50) -> str:
    """Search emails across all or selected accounts. accounts can be 'all' or comma-separated emails."""
    selected_accounts = _account_list(accounts)
    if not selected_accounts:
        return "No accounts authenticated. Use add_account() first."

    all_messages = []
    errors = {}
    for account in selected_accounts:
        try:
            messages, error = _search_one_account(account, query, max_results_per_account)
            if error:
                errors[account] = error
            all_messages.extend(messages)
        except Exception as e:
            errors[account] = str(e)

    return json.dumps({
        "query": query,
        "accounts_checked": selected_accounts,
        "total_found": len(all_messages),
        "errors": errors,
        "messages": all_messages,
    }, indent=2)

@mcp.tool()
def account_health(accounts: str = "all") -> str:
    """Check which authenticated Gmail accounts are usable with the current OAuth client."""
    selected_accounts = _account_list(accounts)
    if not selected_accounts:
        return "No accounts authenticated. Use add_account() first."

    results = []
    for account in selected_accounts:
        try:
            creds = auth.get_credentials(account)
            if not creds:
                results.append({"account": account, "status": "missing_credentials"})
                continue
            actual_email = gmail_client.get_profile_email(creds)
            results.append({
                "account": account,
                "status": "ok" if actual_email.lower() == account.lower() else "email_mismatch",
                "actual_email": actual_email,
            })
        except Exception as e:
            results.append({"account": account, "status": "error", "error": str(e)})

    return json.dumps({"accounts": results}, indent=2)

@mcp.tool()
def weekly_pipeline_report(days: int = 7, accounts: str = "all", max_results_per_category_account: int = 50) -> str:
    """Owner report across Gmail accounts for interviews, vendor replies, tests, screenings, replies, and follow-ups."""
    selected_accounts = _account_list(accounts)
    if not selected_accounts:
        return "No accounts authenticated. Use add_account() first."

    days = max(1, min(int(days), 30))
    max_results = max(1, min(int(max_results_per_category_account), 200))
    report = {
        "period": f"newer_than:{days}d",
        "accounts_checked": selected_accounts,
        "summary": {},
        "categories": {},
        "errors": {},
    }

    for category, category_query in REPORT_CATEGORIES.items():
        query = f"{category_query} newer_than:{days}d"
        category_messages = []
        seen = set()

        for account in selected_accounts:
            try:
                messages, error = _search_one_account(account, query, max_results)
                if error:
                    report["errors"].setdefault(account, []).append(error)
                    continue
                for message in messages:
                    key = (message.get("account"), message.get("id"))
                    if key in seen:
                        continue
                    seen.add(key)
                    category_messages.append(message)
            except Exception as e:
                report["errors"].setdefault(account, []).append(f"{category}: {e}")

        report["summary"][category] = len(category_messages)
        report["categories"][category] = {
            "query": query,
            "count": len(category_messages),
            "messages": category_messages,
        }

    report["owner_summary"] = (
        f"Checked {len(selected_accounts)} account(s) for the last {days} day(s). "
        + ", ".join(f"{name}: {count}" for name, count in report["summary"].items())
        + "."
    )
    return json.dumps(report, indent=2)

@mcp.tool()
def read_email(account: str, message_id: str) -> str:
    """Read the full content of an email by its ID."""
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated. Use add_account() first."
    try:
        msg = gmail_client.get_message(creds, message_id)
        result = f"Subject: {msg['subject']}\nFrom: {msg['from']}\nTo: {msg['to']}\n"
        if msg['cc']: result += f"CC: {msg['cc']}\n"
        result += f"Date: {msg['date']}\nLabels: {', '.join(msg['labels'])}\n\n--- Body ---\n\n{msg['body']}"
        return result
    except Exception as e:
        return f"Error reading email: {str(e)}"

@mcp.tool()
def send_email(account: str, to: str, subject: str, body: str, cc: str = "", bcc: str = "") -> str:
    """Send an email from a Gmail account."""
    if not auth.write_tools_enabled():
        return "Write tools are disabled. Set GMAIL_MCP_ENABLE_WRITE_TOOLS=true in .env and re-authenticate if you need sending."
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated. Use add_account() first."
    try:
        result = gmail_client.send_message(creds, to, subject, body, cc, bcc)
        return f"Email sent successfully! Message ID: {result['id']}"
    except Exception as e:
        return f"Error sending email: {str(e)}"

@mcp.tool()
def get_labels(account: str) -> str:
    """Get all labels/folders for a Gmail account."""
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated. Use add_account() first."
    try:
        labels = gmail_client.get_labels(creds)
        return "Labels:\n" + "\n".join(f"- {l['name']} (ID: {l['id']})" for l in labels)
    except Exception as e:
        return f"Error getting labels: {str(e)}"

@mcp.tool()
def archive_email(account: str, message_id: str) -> str:
    """Archive an email (remove from inbox)."""
    if not auth.write_tools_enabled():
        return "Write tools are disabled. Set GMAIL_MCP_ENABLE_WRITE_TOOLS=true in .env and re-authenticate if you need archive/modify actions."
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated. Use add_account() first."
    try:
        gmail_client.modify_labels(creds, message_id, remove_labels=["INBOX"])
        return f"Email {message_id} archived."
    except Exception as e:
        return f"Error archiving email: {str(e)}"

@mcp.tool()
def mark_as_read(account: str, message_id: str) -> str:
    """Mark an email as read."""
    if not auth.write_tools_enabled():
        return "Write tools are disabled. Set GMAIL_MCP_ENABLE_WRITE_TOOLS=true in .env and re-authenticate if you need archive/modify actions."
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated."
    try:
        gmail_client.modify_labels(creds, message_id, remove_labels=["UNREAD"])
        return f"Email {message_id} marked as read."
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
def mark_as_unread(account: str, message_id: str) -> str:
    """Mark an email as unread."""
    if not auth.write_tools_enabled():
        return "Write tools are disabled. Set GMAIL_MCP_ENABLE_WRITE_TOOLS=true in .env and re-authenticate if you need archive/modify actions."
    creds = auth.get_credentials(account)
    if not creds:
        return f"Account {account} not authenticated."
    try:
        gmail_client.modify_labels(creds, message_id, add_labels=["UNREAD"])
        return f"Email {message_id} marked as unread."
    except Exception as e:
        return f"Error: {str(e)}"

def main():
    mcp.run()

if __name__ == "__main__":
    main()
    
