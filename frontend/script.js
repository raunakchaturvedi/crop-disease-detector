/* KisanSeva front end. Needs i18n.js (STRINGS, t, currentLang) loaded first. */
const $ = id => document.getElementById(id);
const fileInput = $("leafImage"), uploadBox = $("uploadBox"), preview = $("imagePreview"), resultBox = $("resultBox");
const scanForm = $("scanForm"), cropSelect = $("cropSelect"), langSelect = $("language");
const authDialog = $("authDialog"), authForm = $("authForm"), authError = $("authError");
const notifBtn = $("notifBtn"), notifPanel = $("notifPanel"), notifBadge = $("notifBadge");
let user = null, mode = "login", notifs = [], lastData = null, lastCrop = "", authErrMsg = "";

const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const CROPS = ["apple", "blueberry", "cherry", "corn", "grape", "orange", "peach", "pepper", "potato", "raspberry", "soybean", "squash", "strawberry", "tomato"];
const cropKey = plant => CROPS.find(c => plant.toLowerCase().startsWith(c));
const cropName = plant => { const k = cropKey(plant); return k ? t("crop_" + k) : plant; };
const adviceLang = () => (currentLang === "hi" ? "hi" : "en"); // treatment text exists in English and Hindi only
const SERVER_ERRORS = {
  "Please enter a valid email address.": "errEmail", "Please enter your name.": "errName",
  "Password must be 8 to 128 characters.": "errPass", "An account with this email already exists. Please sign in.": "errExists",
  "Incorrect email or password.": "errCreds", "Too many attempts. Please wait a few minutes and try again.": "errMany",
  "Please check the details you entered.": "errCheck"
};
const friendly = msg => (SERVER_ERRORS[msg] ? t(SERVER_ERRORS[msg]) : msg);

/* ---------- language ---------- */
function applyLang() {
  document.documentElement.lang = currentLang;
  document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll("[data-i18n-html]").forEach(el => { el.innerHTML = t(el.dataset.i18nHtml); });
  updateUserLabels();
  setMode(mode, true);
  if (authErrMsg) authError.textContent = friendly(authErrMsg);
  if (!notifPanel.hidden) renderPanel();
  render();
}
langSelect.addEventListener("change", () => {
  currentLang = langSelect.value;
  try { localStorage.setItem("kisan_lang", currentLang); } catch (_) {}
  applyLang();
});

/* ---------- scan ---------- */
function show(html, kind) {
  resultBox.className = "result-box show" + (kind ? " " + kind : "");
  resultBox.innerHTML = html;
}

function render() {
  if (!lastData) return;
  const d = lastData;
  if (d.not_leaf) return show(`<strong class="res-title">${esc(t("notLeaf"))}</strong>${esc(t("notLeafTip"))}`, "warn");
  const top = d.results[0], pct = Math.round(top.confidence * 100);
  const mismatch = cropKey(top.plant) !== lastCrop;
  const kind = d.uncertain || mismatch ? "warn" : top.healthy ? "" : "bad";
  const fallback = !["en", "hi"].includes(currentLang);
  show(`
    <strong class="res-title">${top.healthy ? esc(t("healthy")) : esc(top.disease)}</strong>
    <span class="res-sub">${esc(cropName(top.plant))}</span>
    ${esc(t("conf"))}: ${pct}%<div class="meter"><i style="width:${pct}%"></i></div>
    ${mismatch ? `<div class="res-note">${esc(t("mismatch", { sel: t("crop_" + lastCrop), found: cropName(top.plant) }))}</div>` : ""}
    ${d.uncertain ? `<div class="res-note">${esc(t("unsure"))}</div>` : ""}
    ${fallback ? `<div class="res-note">${esc(t("langNote"))}</div>` : ""}
    <strong class="res-h">${esc(t("treat"))}</strong>${esc(top.treatment[adviceLang()])}
    <strong class="res-h">${esc(t("other"))}</strong>
    ${d.results.slice(1).map(r => `<div class="res-alt"><span>${esc(cropName(r.plant))} – ${esc(r.disease)}</span><b>${Math.round(r.confidence * 100)}%</b></div>`).join("")}
    <small>${esc(t("disc"))}</small>`, kind);
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files && fileInput.files[0];
  if (!file) return;
  if (!file.type.startsWith("image/")) {
    alert("Please choose an image file.");
    fileInput.value = "";
    return;
  }
  preview.src = URL.createObjectURL(file);
  preview.style.display = "block";
  uploadBox.querySelector(".upload-symbol").style.display = "none";
  const title = uploadBox.querySelector("strong"), sub = uploadBox.querySelector("small");
  title.removeAttribute("data-i18n");
  title.textContent = file.name;
  sub.dataset.i18n = "photoReady";
  sub.textContent = t("photoReady");
  resultBox.classList.remove("show");
  lastData = null;
});

["dragenter", "dragover"].forEach(name => uploadBox.addEventListener(name, e => { e.preventDefault(); uploadBox.style.background = "#edf7ef"; }));
["dragleave", "drop"].forEach(name => uploadBox.addEventListener(name, e => { e.preventDefault(); uploadBox.style.background = ""; }));
uploadBox.addEventListener("drop", event => {
  const file = event.dataTransfer.files[0];
  if (!file || !file.type.startsWith("image/")) return;
  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  fileInput.dispatchEvent(new Event("change"));
});

scanForm.addEventListener("submit", async event => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!cropSelect.value) return show(esc(t("pickCrop")), "warn");
  if (!file) return show(esc(t("pickPhoto")), "warn");
  if (location.protocol === "file:") return show(esc(t("offline")), "bad");

  const btn = scanForm.querySelector("button[type=submit]"), lab = btn.querySelector("[data-i18n]");
  btn.disabled = true;
  lab.textContent = t("analysing");
  try {
    const fd = new FormData();
    fd.append("file", file);
    const r = await fetch("/predict", { method: "POST", body: fd });
    if (!r.ok) {
      let detail = "";
      try { detail = (await r.json()).detail; } catch (_) {}
      throw new Error(detail || r.status);
    }
    lastData = await r.json();
    lastCrop = cropSelect.value;
    render();
    if (user) loadNotifs();
  } catch (e) {
    lastData = null;
    show(e instanceof TypeError ? esc(t("offline")) : esc(t("err") + e.message), "bad");
  } finally {
    btn.disabled = false;
    lab.textContent = t("analyse");
  }
});

/* ---------- accounts ---------- */
async function api(path, options = {}) {
  const r = await fetch(path, { credentials: "same-origin", headers: { "Content-Type": "application/json" }, ...options });
  let data = {};
  try { data = await r.json(); } catch (_) {}
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the details you entered.");
  return data;
}

function updateUserLabels() {
  const first = user ? user.name.split(" ")[0] : "";
  $("userChip").textContent = user ? t("hello", { n: first }) : "";
  $("navAuth").textContent = user ? t("navAuthOut", { n: first }) : t("navAuthIn");
}
function setUser(u) {
  user = u;
  $("signInBtn").hidden = $("registerBtn").hidden = !!u;
  $("userChip").hidden = $("signOutBtn").hidden = !u;
  updateUserLabels();
  if (u) loadNotifs(); else { setBadge(0); closePanel(); }
}

function setMode(m, keepError) {
  mode = m;
  const reg = m === "register";
  $("authTitle").textContent = reg ? t("authRegT") : t("signIn");
  $("authSub").textContent = reg ? t("authRegS") : t("authSignInS");
  $("nameRow").hidden = !reg;
  $("authPassword").autocomplete = reg ? "new-password" : "current-password";
  $("authSubmit").textContent = reg ? t("register") : t("signIn");
  $("authSwitchText").textContent = reg ? t("haveAcct") : t("newHere");
  $("authSwitch").textContent = reg ? t("signIn") : t("register");
  if (!keepError) { authErrMsg = ""; authError.textContent = ""; }
}
function openAuth(m) {
  setMode(m);
  closePanel();
  if (!authDialog.open) { authDialog.showModal ? authDialog.showModal() : authDialog.setAttribute("open", ""); }
  (m === "register" ? $("authName") : $("authEmail")).focus();
}
function closeAuth() { authDialog.close ? authDialog.close() : authDialog.removeAttribute("open"); }
async function doLogout() {
  try { await api("/api/logout", { method: "POST" }); } catch (_) {}
  setUser(null);
}

$("signInBtn").addEventListener("click", () => openAuth("login"));
$("registerBtn").addEventListener("click", () => openAuth("register"));
$("signOutBtn").addEventListener("click", doLogout);
$("authSwitch").addEventListener("click", () => setMode(mode === "login" ? "register" : "login"));
$("authClose").addEventListener("click", closeAuth);
authDialog.addEventListener("click", e => { if (e.target === authDialog) closeAuth(); });
$("navAuth").addEventListener("click", e => {
  e.preventDefault();
  document.querySelector(".desktop-nav").style.display = "none";
  user ? doLogout() : openAuth("login");
});

authForm.addEventListener("submit", async e => {
  e.preventDefault();
  authErrMsg = ""; authError.textContent = "";
  const btn = $("authSubmit");
  btn.disabled = true;
  try {
    const body = { email: $("authEmail").value, password: $("authPassword").value };
    if (mode === "register") body.name = $("authName").value;
    const d = await api(mode === "register" ? "/api/register" : "/api/login", { method: "POST", body: JSON.stringify(body) });
    authForm.reset();
    closeAuth();
    setUser(d.user);
  } catch (err) {
    authErrMsg = err instanceof TypeError ? "Cannot reach the server." : err.message;
    authError.textContent = err instanceof TypeError ? t("offline") : friendly(err.message);
  } finally {
    btn.disabled = false;
  }
});

/* ---------- notifications ---------- */
function setBadge(n) { notifBadge.hidden = !n; notifBadge.textContent = n > 99 ? "99+" : n; }
function timeAgo(sec) {
  const m = Math.round((Date.now() / 1000 - sec) / 60);
  if (m < 1) return t("justNow");
  if (m < 60) return t("minAgo", { n: m });
  const h = Math.round(m / 60);
  return h < 24 ? t("hAgo", { n: h }) : t("dAgo", { n: Math.round(h / 24) });
}
function notifText(n) {
  try {
    const o = JSON.parse(n.text);
    if (o && o.k) return t(o.k, { ...o, plant: o.plant ? cropName(o.plant) : "" });
  } catch (_) {}
  return n.text;
}
async function loadNotifs() {
  try {
    const d = await api("/api/notifications");
    notifs = d.items;
    setBadge(d.unread);
    if (!notifPanel.hidden) renderPanel();
  } catch (_) {}
}
function renderPanel() {
  const head = `<div class="notif-head">${esc(t("notifTitle"))}</div>`;
  if (!user) {
    notifPanel.innerHTML = head + `<div class="notif-empty">${esc(t("notifGuest"))}<br><br><button class="button button-small" id="notifSignIn" type="button">${esc(t("signIn"))}</button></div>`;
    $("notifSignIn").onclick = () => openAuth("login");
    return;
  }
  notifPanel.innerHTML = head + (notifs.length
    ? notifs.map(n => `<div class="notif-item${n.read ? "" : " unread"}">${esc(notifText(n))}<time>${esc(timeAgo(n.created))}</time></div>`).join("")
    : `<div class="notif-empty">${esc(t("notifEmpty"))}</div>`);
}
function closePanel() { notifPanel.hidden = true; notifBtn.setAttribute("aria-expanded", "false"); }
async function togglePanel() {
  if (!notifPanel.hidden) return closePanel();
  if (user) await loadNotifs();
  renderPanel();
  notifPanel.hidden = false;
  notifBtn.setAttribute("aria-expanded", "true");
  if (user && notifs.some(n => !n.read)) {
    try { await api("/api/notifications/read", { method: "POST" }); setBadge(0); } catch (_) {}
  }
}
notifBtn.addEventListener("click", e => { e.stopPropagation(); togglePanel(); });
document.addEventListener("click", e => { if (!e.target.closest(".notif-wrap")) closePanel(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") closePanel(); });

/* ---------- mobile menu ---------- */
$("menuBtn").addEventListener("click", () => {
  const nav = document.querySelector(".desktop-nav");
  const visible = nav.style.display === "flex";
  nav.style.display = visible ? "none" : "flex";
  nav.style.position = "absolute";
  nav.style.top = "72px";
  nav.style.left = "0";
  nav.style.right = "0";
  nav.style.padding = "20px";
  nav.style.background = "#fff";
  nav.style.flexDirection = "column";
  nav.style.boxShadow = "0 12px 20px #173c2b12";
});

/* ---------- start ---------- */
try {
  const saved = localStorage.getItem("kisan_lang");
  if (saved && LANGS.includes(saved)) currentLang = saved;
} catch (_) {}
langSelect.value = currentLang;
applyLang();
api("/api/me").then(d => setUser(d.user)).catch(() => setUser(null));
