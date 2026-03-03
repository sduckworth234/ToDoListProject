import json, urllib.request, os

SUPABASE_URL = "https://qfsmnukmgttjncnlyirl.supabase.co"   # replace
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFmc21udWttZ3R0am5jbmx5aXJsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzIxNzQxNTcsImV4cCI6MjA4Nzc1MDE1N30.cV0_vgA_aZ_GzlialkdkQIg_E4exWHJcySiXcipff8U"               # replace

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