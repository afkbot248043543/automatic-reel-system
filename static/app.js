"use strict";
const $ = (s, el=document) => el.querySelector(s);
let STATE = null;

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body)});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
  return data;
}
const esc = s => String(s ?? "").replace(/[&<>"']/g,
  c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = n => Number(n || 0).toLocaleString("en-IN");

async function load() {
  STATE = await api("/api/state");
  renderInstagram();
  renderStats(); renderChannels(); renderReels(); renderDrafts(); renderRun();
  const vm = await api("/api/viral-method");
  $("#viralText").value = vm.content;
  $("#ruleCount").textContent = vm.rule_count;
}

function renderInstagram() {
  const ig = STATE.instagram || {connected: false, usernames: [], auto_publish: true};
  const banner = $("#igBanner");
  if (ig.connected) {
    banner.className = "banner ok";
    banner.innerHTML = `✅ <b>Instagram connected hai</b> — @${esc(ig.usernames.join(", @"))}. ` +
      (ig.auto_publish
        ? "Auto-publish <b>ON</b> hai: approved + scheduled drafts Instagram par schedule ho jayenge."
        : "Auto-publish <b>OFF</b> hai — neeche toggle se on karo.");
  } else {
    banner.className = "banner warn";
    banner.innerHTML = "<b>Instagram connect nahi hai</b> — auto-publish tabhi chalega jab " +
      "account connect hoga. Tab tak approve + schedule ke baad <b>publish package</b> " +
      "ready milega. Connect karne ke baad neeche wala refresh button dabao.";
  }
  $("#igStatus").innerHTML = ig.connected
    ? `Connected account: <b>@${esc(ig.usernames.join(", @"))}</b>` +
      (ig.dry_run ? " • <b>Dry-run mode ON hai — kuch publish nahi hoga</b>" : "")
    : "Koi Instagram account connected nahi hai." +
      (ig.error ? ` <span class="hint">(${esc(ig.error)})</span>` : "");
  $("#autoPublishToggle").checked = !!ig.auto_publish;
  $("#igAccountPick").innerHTML = ig.usernames.length > 1
    ? `<label>Publish kis account par? <select id="igAccountSel">` +
      `<option value="">— chuno —</option>` +
      ig.usernames.map(u => `<option ${u === ig.selected_username ? "selected" : ""}>${esc(u)}</option>`).join("") +
      `</select></label>` : "";
  const sel = $("#igAccountSel");
  if (sel) sel.addEventListener("change", async () => {
    await api("/api/instagram/select-account", {username: sel.value});
    $("#igMsg").textContent = "Account chun liya: @" + sel.value; load();
  });
  const log = STATE.publish_log || [];
  $("#publishLog").innerHTML = log.length
    ? `<pre class="log">${log.map(l =>
        esc(`[${l.created_at}] draft #${l.draft_id ?? "-"} ${l.event}: ${l.detail}`)).join("\n")}</pre>`
    : `<p class="hint">Abhi koi publish koshish nahi hui.</p>`;
}

function publishLabel(d) {
  return {
    "": "", not_connected: "📴 Instagram connect nahi hai",
    scheduled_on_instagram: "📅 Instagram par scheduled hai",
    published: "✅ Instagram par publish ho gaya",
    overdue: "⏰ Time nikal gaya — Publish now dabao",
    failed: "⚠️ Publish fail — neeche wajah dekho",
    failed_uncertain: "❓ Publish uncertain — pehle Instagram app check karo",
    blocked: "🚫 Publish blocked",
  }[d.publish_state || ""] ?? d.publish_state;
}

function renderStats() {
  const s = STATE.stats;
  const items = [
    [s.reels_scanned, "Reels scanned"], [s.outperformers, "Outperformers (≥3x)"],
    [s.drafts_waiting, "Drafts — Approve baaki"], [s.scheduled, "Scheduled"],
    [s.ready, "Ready to Publish"], [s.hook_rules, "Hook rules"]];
  $("#stats").innerHTML = items.map(([v, l]) =>
    `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");
}

function renderRun() {
  const r = STATE.last_run;
  $("#lastRun").innerHTML = r
    ? `<h3>Last Night Run — ${esc(r.started_at)}</h3><pre class="log">${esc(r.log)}</pre>`
    : `<p class="hint">Abhi tak Night Run nahi chala. Upar wala button dabao ya
       terminal mein <code>python3 app.py --night-run</code> chalao.</p>`;
}

function channelOptions(sel) {
  const opts = STATE.channels.map(c =>
    `<option value="${c.id}">${esc(c.name)}</option>`).join("");
  sel.innerHTML = opts;
}

function renderChannels() {
  channelOptions($("#reelChannel")); channelOptions($("#scriptChannel"));
  $("#channels").innerHTML = STATE.channels.map(c => `
    <div class="channel">
      <h3>${esc(c.name)} <span class="hint">— ${esc(c.niche)}</span></h3>
      <label>Brain (tone + rules)
        <textarea id="brain-${c.id}" rows="3">${esc(c.brain)}</textarea></label>
      <button class="btn" onclick="saveBrain(${c.id})">Brain save karo</button>
    </div>`).join("");
}

async function saveBrain(id) {
  await api(`/api/channels/${id}/brain`, {brain: $("#brain-" + id).value});
  alert("Brain save ho gaya.");
}

function renderReels() {
  $("#scriptReel").innerHTML = `<option value="">— koi nahi —</option>` +
    STATE.reels.filter(r => r.is_outperformer).map(r =>
      `<option value="${r.id}">${esc(r.title.slice(0, 50))} (${r.ratio}x)</option>`).join("");
  const rows = STATE.reels.map(r => `<tr>
    <td>${esc(r.title)} ${r.is_demo ? '<span class="badge demo">DEMO</span>' : ""}
        <br><span class="hint">${esc(r.creator)} • ${esc(r.channel_name || "")}</span></td>
    <td>${fmt(r.views)}</td><td>${fmt(r.creator_avg_views)}</td>
    <td>${r.is_outperformer
      ? `<span class="badge hot">${r.ratio}x outperformer</span>` : r.ratio + "x"}</td>
    <td>${fmt(r.likes)} / ${fmt(r.comments)}</td>
    <td><button class="btn" onclick="showBreakdown(${r.id})">Breakdown</button></td>
  </tr>`).join("");
  $("#reelsTable").innerHTML =
    `<tr><th>Reel</th><th>Views</th><th>Creator avg</th><th>Ratio</th>
     <th>Likes / Comments</th><th></th></tr>` + rows;
}

async function showBreakdown(reelId) {
  const reel = STATE.reels.find(r => r.id === reelId);
  let bd = reel.breakdown;
  if (!bd) bd = await api(`/api/reels/${reelId}/breakdown`, {});
  const beats = (bd.beats || []).map(b => `${b.label}: ${b.text}`).join("\n");
  const scenes = (bd.scenes || []).map(s => `Scene ${s.scene}: ${s.text}`).join("\n");
  $("#breakdownPanel").innerHTML = `
    <div class="channel">
      <h3>Breakdown — ${esc(reel.title)}</h3>
      <label>Hook <textarea id="bd-hook" rows="2">${esc(bd.hook)}</textarea></label>
      <label>Structure beats (har line: Label: text)
        <textarea id="bd-beats" rows="6">${esc(beats)}</textarea></label>
      <label>Scenes (har line: Scene N: text)
        <textarea id="bd-scenes" rows="6">${esc(scenes)}</textarea></label>
      <label>CTA <textarea id="bd-cta" rows="2">${esc(bd.cta)}</textarea></label>
      <div class="actions">
        <button class="btn primary" onclick="saveBreakdown(${reelId})">Breakdown save karo</button>
        <button class="btn" onclick="regenBreakdown(${reelId})">Transcript se dobara banao</button>
        <button class="btn" onclick="scriptFromReel(${reelId})">Is pattern par script banao</button>
      </div>
    </div>`;
  $("#breakdownPanel").scrollIntoView({behavior: "smooth"});
}

async function saveBreakdown(reelId) {
  const beats = $("#bd-beats").value.split("\n").filter(Boolean).map(line => {
    const i = line.indexOf(":");
    return i > 0 ? {label: line.slice(0, i).trim(), text: line.slice(i + 1).trim()}
                 : {label: "Beat", text: line.trim()};
  });
  const scenes = $("#bd-scenes").value.split("\n").filter(Boolean).map((line, i) => ({
    scene: i + 1, text: line.replace(/^Scene \d+:\s*/, "")}));
  await api(`/api/reels/${reelId}/breakdown`, {
    hook: $("#bd-hook").value, beats, scenes, cta: $("#bd-cta").value});
  alert("Breakdown save ho gaya."); load();
}

async function regenBreakdown(reelId) {
  await api(`/api/reels/${reelId}/breakdown`, {});
  await load(); showBreakdown(reelId);
}

async function scriptFromReel(reelId) {
  const reel = STATE.reels.find(r => r.id === reelId);
  const topic = reel.title.replace(/^DEMO:\s*/, "");
  await api("/api/scripts/generate",
    {topic, channel_id: reel.channel_id, reel_id: reelId});
  alert("Script draft ban gaya — neeche Drafts mein dekho."); load();
}

function statusLabel(d) {
  return {draft: "Draft — Approve baaki", approved: "Approved",
    rejected: "Rejected", scheduled: "Scheduled: " + (d.scheduled_at || ""),
    ready: "Ready to Publish"}[d.status] || d.status;
}

function renderDrafts() {
  if (!STATE.drafts.length) {
    $("#drafts").innerHTML = `<p class="hint">Abhi koi draft nahi. Script banao ya Night Run chalao.</p>`;
    return;
  }
  $("#drafts").innerHTML = STATE.drafts.map(d => `
  <div class="draft" id="draft-${d.id}">
    <h3>${esc(d.title)}
      ${d.is_demo ? '<span class="badge demo">DEMO</span>' : ""}
      ${d.is_trial ? '<span class="badge trial">TRIAL</span>' : ""}
      <span class="badge status-${esc(d.status)}">${esc(statusLabel(d))}</span></h3>
    <div class="meta">#${d.id} • ${esc(d.channel_name || "")} • Topic: ${esc(d.topic)}
      • ${d.script.split(/\s+/).filter(Boolean).length} shabd
      ${d.has_audio ? "• 🎙 voiceover upload hai" : "• voiceover nahi hai (DEMO silent render hoga)"}
      ${d.render_is_demo && d.video_url ? "• <b>DEMO render hai — Instagram par publish nahi hoga</b>" : ""}
      ${publishLabel(d) ? `• <b>${esc(publishLabel(d))}</b>` : ""}
      ${d.publish_error ? `<br><span class="hint">${esc(d.publish_error)}</span>` : ""}
    </div>
    <textarea id="script-${d.id}">${esc(d.script)}</textarea>
    <label>Caption (package mein jayegi)
      <textarea id="caption-${d.id}" rows="4" readonly>${esc(d.caption)}</textarea></label>
    ${d.video_url ? `<video controls src="${esc(d.video_url)}"></video>` : ""}
    <div class="actions">
      <button class="btn" onclick="saveDraft(${d.id})">Script save</button>
      <a class="btn" href="/api/drafts/${d.id}/script.txt">script.txt export (Cartesia ke liye)</a>
      <input type="file" id="audio-${d.id}" accept=".mp3,.wav,.m4a,.ogg">
      <button class="btn" onclick="uploadAudio(${d.id})">Voiceover upload</button>
      <button class="btn" onclick="renderDraft(${d.id}, false)">Render karo</button>
      <button class="btn" onclick="renderDraft(${d.id}, true)">DEMO render</button>
    </div>
    <div class="actions">
      <button class="btn approve" onclick="draftAction(${d.id},'approve')">✅ Approve</button>
      <button class="btn reject" onclick="draftAction(${d.id},'reject')">Reject</button>
      <input type="datetime-local" id="when-${d.id}">
      <button class="btn" onclick="scheduleDraft(${d.id})">Schedule karo</button>
      <button class="btn" onclick="draftAction(${d.id},'trial')">3 Trial Reels banao</button>
      <a class="btn" href="/api/drafts/${d.id}/package.zip">Publish package download</a>
      ${["approved", "scheduled", "ready"].includes(d.status) && d.scheduled_at &&
        !["scheduled_on_instagram", "published"].includes(d.publish_state)
        ? `<button class="btn primary" onclick="publishDraft(${d.id})">📸 Instagram par ${d.publish_state === "overdue" || d.status === "ready" ? "Publish now" : "schedule karo"}</button>`
        : ""}
    </div>
  </div>`).join("");
}

async function saveDraft(id) {
  const d = STATE.drafts.find(x => x.id === id);
  await api(`/api/drafts/${id}/update`,
    {script: $("#script-" + id).value, title: d.title, topic: d.topic});
  alert("Script save ho gaya."); load();
}
async function uploadAudio(id) {
  const input = $("#audio-" + id);
  if (!input.files.length) { alert("Pehle audio file chuno."); return; }
  const file = input.files[0];
  const res = await fetch(
    `/api/drafts/${id}/audio?filename=${encodeURIComponent(file.name)}`,
    {method: "POST", body: await file.arrayBuffer()});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { alert(data.error || "Upload fail"); return; }
  alert("Voiceover upload ho gaya. Ab Render karo."); load();
}
async function renderDraft(id, demo) {
  const btns = document.querySelectorAll(`#draft-${id} .btn`);
  btns.forEach(b => b.disabled = true);
  try {
    const r = await api(`/api/drafts/${id}/render`, {demo});
    alert(`Render taiyaar: ${r.render.duration}s, ${r.render.width}x${r.render.height}, audio: ${r.render.audio_mode}`);
  } catch (e) { alert("Render fail: " + e.message); }
  load();
}
async function draftAction(id, action) {
  const r = await api(`/api/drafts/${id}/${action}`, {});
  if (action === "trial") alert("3 trial drafts ban gaye: " + r.trial_draft_ids.join(", "));
  load();
}
async function scheduleDraft(id) {
  const when = $("#when-" + id).value;
  if (!when) { alert("Pehle date/time chuno."); return; }
  const r = await api(`/api/drafts/${id}/schedule`, {scheduled_at: when});
  alert("Schedule ho gaya." + (r.publish ? "\n" + r.publish.message : ""));
  load();
}

async function publishDraft(id) {
  const d = STATE.drafts.find(x => x.id === id);
  const nowMode = d && (d.publish_state === "overdue" || d.status === "ready");
  if (nowMode && !confirm("Yeh reel abhi Instagram par publish ho jayegi. Pakka?")) return;
  try {
    const r = await api(`/api/drafts/${id}/publish`, {mode: nowMode ? "now" : "auto"});
    alert(r.publish.message);
  } catch (e) { alert("Publish nahi hua: " + e.message); }
  load();
}

// ------------------------------------------------------------ forms
$("#reelForm").addEventListener("submit", async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.channel_id = Number(body.channel_id);
  ["views", "creator_avg_views", "likes", "comments"]
    .forEach(k => body[k] = Number(body[k] || 0));
  await api("/api/reels", body);
  e.target.reset(); load();
});

$("#metaBtn").addEventListener("click", async () => {
  const form = $("#reelForm");
  const url = form.url.value.trim();
  if (!url) { $("#metaMsg").textContent = "Pehle URL daalo."; return; }
  $("#metaMsg").textContent = "Metadata la raha hoon...";
  try {
    const meta = await api("/api/reels/metadata", {url});
    form.creator.value = meta.creator || "";
    form.title.value = meta.title || "";
    form.likes.value = meta.likes || 0;
    form.comments.value = meta.comments || 0;
    form.transcript.value = meta.caption || "";
    $("#metaMsg").textContent =
      "Caption/author/likes/comments aa gaye. Views + creator avg khud bharo, phir add karo.";
  } catch (err) { $("#metaMsg").textContent = "Nahi mila: " + err.message; }
});

$("#csvBtn").addEventListener("click", async () => {
  const r = await api("/api/reels/import-csv",
    {csv: $("#csvText").value, channel_id: Number($("#reelChannel").value)});
  $("#csvMsg").textContent = r.added + " reels import ho gayi.";
  load();
});

$("#viralSave").addEventListener("click", async () => {
  const r = await api("/api/viral-method", {content: $("#viralText").value});
  $("#viralMsg").textContent = "Save ho gaya. Hook rules: " + r.rule_count;
  load();
});

$("#scriptForm").addEventListener("submit", async e => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const reelId = fd.get("reel_id");
  const r = await api("/api/scripts/generate", {
    topic: fd.get("topic"), channel_id: Number(fd.get("channel_id")),
    reel_id: reelId ? Number(reelId) : null});
  $("#scriptMsg").textContent =
    `Draft #${r.draft.id} ban gaya. ${r.note}`;
  load();
});

$("#nightRunBtn").addEventListener("click", async e => {
  e.target.disabled = true;
  e.target.textContent = "🌙 Night Run chal raha hai...";
  try {
    const r = await api("/api/night-run", {});
    alert("Night Run ho gaya. Draft #" + r.draft_id + " approval queue mein hai.");
  } catch (err) { alert("Night Run fail: " + err.message); }
  e.target.disabled = false;
  e.target.textContent = "🌙 Night Run chalao";
  load();
});

$("#autoPublishToggle").addEventListener("change", async e => {
  const r = await api("/api/settings/auto-publish", {enabled: e.target.checked});
  $("#igMsg").textContent = e.target.checked
    ? "Auto-publish ON ho gaya." + (r.sync ? " " + r.sync.message : "")
    : "Auto-publish band kar diya.";
  load();
});

$("#igSyncBtn").addEventListener("click", async e => {
  e.target.disabled = true;
  try {
    const r = await api("/api/instagram/sync", {});
    $("#igMsg").textContent = r.instagram.connected
      ? `Connected: @${r.instagram.usernames.join(", @")}. ${r.sync.message}`
      : "Abhi bhi koi account connected nahi hai — pehle connect karo.";
  } catch (err) { $("#igMsg").textContent = "Sync fail: " + err.message; }
  e.target.disabled = false;
  load();
});

load().catch(err => {
  document.body.insertAdjacentHTML("afterbegin",
    `<div class="banner warn">Load fail: ${esc(err.message)}</div>`);
});
