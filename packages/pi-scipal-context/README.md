# SciPal Pi Context Anchor Extension

Pinned Pi coding agent SDK: `@earendil-works/pi-coding-agent@1.11.0`.

The extension restores SciPal's immutable Context Anchor on every `context`
event, including after Pi compaction. It reads the anchor from
`SCIPAL_TS_AGENT_CONTEXT_ANCHOR` and adds a `custom` message with
`customType=scipal-context-anchor` and `display=false`.

The Context Anchor is derived from `BioContextPack`; it is not authority and
does not replace SciPal's approval, evidence or audit state.

`bridge.mjs` is the JSON-stdio bridge used by the SciPal benchmark provider:

```text
node packages/pi-scipal-context/bridge.mjs
```

It creates an in-memory Pi session, loads only this extension, and returns
`{"text": ...}` for one `scipal.ts-agent.v1` request.
