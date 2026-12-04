// Load a page in headless Chrome and print its console messages and uncaught errors.
//   node .claude/skills/frontend-iterate/console.mjs <url>
// Exit code 1 if anything was logged at error level. Uses the Chrome DevTools
// protocol; needs Node 22+.
import { spawn } from "node:child_process";

const url = process.argv[2];
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ["--headless=new", "--remote-debugging-port=9334", "--user-data-dir=" + process.env.TMPDIR + "/cdp-console", "about:blank"],
  { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));

let tabs;
for (let i = 0; i < 50 && !tabs; i++) {
  try { tabs = await (await fetch("http://127.0.0.1:9334/json")).json(); } catch { await sleep(200); }
}
const ws = new WebSocket(tabs.find(t => t.type === "page").webSocketDebuggerUrl);
await new Promise(r => (ws.onopen = r));

let id = 0, errors = 0;
const send = (method, params = {}) => ws.send(JSON.stringify({ id: ++id, method, params }));
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.method === "Runtime.consoleAPICalled") {
    const text = m.params.args.map(a => a.value ?? a.description ?? "").join(" ");
    if (m.params.type === "error") errors++;
    console.log(`[${m.params.type}] ${text}`);
  } else if (m.method === "Runtime.exceptionThrown") {
    errors++;
    const d = m.params.exceptionDetails;
    console.log(`[uncaught] ${d.exception?.description ?? d.text}`);
  } else if (m.method === "Log.entryAdded" && m.params.entry.level === "error") {
    errors++;
    console.log(`[${m.params.entry.source}] ${m.params.entry.text} ${m.params.entry.url ?? ""}`);
  }
};
send("Runtime.enable"); send("Log.enable"); send("Page.enable");
send("Page.navigate", { url });
await sleep(3000);
ws.close(); chrome.kill();
console.log(errors ? `${errors} error(s)` : "no errors");
process.exit(errors ? 1 : 0);
