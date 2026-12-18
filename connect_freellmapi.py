"""Validate the FreeLLMAPI unified key on a private terminal and store it in .env."""
import getpass
import os
import re
import sys
import tempfile
from relay.config import Config
from relay.gateway import Gateway


def save_key(root, name, key):
    path = root/".env"
    if path.is_symlink():
        raise ValueError("Refusing to replace a symlinked .env")
    if not re.fullmatch("[A-Za-z_][A-Za-z_0-9]*", name):
        raise ValueError("Invalid key variable name")
    if not key or any(c.isspace() for c in key):
        raise ValueError("Enter a single unified key")
    lines = path.read_text("utf-8-sig").splitlines() if path.exists() else []
    lines = [line for line in lines if line.partition("=")[0].strip()!=name]
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=root/"data", delete=False) as f:
        f.write("\n".join(lines+[name+"="+key])+"\n")
    try:
        os.replace(f.name,path)
    finally:
        if os.path.exists(f.name):
            os.unlink(f.name)


def main():
    c = Config()
    name = c.gateway_key_env
    print("FreeLLMAPI gateway:",c.gateway_base)
    if name in os.environ:
        print("Checking the existing environment variable. No file changes.")
    else:
        if not sys.stdin.isatty():
            raise SystemExit("Run this setup in a private interactive terminal.")
        c.gateway_key = getpass.getpass("Unified key from the FreeLLMAPI Keys page (hidden): ").strip()
    models = Gateway(c).discover()
    if name not in os.environ:
        save_key(c.root,name,c.gateway_key)
        print("Saved to .env. Restart Relay to use the new key.")
    print("Gateway responded.",len(models),"ready models and profiles.")
    if not models:
        print("Connect a provider on the gateway's Keys page and check its quotas.")


if __name__=="__main__":
    try:
        main()
    except ValueError as e:
        raise SystemExit(str(e)) from None
