import time
from math import ceil
from gsp import GSP, SupportCounter
import gsppy.gsp as lib_module

check = lib_module.is_subsequence_with_itemsets
if hasattr(check, "__wrapped__"):
    lib_module.is_subsequence_with_itemsets = check.__wrapped__

def _mot_tien_trinh(self, items, min_support=0, batch_size=100):
    return dict(self._worker_batch(items, self.transactions, min_support))

lib_module.GSP._support_python = _mot_tien_trinh

class LibraryComparator:
    @staticmethod
    def normalize_custom(custom_results: dict, sequences) -> dict:
        result = {}
        for level in custom_results.values():
            for pattern in level:
                key = []
                for itemset in pattern:
                    key.append(tuple(sorted(itemset)))
                result[tuple(key)] = SupportCounter.count_support(pattern, sequences)
        return result

    @staticmethod
    def normalize_library(library_results) -> dict:
        result = {}
        for level in library_results:
            for pattern, support in level.items():
                key = []
                for item in pattern:
                    key.append((item,))
                result[tuple(key)] = support
        return result

    @staticmethod
    def comparable_only(patterns: dict) -> dict:
        result = {}
        for pattern, support in patterns.items():
            hop_le = True
            for itemset in pattern:
                if len(itemset) != 1:
                    hop_le = False
            for i in range(len(pattern) - 1):
                if pattern[i] == pattern[i + 1]:
                    hop_le = False
            if hop_le:
                result[pattern] = support
        return result

    def run_custom(self, database, min_support_ratio: float):
        sequences = database.to_list()
        min_count = ceil(len(sequences) * min_support_ratio)
        start = time.perf_counter()
        results = GSP(sequences, min_count).run()
        return results, time.perf_counter() - start

    def run_library(self, database, min_support_ratio: float):
        from gsppy.gsp import GSP as LibraryGSP
        transactions = []
        for sequence in database.to_list():
            session = []
            for itemset in sequence:
                session.append(sorted(itemset))
            transactions.append(session)
        start = time.perf_counter()
        results = LibraryGSP(transactions).search(min_support=min_support_ratio)
        return results, time.perf_counter() - start

    def compare(self, custom_results: dict, library_results, sequences) -> dict:
        custom_all = self.normalize_custom(custom_results, sequences)
        custom = self.comparable_only(custom_all)
        library = self.normalize_library(library_results)

        common = custom.keys() & library.keys()
        mismatch = 0
        for p in common:
            if custom[p] != library[p]:
                mismatch += 1

        return {
            "custom_patterns": len(custom_all),
            "custom_comparable": len(custom),
            "library_patterns": len(library),
            "common_patterns": len(common),
            "only_custom": len(custom.keys() - library.keys()),
            "only_library": len(library.keys() - custom.keys()),
            "support_mismatch": mismatch,
            "identical": custom == library,
        }

    def run(self, database, min_support_ratio: float) -> dict:
        custom_results, t_custom = self.run_custom(database, min_support_ratio)
        library_results, t_lib = self.run_library(database, min_support_ratio)
        report = self.compare(custom_results, library_results, database.to_list())
        report["custom_seconds"] = t_custom
        report["library_seconds"] = t_lib
        return report