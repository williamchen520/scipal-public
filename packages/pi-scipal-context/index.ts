import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const MARKER = "scipal-context-anchor";
const ENV_KEY = "SCIPAL_TS_AGENT_CONTEXT_ANCHOR";

function env(): Record<string, string | undefined> {
  return (globalThis as {
    process?: { env?: Record<string, string | undefined> };
  }).process?.env ?? {};
}

function readAnchor(): string {
  const raw = String(env()[ENV_KEY] || "").trim();
  if (!raw) return "";
  try {
    return JSON.stringify(JSON.parse(raw));
  } catch {
    return "";
  }
}

export default function (pi: ExtensionAPI) {
  // Re-inject the SciPal Context Anchor before every model request. Pi's
  // compaction may summarize old messages, but the anchor is restored from
  // the SciPal provider environment and is never treated as authority.
  pi.on("context", async (event) => {
    const anchor = readAnchor();
    if (!anchor) return;
    const messages = event.messages.filter((message) => !(
      message
      && typeof message === "object"
      && "customType" in message
      && (message as { customType?: string }).customType === MARKER
    ));
    return {
      messages: [
        ...messages,
        {
          role: "custom",
          customType: MARKER,
          content: anchor,
          display: false,
          timestamp: Date.now(),
        },
      ],
    };
  });

  // Keep Pi's default compaction behavior. The anchor is restored by the
  // context hook above on the next provider request.
  pi.on("session_before_compact", async () => undefined);
}
