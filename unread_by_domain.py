#!/usr/bin/env python3
# do not modify this section it makes it run itself in its own venv
import os
import sys
from pathlib import Path
VENV_DIR = ".venv"
SCRIPT_DIR = Path(__file__).resolve().parent
VENV_PYTHON = SCRIPT_DIR / VENV_DIR / "bin" / "python"

# Detect if already inside this venv
if Path(sys.prefix).resolve() != (SCRIPT_DIR / VENV_DIR).resolve():
    if not VENV_PYTHON.exists():
        sys.stderr.write(f"Virtualenv not found at {VENV_PYTHON}\n")
        sys.exit(1)

    os.execv(
        str(VENV_PYTHON),
        [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
    )

os.chdir(SCRIPT_DIR)
# the rest of your Python script below
import argparse
import json
from collections import Counter
from email.utils import parseaddr
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from publicsuffix2 import get_sld

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def load_credentials(creds_path: Path, token_path: Path) -> Credentials:
    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json())
        return creds

    if creds and creds.valid:
        return creds

    flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    token_path.write_text(creds.to_json())
    return creds


def iter_unread_message_ids(service, user_id: str, max_messages: int | None, query: str):
    fetched = 0
    page_token = None
    while True:
        max_results = 100
        if max_messages is not None:
            remaining = max_messages - fetched
            if remaining <= 0:
                return
            max_results = min(max_results, remaining)

        resp = (
            service.users()
            .messages()
            .list(userId=user_id, q=query, maxResults=max_results, pageToken=page_token)
            .execute()
        )
        msgs = resp.get("messages", [])
        for msg in msgs:
            yield msg["id"]
            fetched += 1
            if max_messages is not None and fetched >= max_messages:
                return

        page_token = resp.get("nextPageToken")
        if not page_token:
            return


def extract_domain(from_header: str) -> str:
    _, email_addr = parseaddr(from_header or "")
    if "@" not in email_addr:
        return "(unknown)"
    domain = email_addr.split("@", 1)[1].strip().lower()
    if not domain:
        return "(unknown)"

    registrable = get_sld(domain)
    return registrable or domain


def fetch_counts(service, user_id: str, max_messages: int | None, query: str) -> Counter:
    counts = Counter()
    for msg_id in iter_unread_message_ids(service, user_id, max_messages, query):
        msg = (
            service.users()
            .messages()
            .get(userId=user_id, id=msg_id, format="metadata", metadataHeaders=["From"])
            .execute()
        )
        headers = msg.get("payload", {}).get("headers", [])
        from_header = ""
        for h in headers:
            if h.get("name", "").lower() == "from":
                from_header = h.get("value", "")
                break
        domain = extract_domain(from_header)
        counts[domain] += 1
    return counts


def print_table(counts: Counter, show_total: bool):
    rows = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    if not rows:
        print("No unread messages found.")
        return

    width_domain = max(len("Domain"), max(len(d) for d, _ in rows))
    width_count = max(len("Count"), max(len(str(c)) for _, c in rows))

    print(f"{'Domain'.ljust(width_domain)}  {'Count'.rjust(width_count)}")
    print(f"{'-' * width_domain}  {'-' * width_count}")
    for domain, count in rows:
        print(f"{domain.ljust(width_domain)}  {str(count).rjust(width_count)}")
    if show_total:
        total = sum(counts.values())
        print(f"{'-' * width_domain}  {'-' * width_count}")
        print(f"{'Total'.ljust(width_domain)}  {str(total).rjust(width_count)}")


def main():
    parser = argparse.ArgumentParser(description="Group unread Gmail by domain.")
    parser.add_argument("--max-messages", type=int, default=None, help="Limit unread messages processed")
    parser.add_argument("--json", dest="json_path", default=None, help="Write JSON output to file")
    parser.add_argument("--all", action="store_true", help="Search all mail instead of only inbox")
    parser.add_argument("--total", action="store_true", help="Show total unread count at the end")
    parser.add_argument("--credentials", default="credentials.json", help="OAuth client JSON path")
    parser.add_argument("--token", default="token.json", help="Token cache path")

    args = parser.parse_args()
    creds_path = Path(args.credentials)
    token_path = Path(args.token)

    if not creds_path.exists():
        raise SystemExit(f"Missing credentials file: {creds_path}")

    creds = load_credentials(creds_path, token_path)
    service = build("gmail", "v1", credentials=creds)

    query = "is:unread" if args.all else "is:unread in:inbox"
    counts = fetch_counts(service, "me", args.max_messages, query)
    print_table(counts, args.total)

    if args.json_path:
        data = {"total_unread": sum(counts.values()), "by_domain": dict(counts)}
        Path(args.json_path).write_text(json.dumps(data, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
