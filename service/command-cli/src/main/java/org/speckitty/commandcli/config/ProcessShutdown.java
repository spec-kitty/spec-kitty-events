package org.speckitty.commandcli.config;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.IntConsumer;
import org.speckitty.commandcli.adapter.out.filesystem.EndpointFile;
import org.speckitty.commandcli.adapter.out.filesystem.ServiceLock;
import org.speckitty.commandcli.application.lifecycle.port.out.ShutdownPort;
import org.speckitty.commandcli.domain.service.InstanceId;

/**
 * The end of the process (LAUNCHER.md "Stop"): once the service has drained, the endpoint file is removed while it still names this
 * instance, the application is closed, the single-instance lock is released and the process exits 0. It runs once, whichever of the
 * shutdown request, the idle exit or a signal comes first.
 *
 * <p>The close is bounded ({@link #CLOSE_BUDGET}): it runs on its own daemon thread, and once the budget is spent the lock is released and the
 * process exits whether or not the close has returned. On macOS, closing the web server while a request body is stalled blocked for seconds
 * (#354), which held the process past the launcher's 10 s stop budget (NFR-003). The drain before it waits at most
 * {@code ServiceLifecycle.DRAIN_BUDGET}, and the production exit is bounded too ({@link ProcessExit}). Every phase ends on a timer that
 * does not depend on the work it waits for, and the last step can halt, so the stop ends whatever blocks. With the default budgets the
 * bound is 5 + 1 + 1 = 7 s against the launcher's 10 s.
 *
 * <p>Ending the process without a finished close keeps the Mission ledger consistent:
 * <ul>
 *   <li>Once the drain starts, a write is refused and a write still waiting for the turn or the Mission lock stops waiting, so no
 *       append starts after the stop began. A write that holds the Mission lock runs its one append to the end, and the drain waits
 *       for it.
 *   <li>A write is acknowledged only after its row is written and forced to disk under the Mission lock, so no acknowledged write is
 *       lost.
 *   <li>If the process ends during an append anyway (the drain budget ran out, or a crash), the Mission lock is released only when the
 *       process dies. The next holder checks the tail before any append: a torn row is refused and then quarantined by the repair,
 *       never read as a row. This is the same guarantee that covers a crash or {@code kill -9}.
 * </ul>
 */
public final class ProcessShutdown implements ShutdownPort {

  private final EndpointFile endpoint;
  private final InstanceId instance;
  private final ServiceLock lock;
  private final Runnable closeApplication;
  private final IntConsumer exit;
  private final Duration closeBudget;
  private final AtomicBoolean ran = new AtomicBoolean();

  /** How long the application close may take before the process exits without it. */
  public static final Duration CLOSE_BUDGET = Duration.ofSeconds(1);

  public ProcessShutdown(EndpointFile endpoint, InstanceId instance, ServiceLock lock, Runnable closeApplication, IntConsumer exit) {
    this(endpoint, instance, lock, closeApplication, exit, CLOSE_BUDGET);
  }

  ProcessShutdown(EndpointFile endpoint, InstanceId instance, ServiceLock lock, Runnable closeApplication, IntConsumer exit, Duration closeBudget) {
    this.closeBudget = closeBudget;
    this.endpoint = endpoint;
    this.instance = instance;
    this.lock = lock;
    this.closeApplication = closeApplication;
    this.exit = exit;
  }

  @Override
  public void stop() {
    if (!ran.compareAndSet(false, true)) {
      return;
    }
    endpoint.removeIfOwn(instance.value());
    try {
      closeWithinBudget();
    } finally {
      releaseLock();
      exit.accept(0);
    }
  }

  /** The signal path (a JVM shutdown hook): only the endpoint file is removed; the JVM is already exiting. */
  public void onSignal() {
    if (ran.get()) {
      return;
    }
    endpoint.removeIfOwn(instance.value());
  }

  /** Runs the close on a daemon thread and waits for it at most {@link #closeBudget}; a close still running is abandoned to the exit. */
  private void closeWithinBudget() {
    Thread closer = Thread.ofPlatform().name("command-cli-close").daemon(true).start(closeApplication);
    try {
      closer.join(closeBudget);
    } catch (InterruptedException interrupted) {
      Thread.currentThread().interrupt();
    }
  }

  private void releaseLock() {
    try {
      lock.close();
    } catch (java.io.IOException | RuntimeException ignored) {
      // the process exits next; the OS releases the lock with the descriptor
    }
  }
}
