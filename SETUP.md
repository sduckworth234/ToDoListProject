# To Do App — Setup Guide

## 1. Run the local web server

Open a terminal in this folder and run:

```
python -m http.server 8000
```

Then open: http://localhost:8000

---

## 2. Connect Claude Desktop (MCP)

Find your Claude Desktop config file:
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **Mac:**     `~/Library/Application Support/Claude/claude_desktop_config.json`

Add this to the config (replace the path with your actual path):

```json
{
  "mcpServers": {
    "todo": {
      "command": "python",
      "args": [
        "C:\\Users\\SDuckworth\\OneDrive - Quantium\\Duckworth\\todo-app\\server.py"
      ]
    }
  }
}
```

**Restart Claude Desktop** after saving.

---

## 3. Use Claude Desktop to manage tasks

You can now say things like:

- "List all my tasks"
- "Add a task: Review Q3 report, due 2026-03-05, category Work"
- "Move task [id] to in progress"
- "Delete task [id]"

Changes will appear in your browser within 5 seconds (auto-refresh).

---

## How it works

```
Claude Desktop
     │  MCP (stdio)
     ▼
server.py  ──reads/writes──▶  tasks.json
                                  ▲
                         index.html polls every 5s
```
