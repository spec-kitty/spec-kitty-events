package org.speckitty.commandcli.config;

import java.time.Duration;
import java.util.function.IntConsumer;

/**
 * The production exit of the write service: {@code System.exit}, with a watchdog that halts the process if the exit has not finished
 * after {@link #HALT_AFTER}. {@code System.exit} runs the shutdown hooks, and Spring's hook waits for an application close that may still be
 * running (one {@link ProcessShutdown} abandoned at its close budget, #354), so without the watchdog that close could still hold the process
 * past the launcher's 10 s stop budget. The endpoint file is removed and the lock released before the exit, so a halt skips nothing the
 * launcher relies on.
 */
final class ProcessExit {

  /** How long the shutdown hooks may run before the process is halted. */
  static final Duration HALT_AFTER = Duration.ofSeconds(2);

  private ProcessExit() {}

  /** {@code exit}, after starting a daemon watchdog that calls {@code halt} with the same status once {@code haltAfter} has passed. */
  static IntConsumer bounded(Duration haltAfter, IntConsumer exit, IntConsumer halt) {
    return status -> {
      Thread.ofPlatform()
          .name("command-cli-exit-watchdog")
          .daemon(true)
          .start(
              () -> {
                try {
                  Thread.sleep(haltAfter);
                } catch (InterruptedException interrupted) {
                  return;
                }
                halt.accept(status);
              });
      exit.accept(status);
    };
  }
}
