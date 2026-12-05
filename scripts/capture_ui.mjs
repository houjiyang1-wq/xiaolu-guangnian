import { writeFile } from "node:fs/promises";

const port = Number(process.env.CDP_PORT || 9223);
const width = Number(process.env.VIEWPORT_WIDTH || 390);
const height = Number(process.env.VIEWPORT_HEIGHT || 844);
const out = process.env.SCREENSHOT_PATH || "ui-home.png";
const targetUrl = process.env.TARGET_URL || "http://127.0.0.1:8787/";
const view = process.env.VIEW || "home";

const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
const target = targets.find((item) => item.type === "page");
if (!target?.webSocketDebuggerUrl) {
  throw new Error("No Chrome page target found");
}

const socket = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  socket.addEventListener("open", resolve, { once: true });
  socket.addEventListener("error", reject, { once: true });
});

let requestId = 0;
const pending = new Map();
socket.addEventListener("message", (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) {
      reject(new Error(message.error.message));
    } else {
      resolve(message.result);
    }
  }
});

function command(method, params = {}) {
  requestId += 1;
  socket.send(JSON.stringify({ id: requestId, method, params }));
  return new Promise((resolve, reject) => {
    pending.set(requestId, { resolve, reject });
  });
}

await command("Page.enable");
await command("Runtime.enable");
await command("Emulation.setDeviceMetricsOverride", {
  width,
  height,
  deviceScaleFactor: 1,
  mobile: true,
  screenWidth: width,
  screenHeight: height,
});
await command("Page.navigate", { url: targetUrl });
await new Promise((resolve) => setTimeout(resolve, 1200));

if (view !== "home") {
  await command("Runtime.evaluate", {
    expression: `document.querySelector('[data-view-target="${view}"]').click()`,
    awaitPromise: true,
  });
  await new Promise((resolve) => setTimeout(resolve, 500));
}

if (process.env.EVAL_EXPRESSION) {
  const evaluated = await command("Runtime.evaluate", {
    expression: process.env.EVAL_EXPRESSION,
    awaitPromise: true,
    returnByValue: true,
  });
  console.log(JSON.stringify(evaluated.result?.value, null, 2));
}

const result = await command("Page.captureScreenshot", {
  format: "png",
  fromSurface: true,
  captureBeyondViewport: false,
});
await writeFile(out, Buffer.from(result.data, "base64"));
socket.close();
console.log(out);
