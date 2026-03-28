from isam import ISAM

def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt_row(row: list[str]) -> str:
        return " | ".join(row[i].ljust(widths[i]) for i in range(len(row)))

    print(fmt_row(headers))
    print("-+-".join("-" * w for w in widths))
    for row in rows:
        print(fmt_row(row))


def _collect_leaf_metrics(isam: ISAM) -> tuple[list[list[str]], dict[str, float | int]]:
    per_leaf_rows: list[list[str]] = []
    chain_lengths: list[int] = []
    total_overflow_pages = 0

    for leaf in isam.iter_leaves():
        chain_len = 0
        overflow_records = 0
        page = leaf.overflow_head
        while page is not None:
            chain_len += 1
            total_overflow_pages += 1
            overflow_records += len(page.records)
            page = page.next_overflow

        chain_lengths.append(chain_len)
        total_pages_for_leaf = 1 + chain_len  # 1 primária + páginas de overflow

        per_leaf_rows.append(
            [
                leaf.page_id,
                str(total_pages_for_leaf),
                str(chain_len),
                str(len(leaf.records)),
                str(overflow_records),
            ]
        )

    avg_chain = (sum(chain_lengths) / len(chain_lengths)) if chain_lengths else 0.0
    max_chain = max(chain_lengths) if chain_lengths else 0

    summary = {
        "total_overflow_pages": total_overflow_pages,
        "avg_chain_len": avg_chain,
        "max_chain_len": max_chain,
    }
    return per_leaf_rows, summary


def main() -> None:
    isam = ISAM()
    print("== Estado inicial ==")
    print(isam.dump())
    isam.validate()

    print("\n== Métricas (estado inicial) ==")
    leaf_rows, summary = _collect_leaf_metrics(isam)
    _print_table(
        headers=["Folha", "Páginas (folha)", "Overflow (páginas)", "Reg (prim)", "Reg (ov)"],
        rows=leaf_rows,
    )
    print(
        "Resumo:",
        f"overflow_total={int(summary['total_overflow_pages'])}",
        f"tam_medio_cadeia={summary['avg_chain_len']:.2f}",
        f"tam_max_cadeia={int(summary['max_chain_len'])}",
    )

    inserts = [18, 22, 27, 35, 41, 44, 63, 67, 83, 86, 121, 145]
    removes = [27, 44, 67, 83, 145]
    searches_equal = [22, 35, 44, 90]
    searches_range = [(20, 50), (60, 90), (120, 150)]

    print("\n== Inserções obrigatórias ==")
    inserted_count = 0
    duplicate_count = 0
    for k in inserts:
        try:
            isam.insert(k, value=f"R{k}")
            inserted_count += 1
        except ValueError:
            # A chave já existe na carga inicial (ou foi inserida antes)
            duplicate_count += 1
            print(f"insert {k} -> duplicada (já existe)")
    print(f"Inserções: tentadas={len(inserts)} feitas={inserted_count} duplicadas={duplicate_count}")
    print(isam.dump())
    isam.validate()

    print("\n== Métricas (após inserções) ==")
    leaf_rows, summary = _collect_leaf_metrics(isam)
    _print_table(
        headers=["Folha", "Páginas (folha)", "Overflow (páginas)", "Reg (prim)", "Reg (ov)"],
        rows=leaf_rows,
    )
    print(
        "Resumo:",
        f"overflow_total={int(summary['total_overflow_pages'])}",
        f"tam_medio_cadeia={summary['avg_chain_len']:.2f}",
        f"tam_max_cadeia={int(summary['max_chain_len'])}",
    )

    print("\n== Remoções obrigatórias ==")
    removed_count = 0
    for k in removes:
        ok = isam.remove(k)
        if ok:
            removed_count += 1
        print("remove", k, "->", ok)
    print(f"Registros removidos (sucesso): {removed_count}")
    print(isam.dump())
    isam.validate()

    print("\n== Métricas (após remoções) ==")
    leaf_rows, summary = _collect_leaf_metrics(isam)
    _print_table(
        headers=["Folha", "Páginas (folha)", "Overflow (páginas)", "Reg (prim)", "Reg (ov)"],
        rows=leaf_rows,
    )
    print(
        "Resumo:",
        f"overflow_total={int(summary['total_overflow_pages'])}",
        f"tam_medio_cadeia={summary['avg_chain_len']:.2f}",
        f"tam_max_cadeia={int(summary['max_chain_len'])}",
    )

    print("\n== Buscas por igualdade (com custo) ==")
    eq_rows: list[list[str]] = []
    eq_total_cost = 0
    for k in searches_equal:
        rec, cost = isam.search_equal_with_cost(k)
        found = "SIM" if rec is not None else "NÃO"
        eq_total_cost += cost.total
        eq_rows.append(
            [
                str(k),
                found,
                str(cost.total),
                str(cost.index_pages),
                str(cost.leaf_pages),
                str(cost.overflow_pages),
            ]
        )

    _print_table(
        headers=["Chave", "Achou?", "Custo", "Índice", "Folha", "Overflow"],
        rows=eq_rows,
    )
    if searches_equal:
        print(f"Custo médio (igualdade): {eq_total_cost / len(searches_equal):.2f}")

    print("\n== Buscas por intervalo (com custo) ==")
    rg_rows: list[list[str]] = []
    rg_total_cost = 0
    for low, high in searches_range:
        res, cost = isam.search_range_with_cost(low, high)
        rg_total_cost += cost.total
        rg_rows.append(
            [
                f"[{low},{high}]",
                str(len(res)),
                str(cost.total),
                str(cost.index_pages),
                str(cost.leaf_pages),
                str(cost.overflow_pages),
            ]
        )

    _print_table(
        headers=["Intervalo", "#Regs", "Custo", "Índice", "Folhas", "Overflow"],
        rows=rg_rows,
    )
    if searches_range:
        print(f"Custo médio (intervalo): {rg_total_cost / len(searches_range):.2f}")

    print("\n== Árvore (após buscas) ==")
    print(isam.dump())
    isam.validate()


if __name__ == "__main__":
    main()
