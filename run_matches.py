import argparse
import collections
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--player', default='a4.py')
    parser.add_argument('--opponents', nargs='+', default=['public_negamax_player.py', 'public_flatMC_player.py'])
    parser.add_argument('--positions', nargs='+', default=[f'heapgo{i}.txt' for i in range(1, 6)])
    parser.add_argument('--time', type=float, default=1.0)
    args = parser.parse_args()
    if not 0 < args.time <= 25:
        parser.error('time must be between 0 and 25 seconds')
    for path in [args.player, *args.opponents, *args.positions, 'play_match.py']:
        if not Path(path).is_file():
            parser.error(f'Missing file: {path}')
    env = dict(os.environ, HEAPGO_TIME=str(args.time))
    for opponent in args.opponents:
        counts = collections.Counter()
        max_time = 0.0
        for position in args.positions:
            n = sum(line.strip().startswith('heapgo') for line in Path(position).read_text().splitlines())
            for number in range(1, n + 1):
                for color in ('b', 'w'):
                    black, white = (args.player, opponent) if color == 'b' else (opponent, args.player)
                    result = subprocess.run([sys.executable, 'play_match.py', position, str(Path(black).resolve()), str(Path(white).resolve()), str(number)], env=env, capture_output=True, text=True)
                    winner = re.search(r'^Winner: ([bw]) ', result.stdout, re.M)
                    reason = re.search(r'^Reason: (.*)$', result.stdout, re.M)
                    timing = re.search(rf'^{color} time per move: max ([\d.]+)s', result.stdout, re.M)
                    if result.returncode or not winner or not reason or not timing:
                        counts['runner_errors'] += 1
                        print(f'{position} #{number} {color}: runner error {result.stderr}', flush=True)
                        continue
                    won = winner[1] == color
                    counts['wins' if won else 'losses'] += 1
                    max_time = max(max_time, float(timing[1]))
                    why = reason[1]
                    if why != 'game over':
                        side = 'player' if why.startswith(color + ' ') else 'opponent'
                        kind = next((k for k in ('timeout', 'crashed', 'illegal move') if k in why), 'other error')
                        counts[f'{side} {kind}'] += 1
                    print(f'{position} #{number} {color} vs {opponent}: {"WIN" if won else "LOSS"}; {why}; max {timing[1]}s', flush=True)
        print(f'Summary vs {opponent}: {dict(counts)}, maximum completed move {max_time:.2f}s', flush=True)


if __name__ == '__main__':
    main()
