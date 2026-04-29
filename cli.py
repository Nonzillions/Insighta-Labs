import requests
import click
import json
import os

BASE_URL = "https://nonzillions.pythonanywhere.com"
CRED_FILE = os.path.expanduser("~/.insighta/credentials.json")


def save_tokens(data):
    os.makedirs(os.path.dirname(CRED_FILE), exist_ok=True)
    with open(CRED_FILE, "w") as f:
        json.dump(data, f)


def load_tokens():
    if not os.path.exists(CRED_FILE):
        return None
    return json.load(open(CRED_FILE))


@click.group()
def cli():
    pass


@cli.command()
def login():
    print("Open this URL in your browser:")
    print(f"{BASE_URL}/auth/github")


@cli.command()
def whoami():
    tokens = load_tokens()
    if not tokens:
        print("Not logged in")
        return
    print("Logged in with token")


@cli.command()
def profiles():
    tokens = load_tokens()

    if not tokens:
        print("Login first")
        return

    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "X-API-Version": "1"
    }

    res = requests.get(f"{BASE_URL}/api/v1/profiles", headers=headers)
    print(json.dumps(res.json(), indent=2))


if __name__ == "__main__":
    cli()