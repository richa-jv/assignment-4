# CMPUT 455 Assignment 2 starter code
# This is a sample solution for assignment 1.
# Implement the new commands to complete the assignment
# Full assignment specification and game rules on Canvas

import ast
import random
import time
from sys import stderr
from typing import Any, Callable, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Assignment restrictions (see assignment page)
# ---------------------------------------------------------------------------
MIN_HEAPS = 1
MAX_HEAPS = 20
MIN_TOKENS = 1
MAX_TOKENS = 20
MIN_VALUE = 1
MAX_VALUE = 20
KOMI_LIMIT = 100  # -100 < komi < 100, and komi must be an integer + 0.5

# The time limit, in seconds, for a single solve or genmove command
MIN_TIMELIMIT = 1
MAX_TIMELIMIT = 100
DEFAULT_TIMELIMIT = 1
TIME_SAFETY_MARGIN = 0.05
MAX_TRANSPOSITION_ENTRIES = 200_000

BLACK = 'b'
WHITE = 'w'
COLORS = (BLACK, WHITE)

Token = Tuple[str, int]
Heap = List[Token]
Heaps = List[Heap]
PositionKey = Tuple[Tuple[Tuple[Token, ...], ...], int, str]


def print_error(error: str) -> None:
    print(error, file=stderr)


def opponent(color: str) -> str:
    return WHITE if color == BLACK else BLACK


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------
def is_int(obj: Any) -> bool:
    # bool is a subclass of int; True/False are not valid values
    return isinstance(obj, int) and not isinstance(obj, bool)


def is_token(obj: Any) -> bool:
    return (isinstance(obj, tuple)
            and len(obj) == 2
            and obj[0] in COLORS
            and is_int(obj[1])
            and MIN_VALUE <= obj[1] <= MAX_VALUE)


def is_heap(obj: Any) -> bool:
    return (isinstance(obj, list)
            and MIN_TOKENS <= len(obj) <= MAX_TOKENS
            and all(is_token(token) for token in obj))


def is_heaps(obj: Any) -> bool:
    return (isinstance(obj, list)
            and MIN_HEAPS <= len(obj) <= MAX_HEAPS
            and all(is_heap(heap) for heap in obj))


def parse_komi(text: str) -> Optional[float]:
    try:
        komi = float(text)
    except ValueError:
        return None
    if not (-KOMI_LIMIT < komi < KOMI_LIMIT):
        return None
    if (komi - 0.5) != int(komi - 0.5):
        return None
    return komi


def parse_heaps(text: str) -> Optional[Heaps]:
    try:
        parsed = ast.literal_eval(text)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return None
    if not is_heaps(parsed):
        return None
    return parsed


def parse_heap_number(args: str) -> Optional[int]:
    parts = args.split()
    if len(parts) != 1:
        return None
    try:
        return int(parts[0])
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------
class HeapGo:
    def __init__(self, komi: float, heaps: Heaps) -> None:
        self.komi = komi
        self.heaps = heaps
        self.toplay = BLACK
        self.score = {BLACK: 0, WHITE: komi}
        self.remaining_value = sum(value for heap in heaps for _, value in heap)
        # Twice (Black's score - White's score), kept integral because komi
        # always ends in .5.
        self.score_difference = -int(2 * komi)
        # One history entry per successful play: (heap index, removed tokens).
        self._move_history: List[Tuple[int, List[Token], int]] = []

    def __str__(self) -> str:
        return "k {} {}".format(self.komi, self.heaps)

    def is_legal(self, heap_number: int) -> bool:
        return 0 <= heap_number < len(self.heaps) and len(self.heaps[heap_number]) > 0

    def legal_moves(self) -> List[int]:
        return [i for i in range(len(self.heaps)) if self.is_legal(i)]

    def game_over(self) -> bool:
        return len(self.legal_moves()) == 0

    def play(self, heap_number: int) -> bool:
        if not self.is_legal(heap_number):
            return False
        heap = self.heaps[heap_number]
        removed: List[Token] = []
        gained = 0
        # Rule 1: take all own-color tokens from the top.
        while heap and heap[-1][0] == self.toplay:
            token = heap.pop()
            removed.append(token)
            gained += token[1]
        # Rule 2: then one opponent token, if any remain.
        if heap:
            token = heap.pop()
            removed.append(token)
            gained += token[1]
        self._move_history.append((heap_number, removed, gained))
        self.score[self.toplay] += gained
        self.remaining_value -= gained
        difference_change = 2 * gained if self.toplay == BLACK else -2 * gained
        self.score_difference += difference_change
        self.toplay = opponent(self.toplay)
        return True

    def undo_move(self) -> None:
        """Reverse the most recent successful play, including score and turn."""
        heap_number, removed, gained = self._move_history.pop()
        self.toplay = opponent(self.toplay)
        self.score[self.toplay] -= gained
        self.remaining_value += gained
        difference_change = 2 * gained if self.toplay == BLACK else -2 * gained
        self.score_difference -= difference_change
        # Tokens were popped top-first; restore them bottom-first.
        self.heaps[heap_number].extend(reversed(removed))

    def position_key(self) -> PositionKey:
        """Return a hashable state key, treating heap order as irrelevant."""
        heaps = tuple(sorted(tuple(heap) for heap in self.heaps if heap))
        return heaps, self.score_difference, self.toplay

    def move_value(self, heap_number: int) -> int:
        """Return the immediate score for playing a heap without changing it."""
        heap = self.heaps[heap_number]
        index = len(heap) - 1
        value = 0
        while index >= 0 and heap[index][0] == self.toplay:
            value += heap[index][1]
            index -= 1
        if index >= 0:
            value += heap[index][1]
        return value

    def ordered_moves(self) -> List[int]:
        """Return one move per distinct heap, highest immediate score first."""
        distinct_moves: List[Tuple[int, int]] = []
        seen_heaps = set()
        for heap_number, heap in enumerate(self.heaps):
            if not heap:
                continue
            heap_key = tuple(heap)
            if heap_key in seen_heaps:
                continue
            seen_heaps.add(heap_key)
            distinct_moves.append((self.move_value(heap_number), heap_number))
        distinct_moves.sort(reverse=True)
        return [heap_number for _, heap_number in distinct_moves]

    def winner(self) -> Optional[str]:
        if not self.game_over():
            return None
        if self.score[BLACK] > self.score[WHITE]:
            return BLACK
        if self.score[WHITE] > self.score[BLACK]:
            return WHITE
        return None  # draw; impossible with komi = integer + 0.5


class SearchContext:
    """Data shared by every node in one solve call."""
    def __init__(self, deadline: float) -> None:
        self.deadline = deadline
        self.table: Dict[PositionKey, bool] = {}
        self.nodes = 0

    def check_time(self) -> None:
        # Reading the clock at every node is expensive. Checking every 64 nodes,
        # together with the command's safety margin, still stops comfortably in
        # time on the lab machines.
        self.nodes += 1
        if self.nodes % 64 == 0 and time.perf_counter() >= self.deadline:
            raise TimeoutError

    def remember(self, key: PositionKey, result: bool) -> None:
        """Cache a solved position without risking the 1 GB memory limit."""
        if len(self.table) < MAX_TRANSPOSITION_ENTRIES:
            self.table[key] = result


def can_current_player_win(game: HeapGo, context: SearchContext) -> bool:
    """True iff the player to move can force a win with perfect play."""
    context.check_time()

    # Even giving every remaining token to the trailing player cannot change
    # the winner once the lead is larger than their total value.
    lead = (game.score_difference if game.toplay == BLACK
            else -game.score_difference)
    remaining = 2 * game.remaining_value
    if lead > remaining:
        return True
    if -lead > remaining:
        return False

    key = game.position_key()
    cached = context.table.get(key)
    if cached is not None:
        return cached

    for move in game.ordered_moves():
        game.play(move)
        try:
            opponent_wins = can_current_player_win(game, context)
        finally:
            game.undo_move()
        if not opponent_wins:
            context.remember(key, True)
            return True

    context.remember(key, False)
    return False


def solve_heapgo(game: HeapGo, deadline: float) -> Optional[int]:
    """Return a winning heap index for the player to move, else None.

    Does not print or change the game. Raises TimeoutError if the
    time limit is reached.
    """
    if time.perf_counter() >= deadline:
        raise TimeoutError
    context = SearchContext(deadline)
    for move in game.ordered_moves():
        game.play(move)
        try:
            opponent_wins = can_current_player_win(game, context)
        finally:
            game.undo_move()
        if not opponent_wins:
            return move
    return None


CommandMap = Dict[str, Callable[[str], bool]]


class CommandInterface:
    def __init__(self) -> None:
        self.game: Optional[HeapGo] = None
        self.timelimit = DEFAULT_TIMELIMIT
        self.commands: CommandMap = {
            "help": self.cmd_help,
            "heapgo": self.cmd_heapgo,
            "show": self.cmd_show,
            "toplay": self.cmd_toplay,
            "play": self.cmd_play,
            "legal": self.cmd_legal,
            "genmove": self.cmd_genmove,
            "score": self.cmd_score,
            "winner": self.cmd_winner,
            "solve": self.cmd_solve,
            "timelimit": self.cmd_timelimit,
            }

#============================================================================
# Command implementations
#============================================================================
    def cmd_heapgo(self, args: str) -> bool:
        parts = args.split(maxsplit=1)
        if len(parts) != 2:
            print_error("usage: heapgo komi game")
            return False
        komi = parse_komi(parts[0])
        if komi is None:
            print_error("invalid komi: {}".format(parts[0]))
            return False
        heaps = parse_heaps(parts[1])
        if heaps is None:
            print_error("invalid game: {}".format(parts[1]))
            return False
        self.game = HeapGo(komi, heaps)
        return True

    def cmd_show(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        print(self.game)
        return True

    def cmd_toplay(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        if args not in COLORS:
            print_error("invalid color: {}".format(args))
            return False
        self.game.toplay = args
        return True

    def cmd_play(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        heap_number = parse_heap_number(args)
        if heap_number is None:
            print_error("invalid heap number: {}".format(args))
            return False
        if not self.game.play(heap_number):
            print_error("illegal move: {}".format(heap_number))
            return False
        return True

    def cmd_legal(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        heap_number = parse_heap_number(args)
        if heap_number is None:
            print_error("invalid heap number: {}".format(args))
            return False
        print("yes" if self.game.is_legal(heap_number) else "no")
        return True

    def cmd_genmove(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        moves = self.game.legal_moves()
        if not moves:
            print_error("no legal moves")
            return False
        deadline = time.perf_counter() + self.timelimit - TIME_SAFETY_MARGIN
        try:
            move = solve_heapgo(self.game, deadline)
        except TimeoutError:
            move = None
        # On a proven loss or timeout, the specification requires a random move.
        if move is None:
            move = random.choice(moves)
        self.game.play(move)
        print(move)
        return True

    def cmd_score(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        print("b {} w {}".format(self.game.score[BLACK], self.game.score[WHITE]))
        return True

    def cmd_winner(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False
        winner = self.game.winner()
        if winner is None:
            print_error("game not over" if not self.game.game_over() else "draw")
            return False
        print(winner)
        return True

    def cmd_solve(self, args: str) -> bool:
        if self.game is None:
            print_error("no game started")
            return False

        deadline = time.perf_counter() + self.timelimit - TIME_SAFETY_MARGIN

        try:
            move = solve_heapgo(self.game, deadline)
        except TimeoutError:
            return False

        if move is not None:
            print("{} {}".format(self.game.toplay, move))
        else:
            print(opponent(self.game.toplay))

        return True

    def cmd_timelimit(self, args: str) -> bool:
        try:
            seconds = int(args)
        except ValueError:
            return False
        if not MIN_TIMELIMIT <= seconds <= MAX_TIMELIMIT:
            return False

        self.timelimit = seconds
        return True

#============================================================================
# The code below should not need modification
# Anyway, you may change or add to this code as you see fit
#============================================================================
    def cmd_help(self, ignore_args: str) -> bool:
        print("\nKnown commands:")
        for cmd in self.commands:
            print(cmd)
        return True

    def process_command(self, cmd_name: str, cmd_args: str) -> None:
        status = "= -1"
        cmd = self.commands.get(cmd_name)
        if cmd:
            try:
                if cmd(cmd_args):
                    status = "= 1"
            except Exception as e:
                print_error(f"Command {cmd_name} with arguments {cmd_args} failed with exception: {e}")
        else:
            print_error("Unknown command. Type 'help' for commands.")
        print(status)

    def main_loop(self) -> None:
        process_commands = True
        while process_commands:
            try:
                line = input()
            except EOFError:
                break
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(maxsplit=1)
            cmd_name = parts[0]
            if cmd_name == "exit":
                process_commands = False
                continue
            cmd_args = parts[1] if len(parts) > 1 else ""
            self.process_command(cmd_name, cmd_args)


if __name__ == "__main__":
    interface = CommandInterface()
    interface.main_loop()
