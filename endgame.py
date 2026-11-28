"""Exact win/loss search with a deadline and bounded transposition table."""

import time


class EndgameSolver:
    def __init__(self, gain, take, num_heaps):
        self.gain, self.take = gain, take
        self.num_heaps = num_heaps
        self.totals = []
        for i in range(num_heaps):
            values = [0]
            for size in range(1, len(gain[0][i])):
                left = size - take[0][i][size]
                values.append(gain[0][i][size] + values[left])
            self.totals.append(values)

    def solve(self, sizes, toplay, difference, deadline):
        """Return a proven winning heap, None for a loss; timeout raises.

        difference is the current player's score minus the opponent's,
        including komi. All recursive differences use the player-to-move view.
        """
        sizes = list(sizes)
        table = {}
        remaining = sum(row[size] for row, size in zip(self.totals, sizes))

        def moves(player):
            return sorted((i for i, size in enumerate(sizes) if size),
                          key=lambda i: -self.gain[player][i][sizes[i]])

        def win(player, lead, total):
            if time.perf_counter() >= deadline:
                raise TimeoutError
            if lead > total:
                return True
            if -lead > total:
                return False
            if total == 0:
                return lead > 0
            key = (tuple(sizes), player, lead)
            cached = table.get(key)
            if cached is not None:
                return cached
            result = False
            for move in moves(player):
                size = sizes[move]
                gained = self.gain[player][move][size]
                sizes[move] -= self.take[player][move][size]
                try:
                    child = win(1-player, -lead-gained, total-gained)
                finally:
                    sizes[move] = size
                if not child:
                    result = True
                    break
            # This table lives for one call, so different komi and score
            # histories cannot reuse an incompatible result.
            if len(table) < 150000:
                table[key] = result
            return result

        if time.perf_counter() >= deadline:
            raise TimeoutError
        legal = moves(toplay)
        if not legal or -difference > remaining:
            return None
        if difference > remaining:
            return legal[0]
        for move in legal:
            if time.perf_counter() >= deadline:
                raise TimeoutError
            size = sizes[move]
            gained = self.gain[toplay][move][size]
            sizes[move] -= self.take[toplay][move][size]
            try:
                child = win(1-toplay, -difference-gained, remaining-gained)
            finally:
                sizes[move] = size
            if not child:
                return move
        return None
