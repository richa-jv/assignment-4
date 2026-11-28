# Person 2: evaluation and endgame

`evaluation.py` and `endgame.py` plug into Person 1's existing interfaces.
No changes to a4.py or the shared game/command implementation are needed.

## Evaluation

Three callable variants are retained for comparison:

- `greedy_value`: a complete greedy playout using precomputed gains/takes.
- `colour_value`: prefix sums attribute tokens by colour, with a correction
  for the best immediate capture of opponent-coloured tokens. With just one
  nonempty heap it returns the exact precomputed forced-play value.
- `smart_value`: a complete playout prioritizing immediate gain plus denial
  of the opponent's current opportunity, minus the exposed same-heap reply.

`value` selects `colour_value`. Values are integer future score differences
from the player-to-move perspective (0 Black, 1 White), with no current score
or komi included. No evaluator mutates the sizes or the game.

Linux/Python 3.8.10 benchmark on ucomm-2086-w17, 1,000 calls on one fixed
400-token board: colour 4.92 us/call, greedy 98.18 us/call, smarter greedy
364.08 us/call. These are measured averages, not worst-case guarantees.
Only the default meets the team's 20-us target; the full playout alternatives
remain experimental and do not meet that target on maximum-sized boards.

The 24-game lab comparison used four generated 10x10 boards, each evaluator
pair in both colours, 20 ms search budgets, and no endgame solver to isolate
evaluation. Wins: colour 9, greedy 7, smarter greedy 8. The same local test
gave 7/9/8, so this small sample is sensitive to machine timing and is not a
claim of statistically established superiority. The lab result and latency
constraint motivate the default; Person 3 should test at tournament budgets
and on additional large, balanced positions.

## Exact endgame

`solve(sizes, toplay, difference, deadline)` returns a proven winning heap,
None for a proven loss (also None on an empty board), or raises built-in
TimeoutError. `difference` includes the current score and komi from the
current player's perspective. The deadline uses time.perf_counter, matching
Person 1. Expiry is checked at every recursive node and root move.

The boolean negamax checks whether the current lead exceeds all remaining
points, tries larger captures first, and memoizes solved states including
heap sizes, turn and score difference. Its 150,000-entry cache is local to a
solve call; incomplete nodes are never cached. The caller's sizes are copied
and recursive changes are undone in finally blocks. It never guesses a win.

## Checks and Person 3 handoff

The required integration match on heapgo1.txt completed normally on the lab
machine with HEAPGO_TIME=2: 194 legal moves, Black (a4.py) 2018 versus White
(public_negamax_player.py) 2055.5. White won by 37.5 points. The referee
reported game over, not a crash, illegal move or timeout. Black's maximum
command time was 2.01 seconds (average 1.68); White's maximum was 1.00 second.
This establishes a successful integration run, not a competitive win. Person 3
should prioritize strength testing and tuning; no tournament win is promised.

Run `python3 -m unittest -v test_person2` for independent token-based minimax
comparisons on 300 generated positions, both turns, and four score margins
(2,400 queries), plus evaluator, expired/mid-search timeout and reuse tests.
Run `python3 test_person2.py --compare` to repeat the timing and match sample.

Person 3 still owns the full tournament-budget checks, threshold tuning,
both public opponents on all five provided boards in both colours, and final
submission packaging. Recheck elapsed time and memory at HEAPGO_TIME=25;
short-time testing is not a replacement for that check.

For final delivery use `script test.log` on a standard UCOMM machine, run
the required match and exit the recording shell. Include the real transcript
and referee-generated game_result.txt. The final readme.txt needs all three
names AND student IDs, group leader first, plus the approach paragraph.
Do not use CCIDs in place of student IDs. Do not reuse an earlier assignment's
log or a manually composed summary. Keep the uncompressed submission total
under 1 MB as well as the archive-size limit. Follow the course's AI-use rules.

Suggested readme contribution:

Our evaluation combines colour-based prefix totals with an immediate-capture
tempo correction and exact forced-play values for single-heap endings. A
separate deadline-aware boolean endgame solver proves wins using score-lead
bounds and a bounded cache that includes both the turn and score difference.
