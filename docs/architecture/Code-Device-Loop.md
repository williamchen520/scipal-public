# CodeAuthoring → Peripheral Device Loop (E16)

`services/runtime/code_device_loop.py` connects an approved code derivation to
a registered peripheral execution site.

## Flow

```text
code derivation: test_status=passed, status=approved
  -> registered ExecutionSite: status=online, capabilities, tool allowlist
  -> signed SiteContractBundle
  -> SiteRunner verifies bundle and device policy
  -> execution backend runs code
  -> status / collect / cancel
  -> artifact refs returned to the loop record
```

## Contract behavior

```text
unregistered device -> device_not_registered
offline device -> device_offline
tests not passed -> tests_not_passed
code not approved -> code_not_approved
tool not allowlisted -> tool_not_allowed
data class denied -> data_class_denied
duplicate idempotency key -> existing execution, duplicate=True
cancel -> cancelled
```

The loop carries `derivation_id`, `code_digest`, `site_id`, `run_id`,
`runner_job_id`, status and artifact refs so the code version, device and
execution can be correlated.
