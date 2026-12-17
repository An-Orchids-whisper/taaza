const $ = (sel) => document.querySelector(sel);
const state = { notices: [], current: null };

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
  { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
));

function human(iso) {
  if (!iso) return "";
  const d = new Date(iso + "T00:00:00");
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}

async function api(path, options) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `request failed (${res.status})`);
  return body;
}

function pill(status, label) {
  return `<span class="pill ${esc(status)}">${esc(label)}</span>`;
}

function renderList() {
  const list = $("#list");
  const empty = $("#empty");
  $("#count").textContent = state.notices.length ? `${state.notices.length} on file` : "";
  empty.hidden = state.notices.length > 0;
  $("#sampleBtn").hidden = state.notices.length > 0;
  list.innerHTML = state.notices.map((n) => `
    <li data-id="${esc(n.id)}" class="${state.current === n.id ? "active" : ""}">
      <div class="no">${esc(n.fields.notice_no || "no number found")}</div>
      <div class="subj">${esc(n.fields.subject || n.source_name || "Untitled notice")}</div>
      ${pill(n.verdict.status, n.verdict.label)}
    </li>`).join("");
  list.querySelectorAll("li").forEach((li) => {
    li.addEventListener("click", () => select(li.dataset.id));
  });
}

function renderDetail(n) {
  const f = n.fields;
  const v = n.verdict;
  const rows = [
    ["Notice number", f.notice_no, n.evidence.notice_no],
    ["Subject", f.subject, n.evidence.subject],
    ["Issued by", f.authority, n.evidence.authority],
    ["Dated", human(f.issued_date), n.evidence.issued_date],
    ["Applies from", human(f.effective_from), n.evidence.effective_from],
    ["Valid until", f.valid_until ? human(f.valid_until) : (f.valid_until_phrase || "no end date written"), n.evidence.valid_until],
    ["Applies to", f.audience, n.evidence.audience],
    ["Read by", n.ocr, null],
  ].filter(([, value]) => value);

  const chain = (v.chain || []).map((step) => `
    <li><strong>No. ${esc(step.notice_no)}</strong> - ${esc(step.subject || "")}
      <span class="muted">${esc(human(step.issued_date))} · ${esc(step.relation === "amends" ? "amended it" : step.relation === "cancels" ? "cancelled it" : "replaced it")}</span>
    </li>`).join("");

  $("#detail").innerHTML = `
    <div class="status-bar ${esc(v.status)}"></div>
    <div class="detail-in">
      <h3>${esc(v.headline)}</h3>
      <p class="detail-text">${esc(v.detail)}</p>
      ${v.replacement ? `<p class="muted">Read instead: <a href="#/n/${esc(v.replacement.id)}">No. ${esc(v.replacement.notice_no)}</a> ${esc(v.replacement.subject || "")}</p>` : ""}
      <dl class="meta">
        ${rows.map(([k, value, ev]) => `
          <dt>${esc(k)}</dt>
          <dd>${esc(value)}${ev ? `<span class="ev">${esc(ev)}</span>` : ""}</dd>`).join("")}
      </dl>
      ${chain ? `<p class="sub">What came after it</p><ul class="chain">${chain}</ul>` : ""}
      ${(v.reasons || []).length ? `<p class="sub">Why</p><ul class="chain">${v.reasons.map((r) => `<li>${esc(r)}</li>`).join("")}</ul>` : ""}
      <p class="sub">The document</p>
      <pre class="source">${esc((n.text || "").slice(0, 4000))}</pre>
      <div class="row-actions">
        <button class="ghost" id="copyLink">Copy share link</button>
        <button class="ghost" id="deleteBtn">Remove from file</button>
        <span class="muted" id="copyMsg"></span>
      </div>
    </div>`;

  $("#copyLink").addEventListener("click", async () => {
    const link = `${location.origin}/#/n/${n.id}`;
    try {
      await navigator.clipboard.writeText(link);
      $("#copyMsg").textContent = "Link copied.";
    } catch {
      $("#copyMsg").textContent = link;
    }
  });
  $("#deleteBtn").addEventListener("click", async () => {
    await api(`/api/notices/${n.id}`, { method: "DELETE" });
    state.current = null;
    location.hash = "";
    await load();
  });
}

async function select(id) {
  state.current = id;
  renderList();
  const body = await api(`/api/notices/${id}`);
  renderDetail(body.notice);
  if (location.hash !== `#/n/${id}`) history.replaceState(null, "", `#/n/${id}`);
}

async function load() {
  const body = await api("/api/notices");
  state.notices = body.notices || [];
  renderList();
  if (state.notices.length && !state.current && !location.hash) select(state.notices[0].id);
  const match = location.hash.match(/^#\/n\/(.+)$/);
  if (match && state.notices.some((n) => n.id === match[1])) {
    state.current = match[1];
    renderList();
    const one = await api(`/api/notices/${match[1]}`);
    renderDetail(one.notice);
  }
}

async function ask(question) {
  const box = $("#answer");
  box.hidden = false;
  box.innerHTML = `<p class="muted">Checking the notices on file...</p>`;
  try {
    const body = await api("/api/ask", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question }),
    });
    const v = body.verdict;
    box.innerHTML = `
      <h3>${esc(body.answer)}</h3>
      ${v ? `<p class="muted">Checked ${esc(v.checked_on)}${body.notice ? ` · <a href="#/n/${esc(body.notice.id)}">open No. ${esc(body.notice.fields.notice_no || "")}</a>` : ""}</p>` : ""}`;
  } catch (err) {
    box.innerHTML = `<p class="muted">${esc(err.message)}</p>`;
  }
}

async function uploadFile(file) {
  $("#modalMsg").textContent = `Reading ${file.name}...`;
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  try {
    const body = await api("/api/notices", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ filename: file.name, content_base64: btoa(binary) }),
    });
    closeModal();
    await load();
    select(body.notice.id);
  } catch (err) {
    $("#modalMsg").textContent = err.message;
  }
}

function openModal() { $("#modal").hidden = false; $("#modalMsg").textContent = ""; }
function closeModal() { $("#modal").hidden = true; }

$("#uploadBtn").addEventListener("click", openModal);
$("#closeModal").addEventListener("click", closeModal);
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });
$("#file").addEventListener("change", (e) => { if (e.target.files[0]) uploadFile(e.target.files[0]); });

const drop = $("#drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]); });

$("#pasteBtn").addEventListener("click", async () => {
  const text = $("#pasteText").value.trim();
  if (!text) return;
  try {
    const body = await api("/api/notices", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text, filename: "pasted notice" }),
    });
    closeModal();
    await load();
    select(body.notice.id);
  } catch (err) {
    $("#modalMsg").textContent = err.message;
  }
});

$("#sampleBtn").addEventListener("click", async () => {
  await api("/api/samples", { method: "POST" });
  await load();
});

$("#askForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#ask").value.trim();
  if (q) ask(q);
});

window.addEventListener("hashchange", () => {
  const match = location.hash.match(/^#\/n\/(.+)$/);
  if (match) select(match[1]);
});

// A question can be linked to: /?q=Is+ABV%2FACA%2F2026%2F097+still+valid
const linked = new URLSearchParams(location.search).get("q");
if (linked) {
  $("#ask").value = linked;
  ask(linked);
}

load().catch((err) => {
  $("#detail").innerHTML = `<p class="pad muted">${esc(err.message)}</p>`;
});
