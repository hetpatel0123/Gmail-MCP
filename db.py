"""SQLite storage for Gmail OAuth tokens."""
import sqlite3
import json
import os
from pathlib import Path
from datetime import datetime
from cryptography.fernet import Fernet

DB_PATH = Path.home() / ".gmail-mcp-tokens.db"
KEY_PATH = Path.home() / ".gmail-mcp-token-key"
ENCRYPTED_PREFIX = "enc:v1:"

def _ensure_private_file(path):
    if os.name != "nt":
        path.chmod(0o600)

def _get_cipher():
    if not KEY_PATH.exists():
        KEY_PATH.write_bytes(Fernet.generate_key())
        _ensure_private_file(KEY_PATH)
    return Fernet(KEY_PATH.read_bytes())

def _encrypt(value):
    if value is None or value.startswith(ENCRYPTED_PREFIX):
        return value
    token = _get_cipher().encrypt(value.encode("utf-8")).decode("utf-8")
    return ENCRYPTED_PREFIX + token

def _decrypt(value):
    if value is None or not value.startswith(ENCRYPTED_PREFIX):
        return value
    token = value[len(ENCRYPTED_PREFIX):].encode("utf-8")
    return _get_cipher().decrypt(token).decode("utf-8")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            email TEXT PRIMARY KEY,
            access_token TEXT NOT NULL,
            refresh_token TEXT NOT NULL,
            token_expiry TEXT,
            scopes TEXT
        )
    """)
    conn.commit()
    return conn

def migrate_plaintext_tokens():
    conn = get_connection()
    rows = conn.execute("SELECT email, access_token, refresh_token FROM accounts").fetchall()
    for email, access_token, refresh_token in rows:
        encrypted_access = _encrypt(access_token)
        encrypted_refresh = _encrypt(refresh_token)
        if encrypted_access != access_token or encrypted_refresh != refresh_token:
            conn.execute(
                "UPDATE accounts SET access_token = ?, refresh_token = ? WHERE email = ?",
                (encrypted_access, encrypted_refresh, email),
            )
    conn.commit()
    conn.close()

def save_tokens(email, access_token, refresh_token, expiry=None, scopes=None):
    conn = get_connection()
    expiry_str = expiry.isoformat() if expiry else None
    scopes_str = json.dumps(scopes) if scopes else None
    conn.execute("""
        INSERT OR REPLACE INTO accounts (email, access_token, refresh_token, token_expiry, scopes)
        VALUES (?, ?, ?, ?, ?)
    """, (email, _encrypt(access_token), _encrypt(refresh_token), expiry_str, scopes_str))
    conn.commit()
    conn.close()

def get_tokens(email):
    migrate_plaintext_tokens()
    conn = get_connection()
    cursor = conn.execute(
        "SELECT access_token, refresh_token, token_expiry, scopes FROM accounts WHERE email = ?",
        (email,)
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "access_token": _decrypt(row[0]),
        "refresh_token": _decrypt(row[1]),
        "expiry": datetime.fromisoformat(row[2]) if row[2] else None,
        "scopes": json.loads(row[3]) if row[3] else None
    }

def list_accounts():
    migrate_plaintext_tokens()
    conn = get_connection()
    cursor = conn.execute("SELECT email FROM accounts")
    accounts = [row[0] for row in cursor.fetchall()]
    conn.close()
    return accounts

def remove_account(email):
    conn = get_connection()
    cursor = conn.execute("DELETE FROM accounts WHERE email = ?", (email,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted
