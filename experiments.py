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


class ExperimentRunner:
    """Chạy GSP với các cấu hình tham số khác nhau."""

    def __init__(self, algorithm: type[GSP] = GSP, seed: int = 42) -> None:
        self.algorithm = algorithm  # lớp thuật toán, mỗi lần chạy sẽ tạo đối tượng mới
        self.seed = seed            # cố định seed

    @staticmethod
    def to_support_count(min_support: int | float, total: int) -> int:
        """Đổi min_support về số session: số nguyên giữ nguyên, tỷ lệ (<1) nhân với tổng rồi làm tròn lên."""
        if isinstance(min_support, float) and min_support < 1:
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
            }
            for result in results
        ]

    @staticmethod
    def patterns_per_level(patterns: dict) -> dict[int, int]:
        """Số mẫu theo từng độ dài, vd {1: 71, 2: 2}."""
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
        table = pd.DataFrame(self.to_records(results)).sort_values("min_support")
        _, axes = plt.subplots(1, 2, figsize=(12, 4.5))

        axes[0].plot(table["min_support"], table["runtime_seconds"], "o-")
        axes[0].set_xlabel("min_support")
        axes[0].set_ylabel("Thời gian chạy (s)")
        axes[0].set_title("Thời gian theo min_support")

        axes[1].plot(table["min_support"], table["number_of_patterns"], "s-", color="tab:red")
        axes[1].set_xlabel("min_support")
        axes[1].set_ylabel("Số mẫu phổ biến")
        axes[1].set_title("Số mẫu phổ biến theo min_support")

        for axis in axes:
            axis.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=150)

    def plot_size(self, results: Iterable[ExperimentResult], path: str) -> None:
        """Vẽ thời gian chạy theo số session."""
        table = pd.DataFrame(self.to_records(results))
        plt.figure(figsize=(6, 4.5))
        plt.plot(table["number_of_sequences"], table["runtime_seconds"], "o-")
        plt.xlabel("Số session")
        plt.ylabel("Thời gian chạy (s)")
        plt.title("Thời gian theo quy mô dữ liệu")
        plt.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=150)


class LibraryComparator:
    """So sánh bản cài đặt của nhóm với thư viện ngoài (gsppy)."""

    @staticmethod
    def normalize_custom(custom_results: dict) -> set[tuple[str, ...]]:
        """Đổi kết quả GSP của nhóm {độ dài: {mẫu}} về tập các tuple item, vd ("A1", "A2")."""
        patterns = set()
        for level in custom_results.values():
            for pattern in level:
                patterns.add(tuple(item for itemset in pattern for item in sorted(itemset)))
        return patterns

    @staticmethod
    def normalize_library(library_results) -> set[tuple[str, ...]]:
        """Đổi kết quả gsppy (danh sách các dict {mẫu: support}) về tập các tuple item."""
        patterns = set()
        for level in library_results:
            patterns.update(level.keys())
        return patterns

    def run_library(self, database: SequenceDatabase, min_support_ratio: float):
        """Chạy gsppy trên cùng dữ liệu, trả về (kết quả, thời gian)."""
        from gsppy.gsp import GSP as LibraryGSP  

        transactions = [
            [item for itemset in sequence for item in sorted(itemset)]
            for sequence in database.to_list()
        ]
        start = time.perf_counter()
        results = LibraryGSP(transactions).search(min_support=min_support_ratio)
        return results, time.perf_counter() - start

    def compare(self, custom_results: dict, library_results) -> dict:
        """So sánh tập mẫu của nhóm với thư viện (chưa so sánh giá trị support)."""
        custom = self.normalize_custom(custom_results)
        library = self.normalize_library(library_results)
        comparison = {
            "custom_patterns": len(custom),
            "library_patterns": len(library),
            "common_patterns": len(custom & library),
            "only_custom": len(custom - library),
            "only_library": len(library - custom),
            "identical": custom == library,
        }
        print("[So sánh]", comparison)
        return comparison
