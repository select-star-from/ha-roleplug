/*
 * A real Home Assistant for the tests in this folder: its own process, its own temporary folder.
 *
 * WHAT THIS DOES
 *     start: copies the pretend home (home/) and this RolePlug to a new folder, starts Home Assistant
 *     there and makes a user. restart, stop.
 *     start("v0.3.0"): the same, with that release of RolePlug, taken from this project's git history.
 *     useThisRolePlug: swaps it for the code in this folder, as an update does. Only while it's stopped.
 *     addAutomation: one written as text, such as an example from the README.
 *     ask: Home Assistant's own API, signed in as that user. stateOf, savedAutomations, savedSwitches.
 *     signIn: a browser page starts out signed in, so no test depends on the login screen.
 * READS
 *     HASS: the command that starts Home Assistant ("hass" if it isn't set).
 * WRITES
 *     Only the temporary folder, removed by stop.
 */
import { execFileSync, spawn } from "node:child_process";
import { randomInt } from "node:crypto";
import { appendFileSync, cpSync, mkdirSync, mkdtempSync, openSync, readFileSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const HOME = fileURLToPath(new URL("home/", import.meta.url));
const ROLEPLUG = fileURLToPath(new URL("../../custom_components/roleplug/", import.meta.url));
const PROJECT = fileURLToPath(new URL("../../", import.meta.url));
const INSIDE = "custom_components/roleplug";
export const FIRST_RELEASE = "v0.3.0";
const LOG = "output.log";
const LONGEST_START_MS = 180_000; // the first start also downloads what Home Assistant still needs
// Below the ports computers use for outgoing connections. One of those could take ours during a restart,
// and Home Assistant would then start in recovery mode, without RolePlug.
const FIRST_PORT = 20_000;
const LAST_PORT = 30_000;
const LOOK_EVERY_MS = 250;
const MS = 1000;
const USER = { name: "Test", username: "test", password: "only-for-this-test", language: "en" };

const wait = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });

function isFree(port) {
  return new Promise((resolve) => {
    const server = createServer();
    server.on("error", () => resolve(false));
    server.listen(port, "127.0.0.1", () => server.close(() => resolve(true)));
  });
}

async function freePort() {
  for (;;) {
    const port = randomInt(FIRST_PORT, LAST_PORT);
    if (await isFree(port)) return port;
  }
}

const git = (...words) => execFileSync("git", ["-C", PROJECT, ...words]);

export function newestRelease() {
  const [newest] = git("tag", "--list", "v*", "--sort=-version:refname").toString().split("\n");
  if (!newest) throw new Error("This copy of the project has no releases in it. Get them with: git fetch --tags");
  return newest;
}

export class HomeAssistant {
  /* release: a version of RolePlug to start with. Without one, the code in this folder. */
  static async start(release = null) {
    const home = new HomeAssistant();
    home.folder = mkdtempSync(join(tmpdir(), "roleplug-home-"));
    cpSync(HOME, home.folder, { recursive: true });
    if (release) home.useRelease(release);
    else home.useThisRolePlug();
    home.port = await freePort();
    home.address = `http://127.0.0.1:${home.port}`;
    home.clientId = `${home.address}/`;
    try {
      await home.run();
      await home.makeUser();
      await home.untilStarted();
      await home.confirmPort();
    } catch (error) {
      const log = home.log();
      await home.stop();
      throw new Error(`Home Assistant didn't start: ${error.message}\n${log}`, { cause: error });
    }
    return home;
  }

  // As an update does: the old files go, so none can stay behind.
  emptyRolePlug() {
    const folder = join(this.folder, INSIDE);
    rmSync(folder, { recursive: true, force: true });
    mkdirSync(folder, { recursive: true });
    return folder;
  }

  useThisRolePlug() {
    cpSync(ROLEPLUG, this.emptyRolePlug(), { recursive: true });
  }

  useRelease(release) {
    this.emptyRolePlug();
    execFileSync("tar", ["-x", "-C", this.folder], { input: git("archive", release, INSIDE) });
  }

  async run() {
    const log = openSync(join(this.folder, LOG), "a");
    this.failure = null;
    this.process = spawn(process.env.HASS || "hass", ["--config", this.folder], {
      env: { ...process.env, ROLEPLUG_TEST_PORT: String(this.port) },
      stdio: ["ignore", log, log],
    });
    this.ended = new Promise((resolve) => {
      this.process.on("error", (error) => { this.failure = error.message; resolve(); });
      this.process.on("exit", (code) => { this.failure ??= `it stopped by itself (${code})`; resolve(); });
    });
    await this.until("its web server answers", async () => (await fetch(`${this.address}/api/onboarding`)).ok || this.token);
  }

  async until(what, isSo) {
    const last = Date.now() + LONGEST_START_MS;
    while (Date.now() < last) {
      if (this.failure) throw new Error(this.failure);
      try {
        if (await isSo()) return;
      } catch { /* not answering yet */ }
      await wait(LOOK_EVERY_MS);
    }
    throw new Error(`waited ${LONGEST_START_MS / MS} seconds until ${what}`);
  }

  // The other steps of the welcome screens are marked as done in home/.storage/onboarding.
  async makeUser() {
    const { auth_code: code } = await this.ask("POST", "/api/onboarding/users", { ...USER, client_id: this.clientId });
    const reply = await fetch(`${this.address}/auth/token`, {
      method: "POST",
      body: new URLSearchParams({ grant_type: "authorization_code", code, client_id: this.clientId }),
    });
    this.token = await reply.json();
  }

  // A new port has to be confirmed within five minutes, or Home Assistant goes back to the old one.
  confirmPort() {
    return this.send({ type: "http/config/promote" });
  }

  // One message to Home Assistant's websocket, where some things are only possible.
  send(message) {
    return new Promise((resolve, reject) => {
      const socket = new WebSocket(`${this.address.replace("http", "ws")}/api/websocket`);
      const finish = (how, result) => { socket.close(); how(result); };
      socket.onerror = () => reject(new Error("the websocket doesn't answer"));
      socket.onmessage = ({ data }) => {
        const reply = JSON.parse(data);
        if (reply.type === "auth_required") socket.send(JSON.stringify({ type: "auth", access_token: this.token.access_token }));
        else if (reply.type === "auth_ok") socket.send(JSON.stringify({ id: 1, ...message }));
        else if (reply.success) finish(resolve, reply.result);
        else finish(reject, new Error(`${message.type}: ${reply.error?.message || reply.message}`));
      };
    });
  }

  async untilStarted() {
    await this.until("everything is loaded", async () => (await this.ask("GET", "/api/config")).state === "RUNNING");
    if ((await this.ask("GET", "/api/config")).recovery_mode) throw new Error("it started in recovery mode; its log says why");
  }

  async restart() {
    await this.end();
    await this.startAgain();
  }

  async startAgain() {
    await this.run();
    await this.untilStarted();
  }

  // Asks it to stop, as a normal restart does: that's when it saves what it was still holding.
  async end() {
    this.failure ??= "it was stopped";
    this.process.kill("SIGTERM");
    await this.ended;
  }

  async stop() {
    if (this.process) await this.end();
    rmSync(this.folder, { recursive: true, force: true });
  }

  async ask(method, path, body) {
    const reply = await fetch(this.address + path, {
      method,
      headers: { "Content-Type": "application/json", ...(this.token ? { Authorization: `Bearer ${this.token.access_token}` } : {}) },
      body: body && JSON.stringify(body),
    });
    if (!reply.ok) throw new Error(`${method} ${path}: ${reply.status} ${await reply.text()}`);
    return reply.json();
  }

  act(action, entityId, data = {}) {
    return this.ask("POST", `/api/services/${action.replace(".", "/")}`, { entity_id: entityId, ...data });
  }

  async stateOf(entityId) {
    return (await this.ask("GET", `/api/states/${entityId}`)).state;
  }

  async addAutomation(id, yaml) {
    const [first, ...others] = [`id: ${id}`, ...yaml.trim().split("\n")];
    appendFileSync(join(this.folder, "automations.yaml"), [`- ${first}`, ...others.map((line) => `  ${line}`), ""].join("\n"));
    await this.ask("POST", "/api/services/automation/reload", {});
  }

  savedAutomations() {
    return readFileSync(join(this.folder, "automations.yaml"), "utf8");
  }

  // {name: settings} of every virtual switch, as Home Assistant keeps them.
  savedSwitches() {
    const { data } = JSON.parse(readFileSync(join(this.folder, ".storage", "core.config_entries"), "utf8"));
    const roleplug = data.entries.find((entry) => entry.domain === "roleplug");
    return Object.fromEntries(roleplug.subentries.map((each) => [each.title, { id: each.subentry_id, ...each.data }]));
  }

  log() {
    return readFileSync(join(this.folder, LOG), "utf8");
  }

  async signIn(page) {
    const tokens = { ...this.token, hassUrl: this.address, clientId: this.clientId, expires: Date.now() + this.token.expires_in * MS };
    await page.addInitScript((saved) => localStorage.setItem("hassTokens", saved), JSON.stringify(tokens));
  }
}
