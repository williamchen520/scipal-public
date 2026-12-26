# Refactor: E16 CodeAuthoring to Peripheral Device Loop

[OVERWRITE_ALLOW]

## Why

Code authoring, code derivations, signed site bundles, SiteRunner and device
registration existed separately. E16 provides a single execution-facing loop
that refuses unapproved/untested code, lacks a device, or runs on an offline
device.

## Implementation

```text
services/runtime/code_device_loop.py
  CodeDeviceExecution
  CodeDeviceLoop
  code derivation approval/test checks
  device registration/status/tool/data-class checks
  signed bundle + SiteRunner execution
  status/collect/cancel and idempotency

tests/test_site_contract_bridge.py
  registered device submit/status/collect
  missing/offline device rejection
  cancel state
  duplicate idempotency key
```

## Boundaries

```text
code/device state comes from existing CodeWorkspaceRegistry and SiteRegistry
execution transport remains SiteRunner + BioRunnerPort
no hardware protocol is hardcoded
```
