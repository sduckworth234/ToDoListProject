# Netlify + Supabase Migration Guide

## What changes

| Now (local) | After (online) |
|---|---|
| `tasks.json` on disk | Supabase PostgreSQL table |
| `tasks-data.js` loaded via `<script>` | `fetch()` to Supabase REST API |
| MCP writes to local file | MCP calls Supabase REST API |
| Opened as `file://` | Hosted at `yourname.netlify.app` |

Tasks currently persist per-deploy (baked into tasks-data.js).
After Supabase: tasks persist permanently in the cloud.

---

## Phase 1 — Netlify drag & drop (NOW, no Supabase needed)

1. Open: https://app.netlify.com/drop
2. Drag the `todo-app` folder onto the drop zone
3. You get a live URL like `https://random-name-123.netlify.app`
4. Sign up for a free account to keep the URL and redeploy

Limitation: tasks reset on every new deploy (read-only online).
This is fine until Supabase is wired up.

---

## Phase 2 — Supabase setup

### 1. Create project
- Go to https://supabase.com → New project
- Choose a region close to you (e.g. ap-southeast-2 for Sydney)
- Save the database password somewhere safe

### 2. Create the tasks table
Run this in the Supabase SQL Editor:

```sql
create table tasks (
  id bigint primary key,
  title text not null,
  description text default '',
  due_date date,
  category text default '',
  importance text default 'medium' check (importance in ('low','medium','high','urgent')),
  status text default 'todo' check (status in ('suggested','todo','inprogress','complete','dismissed')),
  source text default 'manual',
  source_id text default '',
  created_at timestamptz default now()
);

-- Public read/write (single-user app, no auth needed)
alter table tasks enable row level security;
create policy "Public access" on tasks for all using (true) with check (true);
```

### 3. Get your API credentials
Go to Settings → API and copy:
- **Project URL** → `SUPABASE_URL`
- **anon public key** → `SUPABASE_ANON_KEY`

### 4. Seed your existing tasks
Run this Python script once to import tasks.json into Supabase:

```python
import json, urllib.request, os

SUPABASE_URL = "https://xxxx.supabase.co"   # replace
SUPABASE_KEY = "your-anon-key"               # replace

tasks = json.load(open("tasks.json", encoding="utf-8"))

headers = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "resolution=merge-duplicates"
}

for task in tasks:
    # Rename fields to match DB schema
    row = {
        "id": task["id"],
        "title": task["title"],
        "description": task.get("description", ""),
        "due_date": task.get("dueDate") or None,
        "category": task.get("category", ""),
        "importance": task.get("importance", "medium"),
        "status": task.get("status", "todo"),
        "source": task.get("source", "manual"),
        "source_id": task.get("sourceId", "")
    }
    data = json.dumps(row).encode()
    req = urllib.request.Request(
        f"{SUPABASE_URL}/rest/v1/tasks",
        data=data, headers=headers, method="POST"
    )
    urllib.request.urlopen(req)
    print(f"Seeded: {task['title']}")

print("Done!")
```

---

## Phase 3 — Update the app to use Supabase

### index.html changes

Replace `<script src="tasks-data.js"></script>` with:

```html
<script src="config.js"></script>
```

Add this function to load tasks from Supabase instead of the static file:

```javascript
async function initFromSupabase() {
  try {
    const res = await fetch(
      `${SUPABASE_URL}/rest/v1/tasks?select=*&order=id.asc`,
      { headers: { apikey: SUPABASE_ANON_KEY, Authorization: `Bearer ${SUPABASE_ANON_KEY}` }}
    );
    window.tasksData = await res.json();
    tasks = loadTasks();
    renderAll();
    renderSuggestions();
  } catch (e) {
    console.error("Supabase load failed, falling back to localStorage", e);
    tasks = JSON.parse(localStorage.getItem("tasks") || "[]");
    renderAll();
  }
}
```

Replace `renderAll()` at init with `initFromSupabase()`.

For writes (add/move/edit from the browser), add a Supabase upsert after each localStorage save:

```javascript
async function syncTaskToSupabase(task) {
  const row = {
    id: task.id, title: task.title, description: task.description || "",
    due_date: task.dueDate || null, category: task.category || "",
    importance: task.importance || "medium", status: task.status,
    source: task.source || "manual", source_id: task.sourceId || ""
  };
  await fetch(`${SUPABASE_URL}/rest/v1/tasks`, {
    method: "POST",
    headers: {
      apikey: SUPABASE_ANON_KEY,
      Authorization: `Bearer ${SUPABASE_ANON_KEY}`,
      "Content-Type": "application/json",
      Prefer: "resolution=merge-duplicates"
    },
    body: JSON.stringify(row)
  });
}
```

### config.js (DO NOT commit to git)

```javascript
const SUPABASE_URL = "https://xxxx.supabase.co";
const SUPABASE_ANON_KEY = "your-anon-key-here";
```

Add to `.gitignore`:
```
config.js
```

### server.py changes (MCP)

Replace `load_tasks()` / `save_tasks()` with Supabase REST calls.
Claude can write this for you when you're ready — just say "wire up server.py to Supabase".

---

## Phase 4 — Redeploy to Netlify with config

Two options:

**Option A — Simple (anon key in the file, private repo)**
- Add `config.js` with your credentials
- Deploy folder to Netlify
- Keep repo private

**Option B — Proper (env vars, works with public repo)**
- Add `config.js` to `.gitignore`
- In Netlify dashboard: Site Settings → Environment Variables → add `SUPABASE_URL` and `SUPABASE_ANON_KEY`
- Add `netlify.toml`:
```toml
[build]
  command = "printf 'const SUPABASE_URL=\"%s\";\nconst SUPABASE_ANON_KEY=\"%s\";\n' \"$SUPABASE_URL\" \"$SUPABASE_ANON_KEY\" > config.js"
  publish = "."
```
- Connect to GitHub and auto-deploy on push

---

## Summary checklist

- [x] Phase 1: Drag & drop to Netlify (ready now)
- [ ] Phase 2: Create Supabase project + table + seed data
- [ ] Phase 3: Update index.html + server.py to use Supabase
- [ ] Phase 4: Redeploy with config, tasks persist online
