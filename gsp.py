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

class SupportCounter:
    @staticmethod
    def is_subsequence(candidate: Sequence, sequence: Sequence) -> bool:
        if not candidate:
            return True 
        candidate_index = 0
        for itemset in sequence:
            if candidate[candidate_index].issubset(itemset):
                candidate_index += 1
                if candidate_index == len(candidate):
                    return True
                
        return False

    @staticmethod
    def count_support(candidate: Sequence, sequences: Iterable[Sequence]) -> int: 
        support_count = 0
        for data_sequence in sequences:
            if SupportCounter.is_subsequence(candidate, data_sequence):
                support_count += 1

        return support_count

    @staticmethod
    def get_frequent_sequences(
        candidates: Iterable[Sequence], 
        sequences: Iterable[Sequence],
        min_support_count: int) -> dict[Sequence, int]:
        
        frequent_sequences = {}
        for candidate in candidates:
            support_count = SupportCounter.count_support(candidate, sequences)
            if support_count >= min_support_count:
                frequent_sequences[candidate] = support_count

        return frequent_sequences

class GSP:

    def __init__(self, sequences: Iterable[Sequence], min_support_count: int):
        self.sequences = tuple(sequences)
        self.min_support_count = min_support_count
        self.candidate_generator = CandidateGenerator()
        self.candidate_pruner = CandidatePruner()

    def get_frequent_items(self) -> set[str]:
        items = set()
        for sequence in self.sequences:
            for itemset in sequence:
                for item in itemset:
                    items.add(item)

        return items

    def run(self) -> dict[int, dict[Sequence, int]]:
        frequent_patterns = {}
        items = self.get_frequent_items()
        candidates = set()

        for item in items:
            candidates.add((frozenset({item}),))
        current_frequent = SupportCounter.get_frequent_sequences(candidates, self.sequences, self.min_support_count) 
        
        if len(current_frequent) == 0:
            return frequent_patterns
        frequent_patterns[1] = current_frequent 
        frequent_items = set()
        
        for sequence in current_frequent:
            for itemset in sequence:
                for item in itemset:
                    frequent_items.add(item)

        k = 1
        while current_frequent:
            candidates = self.candidate_generator.generate(current_frequent,frequent_items)
            candidates = self.candidate_pruner.prune(candidates,set(current_frequent)) 
            if len(candidates) == 0:
                break
            next_frequent = SupportCounter.get_frequent_sequences(candidates,self.sequences,self.min_support_count)
            if len(next_frequent) == 0:
                break
            k += 1
            frequent_patterns[k] = next_frequent
            current_frequent = next_frequent

        return frequent_patterns

