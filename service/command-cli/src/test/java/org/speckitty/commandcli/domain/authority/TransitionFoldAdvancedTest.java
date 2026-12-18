package org.speckitty.commandcli.domain.authority;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.speckitty.missionstatus.domain.model.Lane;

/** Adversarial histories pin the core reducer arms rather than just the happy-path lane fold. */
class TransitionFoldAdvancedTest {
  @Test
  void theFirstExitOfALaneHoldsWhateverItsKindAndLaterStaleExitsAreDropped() {
    // Oracle: diary.reduce 13.0.0. Up to 12.0.0 the same-at rejection beat the approval.
    List<Map<String, Object>> rows = new ArrayList<>();
    rows.add(event(1, "01", "actor", "in_review", "approved"));
    rows.add(event(2, "01", "actor", "in_review", "planned"));
    rows.add(event(3, "02", "actor", "in_review", "approved"));
    assertThat(WriteFold.fold(rows).of("WP01").lane()).isEqualTo(Lane.APPROVED);

    Map<String, Object> rework = event(3, "02", "actor", "planned", "claimed");
    rows.set(2, rework);
    rows.add(event(4, "03", "actor", "in_review", "approved"));
    assertThat(WriteFold.fold(rows).of("WP01").lane()).isEqualTo(Lane.APPROVED);
  }

  @Test
  void aSeedYieldsToTheRealApprovalItBranchedBesideInEitherOrder() {
    // Oracle: spec_kitty_events.diary.reduce 13.0.0 (spec-kitty#8177). Up to 12.0.0 the seed held the lane against its bare sibling.
    Map<String, Object> seed = event(2, "01", "migration:seed", "in_review", "planned");
    Map<String, Object> approval = event(1, "01", "actor", "in_review", "approved");
    Map<String, Object> rework = event(3, "02", "actor", "planned", "claimed");
    assertThat(WriteFold.fold(List.of(seed, approval, rework)).of("WP01").lane()).isEqualTo(Lane.APPROVED);

    Map<String, Object> seedFirst = event(1, "01", "migration:seed", "in_review", "planned");
    Map<String, Object> bareLater = event(2, "01", "actor", "in_review", "approved");
    assertThat(WriteFold.fold(List.of(seedFirst, bareLater)).of("WP01").lane()).isEqualTo(Lane.APPROVED);
  }

  @Test
  void arrivingRollbackSeedCannotReopenSettledLaneButFillsVerdict() {
    Map<String, Object> done = event(1, "01", "actor", "approved", "done");
    Map<String, Object> seed = event(2, "02", "migration:seed", "in_review", "planned");
    seed.put("review_result", AuthorityFixtures.reviewResult("changes_requested", "historic"));
    WpWriteState state = WriteFold.fold(List.of(done, seed)).of("WP01");
    assertThat(state.lane()).isEqualTo(Lane.DONE);
    assertThat(state.slot("review_result")).isNotNull();
  }

  @Test
  void forwardSeedSetterYieldsAndLosingSeedsFillClaimsWithoutTouchingLane() {
    Map<String, Object> seed = event(1, "01", "migration:seed", "planned", "claimed");
    Map<String, Object> real = event(2, "02", "actor", "planned", "blocked");
    assertThat(WriteFold.fold(List.of(seed, real)).of("WP01").lane()).isEqualTo(Lane.BLOCKED);

    Map<String, Object> current = event(1, "01", "actor", "genesis", "in_progress");
    Map<String, Object> claim = event(2, "02", "migration:seed", "planned", "claimed");
    claim.put("policy_metadata", Map.of("agent", "seed-agent", "shell_pid_created_at", "seed-at"));
    WpWriteState restored = WriteFold.fold(List.of(current, claim)).of("WP01");
    assertThat(restored.lane()).isEqualTo(Lane.IN_PROGRESS);
    assertThat(restored.agent()).isEqualTo("seed-agent");
    assertThat(restored.slot("shell_pid_created_at")).isEqualTo("seed-at");

    Map<String, Object> realClaim = event(3, "03", "actor", "planned", "claimed");
    realClaim.put("force", true);
    realClaim.put("policy_metadata", Map.of("agent", "real-agent", "shell_pid", 10));
    WpWriteState realWins = WriteFold.fold(List.of(current, claim, realClaim)).of("WP01");
    assertThat(realWins.lane()).isEqualTo(Lane.CLAIMED);
    assertThat(realWins.agent()).isEqualTo("real-agent");
    assertThat(realWins.slot("shell_pid")).isEqualTo(10);
    assertThat(realWins.slot("shell_pid_created_at")).isNull();
  }

  @Test
  void aSeedClaimContinuingARejectionAppliesWithItsPayload() {
    // Oracle: diary.reduce 13.0.0. The claim seed continues the lane the rejection left; up to 12.0.0 same-at rejection precedence dropped it.
    Map<String, Object> rollback = event(1, "01", "actor", "in_review", "planned");
    Map<String, Object> claim = event(2, "01", "migration:seed", "planned", "claimed");
    claim.put("policy_metadata", Map.of("agent", "not-restored"));
    WpWriteState state = WriteFold.fold(List.of(rollback, claim)).of("WP01");
    assertThat(state.lane()).isEqualTo(Lane.CLAIMED);
    assertThat(state.agent()).isEqualTo("not-restored");
  }

  @Test
  void aStaleForReviewExitIsDroppedReviewRefOrNotAndAForcedInReviewExitClearsTheVerdict() {
    // Oracle: diary.reduce 13.0.0. The for_review exit does not continue the approved lane; a review_ref no longer exempts it.
    Map<String, Object> forward = event(1, "01", "actor", "for_review", "approved");
    Map<String, Object> rollback = event(2, "01", "actor", "for_review", "planned");
    rollback.put("review_ref", "feedback");
    assertThat(WriteFold.fold(List.of(forward, rollback)).of("WP01").lane()).isEqualTo(Lane.APPROVED);

    Map<String, Object> exit = event(1, "01", "actor", "in_review", "blocked");
    exit.put("review_result", AuthorityFixtures.reviewResult("changes_requested", "ref"));
    Map<String, Object> later = event(2, "02", "actor", "in_review", "canceled");
    later.put("force", true);
    WpWriteState state = WriteFold.fold(List.of(exit, later)).of("WP01");
    assertThat(state.slot("review_result")).isNull();
    assertThat(state.slot("force_count")).isEqualTo(1);
  }

  @Test
  void sameIdSeedsUseCanonicalMinimumIndependentOfFileOrder() {
    Map<String, Object> z = event(1, "01", "migration:seed", "planned", "claimed");
    z.put("policy_metadata", Map.of("agent", "z-agent"));
    Map<String, Object> a = event(1, "01", "migration:seed", "planned", "claimed");
    a.put("policy_metadata", Map.of("agent", "a-agent"));
    assertThat(WriteFold.fold(List.of(z, a)).of("WP01").agent()).isEqualTo("a-agent");
    assertThat(WriteFold.fold(List.of(a, z)).of("WP01").agent()).isEqualTo("a-agent");
  }

  @Test
  void approvedDepartureLiftHandlesEqualTimestampsAndCarriesReworkFloor() {
    Map<String, Object> base = event(0, "00", "actor", "genesis", "in_review");
    Map<String, Object> departure = event(1, "01", "actor", "approved", "in_progress");
    Map<String, Object> approval = event(2, "01", "actor", "in_review", "approved");
    assertThat(WriteFold.fold(List.of(base, departure, approval)).of("WP01").lane()).isEqualTo(Lane.IN_PROGRESS);

    Map<String, Object> lateDeparture = event(3, "01", "actor", "approved", "in_progress");
    Map<String, Object> rework = event(4, "02", "actor", "in_progress", "for_review");
    Map<String, Object> clockAhead = event(5, "03", "actor", "in_review", "approved");
    assertThat(WriteFold.fold(List.of(base, lateDeparture, rework, clockAhead)).of("WP01").lane())
        .isEqualTo(Lane.FOR_REVIEW);
  }

  @Test
  void aLosingSeedNeverWritesItsVerdictOverASeedHoldingTheLaneByADifferentMove() {
    // Oracle: diary.reduce 13.0.0 (spec-kitty#8177) on the same rows. The approval seed loses on continuity; folding its verdict would leave
    // an in_progress lane with an approved verdict, so the setter's verdict stands.
    Map<String, Object> rejection = event(1, "01", "migration:seed", "in_review", "in_progress");
    rejection.put("review_result", AuthorityFixtures.reviewResult("changes_requested", "first"));
    Map<String, Object> approval = event(2, "02", "migration:seed", "in_review", "approved");
    approval.put("review_result", AuthorityFixtures.reviewResult("approved", "second"));
    WpWriteState state = WriteFold.fold(List.of(rejection, approval)).of("WP01");
    assertThat(state.lane()).isEqualTo(Lane.IN_PROGRESS);
    assertThat(state.slot("review_result")).isEqualTo(AuthorityFixtures.reviewResult("changes_requested", "first"));

    // A later seed restating the same move is a later account of the same exit: its verdict is folded.
    Map<String, Object> restatement = event(2, "02", "migration:seed", "in_review", "in_progress");
    restatement.put("review_result", AuthorityFixtures.reviewResult("changes_requested", "second"));
    WpWriteState restated = WriteFold.fold(List.of(rejection, restatement)).of("WP01");
    assertThat(restated.lane()).isEqualTo(Lane.IN_PROGRESS);
    assertThat(restated.slot("review_result")).isEqualTo(AuthorityFixtures.reviewResult("changes_requested", "second"));
  }

  private static Map<String, Object> event(int id, String time, String actor, String from, String to) {
    Map<String, Object> row = AuthorityFixtures.row(from, to);
    row.put("event_id", String.format("%026d", id));
    row.put("at", "2026-01-" + time + "T00:00:00+00:00");
    row.put("actor", actor);
    return row;
  }
}
