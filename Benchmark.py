import time
from math import ceil
import gsppy.gsp as lib_module
from gsppy.gsp import GSP as LibGSP
from gsp import GSP, SupportCounter

import sys
import subprocess
subprocess.check_call([sys.executable, "-m", "pip", "install", "gsppy==5.3.0"])
import gsppy.gsp as lib_module
from gsppy.gsp import GSP as LibGSP

ham_kiem_tra = lib_module.is_subsequence_with_itemsets
if hasattr(ham_kiem_tra, "__wrapped__"):
    lib_module.is_subsequence_with_itemsets = ham_kiem_tra.__wrapped__

def dem_support_1_tien_trinh(self, candidates, min_support=0):
    ket_qua = LibGSP._worker_batch(
        candidates, self.transactions, min_support, self.mingap, self.maxgap, self.maxspan
    )
    return dict(ket_qua)


LibGSP._support = dem_support_1_tien_trinh


def doi_pattern(pattern):
    ket_qua = []
    for itemset in pattern:
        ket_qua.append(tuple(sorted(itemset)))
    return tuple(ket_qua)


def chay_gsp_cua_nhom(sequences, min_count):
    bat_dau = time.perf_counter()
    ket_qua_theo_tang = GSP(sequences, min_count).run()
    thoi_gian = time.perf_counter() - bat_dau

    patterns = {}
    for tang in ket_qua_theo_tang.values():
        for pattern in tang:
            support = SupportCounter.count_support(pattern, sequences)
            patterns[doi_pattern(pattern)] = support
    return patterns, thoi_gian


def chay_gsppy(sequences, min_support):
    transactions = []
    for sequence in sequences:
        session = []
        for itemset in sequence:
            session.append(sorted(itemset))
        transactions.append(session)

    bat_dau = time.perf_counter()
    ket_qua_theo_tang = LibGSP(transactions).search(min_support=min_support)
    thoi_gian = time.perf_counter() - bat_dau

    patterns = {}
    for tang in ket_qua_theo_tang:
        for pattern, support in tang.items():
            key = []
            for item in pattern:
                key.append((item,))
            patterns[tuple(key)] = support
    return patterns, thoi_gian


def chi_giu_pattern_gsppy_tim_duoc(patterns):
    ket_qua = {}
    for pattern, support in patterns.items():
        hop_le = True
        for itemset in pattern:
            if len(itemset) != 1:
                hop_le = False
        for i in range(len(pattern) - 1):
            if pattern[i] == pattern[i + 1]:
                hop_le = False
        if hop_le:
            ket_qua[pattern] = support
    return ket_qua

def so_sanh(database, min_support: float):
    sequences = database.to_list()
    min_count = ceil(len(sequences) * min_support)

    ours, time_ours = chay_gsp_cua_nhom(sequences, min_count)
    lib, time_lib = chay_gsppy(sequences, min_support)

    ours_so_sanh = chi_giu_pattern_gsppy_tim_duoc(ours)

    print("GSP tự cài:", len(ours), "mẫu,", round(time_ours, 3), "giây")
    print("  trong đó gsppy không thể tìm:", len(ours) - len(ours_so_sanh), "mẫu (nhiều món hoặc lặp liền kề)")
    print("gsppy     :", len(lib), "mẫu,", round(time_lib, 3), "giây")

    if ours_so_sanh == lib:
        print("Kết quả (so trên", len(lib), "mẫu chung): giống hệt nhau")
    else:
        print("Kết quả (so trên mẫu chung): có khác biệt")
    return ours, 