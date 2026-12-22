import { createAgentSession, DefaultResourceLoader, getAgentDir, ModelRuntime, SessionManager } from "@earendil-works/pi-coding-agent";
import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const PROTOCOL = "scipal.ts-agent.v1";

function readRequest() {
  const line = readFileSync(0, "utf8").split(/\r?\n/).find((item) => item.trim());
  if (!line) throw new Error("missing request");
  const request = JSON.parse(line);
  if (request.protocol !== PROTOCOL) throw new Error("bad protocol");
  if (request.action !== "complete") throw new Error("unsupported action");
  return request;
}

async function main() {
  const request = readRequest();
  const modelRuntime = await ModelRuntime.create();
  const available = await modelRuntime.getAvailable();
  const preferred = process.env.SCIPAL_PI_MODEL || "deepseek/deepseek-chat";
  const model = available.find((item) => `${item.provider}/${item.id}` === preferred)
    || available.find((item) => String(item.provider || "").toLowerCase() === "deepseek")
    || available[0];
  if (!model) throw new Error("no available Pi model; configure DEEPSEEK_API_KEY");
  const resourceLoader = new DefaultResourceLoader({
    cwd: process.cwd(),
    agentDir: getAgentDir(),
    additionalExtensionPaths: [
      path.join(path.dirname(fileURLToPath(import.meta.url)), "index.ts"),
    ],
    noExtensions: false,
  });
  await resourceLoader.reload();
  const { session } = await createAgentSession({
    model,
    modelRuntime,
    resourceLoader,
    sessionManager: SessionManager.inMemory(),
    noTools: true,
  });
  try {
    session.subscribe((event) => {
      if (event.type === "message_update" && event.assistantMessageEvent?.type === "text_delta") {
        process.stderr.write(event.assistantMessageEvent.delta);
      }
    });
    await session.prompt(`${request.system || ""}\n\n${request.user || ""}`);
    const text = session.getLastAssistantText();
    if (!text || !String(text).trim()) throw new Error("empty assistant text");
    process.stdout.write(JSON.stringify({text: String(text)}) + "\n");
  } finally {
    session.dispose();
  }
}

main().catch((error) => {
  process.stderr.write(`${error?.stack || error}\n`);
  process.exitCode = 1;
});
