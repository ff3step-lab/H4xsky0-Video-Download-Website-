const form = document.getElementById("parseForm");
const input = document.getElementById("urlInput");
const btn = document.getElementById("parseBtn");
const statusBox = document.getElementById("status");
const resultsBox = document.getElementById("results");

let lastResult = null;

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
  lastResult = data;
  let html = `
    <div class="meta">
      ${data.thumbnail ? `<img src="${escapeHtml(data.thumbnail)}" alt="" onerror="this.style.display='none'">` : ""}
      <div>
        <div class="platform">${escapeHtml(data.platform)}</div>
        <div class="title">${escapeHtml(data.title || "Untitled")}</div>
        ${data.author ? `<div class="author">@${escapeHtml(data.author)}</div>` : ""}
      </div>
    </div>`;

  data.streams.forEach((s, i) => {
    const tag = s.needs_merge ? "video-only" : "direct MP4";
    html += `
      <button type="button" class="stream" data-idx="${i}">
        <span>${escapeHtml(s.label)}</span>
        <span class="tag">${tag}</span>
      </button>`;
  });

  resultsBox.innerHTML = html;
}

resultsBox.addEventListener("click", async (e) => {
  const target = e.target.closest("button.stream");
  if (!target || !lastResult) return;
  const item = lastResult.streams[Number(target.dataset.idx)];
  await downloadFile(item, target);
});

async function downloadFile(item, button) {
  button.disabled = true;
  setStatus("Download hocche… ektu wait korun", "info");
  try {
    const res = await fetch(item.url);

    // Error responses are JSON: show the message instead of saving "1.json"
    if (!res.ok) {
      let msg = `Download fail (HTTP ${res.status}). Link expire ba source-block hote pare.`;
      try {
        const j = await res.json();
        if (j && j.detail) msg = j.detail;
      } catch (_) {}
      setStatus(msg, "error");
      return;
    }

    const ctype = (res.headers.get("content-type") || "").toLowerCase();
    if (!ctype.includes("video") && !ctype.includes("audio") && !ctype.includes("octet-stream")) {
      setStatus(
        "Video paoya jayni — platform request block koreche (bot-check/geo). " +
        "PROXY_URL set korun ba notun link paste korun.",
        "error"
      );
      return;
    }

    const blob = await res.blob();
    const a = document.createElement("a");
    const objUrl = URL.createObjectURL(blob);
    a.href = objUrl;
    const base = (item.label || "video").replace(/[\\/:*?"<>|\s·.]+/g, "_");
    a.download = `${base}.${item.ext || "mp4"}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(objUrl), 4000);
    setStatus("Download shuru hoyeche! Link 5 minute valid thake.", "ok");
  } catch (err) {
    setStatus("Network error download er somoy. Abar try korun.", "error");
  } finally {
    button.disabled = false;
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = input.value.trim();
  if (!url) return;

  btn.disabled = true;
  resultsBox.innerHTML = "";
  lastResult = null;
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
