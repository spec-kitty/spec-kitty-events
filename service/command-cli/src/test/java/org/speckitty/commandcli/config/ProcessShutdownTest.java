package org.speckitty.commandcli.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.speckitty.commandcli.adapter.out.filesystem.EndpointFile;
import org.speckitty.commandcli.adapter.out.filesystem.ServiceLock;
import org.speckitty.commandcli.adapter.out.filesystem.StateDirectory;
import org.speckitty.commandcli.domain.service.InstanceId;
import tools.jackson.databind.json.JsonMapper;

/** The stop runs to its exit even when the application close does not return (#354, NFR-003). */
class ProcessShutdownTest {

  @TempDir Path gitCommonDir;

  @Test
  void aCloseThatNeverReturnsStillReleasesTheLockAndExitsWithinTheBudget() throws Exception {
    StateDirectory state = StateDirectory.prepare(gitCommonDir);
    ServiceLock lock = ServiceLock.tryAcquire(state).orElseThrow();
    CountDownLatch never = new CountDownLatch(1);
    AtomicInteger exitStatus = new AtomicInteger(-1);
    ProcessShutdown shutdown =
        new ProcessShutdown(
            new EndpointFile(state, JsonMapper.builder().build()),
            InstanceId.mint(System.currentTimeMillis(), new SecureRandom()),
            lock,
            () -> awaitQuietly(never),
            exitStatus::set,
            Duration.ofMillis(200));
    try {
      long started = System.nanoTime();
      shutdown.stop();
      Duration took = Duration.ofNanos(System.nanoTime() - started);

      assertThat(exitStatus.get()).isZero();
      assertThat(took).isLessThan(Duration.ofSeconds(2));
      // the lock is released: this process can take it again
      try (ServiceLock again = ServiceLock.tryAcquire(state).orElseThrow()) {
        assertThat(again).isNotNull();
      }
    } finally {
      never.countDown();
    }
  }

  @Test
  void aPromptCloseRunsBeforeTheExit() throws Exception {
    StateDirectory state = StateDirectory.prepare(gitCommonDir);
    ServiceLock lock = ServiceLock.tryAcquire(state).orElseThrow();
    CountDownLatch closed = new CountDownLatch(1);
    AtomicInteger exitStatus = new AtomicInteger(-1);
    AtomicInteger closedBeforeExit = new AtomicInteger();
    ProcessShutdown shutdown =
        new ProcessShutdown(
            new EndpointFile(state, JsonMapper.builder().build()),
            InstanceId.mint(System.currentTimeMillis(), new SecureRandom()),
            lock,
            closed::countDown,
            status -> {
              closedBeforeExit.set(closed.getCount() == 0 ? 1 : 0);
              exitStatus.set(status);
            },
            Duration.ofSeconds(5));

    shutdown.stop();

    assertThat(exitStatus.get()).isZero();
    assertThat(closedBeforeExit.get()).isEqualTo(1);
    try (ServiceLock again = ServiceLock.tryAcquire(state).orElseThrow()) {
      assertThat(again).isNotNull();
    }
  }

  @Test
  void theExitWatchdogHaltsWithTheSameStatusWhenTheExitDoesNotFinish() throws Exception {
    CountDownLatch halted = new CountDownLatch(1);
    AtomicInteger haltStatus = new AtomicInteger(-1);
    long started = System.nanoTime();

    // an exit whose hooks never finish: it blocks, as System.exit does while a hook waits
    CountDownLatch never = new CountDownLatch(1);
    Thread exiting =
        Thread.ofPlatform()
            .daemon(true)
            .start(
                () ->
                    ProcessExit.bounded(
                            Duration.ofMillis(200),
                            status -> awaitQuietly(never),
                            status -> {
                              haltStatus.set(status);
                              halted.countDown();
                            })
                        .accept(3));
    try {
      assertThat(halted.await(5, TimeUnit.SECONDS)).isTrue();
      assertThat(haltStatus.get()).isEqualTo(3);
      assertThat(Duration.ofNanos(System.nanoTime() - started)).isGreaterThanOrEqualTo(Duration.ofMillis(200));
    } finally {
      never.countDown();
      exiting.join(1000);
    }
  }

  private static void awaitQuietly(CountDownLatch latch) {
    try {
      latch.await();
    } catch (InterruptedException interrupted) {
      Thread.currentThread().interrupt();
    }
  }
}
