# 0006. Rule based assistant behind an interpreter interface

**Status:** accepted

## Context

The assistant must turn short commands into actions. An LLM understands more phrasings but adds
cost, latency, an external dependency and non-deterministic behavior. The commands needed today
are a small, well defined set.

## Decision

- Implement a deterministic, rule based `RuleBasedInterpreter` that produces typed intents
  (`RegisterMovementIntent`, `SalesQueryIntent`).
- Put it behind the `CommandInterpreter` protocol. `AssistantService` only depends on the
  protocol and executes intents through the regular services.
- Normalize text (lower case, no accents) and match product names with `unaccent` in PostgreSQL.

## Consequences

- Fully unit tested (30+ cases), instant and free to run.
- Limited vocabulary; unknown commands get examples back.
- An LLM interpreter (for example with tool calling) can be added as another implementation of
  the protocol, keeping this one as an offline fallback. Execution and business rules would not
  change.
