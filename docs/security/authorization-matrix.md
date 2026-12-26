# High-Risk Authorization Matrix — F4

`tests/test_authorization_policy.py::AuthorizationMatrixTests` loads the A0
inventory and checks every high-risk route family:

```text
docs/plans/authorization/authorization-inventory.csv (202 high-risk rows)
```

For each row:

```text
materialize path placeholders
compute route action with action_for
assert resource is covered by HIGH_RISK_RESOURCES
assert action is canonical
assert owner role is allowed
assert viewer role is denied
```

A4 object matrix also verifies private objects for claim/artifact/
arbitration_case/hypothesis:

```text
owner + same workspace -> allow
same workspace other user -> deny
cross workspace -> deny
```

The A1 canonical additions make owner/pi execute permissions and
owner/pi release permissions explicit instead of being accidentally denied.
