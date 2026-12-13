const { app, BrowserWindow, dialog } = require("electron");
const { execFile, spawn } = require("node:child_process");
const path = require("node:path");
const http = require("node:http");

const BACKEND_PORT = 8765;
const MODEL = process.env.OLLAMA_MODEL || "qwen3:4b";
let backend;
let ollamaProcess;

function getJson(url) {
  return new Promise((resolve, reject) => {
    const request = http.get(url, (response) => {
      let body = "";
      response.setEncoding("utf8");
      response.on("data", (chunk) => { body += chunk; });
      response.on("end", () => {
        if (response.statusCode !== 200) return reject(new Error(`HTTP ${response.statusCode}`));
        try { resolve(JSON.parse(body)); } catch (error) { reject(error); }
      });
    });
    request.setTimeout(1500, () => request.destroy(new Error("timeout")));
    request.on("error", reject);
  });
}

function runOllama(args) {
  return new Promise((resolve) => execFile("ollama", args, { windowsHide: true }, (error, stdout) => resolve({ error, stdout: stdout || "" })));
}

async function prepareOllama() {
  const first = await runOllama(["list"]);
  if (first.error) {
    await dialog.showMessageBox({ type: "info", title: "Offline mode", message: "Ollama was not found. Edda's Writ will continue in offline rules mode.", detail: "Install Ollama later and restart the app to enable local AI." });
    return;
  }
  try { await getJson("http://127.0.0.1:11434/api/tags"); }
  catch {
    ollamaProcess = spawn("ollama", ["serve"], { detached: true, windowsHide: true, stdio: "ignore" });
    ollamaProcess.unref();
    await new Promise((resolve) => setTimeout(resolve, 1200));
  }
  const models = await runOllama(["list"]);
  if (!models.stdout.split(/\r?\n/).some((line) => line.startsWith(MODEL + " "))) {
    const answer = await dialog.showMessageBox({ type: "question", buttons: ["Download model", "Use offline mode"], defaultId: 0, cancelId: 1, title: "Enable local AI", message: `${MODEL} is not installed.`, detail: "The first download may be large and uses local disk and bandwidth." });
    if (answer.response === 0) {
      const result = await runOllama(["pull", MODEL]);
      if (result.error) await dialog.showMessageBox({ type: "warning", title: "Model unavailable", message: "The model could not be downloaded. Continuing in offline rules mode." });
    }
  }
}

function waitForBackend() {
  return new Promise((resolve, reject) => {
    const started = Date.now();
    const poll = () => getJson(`http://127.0.0.1:${BACKEND_PORT}/api/health`).then(resolve).catch(() => {
      if (Date.now() - started > 15000) reject(new Error("Python backend did not start"));
      else setTimeout(poll, 250);
    });
    poll();
  });
}

async function startBackend() {
  const executable = app.isPackaged
    ? path.join(process.resourcesPath, "backend", "eddas-writ-backend.exe")
    : process.platform === "win32" ? "py" : "python3";
  const args = app.isPackaged
    ? ["--host", "127.0.0.1", "--port", String(BACKEND_PORT), "--save", path.join(app.getPath("userData"), "web_saves")]
    : ["-3", "-m", "eddas_writ.web", "--host", "127.0.0.1", "--port", String(BACKEND_PORT), "--save", path.join(app.getPath("userData"), "web_saves")];
  backend = spawn(executable, args, { cwd: app.isPackaged ? app.getPath("userData") : path.resolve(__dirname, ".."), windowsHide: true, stdio: "ignore" });
  backend.on("error", (error) => dialog.showErrorBox("Backend error", error.message));
  await waitForBackend();
}

async function createWindow() {
  const window = new BrowserWindow({ width: 1280, height: 820, minWidth: 900, minHeight: 620, title: "Edda's Writ", webPreferences: { contextIsolation: true, nodeIntegration: false } });
  await window.loadFile(path.join(__dirname, "frontend", "out", "index.html"));
}

app.whenReady().then(async () => {
  try { await prepareOllama(); await startBackend(); await createWindow(); }
  catch (error) { dialog.showErrorBox("Edda's Writ could not start", error.message); app.quit(); }
});
app.on("window-all-closed", () => { if (backend && !backend.killed) backend.kill(); if (process.platform !== "darwin") app.quit(); });
