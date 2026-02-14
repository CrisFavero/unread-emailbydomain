# Unread Gmail by Domain

Small CLI that finds unread Gmail messages and groups them by registrable domain (eTLD+1), so subdomains collapse into the parent domain (e.g., `a.b.example.co.uk` -> `example.co.uk`).

## Requirements

- Python 3.10+ recommended
- A Google Cloud project with the Gmail API enabled
- OAuth **Desktop app** client credentials (`credentials.json`) in this directory

Google’s Gmail API requires an OAuth client ID for a desktop app and a downloaded client secret JSON file; you place it as `credentials.json` next to the script.

## Setup

### Google Cloud Project + OAuth Client

1. In the Google Cloud console, create a new project (or select an existing one).
2. Enable the Gmail API: `APIs & Services` → `Library` → search for `Gmail API` → `Enable`.
3. Configure the OAuth consent screen (first-time only):
   - `Google Auth platform` → `Branding` → set an app name and save.
   - `Google Auth platform` → `Audience` → choose `Internal` if you’re on Google Workspace; otherwise choose `External` and add your Gmail account as a test user.
4. Create a Desktop OAuth client:
   - `Google Auth platform` → `Clients` → `Create Client` → Application type `Desktop app`.
5. Download the JSON for that client and save it as `credentials.json` in this directory.

### Python Setup

1. Create a virtualenv and install deps:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Usage

```bash
python unread_by_domain.py
```

Optional flags:

- `--max-messages N` limit how many unread messages are processed
- `--json out.json` also write JSON output to a file
- `--all` search all mail (default is only inbox)

## Notes

- The script uses Gmail search `is:unread` and reads only the `From` header for each message. 
- Domain parsing uses the Public Suffix List to accurately derive the registrable domain (handles `co.uk`, etc.). 

## Security

`credentials.json` and the generated `token.json` are ignored by git.
