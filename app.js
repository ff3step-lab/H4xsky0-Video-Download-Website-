const form = document.getElementById('downloadForm');
const urlInput = document.getElementById('videoUrl');
const notice = document.getElementById('notice');
const downloadBtn = document.getElementById('downloadBtn');
const historyList = document.getElementById('historyList');
const HISTORY_KEY = 'h4xsky0_video_downloader_history_v1';

function safeUrl(value) {
  try {
    const u = new URL(value);
    if (!['http:', 'https:'].includes(u.protocol)) return null;
    return u;
  } catch { return null; }
}
function fileNameFromUrl(u) {
  let name = decodeURIComponent(u.pathname.split('/').filter(Boolean).pop() || 'video');
  name = name.split('?')[0].replace(/[\\/:*?"<>|]/g, '_');
  if (!/\.(mp4|webm|mov|m4v|ogv|ogg|avi|mkv)$/i.test(name)) name += '.mp4';
  return name.slice(0, 120);
}
function readHistory() {
  try { return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]'); }
  catch { return []; }
}
function saveHistory(url, name) {
  const items = readHistory().filter(x => x.url !== url);
  items.unshift({url, name, time: Date.now()});
  localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, 15)));
  renderHistory();
}
function renderHistory() {
  const items = readHistory();
  if (!items.length) {
    historyList.innerHTML = '<div class="empty-state"><span class="empty-icon">⇩</span><b>No downloads yet</b><small>Your recent download links will appear here.</small></div>';
    return;
  }
  historyList.innerHTML = items.map(item => {
    const date = new Date(item.time).toLocaleString();
    return `<div class="history-item">
      <span class="history-file">▶</span>
      <div class="history-meta"><b title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</b><small>${escapeHtml(date)}</small></div>
      <a class="history-open" href="${escapeAttr(item.url)}" target="_blank" rel="noopener">Open link ↗</a>
    </div>`;
  }).join('');
}
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function escapeAttr(s) { return escapeHtml(s); }

form.addEventListener('submit', (event) => {
  event.preventDefault();
  const u = safeUrl(urlInput.value.trim());
  if (!u) {
    notice.textContent = 'Please enter a valid http or https video URL.';
    return;
  }
  const name = fileNameFromUrl(u);
  saveHistory(u.href, name);

  // Native browser download handling: browser decides the destination and prompts if needed.
  const link = document.createElement('a');
  link.href = u.href;
  link.download = name;
  link.target = '_blank';
  link.rel = 'noopener';
  document.body.appendChild(link);
  link.click();
  link.remove();

  notice.textContent = 'Download requested. If the file opens instead, use the video player menu to save it, or check your browser Downloads.';
  downloadBtn.disabled = true;
  downloadBtn.innerHTML = '<span>✓</span> Requested';
  setTimeout(() => {
    downloadBtn.disabled = false;
    downloadBtn.innerHTML = '<span>↓</span> Download';
  }, 1800);
});

document.getElementById('pasteBtn').addEventListener('click', async () => {
  try {
    urlInput.value = await navigator.clipboard.readText();
    notice.textContent = 'Link pasted. Press Download to continue.';
  } catch {
    notice.textContent = 'Clipboard access is blocked by this browser. Long-press the field and choose Paste.';
    urlInput.focus();
  }
});
document.getElementById('clearHistoryBtn').addEventListener('click', () => {
  if (confirm('Clear recent download history from this browser?')) {
    localStorage.removeItem(HISTORY_KEY);
    renderHistory();
    notice.textContent = 'Download history cleared.';
  }
});
document.getElementById('themeBtn').addEventListener('click', () => {
  document.body.classList.toggle('light');
  localStorage.setItem('h4xsky0_theme', document.body.classList.contains('light') ? 'light' : 'dark');
});
if (localStorage.getItem('h4xsky0_theme') === 'light') document.body.classList.add('light');
renderHistory();
