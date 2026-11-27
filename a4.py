# CMPUT 455 Assignment 4: Heap Go player
# Iterative deepening alphabeta (negamax form) with a transposition table
# that is kept between moves. Full assignment specification and game rules
# on Canvas.

import os
import time
from typing import List, Optional, Tuple

from heapgo import *  # the Heap Go game and command interface

# Optional parts in their own files. Without them, the player still works:
# it uses a zero evaluation and no separate endgame solver.
try:
    from evaluation import Evaluator
except ImportError:
    Evaluator = None
try:
    from endgame import EndgameSolver
except ImportError:
    EndgameSolver = None

# ---------------------------------------------------------------------------
# Player settings
# ---------------------------------------------------------------------------
# Seconds of search per genmove. The tournament limit is 30 seconds.
# Set the HEAPGO_TIME environment variable to test with a shorter time.
GENMOVE_TIME = float(os.environ.get("HEAPGO_TIME", "25"))
# Do not start another iteration after this fraction of the time is used:
# it would almost never finish.
NEXT_ITERATION_FRACTION = 0.5
# Try the endgame solver once this few tokens are left, for at most this
# fraction of the time.
ENDGAME_TOKENS = 40
ENDGAME_FRACTION = 0.5
CHECK_NODES = 1024  # how often the search looks at the clock

INFINITY = 1 << 30
EXACT, LOWER, UPPER = 0, 1, 2  # what a transposition table value says

SIZE_BITS = 5  # bits per heap size in a state key, enough for MAX_TOKENS
TOPLAY_BIT = 1 << (SIZE_BITS * MAX_HEAPS)
TT_BITS = 20
# Fibonacci hashing: multiply, keep 64 bits, and use the top ones, so that
# every bit of the key picks the slot
TT_MULTIPLIER = 0x9E3779B97F4A7C15
TT_MASK64 = (1 << 64) - 1
TT_SHIFT = 64 - TT_BITS

# For each color, heap and heap size: the points or the number of tokens
# that a move on that heap takes
MoveTable = List[List[List[int]]]


class Searcher:
    """Depth-limited negamax with alphabeta pruning, move ordering and a
    transposition table.

    A position is the list of heap sizes plus the color to play (0 for
    Black, 1 for White): tokens never move between heaps, so the sizes say
    exactly which tokens are left. The value of a position is the best
    reachable (points still to come for the player to move) - (points still
    to come for the opponent), estimated by the evaluator at the depth limit.
    """

    def __init__(self) -> None:
        self.num_heaps = 0
        self.gain: MoveTable = [[], []]
        self.take: MoveTable = [[], []]
        self.tt: List[Optional[Tuple[int, int, int, int, int]]] = []
        self.evaluator = None
        self.endgame = None
        self.deadline = 0.0
        self.nodes = 0

    def new_game(self, heaps: Heaps) -> None:
        """Precompute the move tables and clear the transposition table.
        Table entries are only valid for the heaps of one game."""
        self.num_heaps = len(heaps)
        self.gain, self.take = [[], []], [[], []]
        for color_index, color in enumerate(COLORS):
            for heap in heaps:
                gains, takes = [0], [0]  # nothing to take from an empty heap
                for size in range(1, len(heap) + 1):
                    taken, gained = 0, 0
                    # Rule 1: all own-color tokens from the top
                    while taken < size and heap[size - 1 - taken][0] == color:
                        gained += heap[size - 1 - taken][1]
                        taken += 1
                    # Rule 2: then one opponent token, if any remain
                    if taken < size:
                        gained += heap[size - 1 - taken][1]
                        taken += 1
                    gains.append(gained)
                    takes.append(taken)
                self.gain[color_index].append(gains)
                self.take[color_index].append(takes)
        self.tt = [None] * (1 << TT_BITS)
        start_heaps = [list(heap) for heap in heaps]
        self.evaluator = (Evaluator(start_heaps, self.gain, self.take)
                          if Evaluator is not None else None)
        self.endgame = (EndgameSolver(self.gain, self.take, self.num_heaps)
                        if EndgameSolver is not None else None)

    def evaluate(self, sizes: List[int], toplay: int) -> int:
        if self.evaluator is None:
            return 0
        return self.evaluator.value(sizes, toplay)

    def choose_move(self, game: HeapGo, moves: List[int]) -> int:
        """Return the best move found within GENMOVE_TIME seconds."""
        if len(moves) == 1:
            return moves[0]
        start = time.perf_counter()
        sizes = [len(heap) for heap in game.heaps]
        toplay = COLORS.index(game.toplay)
        tokens = sum(sizes)

        if self.endgame is not None and tokens <= ENDGAME_TOKENS:
            difference = game.score[game.toplay] - game.score[opponent(game.toplay)]
            try:
                move = self.endgame.solve(
                    list(sizes), toplay, difference,
                    start + ENDGAME_FRACTION * GENMOVE_TIME)
                if move is not None:
                    print_error("endgame: winning move {}".format(move))
                    return move
            except TimeoutError:
                pass

        self.deadline = start + GENMOVE_TIME
        self.nodes = 0
        key = self.key(sizes, toplay)
        best_move = self.ordered_moves(sizes, toplay, -1)[0]
        best_value, depth = None, 1
        while True:
            try:
                # Search a copy: a timeout leaves the sizes in a wrong state
                best_move, best_value = self.search_root(
                    list(sizes), toplay, key, tokens, depth, best_move)
            except TimeoutError:
                depth -= 1
                break
            if depth >= tokens:  # searched to the end of the game: exact
                break
            if time.perf_counter() - start > NEXT_ITERATION_FRACTION * GENMOVE_TIME:
                break
            depth += 1
        print_error("search: depth {}, move {}, value {}, {} nodes, {:.2f}s".format(
            depth, best_move, best_value, self.nodes, time.perf_counter() - start))
        return best_move

    def key(self, sizes: List[int], toplay: int) -> int:
        key = sum(size << (SIZE_BITS * i) for i, size in enumerate(sizes))
        return key | TOPLAY_BIT if toplay else key

    def ordered_moves(self, sizes: List[int], toplay: int, first: int) -> List[int]:
        """Legal moves, best first: the given move, then the moves that win
        the most points now."""
        moves = [i for i in range(self.num_heaps) if sizes[i]]
        gain = self.gain[toplay]
        moves.sort(key=lambda move: -gain[move][sizes[move]])
        if first >= 0 and first != moves[0] and sizes[first]:
            moves.remove(first)
            moves.insert(0, first)
        return moves

    def search_root(self, sizes: List[int], toplay: int, key: int, tokens: int,
                    depth: int, first: int) -> Tuple[int, int]:
        """Return the best move and its value, trying the given move first."""
        gain, take = self.gain[toplay], self.take[toplay]
        alpha, best_move = -INFINITY, first
        for move in self.ordered_moves(sizes, toplay, first):
            size = sizes[move]
            taken, gained = take[move][size], gain[move][size]
            sizes[move] = size - taken
            value = gained - self.search(
                sizes, 1 - toplay, (key ^ TOPLAY_BIT) - (taken << (SIZE_BITS * move)),
                tokens - taken, depth - 1, -INFINITY, gained - alpha)
            sizes[move] = size
            if value > alpha:
                alpha, best_move = value, move
        return best_move, alpha

    def search(self, sizes: List[int], toplay: int, key: int, tokens: int,
               depth: int, alpha: int, beta: int) -> int:
        self.nodes += 1
        if self.nodes % CHECK_NODES == 0 and time.perf_counter() > self.deadline:
            raise TimeoutError
        if tokens == 0:
            return 0
        if depth == 0:
            return self.evaluate(sizes, toplay)
        # No game lasts more moves than there are tokens left, so a deeper
        # search gives the same exact result. Capping the depth lets
        # these exact table entries be reused at any depth.
        if depth > tokens:
            depth = tokens

        alpha_original = alpha
        tt_move = -1
        slot = ((key * TT_MULTIPLIER) & TT_MASK64) >> TT_SHIFT
        entry = self.tt[slot]
        if entry is not None and entry[0] == key:
            tt_move = entry[4]
            if entry[3] >= depth:
                value, flag = entry[1], entry[2]
                if flag == EXACT:
                    return value
                if flag == LOWER:
                    if value > alpha:
                        alpha = value
                elif value < beta:
                    beta = value
                if alpha >= beta:
                    return value

        gain, take = self.gain[toplay], self.take[toplay]
        child_toplay, child_key = 1 - toplay, key ^ TOPLAY_BIT
        moves = self.ordered_moves(sizes, toplay, tt_move)
        best, best_move = -INFINITY, moves[0]
        for move in moves:
            size = sizes[move]
            taken, gained = take[move][size], gain[move][size]
            sizes[move] = size - taken
            value = gained - self.search(
                sizes, child_toplay, child_key - (taken << (SIZE_BITS * move)),
                tokens - taken, depth - 1, gained - beta, gained - alpha)
            sizes[move] = size
            if value > best:
                best, best_move = value, move
                if value > alpha:
                    alpha = value
                    if alpha >= beta:
                        break
        if best <= alpha_original:
            flag = UPPER
        elif best >= beta:
            flag = LOWER
        else:
            flag = EXACT
        self.tt[slot] = (key, best, flag, depth, best_move)
        return best


class Player(CommandInterface):
    def __init__(self) -> None:
        super().__init__()
        self.searcher = Searcher()

    def cmd_heapgo(self, args: str) -> bool:
        if not super().cmd_heapgo(args):
            return False
        self.searcher.new_game(self.game.heaps)
        return True

#============================================================================
# You need to implement or modify the following methods.
#============================================================================
    def cmd_genmove(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        moves = self.game.legal_moves()
        if not moves:
            print_error("no legal moves")
            return False
        try:
            move = self.searcher.choose_move(self.game, moves)
        except Exception as e:  # never lose a game by crashing
            print_error("search failed: {}".format(e))
            move = moves[0]
        if not self.game.is_legal(move):
            move = moves[0]
        self.game.play(move)
        print(move)
        return True
#============================================================================
# End of functions requiring implementation
#============================================================================


if __name__ == "__main__":
    interface = Player()
    interface.main_loop()
