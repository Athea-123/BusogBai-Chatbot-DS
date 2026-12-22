/* Busog Bai – chat UI. Talks to the same FastAPI endpoints:
   GET /api/session · POST /api/chat · POST /api/reset */

const $ = (s) => document.querySelector(s);
const form = $('#chat'), input = $('#message'), messages = $('#messages'),
  resetBtn = $('#reset'), sendBtn = $('#send'), welcome = $('#welcome'),
  banner = $('#banner'), counter = $('#counter'),
  budgetForm = $('#budgetForm'), budgetInput = $('#budgetInput'),
  aboutBtn = $('#aboutBtn'), aboutPanel = $('#aboutPanel');

let busy = true;          // true until the session has loaded
let lastUserText = '';

const TOOL_LABELS = {
  find_affordable_meals: 'Checked meals within budget',
  compare_menu_prices: 'Compared stall prices',
  calculate_food_budget: 'Calculated your budget',
  search_menu_knowledge: 'Searched the menu',
};

/* ---------- State ---------- */
function setBusy(value) {
  busy = value;
  resetBtn.disabled = value;
  sendBtn.disabled = value || !input.value.trim();
  document.querySelectorAll('.quick button, .ideas button, #findBtn')
    .forEach((b) => (b.disabled = value));
}

function updateWelcome() {
  welcome.hidden = messages.children.length > 0;
}

function showBanner(text) {
  banner.textContent = text || '';
  banner.hidden = !text;
}

/* ---------- Lightweight, safe markdown ---------- */
const PESO = /₱\s?\d[\d,]*(?:\.\d+)?/g;

function esc(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function inline(raw) {
  let s = esc(raw);
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s).,!?:;]|$)/g, '$1<em>$2</em>');
  s = s.replace(PESO, (m) => `<span class="peso">${m.replace(/\s/g, '')}</span>`);
  return s;
}

/* "Chicken Burger – Pink Macchiato – ₱35.00"  →  menu-board row */
function dishRow(text) {
  const prices = text.match(PESO) || [];
  if (prices.length !== 1) return null;
  const m = text.match(/^(.*?)(₱\s?\d[\d,]*(?:\.\d+)?)\s*(.*)$/s);
  if (!m) return null;
  let name = m[1].replace(/[\s\-–—:@(]+$/, '').replace(/\s+(at|for|is|costs?|only|=)$/i, '').trim();
  let note = m[3].replace(/^[\s)\-–—,.:;]+/, '').trim();
  if (!name || name.length > 90) return null;
  return `<div class="dish"><span class="name">${inline(name)}</span><span class="leader" aria-hidden="true"></span>` +
    `<span class="peso">${m[2].replace(/\s/g, '')}</span>` +
    (note ? `<span class="note">${inline(note)}</span>` : '') + '</div>';
}

function splitRow(line) {
  return line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
}

function renderMarkdown(text) {
  const lines = text.replace(/\r/g, '').split('\n');
  const out = [];
  let i = 0;
  const isListLine = (l) => /^\s*([-*•]|\d+[.)])\s+/.test(l);
  const isTableStart = (l, n) => /^\s*\|/.test(l) && n && /^\s*\|?\s*:?-{2,}/.test(n);

  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (/^\s*([-*_]){3,}\s*$/.test(line)) { i++; continue; }

    const h = line.match(/^#{1,4}\s+(.*)$/);
    if (h) { out.push(`<h4>${inline(h[1])}</h4>`); i++; continue; }

    if (isTableStart(line, lines[i + 1])) {
      const head = splitRow(line);
      i += 2;
      const rows = [];
      while (i < lines.length && /^\s*\|/.test(lines[i])) rows.push(splitRow(lines[i++]));
      const numCol = head.map((_, c) => rows.length && rows.every((r) => /^₱/.test((r[c] || '').replace(/\*/g, ''))));
      out.push('<div class="table-wrap"><table><thead><tr>' +
        head.map((c, k) => `<th${numCol[k] ? ' class="num"' : ''}>${inline(c)}</th>`).join('') +
        '</tr></thead><tbody>' +
        rows.map((r) => '<tr>' + head.map((_, k) => `<td${numCol[k] ? ' class="num"' : ''}>${inline(r[k] || '')}</td>`).join('') + '</tr>').join('') +
        '</tbody></table></div>');
      continue;
    }

    if (isListLine(line)) {
      const ordered = /^\s*\d/.test(line);
      const items = [];
      while (i < lines.length && (isListLine(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length))) {
        if (isListLine(lines[i])) items.push(lines[i].replace(/^\s*([-*•]|\d+[.)])\s+/, ''));
        else items[items.length - 1] += ' ' + lines[i].trim();
        i++;
      }
      const rows = items.map((t) => dishRow(t));
      const allDishes = !ordered && rows.every(Boolean);
      const tag = ordered ? 'ol' : 'ul';
      out.push(`<${tag}${allDishes ? ' class="menu"' : ''}>` +
        items.map((t, k) => `<li>${rows[k] && !ordered ? rows[k] : (rows[k] || inline(t))}</li>`).join('') +
        `</${tag}>`);
      continue;
    }

    const para = [];
    while (i < lines.length && lines[i].trim() && !isListLine(lines[i]) && !/^#{1,4}\s/.test(lines[i]) && !isTableStart(lines[i], lines[i + 1])) {
      para.push(lines[i++]);
    }
    out.push(`<p>${para.map(inline).join('<br>')}</p>`);
  }
  return out.join('');
}

/* ---------- Message rendering ---------- */
function scrollToMessage(node, role) {
  if (role === 'assistant') node.scrollIntoView({ behavior: 'smooth', block: 'start' });
  else window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'smooth' });
}

function addMessage(role, text, tools = [], { scroll = true } = {}) {
  const row = document.createElement('article');
  row.className = `msg ${role}`;

  if (role === 'user') {
    row.textContent = text;
  } else {
    const avatar = Object.assign(document.createElement('div'), { className: 'avatar', textContent: '🍚' });
    avatar.setAttribute('aria-hidden', 'true');
    const body = document.createElement('div');
    body.className = 'body';
    body.innerHTML = renderMarkdown(text);

    const foot = document.createElement('div');
    foot.className = 'foot';
    [...new Set(tools)].forEach((t) => {
      const chip = document.createElement('span');
      chip.className = 'tool-chip';
      chip.textContent = TOOL_LABELS[t] || t.replace(/_/g, ' ');
      foot.append(chip);
    });
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'copy-btn';
    copy.textContent = 'Copy';
    copy.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(text); copy.textContent = 'Copied'; }
      catch { copy.textContent = 'Press Ctrl+C'; }
      setTimeout(() => (copy.textContent = 'Copy'), 1500);
    });
    foot.append(copy);
    body.append(foot);
    row.append(avatar, body);
  }

  messages.append(row);
  updateWelcome();
  if (scroll) scrollToMessage(row, role);
  return row;
}

function addPending() {
  const row = document.createElement('article');
  row.className = 'msg assistant';
  row.innerHTML = '<div class="avatar" aria-hidden="true">🍚</div>' +
    '<div class="body"><div class="typing" role="status"><span class="dots"><i></i><i></i><i></i></span>Checking the menu…</div></div>';
  messages.append(row);
  updateWelcome();
  window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'smooth' });
  return row;
}

function addError(message) {
  const row = document.createElement('article');
  row.className = 'msg assistant';
  row.innerHTML = '<div class="avatar" aria-hidden="true">🍚</div><div class="body"><div class="error-box" role="alert"></div></div>';
  const box = row.querySelector('.error-box');
  box.append(document.createTextNode(message || 'That didn’t go through.'));
  const retry = Object.assign(document.createElement('button'), { type: 'button', textContent: 'Try again' });
  retry.addEventListener('click', () => { row.remove(); sendMessage(lastUserText, { retry: true }); });
  box.append(retry);
  messages.append(row);
  scrollToMessage(row, 'assistant');
}

/* ---------- API ---------- */
async function request(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  let result = {};
  try { result = await response.json(); } catch { /* non-JSON error */ }
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Please try again.');
  return result;
}

async function sendMessage(text, { retry = false } = {}) {
  const message = text.trim();
  if (!message || busy) return;
  lastUserText = message;
  if (!retry) addMessage('user', message);
  input.value = '';
  input.style.height = 'auto';
  updateCounter();
  setBusy(true);
  const pending = addPending();
  try {
    const result = await request('/api/chat', { message });
    pending.remove();
    addMessage('assistant', result.answer, result.tools || []);
  } catch (error) {
    pending.remove();
    addError(error.message);
  } finally {
    setBusy(false);
    input.focus({ preventScroll: true });
  }
}

/* ---------- Composer ---------- */
function updateCounter() {
  const left = input.maxLength - input.value.length;
  counter.hidden = left > 200;
  counter.textContent = `${left} left`;
}

input.addEventListener('input', () => {
  input.style.height = 'auto';
  input.style.height = Math.min(input.scrollHeight, 160) + 'px';
  sendBtn.disabled = busy || !input.value.trim();
  updateCounter();
});
input.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
});
form.addEventListener('submit', (e) => { e.preventDefault(); sendMessage(input.value); });

/* ---------- Welcome interactions ---------- */
function askBudget(raw) {
  const n = parseFloat(String(raw).replace(/[^\d.]/g, ''));
  if (!n || n <= 0) { budgetInput.focus(); budgetInput.setCustomValidity('Enter an amount in pesos'); budgetInput.reportValidity(); return; }
  budgetInput.setCustomValidity('');
  sendMessage(`What meals can I get for ₱${n} or less?`);
  budgetInput.value = '';
}
budgetInput.addEventListener('input', () => {
  budgetInput.value = budgetInput.value.replace(/[^\d.]/g, '');
  budgetInput.setCustomValidity('');
});
budgetForm.addEventListener('submit', (e) => { e.preventDefault(); askBudget(budgetInput.value); });
document.querySelector('.quick').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-budget]');
  if (b) askBudget(b.dataset.budget);
});
document.querySelector('#ideas').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-prompt]');
  if (b) sendMessage(b.dataset.prompt);
});

/* ---------- Header ---------- */
resetBtn.addEventListener('click', async () => {
  if (busy) return;
  setBusy(true);
  try {
    await request('/api/reset', {});
    messages.replaceChildren();
    input.value = '';
    input.style.height = 'auto';
    updateCounter();
    updateWelcome();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (error) {
    showBanner(error.message);
  } finally {
    setBusy(false);
  }
});

function toggleAbout(open) {
  aboutPanel.hidden = !open;
  aboutBtn.setAttribute('aria-expanded', String(open));
}
aboutBtn.addEventListener('click', (e) => { e.stopPropagation(); toggleAbout(aboutPanel.hidden); });
document.addEventListener('click', (e) => { if (!aboutPanel.hidden && !aboutPanel.contains(e.target)) toggleAbout(false); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') toggleAbout(false); });

/* ---------- Boot ---------- */
request('/api/session')
  .then((session) => {
    for (const m of session.messages) addMessage(m.role, m.content, [], { scroll: false });
    if (session.stats) $('#datasetText').textContent = `${session.stats.items} items · ${session.stats.stalls} stalls`;
    if (!session.configured) showBanner('Chat is off. Add your DEEPSEEK_API_KEY to .env and restart the server.');
    if (messages.children.length) window.scrollTo(0, document.documentElement.scrollHeight);
    setBusy(false);
  })
  .catch((error) => {
    showBanner(`${error.message} Refresh the page to reconnect.`);
    setBusy(false);
  });
