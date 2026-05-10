1. **Update `context_agent.py` to include real integrations**
   - Add Jira API integration to fetch ticket details and comments using `JIRA_API_TOKEN` and `JIRA_URL`.
   - Add GitHub API integration to fetch PRs using `GITHUB_TOKEN`.
   - Add Slack API integration to fetch threads using `SLACK_BOT_TOKEN`.
   - Add LLM integration (e.g., OpenAI) to summarize the findings using `OPENAI_API_KEY`.
   - Keep the local API running on `127.0.0.1` instead of `""` to address security concerns.
2. **Complete pre commit steps**
   - Re-run pre commit instructions.
3. **Submit the change**
   - Submit the updated code.
