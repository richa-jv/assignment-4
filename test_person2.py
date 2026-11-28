"""Person 2 correctness, evaluation timing and colour-swapped comparisons."""
import contextlib
import io
import itertools
import random
import time
import unittest
from functools import lru_cache
from unittest.mock import patch

import a4
from heapgo import HeapGo
from evaluation import Evaluator
from endgame import EndgameSolver


def tables(heaps):
    search = a4.Searcher()
    search.new_game(heaps)
    return search


@lru_cache(maxsize=None)
def exact(heaps, player):
    """Independent token-based minimax, without the production move tables."""
    best = None
    for i, heap in enumerate(heaps):
        if not heap:
            continue
        left = list(heap)
        gained = 0
        while left and left[-1][0] == ('b', 'w')[player]:
            gained += left.pop()[1]
        if left:
            gained += left.pop()[1]
        child = heaps[:i] + (tuple(left),) + heaps[i+1:]
        value = gained - exact(child, 1-player)
        best = value if best is None else max(best, value)
    return 0 if best is None else best


class EndgameTests(unittest.TestCase):
    def test_small_positions(self):
        rng = random.Random(455)
        for _ in range(300):
            heaps = [[(rng.choice('bw'), rng.randint(1,20))
                      for _ in range(rng.randint(0,4))]
                     for _ in range(rng.randint(1,4))]
            search = tables(heaps)
            sizes = [len(h) for h in heaps]
            for player in (0, 1):
                value = exact(tuple(map(tuple, heaps)), player)
                for lead in (-value-.5, -value+.5, -99.5, 99.5):
                    before = sizes[:]
                    move = search.endgame.solve(sizes, player, lead,
                                                time.perf_counter()+2)
                    self.assertEqual(sizes, before)
                    if not any(sizes):
                        self.assertIsNone(move)
                        continue
                    self.assertEqual(move is not None, lead+value > 0)
                    if move is not None:
                        game = HeapGo(.5, [h[:] for h in heaps])
                        game.toplay = ('b','w')[player]
                        score = game.score[game.toplay]
                        game.play(move)
                        gained = game.score[('b','w')[player]]-score
                        reply = exact(tuple(map(tuple,game.heaps)),1-player)
                        self.assertGreater(lead+gained-reply,0)
            exact.cache_clear()

    def test_timeout_and_reuse(self):
        search = tables([[('b',1),('w',2)]]*4)
        sizes = [2]*4
        for times in ([10], [0,0,0,0,10]):
            ticks = iter(times)
            with patch('endgame.time.perf_counter', side_effect=lambda: next(ticks,10)):
                with self.assertRaises(TimeoutError):
                    search.endgame.solve(sizes,0,-.5,1)
            self.assertEqual(sizes,[2]*4)
        self.assertIsInstance(search.endgame.solve(sizes,0,99.5,
                                                   time.perf_counter()+1),int)

    def test_evaluators(self):
        heaps = [[('b',3),('w',5)],[('b',2)]]
        search = tables(heaps)
        for name in ('colour_value','greedy_value','smart_value'):
            fn = getattr(search.evaluator,name)
            self.assertEqual(fn([0,0],0),0)
            for player in (0,1):
                sizes = [2,0]
                self.assertEqual(fn(sizes,player), exact((tuple(heaps[0]),()),player))
                self.assertEqual(sizes,[2,0])


def compare():
    rng = random.Random(20261127)
    names = ('colour_value','greedy_value','smart_value')
    large = [[(rng.choice('bw'),rng.randint(1,20)) for _ in range(20)]
             for _ in range(20)]
    evaluator = tables(large).evaluator
    for name in names:
        fn = getattr(evaluator,name)
        start = time.perf_counter()
        for _ in range(1000):
            fn([20]*20,0)
        print(name, '400-token microseconds/call:',
              round((time.perf_counter()-start)*1000,2),flush=True)
    wins = dict.fromkeys(names,0)
    # Equal search budgets, fixed random positions, each pairing in both colours.
    positions = [[[(rng.choice('bw'),rng.randint(1,20))
                   for _ in range(10)] for _ in range(10)] for _ in range(4)]
    with patch.object(a4,'GENMOVE_TIME',.02), patch.object(a4,'ENDGAME_TOKENS',0), \
            patch.object(a4,'print_error'):
        for first,second in itertools.combinations(names,2):
            pair_wins = {first:0,second:0}
            for heaps in positions:
                for order in ((first,second),(second,first)):
                    game = HeapGo(.5,[h[:] for h in heaps])
                    players = [tables(heaps),tables(heaps)]
                    for p,name in zip(players,order):
                        p.evaluator.value = getattr(p.evaluator,name)
                    while not game.game_over():
                        p = players[0 if game.toplay == 'b' else 1]
                        with contextlib.redirect_stderr(io.StringIO()):
                            move = p.choose_move(game,game.legal_moves())
                        assert game.is_legal(move)
                        game.play(move)
                    name = order[0 if game.winner() == 'b' else 1]
                    wins[name] += 1
                    pair_wins[name] += 1
            print('pair',pair_wins,flush=True)
    print('total wins',wins,flush=True)


if __name__ == '__main__':
    import sys
    if '--compare' in sys.argv:
        compare()
    else:
        unittest.main()
