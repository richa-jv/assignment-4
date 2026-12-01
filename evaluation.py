"""Future-score estimates; existing scores and komi belong to the search."""


class Evaluator:
    def __init__(self, heaps, gain, take):
        self.gain = gain
        self.take = take
        self.colour = []
        self.single = [[], []]
        for heap in heaps:
            prefix = [0]
            for colour, value in heap:
                prefix.append(prefix[-1] + (value if colour == 'b' else -value))
            self.colour.append(prefix)
        # Exact future differences when this heap is the only heap left.
        for player in (0, 1):
            self.single[player] = [[0] * len(row) for row in gain[player]]
        for heap, row in enumerate(gain[0]):
            for size in range(1, len(row)):
                for player in (0, 1):
                    left = size - take[player][heap][size]
                    self.single[player][heap][size] = (
                        gain[player][heap][size] - self.single[1-player][heap][left])
        # Each heap as a hot combinatorial game: its mean value for Black and
        # its temperature, the gain from moving there first, both estimated
        # from the forced-play values with Black or White moving first.
        self.mean = []
        self.temperature = []
        for heap in range(len(heaps)):
            black_first, white_first = self.single[0][heap], self.single[1][heap]
            self.mean.append([(b - w) / 2 for b, w in zip(black_first, white_first)])
            self.temperature.append([(b + w) / 2 for b, w in zip(black_first, white_first)])

    def value(self, sizes, toplay):
        return self.temperature_value(sizes, toplay)

    def temperature_value(self, sizes, toplay):
        """Sum of the heap means, plus the tempo from both players taking
        turns at the hottest remaining heap."""
        mean = 0
        temperatures = []
        for means, temps, size in zip(self.mean, self.temperature, sizes):
            if size:
                mean += means[size]
                temperatures.append(temps[size])
        temperatures.sort(reverse=True)
        tempo = sum(temperatures[0::2]) - sum(temperatures[1::2])
        return (mean if toplay == 0 else -mean) + tempo

    def colour_value(self, sizes, toplay):
        """Attribute buried tokens by colour, with a tempo estimate at the top."""
        black = sum(row[size] for row, size in zip(self.colour, sizes))
        base = black if toplay == 0 else -black
        active = [i for i, size in enumerate(sizes) if size]
        if not active:
            return 0
        if len(active) == 1:
            i = active[0]
            return self.single[toplay][i][sizes[i]]
        # The move's gain plus the change in colour ownership estimates its
        # immediate improvement over the static ownership assumption.
        best = 0
        sign = 1 if toplay == 0 else -1
        for i in active:
            size = sizes[i]
            left = size - self.take[toplay][i][size]
            owned = sign * (self.colour[i][size] - self.colour[i][left])
            best = max(best, self.gain[toplay][i][size] - owned)
        return base + best

    def greedy_value(self, sizes, toplay):
        return self._playout(sizes, toplay, False)

    def smart_value(self, sizes, toplay):
        return self._playout(sizes, toplay, True)

    def _playout(self, sizes, toplay, smart):
        remaining = list(sizes)
        active = [i for i, size in enumerate(remaining) if size]
        total, sign = 0, 1
        while active:
            gains, takes = self.gain[toplay], self.take[toplay]
            best_move, best_priority = active[0], -10**9
            for i in active:
                size = remaining[i]
                priority = gains[i][size]
                if smart:
                    # Prefer gains that also deny the opponent a valuable top;
                    # penalize exposing a valuable reply on the same heap.
                    left = size - takes[i][size]
                    priority += self.gain[1-toplay][i][size]
                    priority -= self.gain[1-toplay][i][left]
                if priority > best_priority:
                    best_move, best_priority = i, priority
            size = remaining[best_move]
            total += sign * gains[best_move][size]
            remaining[best_move] -= takes[best_move][size]
            if not remaining[best_move]:
                active.remove(best_move)
            toplay, sign = 1-toplay, -sign
        return total
