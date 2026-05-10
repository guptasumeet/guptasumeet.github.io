# The "Context-Agent" for Jira

An Agentic Context Layer for developers.

Instead of a passive sidebar that just pulls in data, Context-Agent analyzes data from linked GitHub/GitLab PRs and Slack threads to present a "State of the Union" brief for every Jira ticket.

When a developer queries a ticket, a background worker instantly generates a three-sentence brief using a fast LLM:
- **Current Blocker:** (e.g., "Waiting on @Sarah for API key validation")
- **Last Technical Decision:** (e.g., "Decided to use a modular architecture instead of a monolith in Slack thread #dev-backend")
- **Code Drift:** (e.g., "The PR has 4 failing tests not mentioned in the ticket")

## The "Agent-Ready" Edge
Designed to be accessible via CLI or a local API. By piping this context into a developer's local IDE (like Cursor or VS Code) via a Jira token, it becomes an indispensable local-first AI tool for engineering teams.

## Usage

### CLI Mode
You can easily look up the state of any Jira ticket from your terminal:

```bash
python3 context_agent.py JIRA-123
```

**Output:**
```
--- State of the Union for JIRA-123 ---
Current Blocker: Database migration is locked in staging
Last Technical Decision: Using Redis for caching instead of Memcached, discussed in PR #405
Code Drift: Added a new undocumented dependency 'requests' to requirements.txt
----------------------------------------
```

### Local API Server Mode
Run Context-Agent as a local API server so that local-first IDEs can fetch context automatically:

```bash
python3 context_agent.py --serve --port 8080
```

Fetch context for a ticket using an HTTP GET request:
```bash
curl "http://localhost:8080/api/context?ticket=ENG-101"
```
