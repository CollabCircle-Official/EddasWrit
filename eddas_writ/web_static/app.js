const $ = (id) => document.getElementById(id);
let busy = false;

async function request(url, options = {}) {
  const response = await fetch(url, { headers: { "Content-Type": "application/json", ...(options.headers || {}) }, ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data;
}

function showError(error) { $("message").textContent = error.message || "Something went wrong."; }
function setBusy(value) {
  busy = value;
  document.querySelectorAll("button").forEach((button) => { button.disabled = value; });
}

function render(data) {
  const s = data.state;
  $("role").textContent = `${s.role[0].toUpperCase()}${s.role.slice(1)} · ${s.gate}`;
  $("hours").textContent = s.hours;
  $("scene-label").textContent = s.scene;
  $("scene-title").textContent = data.scene.title;
  $("scene-description").textContent = data.scene.description;
  $("message").textContent = data.error || data.message || "";
  $("fact-role").textContent = s.role;
  $("fact-guard").textContent = s.guard;
  $("fact-gate").textContent = s.gate;
  $("fact-location").textContent = data.location;
  $("inventory").textContent = s.inventory.length ? `Pack: ${s.inventory.join(", ")}` : "Pack: empty";
  $("authority").textContent = data.entitled ? (data.registry_verified ? "Entitlement verified by the Crown registry." : "Warning: entitlement is not registry-backed.") : "No protected entitlement is active.";
  const dialogue = $("dialogue");
  dialogue.textContent = data.dialogue || "";
  dialogue.classList.toggle("hidden", !data.dialogue);
  const actions = $("actions"); actions.innerHTML = "";
  data.actions.forEach((item) => {
    const button = document.createElement("button"); button.textContent = item.label;
    button.onclick = () => act(item.id); actions.appendChild(button);
  });
  $("talk-form").classList.toggle("hidden", !data.actions.some((a) => a.id === "talk"));
  $("beliefs").innerHTML = data.beliefs.length ? "<strong>Remembered claims</strong>" + data.beliefs.map((b) => `<div class="journal-item">#${b.id} ${b.npc}: ${b.predicate}=${b.value}<small>${b.source_type} · ${b.source} · confidence ${b.confidence}</small></div>`).join("") : "No remembered claims yet.";
  $("decisions").innerHTML = data.decisions.length ? "<strong>Passage decisions</strong>" + data.decisions.map((d) => `<div class="journal-item">${d.allowed ? "Allowed" : "Denied"}: ${d.reason}<small>${d.condition} · ${d.action}</small></div>`).join("") : "";
}

async function refresh() { try { render(await request("/api/state")); } catch (error) { showError(error); } }
async function act(action, text = "") {
  if (busy) return;
  setBusy(true);
  try { render(await request("/api/action", { method: "POST", body: JSON.stringify({ action, text }) })); }
  catch (error) { showError(error); }
  finally { setBusy(false); }
}

$("talk-form").onsubmit = (event) => { event.preventDefault(); const input = $("talk-text"); act("talk", input.value); input.value = ""; };
$("refresh-button").onclick = refresh;
$("new-button").onclick = () => $("new-dialog").showModal();
$("load-button").onclick = async () => {
  try {
    const saves = (await request("/api/saves")).saves;
    const list = $("save-list"); list.innerHTML = "";
    if (!saves.length) list.textContent = "No saved journeys yet.";
    saves.forEach((save) => {
      const button = document.createElement("button");
      button.type = "button"; button.className = "save-choice";
      button.textContent = `${save.role} · ${save.scene}${save.completed ? " · complete" : ""}`;
      button.title = save.save_id;
      button.onclick = async () => {
        try { setBusy(true); render(await request("/api/load", { method: "POST", body: JSON.stringify({ save_id: save.save_id }) })); $("load-dialog").close(); }
        catch (error) { showError(error); } finally { setBusy(false); }
      };
      list.appendChild(button);
    });
    $("load-dialog").showModal();
  } catch (error) { showError(error); }
};
$("new-form").onsubmit = async (event) => {
  event.preventDefault(); const form = new FormData(event.target);
  try { setBusy(true); render(await request("/api/new", { method: "POST", body: JSON.stringify(Object.fromEntries(form)) })); $("new-dialog").close(); }
  catch (error) { showError(error); } finally { setBusy(false); }
};
refresh();
