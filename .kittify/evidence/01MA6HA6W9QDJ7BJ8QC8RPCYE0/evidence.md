# Events: macOS JVM-journey gating, against the actual platform risks

Op 01MA6HA6 (architect-alphonso), on main at aa456ca, 19 Dec 2026. O = observation (verified), I = interpretation, P = proposal.

## 1. What is actually macOS-specific

| # | Risk | Code | Changes when | Covered by |
|---|---|---|---|---|
| M1 | Mission ledger lock: FFM `open` (variadic mode) + `flock`, Darwin constants | `event-log/.../ledger/FlockLedgerLock` | ledger code changes; JDK FFM changes | `lock-interop (macos)`: StatusLogInteropTest, production lock vs Python flock. Runs on every PR that touches the build paths, and on main pushes. Required through service-gate. Also `jar-journey`'s WriteProcessTest, which does real locked writes through the jar. |
| M2 | Stop path: socket close and Tomcat shutdown, platform-dependent (#354) | command-cli `config/ProcessShutdown`, `ProcessExit`, `application.properties`; Spring Boot/Tomcat/JDK | lifecycle or HTTP-edge changes; **dependency bumps** (#354 came from Boot 4's default) | `jar-journey`: LauncherContractProcessTest, stalled-write stop, plus the ledger reopen test. Not run on PRs. |
| M3 | Process lifecycle on Darwin: SIGTERM hook, owner-only POSIX perms on APFS, service lock, `/var` → `/private/var` symlinks under `toRealPath` | command-cli `ProcessHooks`, `filesystem/OwnerOnly`, `StateDirectory`, `ServiceLock`, `RepositoryIdentity`, `RootCheckout`, `FilesystemMissionCatalog` | changes to those classes; JDK | `jar-journey` processTest (BindAndConfig, LauncherContract and Write process tests run in macOS temp dirs, so the symlinked paths are exercised) |
| M4 | Read service on macOS: plain file reads + HTTP, no file watching (O: no WatchService anywhere) | `service/src/main/.../filesystem` | rarely platform-relevant | `jar-journey` golden replay against `java -jar` |
| M5 | External drift: `macos-15` runner image, Temurin build | not in the repo | outside any commit | only a run at a given time: today the main push and the release run |

Platform-specific, not covered by any CI check (I):
- **Durability of `force()` on macOS.** Java's `FileChannel.force` calls `fsync`, which on macOS does not flush the drive cache (that needs `F_FULLFSYNC`). An acknowledged row is safe across a process crash, but may not survive power loss on a Mac. O: Core's Python writer has the same limitation (`os.fsync`, no `F_FULLFSYNC` in core `src/`), so Java and Python are at parity. CI cannot test this. It is a question of accepted risk, not of gating.
- **Case-insensitive APFS (the default).** No test exercises mission or artifact paths that differ only by case. I: low risk, untested.

Platform-independent and already covered on Linux: domain and write authority, reducer, contracts, codec, torn-tail repair goldens, and all of `verifyAll` including `processTest`. The `gradle` job runs it on every PR that touches the build paths. No macOS run is needed for these.

## 2. How often each needs to run

- **M1 to M3 are tied to commits** (code or dependency changes). To catch them before users do, they must run **before merge** on the changes that can cause them. Today M1 does (lock-interop on PRs). M2 and M3 do not: jar-journey is skipped on PRs, so a #354-type regression from a Boot bump lands on main and is caught only after the merge, at the latest by the release gate.
- **M5 is not tied to commits.** Only a run at some point in time catches it. The release run does, on the day it matters.
- **The release gate today re-runs the same commit.** O: tags must be ancestors of main, and every main push that touches the service paths runs jar-journey. So the release run re-tests a commit already tested on main. Its added value is M5 (drift since that push) and its role as *the* qualification at the moment of release. O: it costs one light macOS job, about 4.5 min (run 50322352495, 15:31:59 to 15:36:23), once per release. The rc.5 problem was native-image on a 7 GB macOS runner, not this job.
- O: jar-journey builds its own boot jar from the commit, as the Linux gradle job does. It qualifies the commit's code, not the published bytes. That is consistent across platforms and is not a gap specific to macOS.

## 3. Options

**A. Keep today's posture.** lock-interop on PRs and main; jar-journey on main pushes and in the release run (gating).
- Gap: M2 and M3 regressions are caught after merge.
- Cost: unchanged.

**B. Shift left, keep the release gate (recommended).**
- *Per change (PR):* jar-journey (macos) also runs on PRs that touch the macOS-sensitive surface. That surface is the command-cli lifecycle, config, filesystem and HTTP-edge packages; event-log ledger and statuslog; `application.properties`; dependency and toolchain files (`gradle/libs.versions.toml`, wrapper, `build-logic/`); and `service.yml`. Required through service-gate when it runs. lock-interop on PRs is unchanged.
- *Main push:* drop jar-journey from main pushes. Changes that could break it already ran it on the PR, and the rest cannot break it on macOS.
- *Release:* keep jar-journey in the release run as the gate. It is cheap, catches M5, and makes "qualified" true when the release is cut.
- *Report only:* nothing new. No scheduled drift run: the release run covers drift when it matters, and a schedule would add a mechanism without a decision behind it.
- Net macOS load: about the same as today or lower (PR runs only on the sensitive paths, main-push runs removed).
- Risk: the path filter must cover the sensitive surface. A miss is not silent: the release run still gates. But it moves detection from the PR to the release. A conservative filter (all of `service/command-cli/src/main`, `service/event-log/src/main`, the dependency and toolchain files) keeps that small.

**C. Charter's posture, report only.** jar-journey on main pushes or nightly, reported but never gating; the release proceeds regardless.
- Consequence: #354 would have shipped, because the release would not have been blocked. This conflicts with "A release may proceed without a native macOS executable when the documented alternative consumer journey has been adequately qualified" unless "qualified" is redefined as "the last report was green".
- Not recommended for Events. I: the write service holds a ledger lock and a launcher stop contract, while Charter's service may not carry comparable platform-specific risk. That would explain why the two components rightly differ. Wayfinder ADR-0010 open question 5 could record the reason instead of forcing one posture on both.

**A′ (lighter variant of A).** Like A, but the release gate checks that the tagged commit's main-push jar-journey passed, instead of re-running it.
- Saves about 4.5 min of macOS per release but adds API-lookup logic to the gate, and loses the drift check (M5).
- Not recommended: more mechanism, less coverage, negligible saving.

## 4. Questions for the Operator
1. B, A, A′ or C?
2. **macOS power-loss durability (fsync without F_FULLFSYNC).** Accept and document it as a known platform limitation at parity with Core (recommended), or raise it as a requirement question for Core and Events together? CI cannot gate it either way.
3. **Case-insensitive APFS.** Accept as untested low risk (recommended), or add a targeted test on the jar journey?

No PR opened: the choice between options is the Operator's. B is a workflow-only change: a second path pattern in `detect`, jar-journey's `if:` and the test in `test_service_workflows.py`. I can open it as a draft once chosen.
