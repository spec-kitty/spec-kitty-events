package org.speckitty.commandcli.domain.authority;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.speckitty.missionstatus.domain.model.Lane;

class WriteFoldTest {
  @Test
  void inputRulesSkipBlanksAndNonLaneRowsAndFailClosed() {
    FoldView folded = WriteFold.fold(List.of(new LogLine.Blank(), new LogLine.Value(Map.of("event_type", "DecisionPointRecorded"))));
    assertThat(folded.all()).isEmpty();
    assertThatThrownBy(() -> WriteFold.fold(List.of(new LogLine.Unparseable()))).isInstanceOf(UnreducibleLog.class);
    assertThatThrownBy(() -> WriteFold.fold(List.of(Map.of("kind", "future"))))
        .isInstanceOf(UnreducibleLog.class).hasMessageContaining("future");
    assertThatThrownBy(() -> WriteFold.fold(List.of(Map.of("event_id", "x")))).isInstanceOf(UnreducibleLog.class);
    Map<String, Object> missingId = AuthorityFixtures.row("genesis", "planned");
    missingId.remove("event_id");
    assertThatThrownBy(() -> WriteFold.fold(List.of(missingId))).isInstanceOf(UnreducibleLog.class);
  }

  @Test
  void transitionsMissingRequiredFieldsAreUnreducible() {
    for (String field : List.of("wp_id", "at", "actor", "force", "execution_mode")) {
      Map<String, Object> malformed = AuthorityFixtures.row("genesis", "planned");
      malformed.remove(field);
      assertThatThrownBy(() -> WriteFold.fold(List.of(malformed)))
          .as(field)
          .isInstanceOf(UnreducibleLog.class)
          .hasMessageContaining(field);
    }
  }

  @Test
  void structuredActorsRequireAnExactCoreKeySet() {
    Map<String, Object> subset = AuthorityFixtures.row("genesis", "planned");
    subset.put("actor", Map.of("tool", "codex"));
    assertThatThrownBy(() -> WriteFold.fold(List.of(subset))).isInstanceOf(UnreducibleLog.class);

    Map<String, Object> extra = AuthorityFixtures.row("genesis", "planned");
    Map<String, Object> actor = new LinkedHashMap<>();
    actor.put("role", "implementer");
    actor.put("profile", null);
    actor.put("tool", "codex");
    actor.put("model", null);
    actor.put("unexpected", null);
    extra.put("actor", actor);
    assertThatThrownBy(() -> WriteFold.fold(List.of(extra))).isInstanceOf(UnreducibleLog.class);
  }

  @Test
  void structuredActorValuesAndProfileSourceFollowCoreValidation() {
    Map<String, Object> wrongType = AuthorityFixtures.row("genesis", "planned");
    wrongType.put("actor", Map.of("role", "implementer", "profile", "p", "tool", 1, "model", "m"));
    assertThatThrownBy(() -> WriteFold.fold(List.of(wrongType))).isInstanceOf(UnreducibleLog.class);

    Map<String, Object> inconsistent = AuthorityFixtures.row("genesis", "planned");
    Map<String, Object> actor = new LinkedHashMap<>();
    actor.put("role", "implementer");
    actor.put("profile", null);
    actor.put("profile_source", "invocation");
    actor.put("tool", "codex");
    actor.put("model", null);
    inconsistent.put("actor", actor);
    assertThatThrownBy(() -> WriteFold.fold(List.of(inconsistent))).isInstanceOf(UnreducibleLog.class);

    actor.put("profile", "java-jenny");
    assertThat(WriteFold.fold(List.of(inconsistent)).of("WP01").tool()).isEqualTo("codex");
  }

  @Test
  void foldedReviewPermitsNullValuesButRemainsUnmodifiable() {
    Map<String, Object> review = new LinkedHashMap<>();
    review.put("at", null);
    review.put("actor", "reviewer-a");
    review.put("wp_id", "WP01");
    review.put("reason", "complete");
    WpWriteState state = WriteFold.fold(List.of(annotation("WP01", Map.of("review", review)))).of("WP01");
    assertThat(state.review()).containsKey("at").containsEntry("actor", "reviewer-a");
    assertThat(state.review().get("at")).isNull();
    assertThatThrownBy(() -> state.review().put("actor", "other"))
        .isInstanceOf(UnsupportedOperationException.class);
  }

  @Test
  void skipsRetrospectiveEventNameRows() {
    assertSkipsRetrospectiveRow(Map.of("event_name", "retrospective.captured"));
  }

  @Test
  void skipsRetrospectiveCapturedTypeRows() {
    assertSkipsRetrospectiveRow(Map.of("type", "RetrospectiveCaptured"));
  }

  @Test
  void skipsRetrospectiveCaptureFailedTypeRows() {
    assertSkipsRetrospectiveRow(Map.of("type", "RetrospectiveCaptureFailed"));
  }

  @Test
  void skipsRetrospectiveSkippedTypeRows() {
    assertSkipsRetrospectiveRow(Map.of("type", "RetrospectiveSkipped"));
  }

  private static void assertSkipsRetrospectiveRow(Map<String, Object> retrospective) {
    FoldView folded = WriteFold.fold(List.of(retrospective, AuthorityFixtures.row("genesis", "planned")));
    assertThat(folded.of("WP01").lane()).isEqualTo(Lane.PLANNED);
  }

  @Test
  void emptyUnknownAndAnnotationOnlyStatesAreUninitialized() {
    FoldView empty = WriteFold.fold(List.<Map<String, Object>>of());
    assertThat(empty.of("WP99").lane()).isEqualTo(Lane.UNINITIALIZED);
    assertThat(empty.of("WP99").hasTransitions()).isFalse();
    assertThat(empty.known("WP99")).isFalse();
    FoldView annotation = WriteFold.fold(List.of(annotation("WP99", Map.of("role", "implementer"))));
    WpWriteState state = annotation.of("WP99");
    assertThat(state.lane()).isEqualTo(Lane.UNINITIALIZED);
    assertThat(state.role()).isEqualTo("implementer");
    assertThat(state.actor()).isEqualTo("implementer-a");
    assertThat(state.tool()).isEqualTo("implementer-a");
    assertThat(annotation.known("WP99")).isTrue();
  }

  @Test
  void firstDuplicateWinsAndFirstOccurrenceOrderDoesNotControlSort() {
    Map<String, Object> blocked = AuthorityFixtures.row("genesis", "blocked");
    Map<String, Object> planned = AuthorityFixtures.row("genesis", "planned");
    FoldView folded = WriteFold.fold(List.of(blocked, planned));
    assertThat(folded.of("WP01").lane()).isEqualTo(Lane.BLOCKED);
    assertThat(folded.of("WP01").hasTransitions()).isTrue();

    Map<String, Object> first = AuthorityFixtures.row("genesis", "planned");
    first.put("event_id", "00000000000000000000000002");
    first.put("at", "2026-01-02T00:00:00+00:00");
    Map<String, Object> second = AuthorityFixtures.row("planned", "canceled");
    second.put("event_id", "00000000000000000000000001");
    second.put("at", "2026-01-01T00:00:00+00:00");
    second.put("reason", "operator close");
    FoldView reordered = WriteFold.fold(List.of(first, second));
    assertThat(reordered.of("WP01").lane()).isEqualTo(Lane.CANCELED);
  }

  @Test
  void foldDoesNotRetainMutableStructuredActorFromInput() {
    Map<String, Object> actor = new LinkedHashMap<>();
    actor.put("tool", "codex");
    actor.put("role", "implementer");
    actor.put("profile", null);
    actor.put("model", null);
    Map<String, Object> row = AuthorityFixtures.row("genesis", "planned");
    row.put("actor", actor);
    WpWriteState state = WriteFold.fold(List.of(row)).of("WP01");
    actor.put("tool", "changed");
    assertThat(state.tool()).isEqualTo("codex");
    Map<String, Object> foldedActor = (Map<String, Object>) state.actor();
    assertThat(foldedActor).containsEntry("tool", "codex");
    assertThatThrownBy(() -> foldedActor.put("tool", "changed"))
        .isInstanceOf(UnsupportedOperationException.class);
  }

  @Test
  void foldsActorsClaimSidecarAndRuntimeSlotsAcrossTransitions() {
    Map<String, Object> claim = AuthorityFixtures.row("planned", "claimed");
    claim.put("event_id", "00000000000000000000000002");
    claim.put("actor", Map.of("role", "implementer", "profile", "java-jenny", "tool", "codex", "model", "k3"));
    claim.put("policy_metadata", new LinkedHashMap<>(Map.of("agent", "codex-agent", "shell_pid", 42)));
    Map<String, Object> progress = AuthorityFixtures.row("claimed", "in_progress");
    progress.put("event_id", "00000000000000000000000003");
    FoldView folded = WriteFold.fold(List.of(claim, progress, AuthorityFixtures.row("genesis", "planned")));
    WpWriteState state = folded.of("WP01");
    assertThat(state.lane()).isEqualTo(Lane.IN_PROGRESS);
    assertThat(state.actor()).isEqualTo("implementer-a");
    assertThat(state.agent()).isEqualTo("codex-agent");
    assertThat(state.implementerOfRecord()).isEqualTo("codex-agent");
    assertThat(state.slot("shell_pid")).isEqualTo(42);
  }

  @Test
  void cancellationProvenanceUsesExplicitSyntheticAndOperatorRules() {
    for (String[] sample : new String[][] {{null, null, "synthetic"}, {null, " ", "synthetic"},
        {null, "Force move to planned", "synthetic"}, {null, "move-task: planned", "synthetic"},
        {null, "human cancellation", "operator"}, {"explicit", null, "explicit"}}) {
      Map<String, Object> cancel = AuthorityFixtures.row("planned", "canceled");
      cancel.put("event_id", "00000000000000000000000002");
      cancel.put("reason", sample[1]);
      cancel.put("reason_source", sample[0]);
      FoldView folded = WriteFold.fold(List.of(AuthorityFixtures.row("genesis", "planned"), cancel));
      assertThat(folded.of("WP01").reasonSource()).isEqualTo(sample[2]);
    }
  }

  @Test
  void annotationDeltasPortAllSlotMergeRules() {
    List<Map<String, Object>> rows = new ArrayList<>();
    rows.add(AuthorityFixtures.row("genesis", "planned"));
    rows.add(annotation("WP01", delta(Map.of(
        "agent", "codex", "role", "implementer", "assignee", "a", "agent_profile", "p",
        "agent_profile_version", "v", "model", "m", "provider", "x", "shell_pid_created_at", "at"))));
    Map<String, Object> second = delta(Map.of("agent", "", "note", "first"));
    second.put("subtasks", Map.of("T001", "not_applicable"));
    second.put("tracker_refs", List.of("b", "a", "b"));
    second.put("review", Map.of("at", "at", "actor", "reviewer", "wp_id", "WP01", "reason", "complete"));
    rows.add(annotation("WP01", second));
    rows.add(annotation("WP01", delta(Map.of("note", "second", "tracker_refs_replace", List.of("c", "a", "c")))));
    FoldView folded = WriteFold.fold(rows);
    WpWriteState state = folded.of("WP01");
    assertThat(state.agent()).isEqualTo("codex");
    assertThat(state.role()).isEqualTo("implementer");
    assertThat(state.subtaskState()).containsEntry("T001", "skipped");
    assertThat(state.slot("notes")).isEqualTo(List.of("first", "second"));
    assertThat(state.slot("tracker_refs")).isEqualTo(List.of("c", "a"));
    assertThat(state.review()).containsEntry("actor", "reviewer");
    assertThat(state.slot("agent_profile")).isEqualTo("p");
    assertThat(state.slot("agent_profile_version")).isEqualTo("v");
    assertThat(state.slot("model")).isEqualTo("m");
    assertThat(state.slot("provider")).isEqualTo("x");
    assertThat(state.slot("assignee")).isEqualTo("a");
    assertThat(state.slot("shell_pid_created_at")).isEqualTo("at");

    FoldView released = WriteFold.fold(List.of(annotation("WP01", delta(Map.of("agent", "codex"))),
        annotation("WP01", delta(Map.of("release_runtime_claim", true, "agent", "next"))),
        annotation("WP01", delta(Map.of("release_runtime_claim", true))),
        annotation("WP01", delta(Map.of("review", Map.of("at", "", "actor", "", "wp_id", "", "reason", ""))))));
    assertThat(released.of("WP01").agent()).isNull();
    assertThat(released.of("WP01").review()).isNull();
  }

  @Test
  void approvedDepartureAndFollowingReworkSortBehindClockAheadApproval() {
    List<Map<String, Object>> rows = new ArrayList<>();
    rows.add(AuthorityFixtures.row("genesis", "in_review"));
    Map<String, Object> approval = AuthorityFixtures.row("in_review", "approved");
    approval.put("event_id", "00000000000000000000000006");
    approval.put("at", "2026-01-03T00:00:00+00:00");
    approval.put("review_result", AuthorityFixtures.reviewResult("approved", "ref"));
    Map<String, Object> departure = AuthorityFixtures.row("approved", "in_progress");
    departure.put("event_id", "00000000000000000000000007");
    departure.put("at", "2026-01-01T00:00:00+00:00");
    Map<String, Object> review = AuthorityFixtures.row("in_progress", "for_review");
    review.put("event_id", "00000000000000000000000008");
    review.put("at", "2026-01-02T00:00:00+00:00");
    rows.addAll(List.of(departure, review, approval));
    FoldView folded = WriteFold.fold(rows);
    assertThat(folded.of("WP01").lane()).isEqualTo(Lane.FOR_REVIEW);
  }

  @Test
  void rollbackAndContinuityArbitrateConcurrentHistories() {
    List<Map<String, Object>> rows = new ArrayList<>();
    rows.add(AuthorityFixtures.row("in_review", "planned"));
    rows.add(AuthorityFixtures.row("in_review", "approved"));
    FoldView folded = WriteFold.fold(rows);
    assertThat(folded.of("WP01").lane()).isEqualTo(Lane.PLANNED);

    Map<String, Object> forced = AuthorityFixtures.row("done", "in_progress");
    forced.put("event_id", "00000000000000000000000002");
    forced.put("force", true);
    assertThat(WriteFold.fold(List.of(AuthorityFixtures.row("approved", "done"), forced)).of("WP01").lane())
        .isEqualTo(Lane.IN_PROGRESS);
  }

  @Test
  void sameIdSeedsAreCanonicalAndLosingSeedFillsOnlyUnwrittenClaimSlots() {
    Map<String, Object> real = AuthorityFixtures.row("genesis", "planned");
    Map<String, Object> seed = AuthorityFixtures.row("approved", "done");
    seed.put("event_id", "00000000000000000000000002");
    seed.put("actor", "migration:seed");
    seed.put("at", "2026-01-02T00:00:00+00:00");
    FoldView folded = WriteFold.fold(List.of(real, seed));
    assertThat(folded.of("WP01").lane()).isEqualTo(Lane.PLANNED);

    Map<String, Object> claim = AuthorityFixtures.row("planned", "claimed");
    claim.put("event_id", "00000000000000000000000003");
    claim.put("actor", "migration:seed");
    claim.put("policy_metadata", Map.of("agent", "seed-agent", "shell_pid", 7));
    FoldView claimed = WriteFold.fold(List.of(real, claim));
    assertThat(claimed.of("WP01").agent()).isEqualTo("seed-agent");
  }

  // ---- claim release vs a later claim: a release never erases what a later claim set (spec-kitty/spec-kitty#7794) ----------

  private static Map<String, Object> step(String id, String from, String to, String day, Map<String, Object> claim) {
    Map<String, Object> row = AuthorityFixtures.row(from, to);
    row.put("event_id", id);
    row.put("at", "2026-01-" + day + "T00:00:00+00:00");
    if (claim != null) row.put("policy_metadata", claim);
    return row;
  }

  private static List<Map<String, Object>> reclaim(Map<String, Object> releaseDelta, String releaseDay, String releaseId) {
    Map<String, Object> release = annotation("WP01", delta(releaseDelta));
    release.put("at", "2026-01-" + releaseDay + "T00:00:00+00:00");
    release.put("event_id", releaseId);
    return new ArrayList<>(List.of(
        step("01J00000000000000000000001", "planned", "claimed", "01", Map.of("agent", "claude", "shell_pid", 111)),
        step("01J00000000000000000000002", "claimed", "in_progress", "02", null),
        step("01J00000000000000000000003", "in_progress", "planned", "03", null),
        release,
        step("01J00000000000000000000005", "planned", "claimed", "05", Map.of("agent", "codex"))));
  }

  @Test
  void aReleaseOrderedAgainstTheLaterClaimByAtThenEventId() {
    Map<String, Object> release = Map.of("release_runtime_claim", true);
    WpWriteState before = WriteFold.fold(reclaim(release, "04", "01J00000000000000000000004")).of("WP01");
    assertThat(before.agent()).as("release before the claim keeps it").isEqualTo("codex");
    assertThat(before.slot("shell_pid")).as("a slot the later claim did not write is released").isNull();
    assertThat(WriteFold.fold(reclaim(release, "06", "01J00000000000000000000006")).of("WP01").agent())
        .as("release after the claim clears it").isNull();
    assertThat(WriteFold.fold(reclaim(release, "05", "01J00000000000000000000004")).of("WP01").agent())
        .as("same at, smaller id: before the claim").isEqualTo("codex");
    assertThat(WriteFold.fold(reclaim(release, "05", "01J00000000000000000000009")).of("WP01").agent())
        .as("same at, larger id: after the claim").isNull();
    assertThat(WriteFold.fold(reclaim(Map.of("release_runtime_claim", true, "agent", "gemini"), "04", "01J00000000000000000000004"))
        .of("WP01").agent()).as("the later claim owns the triple over the delta's replant").isEqualTo("codex");
  }

  @Test
  void aLaterClaimOwnsTheWholeTripleOverTheReleasingDeltasReplants() {
    for (Map<String, Object> replant : List.of(Map.<String, Object>of("agent", "gemini"), Map.<String, Object>of("shell_pid", java.math.BigInteger.valueOf(333)))) {
      Map<String, Object> delta = new LinkedHashMap<>(replant);
      delta.put("release_runtime_claim", true);
      List<Map<String, Object>> rows = reclaim(delta, "04", "01J00000000000000000000004");
      rows.set(4, step("01J00000000000000000000005", "planned", "claimed", "05",
          Map.of("agent", "codex", "shell_pid", 222, "shell_pid_created_at", "9.5")));
      WpWriteState state = WriteFold.fold(rows).of("WP01");
      assertThat(state.agent()).as(replant.toString()).isEqualTo("codex");
      assertThat(state.slot("shell_pid")).as(replant.toString()).isEqualTo(222);
      assertThat(state.slot("shell_pid_created_at")).as(replant.toString()).isEqualTo("9.5");
    }
    List<Map<String, Object>> noLaterClaim = reclaim(Map.of("release_runtime_claim", true, "agent", "gemini"), "04", "01J00000000000000000000004");
    noLaterClaim.remove(4);
    assertThat(WriteFold.fold(noLaterClaim).of("WP01").agent()).as("no claim overtook the release").isEqualTo("gemini");
  }

  @Test
  void twoReleasesOrderEachAgainstTheLaterClaim() {
    List<Map<String, Object>> both = reclaim(Map.of("release_runtime_claim", true), "04", "01J00000000000000000000004");
    Map<String, Object> second = annotation("WP01", delta(Map.of("release_runtime_claim", true)));
    second.put("event_id", "01J00000000000000000000007");
    both.add(second);
    assertThat(WriteFold.fold(both).of("WP01").agent()).as("both before the claim").isEqualTo("codex");
    second.put("at", "2026-01-06T00:00:00+00:00");
    assertThat(WriteFold.fold(both).of("WP01").agent()).as("one before, one after").isNull();
  }

  @Test
  void aSeedRestatementAfterTheReleaseDoesNotOvertakeIt() {
    Map<String, Object> seed = step("01JZZZZZ000000000000000004", "planned", "claimed", "04", Map.of("agent", "seed-agent", "shell_pid", 7));
    seed.put("actor", "migration:seed");
    Map<String, Object> release = annotation("WP01", delta(Map.of("release_runtime_claim", true)));
    release.put("at", "2026-01-03T00:00:00+00:00");
    WpWriteState state = WriteFold.fold(List.of(
        step("01J00000000000000000000001", "planned", "claimed", "01", null),
        step("01J00000000000000000000002", "claimed", "in_progress", "02", null),
        release, seed)).of("WP01");
    assertThat(state.lane()).isEqualTo(Lane.IN_PROGRESS);
    assertThat(state.agent()).isNull();
    assertThat(state.slot("shell_pid")).isNull();
  }

  @Test
  void anAppliedSeedAfterTheLaterClaimLeavesNoHalfTriple() {
    List<Map<String, Object>> rows = reclaim(Map.of("release_runtime_claim", true), "04", "01J00000000000000000000004");
    rows.set(4, step("01J00000000000000000000005", "planned", "claimed", "05", Map.of("agent", "codex", "shell_pid", 222)));
    rows.add(step("01J00000000000000000000006", "claimed", "planned", "06", null));
    Map<String, Object> seed = step("01JZZZZZ000000000000000007", "planned", "claimed", "07", Map.of("agent", "seed-agent"));
    seed.put("actor", "migration:seed");
    rows.add(seed);
    WpWriteState state = WriteFold.fold(rows).of("WP01");
    assertThat(state.lane()).isEqualTo(Lane.CLAIMED);
    assertThat(state.agent()).isNull();
    assertThat(state.slot("shell_pid")).isNull();
  }

  @Test
  void aNonStringClaimIdOnTheReleasesAtOrdersBeforeIt() {
    for (Object id : java.util.Arrays.asList(null, java.math.BigInteger.valueOf(7), true)) {
      List<Map<String, Object>> rows = reclaim(Map.of("release_runtime_claim", true), "05", "01J00000000000000000000004");
      rows.get(4).put("event_id", id);
      assertThat(WriteFold.fold(rows).of("WP01").agent()).as(String.valueOf(id)).isNull();
    }
  }

  // ---- claim-triple replant vs a later claim: a later claim owns the triple over any earlier annotation (#297) -----------------

  private static List<Map<String, Object>> replantBeforeReclaim(Map<String, Object> replant, String day, String id) {
    List<Map<String, Object>> rows = reclaim(replant, day, id);
    rows.set(4, step("01J00000000000000000000005", "planned", "claimed", "05", Map.of("agent", "codex", "shell_pid", 222)));
    return rows;
  }

  @Test
  void anEarlierReplantYieldsToTheLaterClaim() {
    WpWriteState state = WriteFold.fold(replantBeforeReclaim(Map.of("agent", "stale"), "04", "01J00000000000000000000004")).of("WP01");
    assertThat(state.agent()).as("the #297 case").isEqualTo("codex");
    assertThat(state.slot("shell_pid")).isEqualTo(222);
    Map<String, Object> pid = new LinkedHashMap<>();
    pid.put("shell_pid", java.math.BigInteger.valueOf(999));
    pid.put("shell_pid_created_at", "1.5");
    pid.put("assignee", "pat");
    WpWriteState paired = WriteFold.fold(replantBeforeReclaim(pid, "04", "01J00000000000000000000004")).of("WP01");
    assertThat(paired.slot("shell_pid")).isEqualTo(222);
    assertThat(paired.slot("shell_pid_created_at")).as("never the replant's baseline beside the later pid").isNull();
    assertThat(paired.slot("assignee")).as("the overtaken delta's other slots still fold").isEqualTo("pat");
  }

  @Test
  void aReplantOrderedAgainstTheLaterClaimByAtThenEventId() {
    Map<String, Object> replant = Map.of("agent", "stale");
    assertThat(WriteFold.fold(replantBeforeReclaim(replant, "06", "01J00000000000000000000006")).of("WP01").agent())
        .as("replant after the claim wins").isEqualTo("stale");
    assertThat(WriteFold.fold(replantBeforeReclaim(replant, "05", "01J00000000000000000000004")).of("WP01").agent())
        .as("same at, smaller id: before the claim").isEqualTo("codex");
    assertThat(WriteFold.fold(replantBeforeReclaim(replant, "05", "01J00000000000000000000009")).of("WP01").agent())
        .as("same at, larger id: after the claim").isEqualTo("stale");
    List<Map<String, Object>> noLaterClaim = replantBeforeReclaim(replant, "04", "01J00000000000000000000004");
    noLaterClaim.remove(4);
    WpWriteState state = WriteFold.fold(noLaterClaim).of("WP01");
    assertThat(state.agent()).as("no later claim: latest-wins").isEqualTo("stale");
    assertThat(state.slot("shell_pid")).isEqualTo(111);
  }

  // ---- event ids: core keeps the raw scalar, deduplicates by Python equality and orders ties with Python's < --------------------

  private static Map<String, Object> plannedWithId(Object eventId, String at) {
    Map<String, Object> row = AuthorityFixtures.row("genesis", "planned");
    row.put("event_id", eventId);
    row.put("at", at);
    return row;
  }

  private static Map<String, Object> claimWithId(String eventId, String at) {
    Map<String, Object> row = AuthorityFixtures.row("planned", "claimed");
    row.put("event_id", eventId);
    row.put("at", at);
    return row;
  }

  private static final String TIED_AT = "2026-11-07T10:00:00+00:00";
  private static final String EARLIER_AT = "2026-11-07T09:00:00+00:00";
  private static final String ULID = "01J6XW9KQT7M0YB3N4R5CQZ2E1";

  @Test
  void aPriorEventIdOfAnotherTypeThatTiesTheNewRowsAtMakesTheLogUnreducibleAsCoreSortRaises() {
    for (Object id : java.util.Arrays.asList(null, java.math.BigInteger.valueOf(5), true, false)) {
      assertThatThrownBy(() -> WriteFold.fold(List.of(plannedWithId(id, TIED_AT), claimWithId(ULID, TIED_AT))))
          .as(String.valueOf(id)).isInstanceOf(UnreducibleLog.class).hasMessageContaining("cannot be ordered");
      assertThatThrownBy(() -> WriteFold.fold(List.of(claimWithId(ULID, TIED_AT), plannedWithId(id, TIED_AT))))
          .as(id + " in the other order").isInstanceOf(UnreducibleLog.class);
    }
    assertThatThrownBy(() -> WriteFold.fold(List.of(plannedWithId(null, TIED_AT), plannedWithId(java.math.BigInteger.valueOf(5), TIED_AT))))
        .as("None against a number").isInstanceOf(UnreducibleLog.class);
  }

  @Test
  void anEventIdOfAnotherTypeThatTiesNothingIsReadAsCoreReadsIt() {
    for (Object id : java.util.Arrays.asList(null, java.math.BigInteger.valueOf(5), true)) {
      FoldView folded = WriteFold.fold(List.of(plannedWithId(id, EARLIER_AT), claimWithId(ULID, TIED_AT)));
      assertThat(folded.of("WP01").lane()).as(String.valueOf(id)).isEqualTo(Lane.CLAIMED);
    }
  }

  @Test
  void idsThatAreEqualInPythonDeduplicateAndNumbersOrderByValue() {
    java.math.BigInteger five = java.math.BigInteger.valueOf(5);
    assertThat(WriteFold.fold(List.of(plannedWithId(five, TIED_AT), numericClaim(java.math.BigInteger.valueOf(7), TIED_AT)))
        .of("WP01").lane()).as("5 then 7, tied").isEqualTo(Lane.CLAIMED);
    assertThat(WriteFold.fold(List.of(plannedWithId(true, TIED_AT), numericClaim(java.math.BigInteger.ONE, TIED_AT))).of("WP01").lane())
        .as("True and 1").isEqualTo(Lane.PLANNED);
    assertThat(WriteFold.fold(List.of(plannedWithId(null, TIED_AT), numericClaim(null, TIED_AT))).of("WP01").lane())
        .as("None and None").isEqualTo(Lane.PLANNED);
  }

  @Test
  void idsThatSpellAlikeWithoutBeingEqualAreUnreducibleHereWhereCoreWouldReadThem() {
    assertThatThrownBy(() -> WriteFold.fold(List.of(plannedWithId("1", EARLIER_AT), numericClaim(java.math.BigInteger.ONE, TIED_AT))))
        .isInstanceOf(UnreducibleLog.class).hasMessageContaining("spell alike");
  }

  /** #298 case 3 (operator ruling 2026-11-29): a float id has no Python spelling the fold reproduces, so both folds refuse it. */
  @Test
  void aFloatEventIdIsUnreducibleWhereverItSits() {
    for (Object id : List.of(5.0, 5.5, 1.0E16, 1.0E-5, 1.0E7)) {
      assertThatThrownBy(() -> WriteFold.fold(List.of(plannedWithId(id, EARLIER_AT), claimWithId(ULID, TIED_AT))))
          .as(String.valueOf(id)).isInstanceOf(UnreducibleLog.class).hasMessageContaining("event_id");
      assertThatThrownBy(() -> WriteFold.fold(List.of(plannedWithId(java.math.BigInteger.valueOf(5), TIED_AT), numericClaim(id, TIED_AT))))
          .as(id + " beside its integer").isInstanceOf(UnreducibleLog.class).hasMessageContaining("event_id");
    }
  }

  /**
   * #298 case 2 (operator re-ruling 2026-12-01): the contract types {@code wp_id} as a string, so a number, boolean, null, array or
   * object on a transition or an annotation makes the log unreducible, as it is to the package's reader.
   */
  @Test
  void aNonStringWpIdOnATransitionOrAnAnnotationIsUnreducible() {
    for (Object wpId : java.util.Arrays.asList(java.math.BigInteger.ONE, true, null, List.of("WP01"), Map.of("id", "WP01"))) {
      Map<String, Object> claim = AuthorityFixtures.row("planned", "claimed");
      claim.put("wp_id", wpId);
      assertThatThrownBy(() -> WriteFold.fold(List.of(claim))).as("transition " + wpId)
          .isInstanceOf(UnreducibleLog.class).hasMessageContaining("wp_id");
      Map<String, Object> note = annotation("WP01", delta(Map.of("agent", "bob")));
      note.put("wp_id", wpId);
      assertThatThrownBy(() -> WriteFold.fold(List.of(AuthorityFixtures.row("planned", "claimed"), note))).as("annotation " + wpId)
          .isInstanceOf(UnreducibleLog.class).hasMessageContaining("wp_id");
    }
  }

  /**
   * #298 case 1 (operator re-ruling 2026-12-01): the contract types {@code release_runtime_claim} as a boolean, so a non-boolean makes
   * the log unreducible instead of being read with Python truthiness. {@code true} releases; {@code false} and null (absent) do not.
   */
  @Test
  void aReleaseRuntimeClaimIsABooleanOrTheLogIsUnreducible() {
    for (Object flag : List.of(java.math.BigInteger.ONE, java.math.BigInteger.ZERO, "yes", "", 0.5, List.of(0), List.of(), Map.of("a", 1))) {
      assertThatThrownBy(() -> releasedAgent(flag)).as("non-boolean " + flag)
          .isInstanceOf(UnreducibleLog.class).hasMessageContaining("delta.release_runtime_claim");
    }
    assertThat(releasedAgent(true)).as("true").isNull();
    for (Object flag : java.util.Arrays.asList(false, null)) {
      assertThat(releasedAgent(flag)).as(String.valueOf(flag)).isEqualTo("codex");
    }
  }

  private static String releasedAgent(Object flag) {
    Map<String, Object> release = new LinkedHashMap<>();
    release.put("release_runtime_claim", flag);
    Map<String, Object> claim = annotation("WP01", delta(Map.of("agent", "codex", "shell_pid", java.math.BigInteger.valueOf(7))));
    claim.put("at", "2026-11-07T10:00:00+00:00");
    claim.put("event_id", "01J6XW9KQT7M0YB3N4R5CQZ2E2");
    Map<String, Object> released = annotation("WP01", release);
    released.put("at", "2026-11-07T11:00:00+00:00");
    released.put("event_id", "01J6XW9KQT7M0YB3N4R5CQZ2E3");
    return WriteFold.fold(List.of(claim, released)).of("WP01").agent();
  }

  private static Map<String, Object> numericClaim(Object eventId, String at) {
    Map<String, Object> row = AuthorityFixtures.row("planned", "claimed");
    row.put("event_id", eventId);
    row.put("at", at);
    return row;
  }

  private static Map<String, Object> annotation(String wpId, Map<String, Object> delta) {
    Map<String, Object> annotation = new LinkedHashMap<>();
    annotation.put("kind", "annotation");
    annotation.put("event_id", "0000000000000000000000000A");
    annotation.put("wp_id", wpId);
    annotation.put("at", "2026-01-04T00:00:00+00:00");
    annotation.put("actor", "implementer-a");
    annotation.put("delta", delta);
    return annotation;
  }

  private static Map<String, Object> delta(Map<String, Object> values) {
    return new LinkedHashMap<>(values);
  }
}
