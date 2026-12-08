"""Chạy thực nghiệm GSP và tổng hợp kết quả."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from math import ceil
from typing import Iterable

import matplotlib.pyplot as plt
import pandas as pd

from data_processing import SequenceDatabase
from gsp import GSP, SupportCounter


@dataclass
class ExperimentResult:
    """Kết quả của một lần chạy GSP."""

    min_support: int | float  
    runtime_seconds: float     
    number_of_patterns: int    
    number_of_sequences: int = 0  
    min_support_count: int = 0    


class ExperimentRunner:
    """Chạy GSP với các cấu hình tham số khác nhau."""

    def __init__(self, algorithm: type[GSP] = GSP, seed: int = 42) -> None:
        self.algorithm = algorithm  
        self.seed = seed            # cố định seed 

    @staticmethod
    def to_support_count(min_support: int | float, total: int) -> int:
        """Đổi min_support về số session: số thực là tỷ lệ (0 < x <= 1, nhân với tổng rồi làm tròn lên), số nguyên là số session."""
        if isinstance(min_support, float):
            if not 0 < min_support <= 1:
                raise ValueError("min_support dạng tỷ lệ phải nằm trong khoảng (0, 1].")
            return ceil(min_support * total)
        return int(min_support)

    def run_one(
        self,
        database: SequenceDatabase,
        min_support: int | float,
    ) -> tuple[dict, ExperimentResult]:
        """Chạy một cấu hình và ghi lại thời gian, số mẫu."""
        sequences = database.to_list()
        min_count = self.to_support_count(min_support, len(sequences))

        start = time.perf_counter()
        patterns = self.algorithm(sequences, min_count).run()
        runtime = time.perf_counter() - start

        result = ExperimentResult(
            min_support=min_support,
            runtime_seconds=runtime,
            number_of_patterns=sum(len(level) for level in patterns.values()),
            number_of_sequences=len(sequences),
            min_support_count=min_count,
        )
        print("[GSP]", result)
        return patterns, result

    def run_many(
        self,
        database: SequenceDatabase,
        min_support_values: Iterable[int | float],
    ) -> list[tuple[dict, ExperimentResult]]:
        """Thí nghiệm 1: chạy GSP với từng giá trị min_support, giữ nguyên dữ liệu."""
        return [self.run_one(database, value) for value in min_support_values]

    def run_size_experiment(
        self,
        database: SequenceDatabase,
        fractions: Iterable[float],
        min_support: int | float,
    ) -> list[tuple[dict, ExperimentResult]]:
        """Thí nghiệm 2: giữ nguyên min_support (dạng tỷ lệ), thay đổi số session."""
        fractions = list(fractions)
        if any(not 0 < fraction <= 1 for fraction in fractions):
            raise ValueError("Mỗi phân số phải nằm trong khoảng (0, 1].")
        sequence_ids = database.get_sequence_ids()
        random.Random(self.seed).shuffle(sequence_ids)  # xáo trộn để lấy mẫu ngẫu nhiên

        outputs = []
        for fraction in fractions:
            chosen_ids = sequence_ids[: int(len(sequence_ids) * fraction)]
            subset = SequenceDatabase({sid: database.sequences[sid] for sid in chosen_ids})
            outputs.append(self.run_one(subset, min_support))
        return outputs


class ExperimentAnalyzer:
    """Tổng hợp số liệu và nhận xét từ kết quả thực nghiệm."""

    @staticmethod
    def to_records(results: Iterable[ExperimentResult]) -> list[dict]:
        """Đổi danh sách kết quả thành các dòng để lưu CSV."""
        return [
            {
                "min_support": result.min_support,
                "runtime_seconds": result.runtime_seconds,
                "number_of_patterns": result.number_of_patterns,
                "number_of_sequences": result.number_of_sequences,
                "min_support_count": result.min_support_count,
            }
            for result in results
        ]

    @staticmethod
    def patterns_per_level(patterns: dict) -> dict[int, int]:
        """Số mẫu theo từng độ dài:"""
        return {length: len(level) for length, level in patterns.items()}

    @staticmethod
    def top_patterns(database: SequenceDatabase, patterns: dict, top_n: int = 15) -> pd.DataFrame:
        """Các mẫu có từ 2 sản phẩm trở lên và support cao nhất."""
        sequences = database.to_list()
        rows = []
        for length, level in patterns.items():
            if length < 2:
                continue
            for pattern in level:
                count = SupportCounter.count_support(pattern, sequences)
                rows.append({
                    "pattern": " -> ".join(",".join(sorted(itemset)) for itemset in pattern),
                    "length": length,
                    "support_count": count,
                    "support_%": round(count / len(sequences) * 100, 2),
                })
        table = pd.DataFrame(rows, columns=["pattern", "length", "support_count", "support_%"])
        return table.sort_values("support_count", ascending=False).head(top_n)

    def plot_minsup(self, results: Iterable[ExperimentResult], path: str) -> None:
        """Vẽ thời gian chạy và số mẫu theo min_support."""
        table = pd.DataFrame(self.to_records(results))
        # Quy mọi min_support về % số session để cùng một thang đo
        table["min_support_percent"] = (
            table["min_support_count"] / table["number_of_sequences"] * 100
        ).round(2)
        table = table.sort_values("min_support_percent")
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

        axes[0].plot(table["min_support_percent"], table["runtime_seconds"], "o-")
        axes[0].set_xlabel("min_support (%)")
        axes[0].set_ylabel("Thời gian chạy (s)")
        axes[0].set_title("Thời gian theo min_support")

        axes[1].plot(table["min_support_percent"], table["number_of_patterns"], "s-", color="tab:red")
        axes[1].set_xlabel("min_support (%)")
        axes[1].set_ylabel("Số mẫu phổ biến")
        axes[1].set_title("Số mẫu phổ biến theo min_support")

        for axis in axes:
            axis.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(path, dpi=150)

    def plot_size(self, results: Iterable[ExperimentResult], path: str) -> None:
        """Vẽ thời gian chạy theo số session."""
        table = pd.DataFrame(self.to_records(results)).sort_values("number_of_sequences")
        fig, axis = plt.subplots(figsize=(6, 4.5))
        axis.plot(table["number_of_sequences"], table["runtime_seconds"], "o-")
        axis.set_xlabel("Số session")
        axis.set_ylabel("Thời gian chạy (s)")
        axis.set_title("Thời gian theo quy mô dữ liệu")
        axis.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(path, dpi=150)
