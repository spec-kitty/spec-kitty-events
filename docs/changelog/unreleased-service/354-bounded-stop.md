---
section: Fixed
---

- The write service (`command-cli`) now exits within the launcher's 10 s stop budget (NFR-003)
  when it is stopped during a stalled write. On macOS its jar exceeded the budget: closing the
  web server blocked on the stalled connection, and nothing bounded that close (#354).
  - `server.shutdown=immediate` is set explicitly. Spring Boot 4 defaults to a graceful
    web-server phase, which the configuration's comment said was off. The service's own drain
    (5 s at most) stays the only wait for requests in flight.
  - The application close is bounded at 1 s (`ProcessShutdown.CLOSE_BUDGET`). After that the
    lock is released and the process exits whether or not the close has returned.
  - The production exit halts the process if the shutdown hooks are still running 1 s after
    `System.exit` (`ProcessExit`). Spring's hook waits for a close in progress, so without this
    it could still hold the process.
  - The stop is bounded at 5 + 1 + 1 = 7 s against the 10 s budget. The ledger stays consistent:
    a write is acknowledged only after its fsync under the Mission lock, no append starts once the
    drain has begun, and a row torn by an ended process is refused and quarantined, never read.
    A new process test stops the service during a stalled write and then checks that the next
    instance finds the acknowledged row complete and nothing partial, and appends after it.
