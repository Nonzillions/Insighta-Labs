cat > cli_simple.py << 'EOF'
#!/usr/bin/env python3
import requests
import json
import os
import sys

BASE_URL = "https://nonzillions.pythonanywhere.com"
CRED_FILE = os.path.expanduser("~/.insighta/credentials.json")

def save_tokens(access_token, refresh_token, user):
    os.makedirs(os.path.dirname(CRED_FILE), exist_ok=True)
    with open(CRED_FILE, 'w') as f:
        json.dump({'access_token': access_token, 'refresh_token': refresh_token, 'user': user}, f)

def load_tokens():
    if not os.path.exists(CRED_FILE):
        return None
    with open(CRED_FILE, 'r') as f:
        return json.load(f)

def api_request(endpoint, method='GET', data=None):
    tokens = load_tokens()
    if not tokens:
        print("❌ Not logged in. Run 'python cli_simple.py login' first")
        return None
    
    headers = {
        'Authorization': f'Bearer {tokens["access_token"]}',
        'X-API-Version': '1'
    }
    
    url = f"{BASE_URL}{endpoint}"
    if method == 'GET':
        resp = requests.get(url, headers=headers, params=data)
    else:
        resp = requests.post(url, headers=headers, json=data)
    
    if resp.status_code == 401:
        print("❌ Session expired. Please login again.")
        return None
    return resp

def login():
    print("1. Getting auth URL...")
    resp = requests.get(f"{BASE_URL}/auth/github")
    auth_url = resp.json().get('auth_url')
    print(f"\n2. Open this URL in your browser:\n{auth_url}\n")
    print("3. After authorizing, look for the 'code' in the redirect URL")
    code = input("4. Paste the code from the URL: ").strip()
    state = input("5. Paste the state from the URL: ").strip()
    
    print("\n6. Exchanging code for tokens...")
    resp = requests.post(f"{BASE_URL}/auth/github/callback", 
                        json={'code': code, 'state': state})
    
    if resp.status_code == 200:
        data = resp.json()
        save_tokens(data['access_token'], data['refresh_token'], data['user'])
        print(f"✅ Logged in as @{data['user']['username']} (Role: {data['user']['role']})")
    else:
        print(f"❌ Login failed: {resp.json().get('message')}")

def whoami():
    tokens = load_tokens()
    if tokens:
        print(f"👤 User: @{tokens['user']['username']}")
        print(f"   Role: {tokens['user']['role']}")
    else:
        print("❌ Not logged in")

def list_profiles():
    resp = api_request('/api/profiles')
    if resp and resp.status_code == 200:
        data = resp.json()
        print(f"\n📊 Profiles (Page {data['page']}/{data['total_pages']}, Total: {data['total']})")
        print("-" * 60)
        for p in data['data']:
            print(f"  {p['name']:<20} {p.get('gender', '-'):<8} {p.get('age', '-'):<6} {p.get('country_id', '-'):<8}")
        print("-" * 60)
    elif resp:
        print(f"❌ Error: {resp.json().get('message')}")

def search(query):
    resp = api_request('/api/profiles/search', params={'q': query})
    if resp and resp.status_code == 200:
        data = resp.json()
        print(f"\n🔍 Search: '{query}'")
        print(f"   Interpreted as: {data.get('interpreted_as', {})}")
        print(f"   Found: {data['total']} profiles")
        print("-" * 60)
        for p in data['data']:
            print(f"  {p['name']:<20} {p.get('gender', '-'):<8} {p.get('age', '-'):<6} {p.get('country_id', '-'):<8}")
    elif resp:
        print(f"❌ Error: {resp.json().get('message')}")

def logout():
    tokens = load_tokens()
    if tokens:
        try:
            requests.post(f"{BASE_URL}/auth/logout", json={'refresh_token': tokens['refresh_token']})
        except:
            pass
    if os.path.exists(CRED_FILE):
        os.remove(CRED_FILE)
    print("✅ Logged out")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Commands: login, whoami, list, search <query>, logout")
        sys.exit(1)
    
    cmd = sys.argv[1]
    if cmd == 'login':
        login()
    elif cmd == 'whoami':
        whoami()
    elif cmd == 'list':
        list_profiles()
    elif cmd == 'search' and len(sys.argv) > 2:
        search(' '.join(sys.argv[2:]))
    elif cmd == 'logout':
        logout()
    else:
        print(f"Unknown command: {cmd}")
EOF

# Test the simple CLI
python3.8 cli_simple.py whoami