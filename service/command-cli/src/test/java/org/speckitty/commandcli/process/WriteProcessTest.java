package org.speckitty.commandcli.process;

import static org.assertj.core.api.Assertions.assertThat;

import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.speckitty.commandcli.adapter.in.http.edge.RawClient;
import tools.jackson.databind.JsonNode;

@Tag("process")
class WriteProcessTest {
  private static final String MISSION = "01J6XW9KQT7M0YB3N4R5CQZ2EX";

  @TempDir Path repository;

  @Test
  void bootJarWritesALegalUnitWithoutRestrictedMethodWarnings() throws Exception {
    gitInit();
    Path mission = repository.resolve("kitty-specs/mission");
    Files.createDirectories(mission.resolve("tasks"));
    Files.writeString(mission.resolve("meta.json"), "{\"mission_id\":\"" + MISSION + "\"}\n");
    Files.writeString(mission.resolve("tasks/WP01.md"), "---\nwork_package_id: WP01\ndependencies: []\nsubtasks: []\n---\n");
    Files.writeString(mission.resolve("status.events.jsonl"),
        "{\"actor\": \"java-jenny\", \"at\": \"2026-11-07T09:00:00+00:00\", \"event_id\": \"00000000000000000000000001\", "
            + "\"evidence\": null, \"execution_mode\": \"direct_repo\", \"force\": false, \"from_lane\": \"genesis\", "
            + "\"policy_metadata\": null, \"reason\": null, \"review_ref\": null, \"to_lane\": \"planned\", \"wp_id\": \"WP01\"}\n");
    try (ServiceProcess service = ServiceProcess.launch(repository.resolve(".git"))) {
      JsonNode endpoint = LauncherContractProcessTest.assertReady(service);
      String row = "{\"event_id\":\"01J6XW9KQT7M0YB3N4R5CQZ2EY\",\"wp_id\":\"WP01\",\"from_lane\":\"planned\","
          + "\"to_lane\":\"claimed\",\"at\":\"2026-11-07T10:00:00+00:00\",\"actor\":\"java-jenny\",\"force\":false,"
          + "\"execution_mode\":\"direct_repo\",\"reason\":null,\"review_ref\":null,\"evidence\":null,\"policy_metadata\":null}";
      String context = "{\"actor\":\"java-jenny\",\"checkout\":\".\",\"missionDirectory\":\"kitty-specs/mission\","
          + "\"writeSurface\":\"checkout_append\",\"destinationRef\":null}";
      String body = "{\"wpId\":\"WP01\",\"rows\":[" + row + "],\"context\":" + context + "}";
      int port = endpoint.get("port").asInt();
      RawClient.Reply reply = RawClient.request(port,
          "POST /api/v1/missions/" + MISSION + "/work-package-transitions HTTP/1.1", body,
          "Host: 127.0.0.1:" + port, "Authorization: Bearer " + endpoint.get("token").asString(),
          "Spec-Kitty-Write-Protocol: 1", "Content-Type: application/json");
      assertThat(reply.status()).as(reply.text()).isEqualTo(201);
      assertThat(service.log()).doesNotContainIgnoringCase("restricted method");
      assertThat(ServiceProcess.shutdown(endpoint).status()).isEqualTo(202);
      assertThat(service.awaitExit(Duration.ofSeconds(10))).isTrue();
    }
  }

  /**
   * #354: a stop that lands during a stalled write ends the process within the stop budget and leaves the ledger consistent. The
   * acknowledged row is present and complete, no partial row exists, and a second instance on the same git common dir takes the
   * service and Mission locks and appends after it.
   */
  @Test
  void aStopDuringAStalledWriteKeepsTheLedgerConsistentForTheNextInstance() throws Exception {
    gitInit();
    Path mission = repository.resolve("kitty-specs/mission");
    Files.createDirectories(mission.resolve("tasks"));
    Files.writeString(mission.resolve("meta.json"), "{\"mission_id\":\"" + MISSION + "\"}\n");
    for (String wp : List.of("WP01", "WP02")) {
      Files.writeString(mission.resolve("tasks/" + wp + ".md"), "---\nwork_package_id: " + wp + "\ndependencies: []\nsubtasks: []\n---\n");
    }
    Path log = mission.resolve("status.events.jsonl");
    Files.writeString(log, genesis("WP01", "00000000000000000000000001") + genesis("WP02", "00000000000000000000000002"));

    try (ServiceProcess first = ServiceProcess.launch(repository.resolve(".git"))) {
      JsonNode endpoint = LauncherContractProcessTest.assertReady(first);
      int port = endpoint.get("port").asInt();
      RawClient.Reply acknowledged = claim(endpoint, "WP01", "01J6XW9KQT7M0YB3N4R5CQZ2EY");
      assertThat(acknowledged.status()).as(acknowledged.text()).isEqualTo(201);

      // a write to the same Mission that declares 100 bytes, sends 5 and stalls with the connection open
      try (Socket stalled = new Socket("127.0.0.1", port)) {
        String head =
            "POST /api/v1/missions/" + MISSION + "/work-package-transitions HTTP/1.1\r\nHost: 127.0.0.1:" + port
                + "\r\nAuthorization: Bearer " + endpoint.get("token").asString()
                + "\r\nSpec-Kitty-Write-Protocol: 1\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n{\"wp";
        stalled.getOutputStream().write(head.getBytes(StandardCharsets.UTF_8));
        stalled.getOutputStream().flush();
        Thread.sleep(300);
        assertThat(ServiceProcess.shutdown(endpoint).status()).isEqualTo(202);
        assertThat(first.awaitExit(Duration.ofSeconds(10))).as("NFR-003 with a stalled write; log:\n" + first.log()).isTrue();
      }
    }

    List<String> afterStop = completeRows(log);
    assertThat(afterStop).as("the seed rows and the acknowledged row, nothing partial").hasSize(3);
    assertThat(afterStop.get(2)).contains("01J6XW9KQT7M0YB3N4R5CQZ2EY");

    try (ServiceProcess second = ServiceProcess.launch(repository.resolve(".git"))) {
      JsonNode endpoint = LauncherContractProcessTest.assertReady(second);
      RawClient.Reply next = claim(endpoint, "WP02", "01J6XW9KQT7M0YB3N4R5CQZ2EZ");
      assertThat(next.status()).as(next.text()).isEqualTo(201);
      assertThat(ServiceProcess.shutdown(endpoint).status()).isEqualTo(202);
      assertThat(second.awaitExit(Duration.ofSeconds(10))).isTrue();
    }
    List<String> afterReopen = completeRows(log);
    assertThat(afterReopen).hasSize(4);
    assertThat(afterReopen.subList(0, 3)).isEqualTo(afterStop);
    assertThat(afterReopen.get(3)).contains("01J6XW9KQT7M0YB3N4R5CQZ2EZ");
  }

  private static String genesis(String wp, String eventId) {
    return "{\"actor\": \"java-jenny\", \"at\": \"2026-11-07T09:00:00+00:00\", \"event_id\": \"" + eventId + "\", "
        + "\"evidence\": null, \"execution_mode\": \"direct_repo\", \"force\": false, \"from_lane\": \"genesis\", "
        + "\"policy_metadata\": null, \"reason\": null, \"review_ref\": null, \"to_lane\": \"planned\", \"wp_id\": \"" + wp + "\"}\n";
  }

  private static RawClient.Reply claim(JsonNode endpoint, String wp, String eventId) {
    String row = "{\"event_id\":\"" + eventId + "\",\"wp_id\":\"" + wp + "\",\"from_lane\":\"planned\","
        + "\"to_lane\":\"claimed\",\"at\":\"2026-11-07T10:00:00+00:00\",\"actor\":\"java-jenny\",\"force\":false,"
        + "\"execution_mode\":\"direct_repo\",\"reason\":null,\"review_ref\":null,\"evidence\":null,\"policy_metadata\":null}";
    String context = "{\"actor\":\"java-jenny\",\"checkout\":\".\",\"missionDirectory\":\"kitty-specs/mission\","
        + "\"writeSurface\":\"checkout_append\",\"destinationRef\":null}";
    String body = "{\"wpId\":\"" + wp + "\",\"rows\":[" + row + "],\"context\":" + context + "}";
    int port = endpoint.get("port").asInt();
    return RawClient.request(port, "POST /api/v1/missions/" + MISSION + "/work-package-transitions HTTP/1.1", body,
        "Host: 127.0.0.1:" + port, "Authorization: Bearer " + endpoint.get("token").asString(),
        "Spec-Kitty-Write-Protocol: 1", "Content-Type: application/json");
  }

  /** The log's rows, after checking it ends on a row boundary and every row is one complete JSON object. */
  private static List<String> completeRows(Path log) throws Exception {
    byte[] bytes = Files.readAllBytes(log);
    assertThat(bytes).isNotEmpty();
    assertThat(bytes[bytes.length - 1]).as("the log ends on a complete row").isEqualTo((byte) '\n');
    assertThat(log.resolveSibling("status.events.jsonl.torn")).as("nothing was quarantined").doesNotExist();
    List<String> rows = new String(bytes, StandardCharsets.UTF_8).lines().toList();
    tools.jackson.databind.json.JsonMapper json = tools.jackson.databind.json.JsonMapper.builder().build();
    for (String row : rows) {
      assertThat(json.readTree(row).isObject()).as(row).isTrue();
    }
    return rows;
  }

  private void gitInit() throws Exception {
    Process process = new ProcessBuilder("git", "init", "--quiet").directory(repository.toFile()).start();
    if (!process.waitFor(30, TimeUnit.SECONDS) || process.exitValue() != 0) throw new AssertionError("git init failed");
  }
}
