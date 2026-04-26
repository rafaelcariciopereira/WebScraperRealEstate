"""
Utilitários para escrita e backup de arquivos CSV.
"""
import csv
from pathlib import Path

from config import FIELDNAMES, CSV_SEP


def write_csv(path: Path, records: list[dict], mode: str = "w") -> None:
    """
    Escreve registos no CSV com separador ';' compatível com Excel PT.

    Args:
        path: Caminho do arquivo CSV
        records: Lista de dicionários com os dados
        mode: Modo de escrita ('w' para sobrescrever, 'a' para adicionar)
    """
    with open(path, mode, newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=FIELDNAMES,
            delimiter=CSV_SEP,
            quoting=csv.QUOTE_ALL,   # força aspas em todos os campos
        )
        if mode == "w":
            writer.writeheader()
        writer.writerows(records)


def create_backup(output_path: Path, all_records: list[dict]) -> None:
    """
    Cria um backup do CSV com todos os registos coletados.

    Args:
        output_path: Caminho do arquivo CSV original
        all_records: Lista de todos os registos coletados
    """
    if all_records:
        backup_path = output_path.with_stem(output_path.stem + "_backup")
        write_csv(backup_path, all_records, mode="w")
        print(f"  [BACKUP] {len(all_records)} registos guardados em {backup_path.name}")
