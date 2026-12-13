---
id: 20261213-04-lan-mode-mdns-hostname-advertisement-and-host
title: "LAN mode, mDNS hostname advertisement, and Host allowlist"
type: feature
priority: high
status: todo
created: 2026-12-13
updated: 2026-12-13
closed:
notes: "Execution gated until PerfPhaseB and Phase 2 Ask contract stabilize"
parent:
depends_on:
- 20261213-03-async-http-static-server-csp-range-etag-gzip-and
subtasks: []
---

## Description

Implement localhost-default binding (`127.0.0.1`), opt-in `--listen` LAN appliance mode, `--hostname <name>` mDNS `.local` advertisement (`tools/caixa-serve/src/mdns.rs`), DNS-rebinding `Host`/`Origin` allowlist checks, and optional `--token` access control (Requirement R4, Decision D1).

## Acceptance criteria

- [ ] Defaults to binding `127.0.0.1` cleanly with strict localhost `Host` / `Sec-Fetch-Site` guards matching `caixa/web.py`.
- [ ] Passing `--listen <addr>` enables LAN binding, automatically defaults `--max-privacy` to `family` unless explicitly overridden, and supports optional `--token` authentication.
- [ ] Passing `--hostname <name>` advertises `_http._tcp.local` (`<name>.local`) over mDNS/Avahi while `caixa-serve` is running (stopping cleanly on shutdown) and allowlists `<name>` and `<name>.local` (with port) in HTTP `Host` validation while continuing to reject unknown hosts against DNS rebinding.

## Context

- Requirements: R4, D1, *Key flows #2*, *Risks and assumptions (mDNS multicast quirks)*.
- Files: `tools/caixa-serve/src/{mdns,http,config}.rs`.

## Subtasks

Detailed checklist. Major subtasks should also appear in the frontmatter
`subtasks` field so they show up in `Status.md`.

## Implementation plan

Status: draft
Current task:

## Completion report

- **Outcome:**
- **Files:**
- **Errors:**
- **Verify:**

## Notes

Append-only running log. Each entry dated.
