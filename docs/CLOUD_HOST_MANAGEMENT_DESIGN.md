# PUC-03.6e — Host management boundary

## Status

Source-only session contract and integration design. No live host authentication,
IPC endpoint, registry or Windows credential modification, deployment, or inference.
The existing production registration remains static.

## Trust boundaries

- A future reviewed Windows host adapter must independently authenticate a local
  peer using an OS-backed authenticated channel and an explicitly administered
  allowlist. Local connection alone and administrator group membership alone
  are not sufficient authorization.
- The adapter must derive the principal from the authenticated peer, never from
  request fields, bearer credentials for diagnostics, CLI session state, Slack
  identity, or caller-supplied SID text. It must reject remote peers and reject
  failure to establish identity, authorization, or channel integrity.
- A separately administered host policy supplies exact renewal and revocation
  grants. No implied grant, anonymous fallback, or automatic identity linking.
- One host session instance per authenticated connection, not a reusable
  principal-keyed cache. Do not expose the raw manager to clients. The session
  binds confirmation to the connection that proposed, even across connections
  with the same principal. Disconnect cancels only that session's pending
  proposal; no renewal occurs on disconnect.
- An identifier is a correlation handle only, not a bearer credential, MFA, or
  dual-person approval. The 60-second generation-bound manager remains the
  authoritative expiry gate. No background renewal or provider invocation.

## Future adapter acceptance (not implemented)

| Gate | Required evidence |
| --- | --- |
| Identity | OS-authenticated peer, remote and unauthenticated peers rejected; spoofed request identity ignored or rejected |
| Authorization | Independent exact grants; denied renewals and revocations do not mutate state; review policy changes and session invalidation |
| Isolation | No CHROMA, Slack, public HTTP, provider or diagnostics route can reach management |
| Lifetime | Disconnect, timeout, shutdown and policy revocation cancel pending approvals; same-principal reconnect cannot confirm a prior connection |
| Concurrency | Concurrent confirmation/revocation serialized; stale generation and replay rejected |
| Logging | Fixed event names without descriptors, raw tokens, proposal identifiers or identity text |
| Recovery | Document restart behavior, authorized re-provisioning, credential delivery and rollback without silent credential reactivation |

A production adapter requires separate review of host-specific authentication,
transport, policy refresh, connection lifetimes, deployment prerequisites and
recovery. A source-level session object cannot establish OS identity or guarantee
that an adapter actually closes it. The host must enforce these requirements.
Do not treat this contract or passing CI as production acceptance.

## Source validation and policy shutdown

The management controller now supports terminal management-only shutdown: it clears pending approvals, rejects new sessions and prevents further management mutations through prior sessions. Host policy replacement must close the old manager first and construct a new one with the independently administered authorization. Shutdown and confirmation serialize under the same lock; confirmation committed before shutdown remains committed. This does not revoke current cloud data-plane access: the separate host-owned rotation must be closed when the host shuts down or revokes access.

The test-only simulated adapter exercises denied or failed authentication, an authenticated connection without request-supplied identity, exception-driven session cleanup, policy shutdown, and confirmation/shutdown concurrency. Its mock authenticator is not an OS-backed authenticator. The tests do not validate actual Windows peer authentication, remote peer rejection, transport integrity, ACLs, or live policy administration. Those remain production acceptance gates.
