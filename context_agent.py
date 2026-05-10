import argparse
import http.server
import socketserver
import json
import threading
import sys
import os
import urllib.request
import urllib.parse
import base64

# Mock data simulating a small fast LLM analyzing PRs and Slack threads
# Used as fallback if API credentials are not provided
MOCK_DATABASE = {
    "ENG-101": {
        "Current Blocker": "Waiting on @Sarah for API key validation",
        "Last Technical Decision": "Decided to use a modular architecture instead of a monolith in Slack thread #dev-backend",
        "Code Drift": "The PR has 4 failing tests not mentioned in the ticket"
    },
    "JIRA-123": {
        "Current Blocker": "Database migration is locked in staging",
        "Last Technical Decision": "Using Redis for caching instead of Memcached, discussed in PR #405",
        "Code Drift": "Added a new undocumented dependency 'requests' to requirements.txt"
    }
}

def fetch_jira_ticket(ticket_id):
    jira_url = os.environ.get("JIRA_URL")
    jira_email = os.environ.get("JIRA_EMAIL")
    jira_api_token = os.environ.get("JIRA_API_TOKEN")

    if not (jira_url and jira_email and jira_api_token):
        return None

    url = f"{jira_url.rstrip('/')}/rest/api/2/issue/{ticket_id}"
    req = urllib.request.Request(url)
    auth_str = f"{jira_email}:{jira_api_token}"
    b64_auth_str = base64.b64encode(auth_str.encode()).decode()
    req.add_header("Authorization", f"Basic {b64_auth_str}")

    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            return {
                "summary": data.get("fields", {}).get("summary", ""),
                "description": data.get("fields", {}).get("description", "")
            }
    except Exception as e:
        print(f"Error fetching Jira ticket: {e}", file=sys.stderr)
        return None

def fetch_github_pr(ticket_id):
    github_token = os.environ.get("GITHUB_TOKEN")
    if not github_token:
        return None

    # Normally we would search for PRs mentioning the ticket_id
    url = f"https://api.github.com/search/issues?q={ticket_id}+type:pr"
    req = urllib.request.Request(url)
    req.add_header("Authorization", f"token {github_token}")
    req.add_header("Accept", "application/vnd.github.v3+json")

    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            items = data.get("items", [])
            if items:
                # Return context from the first matching PR
                return {
                    "title": items[0].get("title", ""),
                    "body": items[0].get("body", ""),
                    "state": items[0].get("state", "")
                }
            return None
    except Exception as e:
        print(f"Error fetching GitHub PR: {e}", file=sys.stderr)
        return None

def fetch_slack_threads(ticket_id):
    slack_token = os.environ.get("SLACK_BOT_TOKEN")
    if not slack_token:
        return None

    url = f"https://slack.com/api/search.messages?query={ticket_id}"
    req = urllib.request.Request(url)
    req.add_header("Authorization", f"Bearer {slack_token}")

    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            messages = data.get("messages", {}).get("matches", [])
            if messages:
                # Compile matching messages
                return " | ".join([m.get("text", "") for m in messages[:3]])
            return None
    except Exception as e:
        print(f"Error fetching Slack threads: {e}", file=sys.stderr)
        return None

def generate_llm_brief(ticket_context):
    openai_api_key = os.environ.get("OPENAI_API_KEY")
    if not openai_api_key:
        return None

    prompt = f"""
Analyze the following context for a Jira ticket and provide a three-sentence brief.
Context: {json.dumps(ticket_context)}

Format the output strictly as a JSON object with exactly these three keys:
- "Current Blocker"
- "Last Technical Decision"
- "Code Drift"
    """

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {openai_api_key}"
    }
    payload = {
        "model": "gpt-3.5-turbo",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2
    }

    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)
    except Exception as e:
        print(f"Error communicating with OpenAI: {e}", file=sys.stderr)
        return None

def generate_brief(ticket_id):
    """
    Simulates the agent analyzing a ticket and returning a brief.
    Returns a dictionary with the State of the Union or an error message.
    """
    ticket_id = ticket_id.upper()

    # Try fetching real data
    jira_data = fetch_jira_ticket(ticket_id)
    github_data = fetch_github_pr(ticket_id)
    slack_data = fetch_slack_threads(ticket_id)

    # If any API keys are provided and data is fetched, try generating an LLM brief
    if os.environ.get("OPENAI_API_KEY") and (jira_data or github_data or slack_data):
        context = {
            "ticket_id": ticket_id,
            "jira": jira_data,
            "github": github_data,
            "slack": slack_data
        }
        llm_brief = generate_llm_brief(context)
        if llm_brief:
            return llm_brief

    # Fallback to mock data if APIs fail or credentials are not provided
    if ticket_id in MOCK_DATABASE:
        return MOCK_DATABASE[ticket_id]
    else:
        return {
            "Current Blocker": f"Waiting on design sign-off for {ticket_id}",
            "Last Technical Decision": "Proceeding with standard UI components",
            "Code Drift": "No open PRs found for this ticket."
        }

def format_brief_cli(ticket_id, brief):
    print(f"--- State of the Union for {ticket_id} ---")
    for key, value in brief.items():
        print(f"{key}: {value}")
    print("-" * 40)

class ContextAgentAPIHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed_path = urllib.parse.urlparse(self.path)
        if parsed_path.path == "/api/context":
            query_params = urllib.parse.parse_qs(parsed_path.query)
            if "ticket" in query_params:
                ticket_id = query_params["ticket"][0]
                brief = generate_brief(ticket_id)
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({ticket_id: brief}).encode('utf-8'))
            else:
                self.send_response(400)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Missing 'ticket' parameter"}).encode('utf-8'))
        else:
            self.send_response(404)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Not Found"}).encode('utf-8'))

def run_server(port=8080):
    # Bind only to 127.0.0.1 to address security concerns for local use
    with socketserver.TCPServer(("127.0.0.1", port), ContextAgentAPIHandler) as httpd:
        print(f"Context-Agent local API running on 127.0.0.1:{port}...")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server.")
            httpd.shutdown()

def main():
    parser = argparse.ArgumentParser(description="The Context-Agent for Jira: An Agentic Context Layer")
    parser.add_argument("ticket_id", nargs="?", help="Jira Ticket ID (e.g., JIRA-123) to analyze")
    parser.add_argument("--serve", action="store_true", help="Run as a local API server for IDE integration")
    parser.add_argument("--port", type=int, default=8080, help="Port to run the API server on")

    args = parser.parse_args()

    if args.serve:
        run_server(args.port)
    elif args.ticket_id:
        brief = generate_brief(args.ticket_id)
        format_brief_cli(args.ticket_id, brief)
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
