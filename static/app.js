const form = document.getElementById("parseForm");
const input = document.getElementById("urlInput");
const btn = document.getElementById("parseBtn");
const statusBox = document.getElementById("status");
const resultsBox = document.getElementById("results");

function setStatus(text, type) {
  statusBox.textContent = text;
  statusBox.className = "status " + (type || "info");
}

function escapeHtml(s) {
  return String(s || "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function renderResult(data) {
  let html = `
    <div class="meta">
      ${data.thumbnail ? `<img src="${escapeHtml(data.thumbnail)}" alt="" onerror="this.style.display='none'">` : ""}
      <div>
        <div class="platform">${escapeHtml(data.platform)}</div>
        <div class="title">${escapeHtml(data.title || "Untitled")}</div>
        ${data.author ? `<div class="author">@${escapeHtml(data.author)}</div>` : ""}
      </div>
    </div>`;

  data.streams.forEach((s) => {
    const tag = s.needs_merge ? "video-only" : "direct MP4";
    html += `
      <a class="stream" href="${escapeHtml(s.url)}" download>
        <span>${escapeHtml(s.label)}</span>
        <span class="tag">${tag}</span>
      </a>`;
  });

  resultsBox.innerHTML = html;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = input.value.trim();
  if (!url) return;

  btn.disabled = true;
  resultsBox.innerHTML = "";
  setStatus("Processing… public link parse kora hocche", "info");

  try {
    const res = await fetch("/api/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();

    if (!res.ok) {
      setStatus(data.detail || "Kono ekta problem hoyeche.", "error");
      return;
    }

    renderResult(data);
    const mins = Math.round((data.expires_in || 300) / 60);
    setStatus(`Ready! Download link ${mins} minute valid thake. Private content download possible noy.`, "ok");
  } catch (err) {
    setStatus("Network error. Abar try korun.", "error");
  } finally {
    btn.disabled = false;
  }
});
