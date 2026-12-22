# SciPal Pi Context Anchor Extension

Pinned Pi coding agent SDK: `@earendil-works/pi-coding-agent@1.11.0`.

The extension restores SciPal's immutable Context Anchor on every `context`
event, including after Pi compaction. It reads the anchor from
`SCIPAL_TS_AGENT_CONTEXT_ANCHOR` and adds a `custom` message with
`customType=scipal-context-anchor` and `display=false`.

The Context Anchor is derived from `BioContextPack`; it is not authority and
does not replace SciPal's approval, evidence or audit state.
