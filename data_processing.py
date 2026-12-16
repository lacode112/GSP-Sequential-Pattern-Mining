"""Load and transform transaction-level CSV data into a sequence database."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from collections import Counter
from typing import Iterable


@dataclass
class SequenceDatabase:
    """Một cơ sở dữ liệu chuỗi dạng ngang.
    Mỗi khóa là một mã định danh chuỗi (sequence ID). Giá trị tương ứng là một danh sách các tập mục (itemset) được sắp xếp theo thứ tự.
    Một tập mục được biểu diễn dưới dạng frozenset[str].
    """
    sequences: dict[str, tuple[frozenset[str], ...]]
    def __len__(self) -> int:
        """Trả về số lượng chuỗi trong dữ liệu tuần tự."""
        return len(self.sequences)
    def get_sequence_ids(self) -> list[str]:
        """Trả về danh sách ID chuỗi theo thứ tự lưu sẵn."""
        return list(self.sequences.keys())
    def to_list(self) -> list[tuple[frozenset[str], ...]]:
        """Trả về danh sách các chuỗi từ cơ sở dữ liệu."""
        return list(self.sequences.values())
class EshopPreprocessor:
    """Tền xử lý dữ liệu Eshop trước khi chuyển thành dữ liệu sequence"""

    REQUIRED_COLUMNS = (
        "session ID",
        "order",
        "page 2 (clothing model)"
    )

    def __init__(self, raw_records):
        self.raw_records = raw_records

    def to_records(self):
        rows = sorted(
            self.raw_records,
            key=lambda row: (
                DataPreprocessor._transaction_sort_key(
                    row["session ID"]
                ),
                DataPreprocessor._transaction_sort_key(
                    row["order"]
                )
            )
        )
        return [
            {
                "sequence_id": str(row["session ID"]),
                "transaction_id": str(row["order"]),
                "items": str(row["page 2 (clothing model)"])
            }
            for row in rows
        ]

class DataLoader:
    """Đọc và kiểm tra tính hợp lệ của tệp CSV thô."""

    @staticmethod
    def load_csv(
        file_path: str | Path,
        delimiter: str = ";",
    ) -> list[dict[str, str]]:
        """Load rows from CSV.

        delimiter=";" for the raw E-shop file (default),
        delimiter="," for a sequence database saved by SequenceDatabaseManager.save().
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Dataset not found: {path}")

        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, delimiter=delimiter)

            columns = set(reader.fieldnames or [])
            records = list(reader)

        return records
        

class EshopPreprocessor:
   """Tền xử lý dữ liệu Eshop trước khi chuyển thành dữ liệu sequence"""
   REQUIRED_COLUMNS = (
       "session ID",
       "order",
       "page 2 (clothing model)"
   )
   def __init__(self, raw_records):
       self.raw_records = raw_records
   def to_records(self):
       rows = sorted(
           self.raw_records,
           key=lambda row: (
               DataPreprocessor._transaction_sort_key(row["session ID"]),
               DataPreprocessor._transaction_sort_key(row["order"])
           )
       )
       return [
           {
               "sequence_id": str(row["session ID"]),
               "transaction_id": str(row["order"]),
               "items": str(row["page 2 (clothing model)"])
           }
           for row in rows
       ]

class DataPreprocessor:
    """Làm sạch các hàng giao dịch và xây dựng một SequenceDatabase."""
    @staticmethod
    def _transaction_sort_key(value: str):
        """Sắp xếp mã giao dịch dạng số theo giá trị số, còn lại sắp xếp theo thứ tự từ điển."""
        try:
            return (0, float(value))
        except (TypeError, ValueError):
            return (1, str(value))
    @classmethod
    def to_sequence_database(
        cls,
        records: Iterable[dict[str, str]],
        item_separator: str = ";",
    ) -> SequenceDatabase:
        """Nhóm các giao dịch theo ID trình tự (sequence ID) và sắp xếp chúng theo ID giao dịch (transaction ID).
        Theo quy ước CSV hiện tại, tất cả các mục được lưu trữ trong cùng một ô, phân tách bằng
        `item_separator`. Các mục nằm trong cùng một giao dịch được coi là một tập hợp.
        """
        grouped: dict[str, list[tuple[str, frozenset[str]]]] = {}
        for row_number, row in enumerate(records, start=2):
            sequence_id = str(row.get("sequence_id", "")).strip()
            transaction_id = str(row.get("transaction_id", "")).strip()
            raw_items = str(row.get("items", "")).strip()
            if not sequence_id or not transaction_id:
                raise ValueError(
                    f"Empty sequence_id or transaction_id at CSV row {row_number}"
                )
            items = frozenset(
                item.strip()
                for item in raw_items.split(item_separator)
                if item.strip()
            )
            if not items:
                raise ValueError(f"No valid items at CSV row {row_number}")
            grouped.setdefault(sequence_id, []).append((transaction_id, items))

        sequences: dict[str, tuple[frozenset[str], ...]] = {}
        for sequence_id, transactions in grouped.items():
            transactions.sort(key=lambda pair: cls._transaction_sort_key(pair[0]))
            sequences[sequence_id] = tuple(items for _, items in transactions)

        return SequenceDatabase(sequences=sequences)
    
class SequenceDatabaseManager:
    """Các hàm quản lý cơ sở dữ liệu tuần ự."""

    def __init__(self, database: SequenceDatabase | None = None):
        self.database = database
    def _validate_database(self):
        if self.database is None:
            raise ValueError("Sequence Database chưa được khởi tạo")

    def build(self, records):
        self.database = DataPreprocessor.to_sequence_database(
            records
        )
        return self.database
    
    def get_database(self):
        self._validate_database()
        return self.database

    def get_sequence(self, sequence_id: str) -> tuple[frozenset[str], ...]:
        self._validate_database()
        return self.database.sequences[sequence_id]

    def save(self, file_path):
        """Lưu cơ sở dữ liệu trong 1 file CSV."""
        database = self.get_database()
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8-sig",newline="" ) as file:
            writer = csv.writer(file)
            writer.writerow(["sequence_id","transaction_id","items"])
            for sequence_id, sequence in database.sequences.items():
                for transaction_id, itemset in enumerate(sequence, start=1):
                    writer.writerow([sequence_id,transaction_id,";".join(sorted(itemset))
                    ])
        print(f"Sequence database được lưu ở: {path}")
    def load(self, file_path):
        """Tải file CSV và chuyển thành cơ sở dữ liệu tuần tự."""
        records = DataLoader.load_csv(file_path, delimiter=",")
        self.database = DataPreprocessor.to_sequence_database(
            records,
            item_separator=";"
        )
        return self.database




