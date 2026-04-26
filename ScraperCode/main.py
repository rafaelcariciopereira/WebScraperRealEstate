"""
ZAP Imóveis Scraper - Orquestrador principal.

Este é o ponto de entrada do scraper. Mantém a mesma lógica de fluxo
do projeto original, agora organizado em módulos.
"""
import asyncio
import random
import signal
import time
from pathlib import Path

from playwright.async_api import async_playwright

# Imports de configuração
from config import (
    START_URL,
    OUTPUT_CSV,
    BACKUP_EVERY,
    PAGE_DELAY,
    IMOVEL_DELAY,
    TIMEOUT_MS,
    MAX_RETRIES,
    RETRY_DELAY,
)

# Imports de modelos
from models.imovel import ExecutionStats

# Imports de browser
from browser.setup import create_browser, setup_page
from browser.stealth import print_python_info

# Imports de scraper
from scraper.listings import get_listing_links, navigate_to_page
from scraper.imovel import scrape_imovel
from scraper.parser import is_valid_record

# Imports de utilitários
from utils.csv_writer import write_csv, create_backup


def rand_sleep(low: float, high: float) -> None:
    """Sleep com duração aleatória entre low e high segundos."""
    time.sleep(random.uniform(low, high))


def print_resumo(
    all_records: list,
    errors: list,
    output_path: Path,
    stats: "ExecutionStats | None" = None,
) -> None:
    """
    Imprime resumo final da execução do scraper.

    Args:
        all_records: Lista de todos os registos coletados
        errors: Lista de erros ocorridos
        output_path: Caminho do arquivo CSV de saída
        stats: Estatísticas de execução
    """
    print("\n" + "=" * 60)
    print("  RESUMO FINAL")
    print("=" * 60)
    print(f"  Total coletado com sucesso : {len(all_records)}")
    print(f"  Total de erros             : {len(errors)}")
    print(f"  Ficheiro CSV               : {output_path.resolve()}")
    if stats:
        print()
        print("  ── Execução ──────────────────────────────────────────")
        print(f"  Tempo total de execução    : {stats.elapsed_str()}")
        print(f"  Páginas de listagem        : {stats.pages_processed}")
        print(f"  Páginas com retry          : {stats.pages_with_retry}")
        print(f"  Páginas falhadas (após retry): {stats.pages_failed}")
        print(f"  Imóveis processados        : {stats.imoveis_processed}")
        print(f"  Imóveis com retry          : {stats.imoveis_with_retry}")
        print(f"  Imóveis falhados (após retry): {stats.imoveis_failed}")
    if errors:
        print("\n  Erros:")
        for e in errors[:20]:
            print(f"    * {e}")
        if len(errors) > 20:
            print(f"    ... e mais {len(errors) - 20}")
    print("=" * 60)


async def main():
    """
    Função principal do scraper.

    Fluxo:
    1. Abre o browser
    2. Coleta links de todas as páginas de listagem (com retry)
    3. Itera sobre cada imóvel coletando dados (com retry)
    4. Salva CSV incrementalmente e faz backups periódicos
    """
    print_python_info()
    print("=" * 60)
    print("  ZAP Imoveis Scraper - Copacabana (Venda)")
    print("=" * 60)
    print("  Pressiona CTRL+C a qualquer momento para parar e guardar o CSV")
    print("=" * 60)

    output_path = Path(OUTPUT_CSV)
    errors = []
    all_records = []
    stats = ExecutionStats()

    # Flag de paragem controlada por CTRL+C
    stop_requested = False

    def handle_sigint(*_):
        nonlocal stop_requested
        if not stop_requested:
            stop_requested = True
            print("\n\nA parar... aguarda.")

    signal.signal(signal.SIGINT, handle_sigint)

    browser = None
    ctx = None
    ctx2 = None

    try:
        async with async_playwright() as pw:
            browser = await create_browser(pw)

            # ── Fase 1: total de páginas ──
            ctx, page = await setup_page(browser)
            print(f"\n[1/3] Abrindo listagem principal...")
            await page.goto(START_URL, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
            await page.wait_for_timeout(3000)

            # ── Fase 2: coletar links (com retry por página) ──
            print(f"\n[2/3] Coletando links pagina por pagina...")
            all_links = []
            pg = 1

            while not stop_requested:
                print(f"  Pagina {pg}...", end=" ", flush=True)
                if pg > 1:
                    ok = await navigate_to_page(page, START_URL, pg)
                    if not ok:
                        print("ERRO - parando coleta de links")
                        break
                    rand_sleep(*PAGE_DELAY)

                # ── Retry com refresh para página de listagem ──
                links: list[str] = []
                had_page_retry = False
                for attempt in range(MAX_RETRIES + 1):
                    links = await get_listing_links(page)
                    new_links_check = [l for l in links if l not in all_links]
                    if new_links_check:
                        if attempt > 0:
                            print(f"\n    [RETRY {attempt}] OK - {len(new_links_check)} links encontrados", end=" ")
                        break
                    if attempt < MAX_RETRIES:
                        had_page_retry = True
                        print(f"\n    [RETRY {attempt + 1}/{MAX_RETRIES}] Página vazia - refresh...", end=" ", flush=True)
                        await page.reload(wait_until="domcontentloaded", timeout=TIMEOUT_MS)
                        rand_sleep(*RETRY_DELAY)

                stats.pages_processed += 1
                new_links = [l for l in links if l not in all_links]

                if had_page_retry:
                    stats.pages_with_retry += 1

                if not new_links:
                    if had_page_retry:
                        stats.pages_failed += 1
                        print(f"  [FALHA] Página {pg} sem links após {MAX_RETRIES} retries - avançando")
                    else:
                        print("sem novos links - fim da paginacao")
                    break

                all_links.extend(new_links)
                print(f"{len(new_links)} novos links ({len(all_links)} total)")
                pg += 1

            await ctx.close()
            ctx = None

            total_imoveis = len(all_links)
            print(f"\n[2/3] Total de anuncios: {total_imoveis}")

            if total_imoveis == 0:
                print("[AVISO] Nenhum link encontrado.")
                await browser.close()
                return

            # ── Fase 3: scraping individual (com retry por imóvel) ──
            print(f"\n[3/3] Coletando dados de cada anuncio (networkidle)...")
            ctx2, page2 = await setup_page(browser)

            # Cria CSV com cabeçalho
            write_csv(output_path, [], mode="w")

            for idx, url in enumerate(all_links, start=1):
                if stop_requested:
                    break

                print(
                    f"  Imovel {idx}/{total_imoveis} | {url[:65]}...",
                    end=" ", flush=True,
                )

                # ── Retry com refresh para imóvel individual ──
                record = None
                had_imovel_retry = False
                last_error: Exception | None = None

                for attempt in range(MAX_RETRIES + 1):
                    attempt_label = "tentativa inicial" if attempt == 0 else f"retry {attempt}/{MAX_RETRIES}"
                    try:
                        record = await scrape_imovel(page2, url)
                        if is_valid_record(record):
                            if attempt > 0:
                                print(f"\n    [{attempt_label}] OK", end=" ")
                            break
                        # Registo inválido (sem título nem preço)
                        last_error = None
                        print(f"\n    [{attempt_label}] dados inválidos", end=" ", flush=True)
                    except Exception as e:
                        last_error = e
                        print(f"\n    [{attempt_label}] ERRO: {e}", end=" ", flush=True)
                        record = None

                    if attempt < MAX_RETRIES:
                        had_imovel_retry = True
                        print(f"- refresh aguardando...", end=" ", flush=True)
                        try:
                            await page2.reload(wait_until="networkidle", timeout=TIMEOUT_MS)
                        except Exception:
                            pass
                        rand_sleep(*RETRY_DELAY)

                stats.imoveis_processed += 1

                if had_imovel_retry:
                    stats.imoveis_with_retry += 1

                if record and is_valid_record(record):
                    all_records.append(record)
                    write_csv(output_path, [record], mode="a")
                    print("OK")
                else:
                    stats.imoveis_failed += 1
                    msg = str(last_error) if last_error else "dados inválidos após retries"
                    errors.append(f"FALHA em {url}: {msg}")
                    print(f"FALHA DEFINITIVA")

                # Backup automático a cada BACKUP_EVERY imóveis
                if len(all_records) % BACKUP_EVERY == 0 and all_records:
                    create_backup(output_path, all_records)

                rand_sleep(*IMOVEL_DELAY)

            await ctx2.close()
            ctx2 = None
            await browser.close()
            browser = None

    except Exception as e:
        if not stop_requested:
            print(f"\n[ERRO FATAL] {e}")
    finally:
        stats.end_time = time.time()

        # Garante fecho limpo mesmo em caso de erro ou CTRL+C
        for ctx_obj in [ctx, ctx2]:
            if ctx_obj:
                try:
                    await ctx_obj.close()
                except Exception:
                    pass
        if browser:
            try:
                await browser.close()
            except Exception:
                pass

        # Guarda backup final com todos os dados coletados
        if all_records:
            backup_path = output_path.with_stem(output_path.stem + "_backup")
            write_csv(backup_path, all_records, mode="w")
            print(f"  [BACKUP FINAL] {backup_path.name} guardado com {len(all_records)} registos.")

    print_resumo(all_records, errors, output_path, stats)


if __name__ == "__main__":
    asyncio.run(main())
