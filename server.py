#!/usr/bin/env python3
"""
Todo MCP Server — Supabase backend  v4.0
==========================================
Status flow:
  suggested → todo → inprogress → complete → (archived via archive_completed)
  suggested → dismissed
  todo/inprogress → snoozed → todo (auto, when snooze_until passes)

New in v4:
  - source: 'slack' added
  - status: 'snoozed' added
  - snooze_until: date field (YYYY-MM-DD) for snoozed tasks
  - snooze_task tool
  - archive_completed tool (returns tasks for Done List, then dismisses them)

Supabase table: tasks
  id bigint, title text, description text, due_date date,
  category text, importance text, status text,
  source text, source_id text, created_at timestamptz,
  snooze_until date  ← ADD THIS COLUMN (see migration below)

Migration SQL to run in Supabase SQL editor:
  ALTER TABLE tasks ADD COLUMN IF NOT EXISTS snooze_until date;
"""

import json
import sys
import time
import datetime
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

# ── Supabase config ───────────────────────────────────────────────────────────
SUPABASE_URL = "https://qfsmnukmgttjncnlyirl.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFmc21udWttZ3R0am5jbmx5aXJsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzIxNzQxNTcsImV4cCI6MjA4Nzc1MDE1N30.cV0_vgA_aZ_GzlialkdkQIg_E4exWHJcySiXcipff8U"

VALID_STATUSES   = ["suggested", "todo", "inprogress", "complete", "dismissed", "snoozed"]
VALID_CATEGORIES = ["Work", "Personal", "Urgent", "Admin"]
VALID_IMPORTANCE = ["low", "medium", "high", "urgent"]
VALID_SOURCES    = ["calendar", "email", "jira", "slack", "manual"]

# ── Supabase helpers ──────────────────────────────────────────────────────────

def sb_headers():
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation"
    }

def sb_request(path, method="GET", data=None, extra_headers=None):
    url = f"{SUPABASE_URL}/rest/v1/{path}"
    headers = sb_headers()
    if extra_headers:
        headers.update(extra_headers)
    body = json.dumps(data, ensure_ascii=False).encode('utf-8') if data is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            text = resp.read().decode('utf-8')
            return json.loads(text) if text.strip() else None
    except urllib.error.HTTPError as e:
        err = e.read().decode()
        raise RuntimeError(f"Supabase {method} {path} → {e.code}: {err}")

def row_to_task(r):
    return {
        "id":          r["id"],
        "title":       r["title"],
        "description": r.get("description", ""),
        "dueDate":     r.get("due_date") or "",
        "category":    r.get("category", ""),
        "importance":  r.get("importance", "medium"),
        "status":      r["status"],
        "source":      r.get("source", "manual"),
        "sourceId":    r.get("source_id", ""),
        "snoozeUntil": r.get("snooze_until") or "",
        "createdAt":   r.get("created_at", "")
    }

# ── Tool implementations ──────────────────────────────────────────────────────

def list_tasks(status=None):
    today = datetime.date.today().isoformat()

    # Auto-unsnooze: wake any snoozed tasks whose snooze_until <= today
    try:
        wake = sb_request(
            f"tasks?status=eq.snoozed&snooze_until=lte.{today}&select=id",
        )
        if wake:
            for t in wake:
                sb_request(f"tasks?id=eq.{t['id']}", method="PATCH",
                           data={"status": "todo", "snooze_until": None})
    except Exception:
        pass  # Non-fatal

    path = "tasks?select=*&order=id.asc"
    if status:
        path += f"&status=eq.{status}"
    else:
        # Exclude dismissed by default; include snoozed so Claude knows they exist
        path += "&status=neq.dismissed"
    rows = sb_request(path)
    return [row_to_task(r) for r in rows] if rows else []


def add_task(title, due_date="", category="", importance="medium",
             description="", status="todo", source="manual", source_id=""):
    # Dedup by source_id
    if source_id:
        existing = sb_request(f"tasks?source_id=eq.{urllib.parse.quote(source_id)}&select=id")
        if existing:
            return {"skipped": True, "reason": f"Already exists: {source_id}"}

    row = {
        "id":          int(time.time() * 1000),
        "title":       title,
        "description": description,
        "due_date":    due_date or None,
        "category":    category if category in VALID_CATEGORIES else "",
        "importance":  importance if importance in VALID_IMPORTANCE else "medium",
        "status":      status if status in VALID_STATUSES else "todo",
        "source":      source if source in VALID_SOURCES else "manual",
        "source_id":   source_id,
    }
    result = sb_request("tasks", method="POST", data=row)
    if result and isinstance(result, list):
        return row_to_task(result[0])
    return row_to_task(row)


def add_suggestions(suggestions):
    added, skipped = [], []
    for s in suggestions:
        result = add_task(
            title=s.get("title", ""),
            due_date=s.get("due_date", ""),
            category=s.get("category", ""),
            importance=s.get("importance", "medium"),
            description=s.get("description", ""),
            status="suggested",
            source=s.get("source", "manual"),
            source_id=s.get("source_id", ""),
        )
        if result.get("skipped"):
            skipped.append(s.get("title", ""))
        else:
            added.append(s.get("title", ""))
    return {"added": added, "skipped": skipped}


def move_task(task_id, status):
    if status not in VALID_STATUSES:
        return {"error": f"Status must be one of {VALID_STATUSES}"}
    result = sb_request(
        f"tasks?id=eq.{task_id}",
        method="PATCH",
        data={"status": status}
    )
    if result and isinstance(result, list):
        return row_to_task(result[0])
    return {"updated": task_id, "status": status}


def snooze_task(task_id, snooze_until):
    """
    Snooze a task until a specific date. Sets status=snoozed and stores the date.
    list_tasks() auto-wakes snoozed tasks when snooze_until <= today.
    snooze_until: YYYY-MM-DD
    """
    result = sb_request(
        f"tasks?id=eq.{task_id}",
        method="PATCH",
        data={"status": "snoozed", "snooze_until": snooze_until}
    )
    if result and isinstance(result, list):
        return row_to_task(result[0])
    return {"snoozed": task_id, "until": snooze_until}


def edit_task(task_id, title=None, description=None, due_date=None,
              category=None, importance=None):
    patch = {}
    if title       is not None: patch["title"]       = title
    if description is not None: patch["description"] = description
    if due_date    is not None: patch["due_date"]    = due_date or None
    if category    is not None: patch["category"]    = category
    if importance  is not None: patch["importance"]  = importance
    if not patch:
        return {"error": "No fields to update"}
    result = sb_request(f"tasks?id=eq.{task_id}", method="PATCH", data=patch)
    if result and isinstance(result, list):
        return row_to_task(result[0])
    return {"updated": task_id}


def archive_completed():
    """
    Fetch all complete tasks, return them for the Done List, then dismiss them.
    Returns the tasks so Claude can write them to the Done List MD file.
    """
    rows = sb_request("tasks?status=eq.complete&select=*&order=id.asc")
    if not rows:
        return {"archived": 0, "tasks": []}

    tasks = [row_to_task(r) for r in rows]

    # Dismiss all completed tasks
    for r in rows:
        sb_request(f"tasks?id=eq.{r['id']}", method="PATCH", data={"status": "dismissed"})

    return {
        "archived": len(tasks),
        "tasks": tasks,
        "message": f"Archived {len(tasks)} completed tasks. Use these to write the Done List."
    }


def delete_task(task_id):
    sb_request(f"tasks?id=eq.{task_id}", method="DELETE")
    return {"deleted": task_id}


# ── MCP Tool definitions ──────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "list_tasks",
        "description": "List tasks from Supabase. Omit status to get all active tasks (excludes dismissed). Automatically wakes any snoozed tasks whose snooze date has passed. Filter by: suggested, todo, inprogress, complete, dismissed, snoozed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": VALID_STATUSES}
            }
        }
    },
    {
        "name": "add_task",
        "description": "Add a single task. status='todo' = direct to board (urgent/today items). status='suggested' = suggestions panel (prep reminders, upcoming things). ONLY add if Sam needs to DO something. Do NOT add: attend-only events, FYI emails, automated notifications. Use source_id to prevent duplicates.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title":       {"type": "string"},
                "due_date":    {"type": "string", "description": "YYYY-MM-DD"},
                "category":    {"type": "string", "enum": VALID_CATEGORIES},
                "importance":  {"type": "string", "enum": VALID_IMPORTANCE},
                "description": {"type": "string"},
                "status":      {"type": "string", "enum": VALID_STATUSES},
                "source":      {"type": "string", "enum": VALID_SOURCES},
                "source_id":   {"type": "string"}
            },
            "required": ["title"]
        }
    },
    {
        "name": "add_suggestions",
        "description": "Bulk-add suggestions (status=suggested) from Outlook, Slack, or Jira. Only include items that require Sam to DO something. DO NOT include: attend-only events, inductions, seminars, panels, large cohort sessions, social events, automated notifications, FYI emails. Deduplicates by source_id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "suggestions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title":       {"type": "string"},
                            "due_date":    {"type": "string"},
                            "category":    {"type": "string"},
                            "importance":  {"type": "string"},
                            "description": {"type": "string"},
                            "source":      {"type": "string", "enum": VALID_SOURCES},
                            "source_id":   {"type": "string"}
                        },
                        "required": ["title"]
                    }
                }
            },
            "required": ["suggestions"]
        }
    },
    {
        "name": "move_task",
        "description": "Move a task to a different status. Use 'dismissed' to permanently hide. Use 'snoozed' only via snooze_task (which also sets the wake date).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer"},
                "status":  {"type": "string", "enum": VALID_STATUSES}
            },
            "required": ["task_id", "status"]
        }
    },
    {
        "name": "snooze_task",
        "description": "Snooze a task until a specific date. It disappears from the board and automatically comes back on the wake date. Use when Sam says 'remind me on Monday', 'snooze until next week', etc. snooze_until must be a future date in YYYY-MM-DD format.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id":     {"type": "integer", "description": "ID of the task to snooze"},
                "snooze_until": {"type": "string", "description": "Wake date in YYYY-MM-DD format"}
            },
            "required": ["task_id", "snooze_until"]
        }
    },
    {
        "name": "edit_task",
        "description": "Update fields on an existing task: title, description, due_date, category, importance.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id":     {"type": "integer"},
                "title":       {"type": "string"},
                "description": {"type": "string"},
                "due_date":    {"type": "string"},
                "category":    {"type": "string", "enum": VALID_CATEGORIES},
                "importance":  {"type": "string", "enum": VALID_IMPORTANCE}
            },
            "required": ["task_id"]
        }
    },
    {
        "name": "archive_completed",
        "description": "End-of-week cleanup. Fetches all completed tasks, returns them (so Claude can write a Done List summary), then marks them as dismissed. Call this when Sam runs the end-of-week prompt.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "delete_task",
        "description": "Hard-delete a task. Prefer move_task(dismissed) for suggestions, snooze_task for deferring, archive_completed for end-of-week cleanup.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "integer"}
            },
            "required": ["task_id"]
        }
    }
]

# ── MCP request handler ───────────────────────────────────────────────────────

def handle_mcp_request(request):
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0", "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "todo-mcp", "version": "4.0.0"}
            }
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name")
        args      = params.get("arguments", {})
        try:
            if tool_name == "list_tasks":
                result = list_tasks(args.get("status"))
            elif tool_name == "add_task":
                result = add_task(
                    title=args["title"],
                    due_date=args.get("due_date", ""),
                    category=args.get("category", ""),
                    importance=args.get("importance", "medium"),
                    description=args.get("description", ""),
                    status=args.get("status", "todo"),
                    source=args.get("source", "manual"),
                    source_id=args.get("source_id", ""),
                )
            elif tool_name == "add_suggestions":
                result = add_suggestions(args["suggestions"])
            elif tool_name == "move_task":
                result = move_task(int(args["task_id"]), args["status"])
            elif tool_name == "snooze_task":
                result = snooze_task(int(args["task_id"]), args["snooze_until"])
            elif tool_name == "edit_task":
                result = edit_task(
                    int(args["task_id"]),
                    title=args.get("title"),
                    description=args.get("description"),
                    due_date=args.get("due_date"),
                    category=args.get("category"),
                    importance=args.get("importance"),
                )
            elif tool_name == "archive_completed":
                result = archive_completed()
            elif tool_name == "delete_task":
                result = delete_task(int(args["task_id"]))
            else:
                result = {"error": f"Unknown tool: {tool_name}"}

            return {
                "jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text", "text": f"Error: {str(e)}"}], "isError": True}
            }

    if method == "notifications/initialized":
        return None

    return {
        "jsonrpc": "2.0", "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"}
    }

# ── MCP stdio loop ────────────────────────────────────────────────────────────

def run_mcp_server():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request  = json.loads(line)
            response = handle_mcp_request(request)
            if response is not None:
                print(json.dumps(response), flush=True)
        except json.JSONDecodeError:
            pass

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Testing Supabase connection...")
        try:
            tasks = list_tasks()
            print(f"✅ Connected — {len(tasks)} tasks found")
            for t in tasks[:5]:
                snooze = f" (snoozed until {t['snoozeUntil']})" if t.get('snoozeUntil') else ""
                print(f"  [{t['status']}] {t['title']}{snooze}")
        except Exception as e:
            print(f"❌ Failed: {e}")
        import sys; sys.exit(0)

    if sys.stdin.isatty():
        print("Run with 'python server.py test' to test")
        print("Or configure as MCP server in Claude Desktop")
    else:
        run_mcp_server()
