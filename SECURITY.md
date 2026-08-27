# Security policy

## Secrets and market data

This repository must never contain customer credentials, private keys,
certificates, production endpoints, device identifiers, entitlement receipts,
or real market-data captures. The ignore rules are a convenience, not a
security boundary.

If a secret was committed, revoke or rotate it first and then remove it from
Git history. Merely deleting the latest copy is not sufficient.

## Reporting

Report a suspected vulnerability through a private GitHub security advisory
after the repository is published. Do not include live credentials or licensed
market data in a public issue.

## Scope

`Lovel2Gateway` is intentionally read-only. Any change that introduces trading,
account access, remote command execution, or automatic credential discovery
requires a separate threat model and security review.

