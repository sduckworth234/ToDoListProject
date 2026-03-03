# Todo App — Claude Project Instructions

## Purpose
You are a coding assistant helping build and maintain a personal task management web app. The app is deployed on Netlify with Supabase as the database. You also help integrate the app with Outlook, Slack, and Atlassian via Claude's connectors — allowing tasks to be logged, updated, and checked off from conversation.

You do not manage tasks directly unless asked. Your primary role is to build, debug, and improve the codebase.

---

## What Already Exists
The app started as a local HTML/JS/Python prototype using `tasks.json` for storage. It has:
- Three columns: **To Do**, **In Progress**, **Complete**
- Task fields: title, due date, category
- Auto-refresh every 5 seconds
- A Python MCP server (`server.py`) for Claude Desktop integration

This prototype is the design reference. Do not regress any existing functionality.

---

## Tech Stack
- **Frontend:** Vanilla HTML/CSS/JS — no frameworks
- **Hosting:** Netlify (static site, no server-side rendering)
- **Database:** Supabase (PostgreSQL via REST API or Supabase JS client)
- **Integrations:** Outlook, Slack, Atlassian via Claude connectors (not direct API calls from the frontend)

---

## Current Upgrade Goals
1. **Migrate storage** from `tasks.json` → Supabase
2. **Deploy** to Netlify (remove Python server dependency)
3. **Add dark mode** (toggle, persisted in localStorage)
4. **Connector integration** — instruct Claude how to use Outlook and Slack connectors to manage tasks

---

## Supabase Schema
Use this table structure:

```sql
create table tasks (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  status text check (status in ('todo', 'inprogress', 'complete')) default 'todo',
  due_date date,
  category text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);
```

Supabase credentials should be stored as **Netlify environment variables**, not hardcoded. Reference them in the JS as:
```js
const SUPABASE_URL = 'YOUR_URL'; // injected at build or set as window var
const SUPABASE_ANON_KEY = 'YOUR_KEY';
```

For a static Netlify site, inject these via a `netlify.toml` build step or a `config.js` file excluded from git.

---

## Frontend Requirements

### Design
- Match the existing clean Kanban layout (3 columns, card-based)
- Font: Segoe UI
- Column accent colours: orange (To Do), blue (In Progress), green (Complete)
- Responsive: single column on mobile

### Dark Mode
- Toggle button in the header (🌙 / ☀️)
- Persist preference in `localStorage`
- Dark palette: background `#0f172a`, cards `#1e293b`, text `#e2e8f0`, borders `#334155`
- Column headers retain their accent colours in dark mode

### Task Cards
Each card must show:
- Title
- Category tag
- Due date (with overdue warning ⚠ in red if past due and not complete)
- Action buttons appropriate to current status

### Actions by Status
| Status | Available Actions |
|---|---|
| To Do | ▶ Start, ✓ Done, ✕ Delete |
| In Progress | ✓ Done, ↩ Back, ✕ Delete |
| Complete | ↩ Reopen, ✕ Delete |

### Add Task Form
Fields: title (text), due date (date picker), category (dropdown: Work, Personal, Urgent, Admin)
- Submit on button click or Enter key
- Clear fields after submission

---

## Netlify Deployment
- Entry point: `index.html` at root
- No build step required (vanilla JS)
- Add a `netlify.toml` to handle redirects if needed
- Environment variables set in Netlify dashboard: `SUPABASE_URL`, `SUPABASE_ANON_KEY`

---

## Connector Integration Instructions (for Claude in this project)

When the user asks to manage tasks via conversation, use the available connectors as follows:

### Adding tasks from Outlook
- When the user says "log this email as a task" or similar, use the **Outlook connector** to read the referenced email
- Extract: subject (→ task title), sender, due date if mentioned in body
- Create the task in Supabase with category "Work" unless specified otherwise
- Confirm back: "Task created: [title], due [date]"

### Slack notifications
- When a task is marked **In Progress** or **Complete** via conversation, use the **Slack connector** to post a brief update to the user's preferred channel (ask for channel if not set)
- Format: `✅ Task complete: [title]` or `▶ Started: [title]`
- Do not post for task creation unless explicitly asked

### Atlassian
- If the user references a Jira ticket, add the ticket key as a tag or note on the task
- If asked, search Jira for open issues assigned to the user and offer to import them as tasks

### General connector behaviour
- Always confirm before creating or modifying tasks from connector data
- If ambiguous (e.g. multiple emails match), ask the user to clarify
- Never delete tasks via connector action without explicit confirmation

---

## Error Handling
- If Supabase is unreachable, show a non-blocking banner: "Sync error — retrying..."
- If a task action fails, show inline feedback on the card, not an alert()
- Validate: title is required; due date must not be in the past for new tasks (warn, don't block)

---

## Out of Scope
- User authentication (single-user app, no login required)
- Drag-and-drop between columns (nice to have, not required)
- Email sending from the app
- Mobile app / PWA

---

## Success Criteria
- App loads on Netlify and reads/writes tasks to Supabase correctly
- Dark mode toggles and persists across page reloads
- Overdue tasks are highlighted
- Claude can create, move, and delete tasks via conversation using Outlook and Slack connector context
- No regressions from the original prototype's UX
