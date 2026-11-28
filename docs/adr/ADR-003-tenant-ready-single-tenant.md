# ADR-003: Tenant-ready single-tenant delivery before full enterprise SaaS

- Date: 2026-11-14
- Status: accepted
- Related: `docs/plans/tenant-federation/DECISION-single-tenant-first.md`,
  `docs/architecture/Tenant-Freeze-Register.md`

## Context

A full multi-tenant control plane would add provisioning, migrations, quotas,
billing, support access, and cross-tenant isolation. The project currently has
one real tenant and one public main library. Building the full control plane
before that need exists would delay the research workflow and increase the
surface that must be audited.

## Decision

Use a **tenant-ready single-tenant architecture**:

```text
one tenant + main library
tenant -> main federation when needed
no tenant -> tenant federation
TenantContext used from the start
```

Keep:

```text
E0 capability + resource scope
E1 federation_catalog + star-shaped constraints
E2 tenant stack DDL (optional)
```

Defer:

```text
E3 tenant connector
E4 gateway scope
E5 peer deny tests
E6 support access
E7 ImportSession for all tenants
E8 quota / deletion / migration
```

Resume E3–E8 only when one of the recorded triggers is true: more than three
real tenants, self-service onboarding, external customer isolation, compliance
requiring separate DB/backup, or tenant-level quota/billing.

## Why

- The expensive part is provisioning, migration, and operations, not the
  `tenant_id` column.
- A half-built multi-tenant control plane is harder to audit than a clear
  single-tenant boundary.
- TenantContext preserves the upgrade path without pretending the feature is
  already delivered.

## Consequences

- Do not describe the system as a complete SaaS multi-tenant product.
- New entry points must obtain connections and scopes from TenantContext.
- E3–E8 stay visible as deferred, not silently dropped.
- Any resumption requires a new ADR or an update to this one.
