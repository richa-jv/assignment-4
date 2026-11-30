import argparse
import random
import statistics
from heapgo import HeapGo, is_heaps, parse_komi


def greedy_difference(heaps, rng):
    game = HeapGo(0, [heap[:] for heap in heaps])
    while not game.game_over():
        scores = []
        for move in game.legal_moves():
            taken, gain = game.play_move(move)
            game.undo_move(move, taken, gain)
            scores.append((gain, move))
        best = max(gain for gain, _ in scores)
        game.play(rng.choice([move for gain, move in scores if gain == best]))
    return game.score['b'] - game.score['w']


def generate(rng):
    heaps = [[(rng.choice(('b', 'w')), rng.randint(1, 20))
              for _ in range(rng.randint(15, 20))]
             for _ in range(rng.randint(15, 20))]
    estimate = statistics.median(greedy_difference(heaps, rng) for _ in range(7))
    komi = max(-99.5, min(99.5, round(estimate) + 0.5))
    assert is_heaps(heaps) and parse_komi(str(komi)) is not None
    return f'heapgo {komi} {heaps!r}'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=5)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', default='positions.txt')
    args = parser.parse_args()
    if args.count < 1:
        parser.error('count must be positive')
    rng = random.Random(args.seed)
    with open(args.output, 'w') as f:
        for _ in range(args.count):
            f.write(generate(rng) + '\n')
    print(f'Wrote {args.count} positions to {args.output}')


if __name__ == '__main__':
    main()
