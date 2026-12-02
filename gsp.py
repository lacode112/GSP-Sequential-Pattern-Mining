
from __future__ import annotations

from typing import Iterable

Itemset = frozenset[str]
Sequence = tuple[Itemset, ...]


def sequence_length(sequence: Sequence) -> int:
    return sum(len(itemset) for itemset in sequence)

class CandidateGenerator:
    @staticmethod
    def s_extension(sequence: Sequence, item: str) -> Sequence:
        return sequence + (frozenset({item}),)

    @staticmethod
    def i_extension(sequence: Sequence, item: str) -> Sequence | None:
        last_itemset = sequence[-1]
        if item <= max(last_itemset):
            return None
        return sequence[:-1] + (last_itemset | {item},)

    def generate(
        self,
        frequent_sequences: Iterable[Sequence],
        frequent_items: Iterable[str],
    ) -> set[Sequence]:
        items = sorted(set(frequent_items))
        candidates: set[Sequence] = set()

        for sequence in frequent_sequences:
            for item in items:
                candidates.add(self.s_extension(sequence, item))

                extended = self.i_extension(sequence, item)
                if extended is not None:
                    candidates.add(extended)

        return candidates


class CandidatePruner:
    @staticmethod
    def immediate_subsequences(sequence: Sequence) -> set[Sequence]:
        subsequences: set[Sequence] = set()

        for position, itemset in enumerate(sequence):
            for item in itemset:
                reduced = itemset - {item}
                if reduced:
                    sub = sequence[:position] + (reduced,) + sequence[position + 1:]
                else:
                    sub = sequence[:position] + sequence[position + 1:]
                subsequences.add(sub)

        return subsequences

    def is_prunable(self, candidate: Sequence, frequent_sequences: set[Sequence]) -> bool:
        return any(
            sub not in frequent_sequences
            for sub in self.immediate_subsequences(candidate)
        )

    def prune(
        self,
        candidates: Iterable[Sequence],
        frequent_sequences: set[Sequence],
    ) -> set[Sequence]:
        frequent_sequences = set(frequent_sequences)
        return {
            candidate
            for candidate in candidates
            if not self.is_prunable(candidate, frequent_sequences)
        }


# =============================================================================
# TV3 - Support Counting và GSP Controller
# =============================================================================
# class SupportCounter:

# class GSP:
