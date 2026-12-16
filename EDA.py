from collections import Counter
from math import ceil
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


def analyze_sequence_database(database, output_dir=None, top_n=20):
    """
    Exploratory Data Analysis for a clickstream SequenceDatabase.

    Unit of analysis:
    - Sequence: one session
    - Itemset: one click (one product)
    - Item: product code
    """

    sequences = database.sequences

    if not sequences:
        raise ValueError("Sequence database is empty.")

    # 1. Thống kê mô tả cơ bản về tập dữ liệu

    N = len(sequences)

    sequence_lengths = [
        len(sequence)
        for sequence in sequences.values()
    ]

    length_stats = pd.Series(
        sequence_lengths,
        name="Sequence_Length"
    )

    print("1. Thống kê mô tả cơ bản về tập dữ liệu")

    print(f"Total sessions (N): {N:,}")
    print(f"Total clicks: {sum(sequence_lengths):,}")
    unique_products = len({
        item
        for sequence in sequences.values()
        for itemset in sequence
        for item in itemset
    })
    print(f"Unique products: {unique_products:,}")

    print("\nĐộ dài sessions:")
    display(length_stats.describe())

    # 2. Các sản phẩm được click lặp lại trong cùng một session

    repeated_sessions = 0
    repeated_visit_events = 0

    for sequence in sequences.values():

        product_counts = Counter(
            item
            for itemset in sequence
            for item in itemset
        )

        if any(count > 1 for count in product_counts.values()):
            repeated_sessions += 1

        repeated_visit_events += sum(
            count - 1
            for count in product_counts.values()
            if count > 1
        )

    repeated_percentage = repeated_sessions / N * 100
    # 3. THỐNG KÊ HÀNH VI VÀ PHÁT HIỆN SESSION BẤT THƯỜNG

    print("\n3. PHÂN TÍCH HÀNH VI VÀ SESSION BẤT THƯỜNG")

    # 3.1. Thống kê phân bố độ dài session

    median_length = length_stats.median()
    skewness = length_stats.skew()
    kurtosis = length_stats.kurtosis()

    q1 = length_stats.quantile(0.25)
    q2 = length_stats.quantile(0.50)
    q3 = length_stats.quantile(0.75)

    iqr = q3 - q1
    upper_fence = q3 + 1.5 * iqr

    # Xác định session có độ dài bất thường
    long_session_ids = [
        session_id
        for session_id, sequence in sequences.items()
        if len(sequence) > upper_fence
    ]

    long_sessions = len(long_session_ids)

    # 3.2. Phân tích số sản phẩm và lượt truy cập lặp trong mỗi session

    single_click_sessions = 0
    single_product_sessions = 0
    repeated_sessions = 0
    multiple_repeat_sessions = 0

    total_repeated_visits = 0

    session_behavior = []

    for session_id, sequence in sequences.items():

        product_counts = Counter(
            item
            for itemset in sequence
            for item in itemset
        )

        total_clicks = len(sequence)
        unique_products = len(product_counts)

        additional_visits = sum(
            count - 1
            for count in product_counts.values()
        )

        # Session chỉ có một click
        if total_clicks == 1:
            single_click_sessions += 1

        # Session chỉ truy cập một sản phẩm duy nhất
        # Bao gồm cả trường hợp A -> A -> A
        if unique_products == 1:
            single_product_sessions += 1

        # Session có ít nhất một lượt truy cập lặp
        if additional_visits >= 1:
            repeated_sessions += 1

        # Session có từ hai lượt truy cập lặp trở lên
        if additional_visits >= 2:
            multiple_repeat_sessions += 1

        total_repeated_visits += additional_visits

        session_behavior.append({
            "Session_ID": session_id,
            "Total_Clicks": total_clicks,
            "Unique_Products": unique_products,
            "Additional_Visits": additional_visits
        })

    # 3.3. Tổng hợp các chỉ số nghiệp vụ

    behavior_stats = pd.DataFrame([
        {
            "Hành vi": "Sessions 1 click",
            "Số lượng Sessions": single_click_sessions
        },
        {
            "Hành vi": "Sessions có 1 sản phẩm duy nhất",
            "Số lượng Sessions": single_product_sessions
        },
        {
            "Hành vi": "Sessions với ít nhất 1 lượt truy cập lặp",
            "Số lượng Sessions": repeated_sessions
        },
        {
            "Hành vi": "Sessions với nhiều lượt truy cập lặp",
            "Số lượng Sessions": multiple_repeat_sessions
        },
        {
            "Hành vi": "Sessions dài (1.5 IQR)",
            "Số lượng Sessions": long_sessions
        }
    ])

    behavior_stats["Phần trăm"] = (
        behavior_stats["Số lượng Sessions"] / N * 100
    )

    print("\nPhân bố độ dài session:")
    print(f"Mean: {length_stats.mean():.2f}")
    print(f"Median: {median_length:.2f}")
    print(f"Q1: {q1:.2f}")
    print(f"Q2: {q2:.2f}")
    print(f"Q3: {q3:.2f}")
    print(f"IQR: {iqr:.2f}")
    print(f"Upper Fence: {upper_fence:.2f}")
    print(f"Skewness: {skewness:.2f}")
    print(f"Kurtosis: {kurtosis:.2f}")

    print("\nCác chỉ số hành vi bất thường:")
    display(behavior_stats)
    # 4. Support của từng sản phẩm (số lượng session chứa sản phẩm đó)

    # Đếm số lượng session chứa mỗi sản phẩm.
    item_session_frequency = Counter()

    for sequence in sequences.values():

        session_items = {
            item
            for itemset in sequence
            for item in itemset
        }

        item_session_frequency.update(session_items)

    item_support = pd.DataFrame([
        {
            "Item": item,
            "Session_Count": count,
            "Support": count / N,
            "Support_Percent": count / N * 100
        }
        for item, count in item_session_frequency.items()
    ])

    item_support = (
        item_support
        .sort_values(
            by="Session_Count",
            ascending=False
        )
        .reset_index(drop=True)
    )

    print("4. SUPPORT CỦA TỪNG SẢN PHẨM")

    print(f"Number of unique products: {len(item_support)}")

    print("\nTop products by session support:")
    display(item_support.head(top_n))

    # 5. Phân tích MinSup (Minimum Support) để xác định các sản phẩm ít phổ biến

    minsup_values = [0.005, 0.01, 0.02, 0.05]

    minsup_results = []

    for minsup in minsup_values:

        min_count = ceil(minsup * N)

        remaining_items = (
            item_support["Session_Count"] >= min_count
        ).sum()

        minsup_results.append({
            "MinSup": f"{minsup * 100:g}%",
            "MinSupport_Count": min_count,
            "Remaining_Items": remaining_items,
            "Removed_Items": len(item_support) - remaining_items,
            "Remaining_Percentage": (
                remaining_items / len(item_support) * 100
            )
        })

    minsup_table = pd.DataFrame(minsup_results)
    print("5. PHÂN TÍCH MINIMUM SUPPORT")

    display(minsup_table)

    # 6. Kiểm tra cấu trúc itemset (các click trong session) để xác định các itemset đơn lẻ (singleton itemsets)

    itemset_sizes = [
        len(itemset)
        for sequence in sequences.values()
        for itemset in sequence
    ]

    singleton_itemsets = sum(
        size == 1 for size in itemset_sizes
    )

    total_itemsets = len(itemset_sizes)

    print("6. Kiểm tra cấu trúc itemset (các click trong session) để xác định các itemset đơn lẻ (singleton itemsets)")

    print(f"Total itemsets: {total_itemsets:,}")
    print(f"Singleton itemsets: {singleton_itemsets:,}")
    print(
        f"Singleton percentage: "
        f"{singleton_itemsets / total_itemsets * 100:.2f}%"
    )
    # 7. Trực quan hóa dữ liệu

    # 7.1 Phân bố độ dài của các session (số lượng click trong mỗi session)
    plt.figure(figsize=(10, 5))

    plt.hist(
        sequence_lengths,
        bins=40,
        edgecolor="black"
    )

    plt.yscale("log")
    plt.xlabel("Sequence length (number of clicks)")
    plt.ylabel("Number of sessions (log scale)")
    plt.title("Distribution of Sequence Lengths")
    plt.grid(axis="y", alpha=0.3)

    # 7.2 Top 20 sản phẩm theo support của session
    top_items = item_support.head(top_n).sort_values(
        "Session_Count"
    )

    plt.figure(figsize=(10, 7))

    plt.barh(
        top_items["Item"].astype(str),
        top_items["Session_Count"]
    )

    plt.xlabel("Number of sessions containing product")
    plt.ylabel("Product")
    plt.title(f"Top {top_n} Products by Session Support")
    plt.grid(axis="x", alpha=0.3)

    # 7.3 Phân bố tần suất theo thứ hạng của tất cả các sản phẩm
    plt.figure(figsize=(10, 5))

    plt.plot(
        range(1, len(item_support) + 1),
        item_support["Session_Count"],
        marker=".",
        markersize=4
    )

    plt.xlabel("Product rank")
    plt.ylabel("Number of sessions containing product")
    plt.title("Product Support Distribution (All Products)")
    plt.grid(alpha=0.3)

    # 7.4 Số lượng sản phẩm còn lại ở các ngưỡng MinSup khác nhau
    plt.figure(figsize=(8, 5))

    plt.bar(
        minsup_table["MinSup"],
        minsup_table["Remaining_Items"]
    )

    plt.xlabel("Minimum Support")
    plt.ylabel("Number of remaining products")
    plt.title("Remaining Products at Different MinSup Thresholds")
    plt.grid(axis="y", alpha=0.3)

    #8. Lưu kết quả phân tích vào thư mục đầu ra (nếu được chỉ định)

    return {
        "sequence_length_stats": length_stats.describe(),
        "repeated_sessions": repeated_sessions,
        "repeated_percentage": repeated_percentage,
        "repeated_visit_events": repeated_visit_events,
        "upper_fence": upper_fence,
        "long_sessions": long_sessions,
        "item_support": item_support,
        "minsup_table": minsup_table,
        "itemset_sizes": itemset_sizes
    }
        