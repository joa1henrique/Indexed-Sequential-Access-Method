from __future__ import annotations

from dataclasses import dataclass, field
from bisect import bisect_left, bisect_right
from typing import Any, Iterable, Iterator, Optional


@dataclass(order=True, frozen=True)
class Record:
    key: int
    value: Any = field(compare=False, default=None)


@dataclass(frozen=True)
class SearchCost:
    index_pages: int = 0
    leaf_pages: int = 0
    overflow_pages: int = 0

    @property
    def total(self) -> int:
        return self.index_pages + self.leaf_pages + self.overflow_pages


@dataclass
class OverflowPage:
    capacity: int
    records: list[Record] = field(default_factory=list)
    next_overflow: Optional[OverflowPage] = None

    def has_space(self) -> bool:
        return len(self.records) < self.capacity

    def insert_sorted(self, record: Record) -> None:
        idx = bisect_left([r.key for r in self.records], record.key)
        self.records.insert(idx, record)

    def remove_key(self, key: int) -> bool:
        keys = [r.key for r in self.records]
        idx = bisect_left(keys, key)
        if idx < len(self.records) and self.records[idx].key == key:
            self.records.pop(idx)
            return True
        return False


@dataclass
class LeafPage:
    page_id: str
    capacity: int
    records: list[Record] = field(default_factory=list)
    overflow_head: Optional[OverflowPage] = None
    next_leaf: Optional[LeafPage] = None
    prev_leaf: Optional[LeafPage] = None

    def has_space(self) -> bool:
        return len(self.records) < self.capacity

    def insert_sorted(self, record: Record) -> None:
        idx = bisect_left([r.key for r in self.records], record.key)
        self.records.insert(idx, record)

    def find_in_primary(self, key: int) -> Optional[Record]:
        keys = [r.key for r in self.records]
        idx = bisect_left(keys, key)
        if idx < len(self.records) and self.records[idx].key == key:
            return self.records[idx]
        return None


@dataclass
class IndexNode:
    separators: list[int]
    children: list["IndexNode | LeafPointerNode"]

    def choose_child(self, key: int) -> "IndexNode | LeafPointerNode":
        idx = bisect_right(self.separators, key)
        return self.children[idx]


@dataclass
class LeafPointerNode:
    leaf: LeafPage


class ISAM:
    def __init__(
        self,
        leaf_capacity: int = 2,
        overflow_capacity: int = 2,
        initial_records: Optional[dict[str, list[int]]] = None,
    ) -> None:
        self.leaf_capacity = leaf_capacity
        self.overflow_capacity = overflow_capacity
        self._free_overflow_pages: list[OverflowPage] = []

        # estrutura inicial
        self._leaves: list[LeafPage] = [
            LeafPage("L0", leaf_capacity),
            LeafPage("L1", leaf_capacity),
            LeafPage("L2", leaf_capacity),
            LeafPage("L3", leaf_capacity),
            LeafPage("L4", leaf_capacity),
            LeafPage("L5", leaf_capacity),
        ]
        for i in range(len(self._leaves) - 1):
            self._leaves[i].next_leaf = self._leaves[i + 1]
            self._leaves[i + 1].prev_leaf = self._leaves[i]

        level2_nodes = [LeafPointerNode(leaf) for leaf in self._leaves]

        # segundo nivel intermediario
        self._lvl2: list[IndexNode] = [IndexNode([], [lp]) for lp in level2_nodes]

        # primeiro nivel intermediario
        left = IndexNode([20, 33], [self._lvl2[0], self._lvl2[1], self._lvl2[2]])
        right = IndexNode([51, 63], [self._lvl2[3], self._lvl2[4], self._lvl2[5]])

        # raiz
        self.root = IndexNode([40], [left, right])

        if initial_records is None:
            initial_records = {
                "L0": [10, 15],
                "L1": [20, 27],
                "L2": [33, 37],
                "L3": [40, 46],
                "L4": [51, 55],
                "L5": [63, 97],
            }

        self._load_initial_records(initial_records)

    # operaçoes obrigatorias

    def insert(self, key: int, value: Any = None) -> None:
        self._ensure_int_key(key)
        if self.search_equal(key) is not None:
            raise ValueError(f"Chave duplicada: {key}")

        leaf = self._locate_leaf(key)
        record = Record(key=key, value=value)

        if leaf.has_space():
            leaf.insert_sorted(record)
            return

        # sem espaço na pagina primaria -> alocar pagina de overflow
        page = leaf.overflow_head
        if page is None:
            leaf.overflow_head = self._alloc_overflow_page()
            leaf.overflow_head.insert_sorted(record)
            return

        prev: Optional[OverflowPage] = None
        while page is not None:
            if page.has_space():
                page.insert_sorted(record)
                return
            prev = page
            page = page.next_overflow

        # alocar pagina de overflow
        new_page = self._alloc_overflow_page()
        new_page.insert_sorted(record)
        assert prev is not None
        prev.next_overflow = new_page

    def remove(self, key: int) -> bool:
        self._ensure_int_key(key)
        leaf = self._locate_leaf(key)

        keys = [r.key for r in leaf.records]
        idx = bisect_left(keys, key)
        if idx < len(leaf.records) and leaf.records[idx].key == key:
            leaf.records.pop(idx)
            return True

        # percorre a cadeia de páginas de overflow
        prev: Optional[OverflowPage] = None
        page = leaf.overflow_head
        while page is not None:
            removed = page.remove_key(key)
            if removed:
                if len(page.records) == 0:
                    # desencadeia e libera a pagina de overflow
                    if prev is None:
                        leaf.overflow_head = page.next_overflow
                    else:
                        prev.next_overflow = page.next_overflow
                    page.next_overflow = None
                    self._free_overflow_pages.append(page)
                return True
            prev = page
            page = page.next_overflow

        return False

    def search_equal(self, key: int) -> Optional[Record]:
        self._ensure_int_key(key)
        leaf = self._locate_leaf(key)

        rec = leaf.find_in_primary(key)
        if rec is not None:
            return rec

        page = leaf.overflow_head
        while page is not None:
            keys = [r.key for r in page.records]
            idx = bisect_left(keys, key)
            if idx < len(page.records) and page.records[idx].key == key:
                return page.records[idx]
            page = page.next_overflow

        return None

    def search_equal_with_cost(self, key: int) -> tuple[Optional[Record], SearchCost]:
        self._ensure_int_key(key)
        leaf, index_pages = self._locate_leaf_with_cost(key)

        rec = leaf.find_in_primary(key)
        if rec is not None:
            return rec, SearchCost(index_pages=index_pages, leaf_pages=1, overflow_pages=0)

        overflow_pages = 0
        page = leaf.overflow_head
        while page is not None:
            overflow_pages += 1
            keys = [r.key for r in page.records]
            idx = bisect_left(keys, key)
            if idx < len(page.records) and page.records[idx].key == key:
                return page.records[idx], SearchCost(
                    index_pages=index_pages,
                    leaf_pages=1,
                    overflow_pages=overflow_pages,
                )
            page = page.next_overflow

        return None, SearchCost(index_pages=index_pages, leaf_pages=1, overflow_pages=overflow_pages)

    def search_range(self, low: int, high: int) -> list[Record]:
        self._ensure_int_key(low)
        self._ensure_int_key(high)
        if low > high:
            low, high = high, low

        leaf = self._locate_leaf(low)
        results: list[Record] = []

        while leaf is not None:
            # pagina primaria
            for rec in leaf.records:
                if low <= rec.key <= high:
                    results.append(rec)
            # overflow
            page = leaf.overflow_head
            while page is not None:
                for rec in page.records:
                    if low <= rec.key <= high:
                        results.append(rec)
                page = page.next_overflow
            leaf = leaf.next_leaf

        results.sort(key=lambda r: r.key)
        return results

    def search_range_with_cost(self, low: int, high: int) -> tuple[list[Record], SearchCost]:
        self._ensure_int_key(low)
        self._ensure_int_key(high)
        if low > high:
            low, high = high, low

        leaf, index_pages = self._locate_leaf_with_cost(low)
        results: list[Record] = []
        leaf_pages = 0
        overflow_pages = 0

        while leaf is not None:
            leaf_pages += 1

            # pagina primaria
            for rec in leaf.records:
                if low <= rec.key <= high:
                    results.append(rec)

            # overflow
            page = leaf.overflow_head
            while page is not None:
                overflow_pages += 1
                for rec in page.records:
                    if low <= rec.key <= high:
                        results.append(rec)
                page = page.next_overflow

            upper_bound = self._leaf_upper_bound(leaf.page_id)
            if upper_bound is not None and high <= upper_bound:
                break
            leaf = leaf.next_leaf

        results.sort(key=lambda r: r.key)
        return results, SearchCost(index_pages=index_pages, leaf_pages=leaf_pages, overflow_pages=overflow_pages)

    def dump(self) -> str:
        lines: list[str] = []
        lines.append("ISAM dump")
        lines.append(f"leaf_capacity={self.leaf_capacity} overflow_capacity={self.overflow_capacity}")
        lines.append("Index: root [40] -> left [20,33], right [51,63] -> L0..L5")
        for leaf in self._leaves:
            lines.append(self._dump_leaf(leaf))
        return "\n".join(lines)

    def iter_leaves(self) -> Iterator[LeafPage]:
        yield from self._leaves

    def validate(self) -> None:
        all_keys: list[int] = []
        for leaf in self._leaves:
            all_keys.extend([r.key for r in leaf.records])
            page = leaf.overflow_head
            while page is not None:
                all_keys.extend([r.key for r in page.records])
                page = page.next_overflow
        if len(all_keys) != len(set(all_keys)):
            raise AssertionError("Chaves duplicadas na estrutura")

        for leaf in self._leaves:
            keys = [r.key for r in leaf.records]
            if keys != sorted(keys):
                raise AssertionError(f"Folha {leaf.page_id} não está ordenada")

    # funcoes auxiliares

    def _load_initial_records(self, initial_records: dict[str, list[int]]) -> None:
        for leaf in self._leaves:
            leaf.records.clear()
            leaf.overflow_head = None

        for page_id, keys in initial_records.items():
            leaf = self._leaf_by_id(page_id)
            if len(keys) != 2:
                raise ValueError("Cada folha deve iniciar com exatamente 2 registros")
            for key in sorted(keys):
                if len(leaf.records) >= leaf.capacity:
                    raise ValueError(f"Folha {page_id} inicial excede a capacidade")
                if self.search_equal(key) is not None:
                    raise ValueError(f"Chave duplicada na carga inicial: {key}")
                leaf.insert_sorted(Record(key, value=f"R{key}"))

    def _leaf_by_id(self, page_id: str) -> LeafPage:
        for leaf in self._leaves:
            if leaf.page_id == page_id:
                return leaf
        raise KeyError(page_id)

    def _locate_leaf(self, key: int) -> LeafPage:
        node: IndexNode | LeafPointerNode = self.root
        while isinstance(node, IndexNode):
            node = node.choose_child(key)
        return node.leaf

    def _locate_leaf_with_cost(self, key: int) -> tuple[LeafPage, int]:
        index_pages = 0
        node: IndexNode | LeafPointerNode = self.root
        while isinstance(node, IndexNode):
            index_pages += 1
            node = node.choose_child(key)
        return node.leaf, index_pages

    @staticmethod
    def _leaf_upper_bound(page_id: str) -> Optional[int]:
        # Limites derivados do índice fixo:
        # L0: (-inf, 20]
        # L1: (20, 33]
        # L2: (33, 40]
        # L3: (40, 51]
        # L4: (51, 63]
        # L5: (63, +inf)
        return {
            "L0": 20,
            "L1": 33,
            "L2": 40,
            "L3": 51,
            "L4": 63,
            "L5": None,
        }[page_id]

    def _alloc_overflow_page(self) -> OverflowPage:
        if self._free_overflow_pages:
            page = self._free_overflow_pages.pop()
            page.records.clear()
            page.next_overflow = None
            page.capacity = self.overflow_capacity
            return page
        return OverflowPage(capacity=self.overflow_capacity)

    @staticmethod
    def _ensure_int_key(key: int) -> None:
        if not isinstance(key, int):
            raise TypeError("A chave deve ser um inteiro")

    def _dump_leaf(self, leaf: LeafPage) -> str:
        def fmt_records(records: Iterable[Record]) -> str:
            return "[" + ", ".join(str(r.key) for r in records) + "]"

        parts = [f"{leaf.page_id} primary={fmt_records(leaf.records)}"]
        page = leaf.overflow_head
        i = 0
        while page is not None:
            parts.append(f"ov{i}={fmt_records(page.records)}")
            i += 1
            page = page.next_overflow
        return " | ".join(parts)
