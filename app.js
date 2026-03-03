// --- State ---
let tasks = JSON.parse(localStorage.getItem('tasks') || '[]');

function saveTasks() {
  localStorage.setItem('tasks', JSON.stringify(tasks));
}

// --- Add Task ---
function addTask() {
  const title = document.getElementById('taskInput').value.trim();
  if (!title) return alert('Please enter a task title.');

  const task = {
    id: Date.now(),
    title,
    dueDate: document.getElementById('dueDateInput').value,
    category: document.getElementById('categoryInput').value,
    status: 'todo'
  };

  tasks.push(task);
  saveTasks();
  renderAll();

  document.getElementById('taskInput').value = '';
  document.getElementById('dueDateInput').value = '';
  document.getElementById('categoryInput').value = '';
}

// --- Move / Delete ---
function moveTask(id, newStatus) {
  tasks = tasks.map(t => t.id === id ? { ...t, status: newStatus } : t);
  saveTasks();
  renderAll();
}

function deleteTask(id) {
  tasks = tasks.filter(t => t.id !== id);
  saveTasks();
  renderAll();
}

// --- Render ---
function renderAll() {
  renderList('todo');
  renderList('inprogress');
  renderList('complete');
}

function renderList(status) {
  const list = document.getElementById('list-' + status);
  const filtered = tasks.filter(t => t.status === status);
  list.innerHTML = '';

  if (filtered.length === 0) {
    list.innerHTML = '<p style="color:#bbb;font-size:0.85rem;text-align:center;margin-top:20px;">No tasks</p>';
    return;
  }

  filtered.forEach(task => {
    const today = new Date().toISOString().split('T')[0];
    const isOverdue = task.dueDate && task.dueDate < today && status !== 'complete';
    const dueTxt = task.dueDate
      ? `Due: <span class="${isOverdue ? 'overdue' : ''}">${formatDate(task.dueDate)}${isOverdue ? ' ⚠ Overdue' : ''}</span>`
      : '';

    const catTag = task.category ? `<span class="tag">${task.category}</span>` : '';

    let actions = '';
    if (status === 'todo') {
      actions = `
        <button class="btn-start" onclick="moveTask(${task.id}, 'inprogress')">▶ Start</button>
        <button class="btn-done"  onclick="moveTask(${task.id}, 'complete')">✓ Done</button>
        <button class="btn-delete" onclick="deleteTask(${task.id})">✕ Delete</button>`;
    } else if (status === 'inprogress') {
      actions = `
        <button class="btn-done"  onclick="moveTask(${task.id}, 'complete')">✓ Done</button>
        <button class="btn-back"  onclick="moveTask(${task.id}, 'todo')">↩ Back</button>
        <button class="btn-delete" onclick="deleteTask(${task.id})">✕ Delete</button>`;
    } else {
      actions = `
        <button class="btn-back"  onclick="moveTask(${task.id}, 'todo')">↩ Reopen</button>
        <button class="btn-delete" onclick="deleteTask(${task.id})">✕ Delete</button>`;
    }

    list.innerHTML += `
      <div class="task-card">
        <div class="task-title">${task.title}</div>
        <div class="task-meta">${catTag} ${dueTxt}</div>
        <div class="task-actions">${actions}</div>
      </div>`;
  });
}

function formatDate(d) {
  const [y, m, day] = d.split('-');
  return `${day}/${m}/${y}`;
}

// --- Enter key support ---
document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('taskInput').addEventListener('keydown', e => {
    if (e.key === 'Enter') addTask();
  });
  renderAll();
});
