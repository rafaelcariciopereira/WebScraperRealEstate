import asyncio
import csv
import random
import re
import signal
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright
import sys
print("PYTHON EM USO:", sys.executable)
try:
    from playwright_stealth.stealth import Stealth   
    HAS_STEALTH = True
except ImportError:
    HAS_STEALTH = False
    print("[AVISO] playwright-stealth não encontrado. Continuando sem stealth.")

# ── Configuração ──────────────────────────────────────────────────────────────
START_URL = (
    "https://www.zapimoveis.com.br/venda/imoveis/rj+rio-de-janeiro+zona-norte+ilha-do-governador/?onde=%2CRio+de+Janeiro%2CRio+de+Janeiro%2CZona+Norte%2CIlha+do+Governador%2C%2C%2Cneighborhood%2CBR%3ERio+de+Janeiro%3ENULL%3ERio+de+Janeiro%3EZona+Norte%3EIlha+do+Governador%2C-22.816526%2C-43.186651%2C&origem=busca-recente"
)
OUTPUT_CSV = "ilha_teste-1.csv"
CSV_SEP = ";"          # ponto e vírgula para abrir corretamente no Excel PT
BACKUP_EVERY = 10      # guardar backup a cada N imóveis
HEADLESS = False
PAGE_DELAY = (2, 5)
IMOVEL_DELAY = (1, 3)
TIMEOUT_MS = 45_000
MAX_RETRIES = 2          # número máximo de refreshes por página/imóvel
RETRY_DELAY = (2, 5)     # delay aleatório entre retries (segundos)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/123.0.0.0 Safari/537.36"
)

FIELDNAMES = [
    "titulo", "preco", "endereco", "bairro", "cidade", "area_m2",
    "quartos", "banheiros", "vagas", "descricao",
    "data_criacao", "data_atualizacao",
    "url", "data_coleta",
    "foto_url", "anunciante_nome", "anunciante_tipo",
]

# ── Contador de execução ──────────────────────────────────────────────────────

@dataclass
class ExecutionStats:
    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0
    pages_processed: int = 0
    pages_with_retry: int = 0
    pages_failed: int = 0
    imoveis_processed: int = 0
    imoveis_with_retry: int = 0
    imoveis_failed: int = 0

    def elapsed_str(self) -> str:
        elapsed = (self.end_time or time.time()) - self.start_time
        mins, secs = divmod(int(elapsed), 60)
        return f"{mins}m {secs}s" if mins else f"{secs}s"


# ── Helpers ───────────────────────────────────────────────────────────────────

def rand_sleep(low: float, high: float) -> None:
    time.sleep(random.uniform(low, high))


def safe_text(t) -> str | None:
    if t is None:
        return None
    t = t.strip()
    return t if t else None


def clean_text(t: str | None) -> str | None:
    """Remove quebras de linha e espaços duplos de um campo de texto."""
    if not t:
        return t
    # Substitui quebras de linha por espaço
    t = re.sub(r"[\r\n]+", " ", t)
    # Colapsa espaços múltiplos
    t = re.sub(r" {2,}", " ", t)
    return t.strip() or None


def clean_descricao(t: str | None) -> str | None:
    """Limpa a descrição: remove quebras de linha e 'Ver mais' do final."""
    if not t:
        return t
    t = re.sub(r"[\r\n]+", " ", t)
    t = re.sub(r" {2,}", " ", t)
    # Remove "Ver mais" isolado no final (com ou sem pontuação)
    t = re.sub(r"\s*Ver mais\.?\s*$", "", t, flags=re.IGNORECASE)
    return t.strip() or None


def write_csv(path: Path, records: list[dict], mode: str = "w") -> None:
    """Escreve registos no CSV com separador ';' compatível com Excel PT."""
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


def clean_price(raw: str) -> str | None:
    """Extrai apenas o primeiro valor 'R$ X.XXX' do texto de preço."""
    if not raw:
        return None
    # Remove espaço não-quebrável e normaliza
    raw = raw.replace("\xa0", " ").replace("\u00a0", " ")
    # Pega a primeira ocorrência de R$ seguido de número
    m = re.search(r"R\$\s*([\d.,]+(?:\s*[\d.,]+)*)", raw)
    if m:
        valor = re.sub(r"\s+", "", m.group(1))
        return f"R$ {valor}"
    return safe_text(raw.split("\n")[0])


def parse_datas_anuncio(texto: str) -> tuple[str | None, str | None]:
    """
    Extrai data_criacao e data_atualizacao de strings como:
      'Anúncio criado em 25 de setembro de 2024, atualizado há 3 semanas.'
      'Publicado há 1 ano, atualizado há 3 semanas.'
    """
    if not texto:
        return None, None

    texto = texto.replace("\xa0", " ").strip()
    criacao = None
    atualizacao = None

    # "criado em DD de mês de AAAA"
    m = re.search(r"criado\s+em\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})", texto, re.IGNORECASE)
    if m:
        criacao = m.group(1).strip()
    else:
        m = re.search(r"criado\s+em\s+(\d{1,2}/\d{1,2}/\d{4})", texto, re.IGNORECASE)
        if m:
            criacao = m.group(1).strip()
        else:
            # "Publicado há X ..."
            m = re.search(r"publicado\s+(há\s+[\w\s]+?)(?:,|\.|$)", texto, re.IGNORECASE)
            if m:
                criacao = m.group(1).strip()

    # "atualizado em DD de mês de AAAA"
    m3 = re.search(r"atualizado\s+em\s+(\d{1,2}\s+de\s+\w+\s+de\s+\d{4})", texto, re.IGNORECASE)
    if m3:
        atualizacao = m3.group(1).strip()
    else:
        m4 = re.search(r"atualizado\s+(há\s+[\w\s]+?)(?:,|\.|$)", texto, re.IGNORECASE)
        if m4:
            atualizacao = m4.group(1).strip()
        else:
            m5 = re.search(r"atualizado\s+(\d{1,2}/\d{1,2}/\d{4})", texto, re.IGNORECASE)
            if m5:
                atualizacao = m5.group(1).strip()

    return criacao, atualizacao


def parse_address(endereco: str) -> tuple[str | None, str | None]:
    """
    Extrai bairro e cidade de 'Rua X, 200 - Bairro, Cidade - UF'
    ou 'Rua X - Bairro, Cidade - UF'
    """
    if not endereco:
        return None, None
    # Remove sufixo "- UF" do final
    addr = re.sub(r"\s*-\s*[A-Z]{2}\s*$", "", endereco).strip()
    # Separa pelo último " - " para isolar "Bairro, Cidade"
    parts = addr.rsplit(" - ", 1)
    if len(parts) == 2:
        bairro_cidade = parts[1].strip()
        bc_parts = [p.strip() for p in bairro_cidade.split(",")]
        bairro = bc_parts[0] if bc_parts else None
        cidade = bc_parts[1] if len(bc_parts) > 1 else None
        return bairro, cidade
    return None, None


def is_valid_record(record: dict) -> bool:
    """Considera um registo válido se tiver pelo menos título ou preço."""
    return bool(record.get("titulo") or record.get("preco"))


# ── Scraping de um anúncio ────────────────────────────────────────────────────

async def scrape_imovel(page, url: str) -> dict:
    data = {f: None for f in FIELDNAMES}
    data["url"] = url
    data["data_coleta"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # networkidle garante que o JS do Next.js terminou de renderizar
    await page.goto(url, wait_until="networkidle", timeout=TIMEOUT_MS)
    await page.wait_for_timeout(1000)

    # ── Título ──
    for sel in ["h1", "[data-testid='listing-title']"]:
        el = await page.query_selector(sel)
        if el:
            t = clean_text(await el.inner_text())
            if t:
                data["titulo"] = t
                break

    # ── Preço ──
    # O ZAP coloca preço, condomínio e IPTU num mesmo bloco; pegamos só o primeiro R$
    price_raw = None
    for sel in [
        "[data-testid='price-info-value']",
        "[class*='price']",
        "p[itemprop='price']",
    ]:
        el = await page.query_selector(sel)
        if el:
            price_raw = await el.inner_text()
            if price_raw and "R$" in price_raw:
                break
    data["preco"] = clean_price(price_raw)

    # ── Endereço ──
    # O ZAP renderiza o endereço num div próximo à secção "Localização"
    endereco = None

    # Seletor 1: div com texto no padrão "Rua ..., N - Bairro, Cidade - UF"
    addr_els = await page.query_selector_all("div")
    for el in addr_els:
        try:
            txt = (await el.inner_text()).strip()
            # Padrão: contém " - " e vírgula e cidade do RJ
            if (
                " - " in txt
                and "," in txt
                and re.search(r"\b(RJ|Rio de Janeiro)\b", txt)
                and len(txt) < 150
                and "\n" not in txt
            ):
                endereco = txt
                break
        except Exception:
            pass

    # Seletor 2: secção que contém "Localização"
    if not endereco:
        sections = await page.query_selector_all("section")
        for sec in sections:
            try:
                txt = await sec.inner_text()
                if "Localiza" in txt:
                    # Pega o padrão de endereço dentro da secção
                    m = re.search(
                        r"((?:Rua|Av\.|Avenida|Alameda|Travessa|Estrada|Rod\.|Rodovia)[^,\n]+,?\s*\d*\s*-[^\n]{5,80})",
                        txt, re.IGNORECASE
                    )
                    if m:
                        endereco = m.group(1).strip()
                    break
            except Exception:
                pass

    data["endereco"] = clean_text(endereco)
    if endereco:
        data["bairro"], data["cidade"] = parse_address(endereco)

    # ── Quartos / Banheiros / Vagas / Área ──
    # A página renderiza <LI> com texto "Label\n\nValor" (ex: "Quartos\n\n2")
    # e também <LI> com "N quartos", "N banheiros", "N vaga(s)"
    li_els = await page.query_selector_all("li")
    for el in li_els:
        try:
            txt = (await el.inner_text()).strip()
        except Exception:
            continue
        if not txt or len(txt) > 80:
            continue
        txt_lower = txt.lower()

        # Padrão "Label\n\nValor" — o valor é a última linha
        linhas = [l.strip() for l in txt.split("\n") if l.strip()]

        # Área
        if data["area_m2"] is None and ("metragem" in txt_lower or "m²" in txt_lower or "m2" in txt_lower):
            m = re.search(r"([\d.,]+)\s*m", txt_lower)
            if m:
                data["area_m2"] = m.group(1).replace(",", ".")

        # Quartos
        if data["quartos"] is None and any(k in txt_lower for k in ["quarto", "dormit", "suíte", "suite"]):
            # "Quartos\n\n2" → último token numérico
            nums = re.findall(r"\d+", txt)
            if nums:
                data["quartos"] = nums[-1]
            elif len(linhas) >= 2:
                data["quartos"] = linhas[-1]

        # Banheiros
        if data["banheiros"] is None and "banheiro" in txt_lower:
            nums = re.findall(r"\d+", txt)
            if nums:
                data["banheiros"] = nums[-1]

        # Vagas
        if data["vagas"] is None and ("vaga" in txt_lower or "garagem" in txt_lower):
            nums = re.findall(r"\d+", txt)
            if nums:
                data["vagas"] = nums[-1]

    # Fallback área via HTML bruto
    if data["area_m2"] is None:
        html = await page.content()
        m = re.search(r'(\d+[\d.,]*)\s*m[²2²]', html, re.IGNORECASE)
        if m:
            data["area_m2"] = m.group(1).replace(",", ".")

    # ── Descrição ──
    # O ZAP usa data-cy="ldp-TextCollapse" para a descrição principal
    for sel in [
        "[data-cy='ldp-TextCollapse']",
        "[data-testid='description-content']",
        "div[class*='description']",
        "section[class*='description']",
    ]:
        el = await page.query_selector(sel)
        if el:
            t = clean_descricao(await el.inner_text())
            if t and len(t) > 20:
                data["descricao"] = t
                break

    # ── Datas do anúncio ──
    # Seletor confirmado: data-testid="info-date"
    # Texto: "Anúncio criado em 25 de setembro de 2024, atualizado há 3 semanas."
    date_raw = None
    for sel in [
        "[data-testid='info-date']",
        "[data-testid='listing-date']",
        "section.flex.gap-1",          # "Publicado há X, atualizado há Y."
    ]:
        el = await page.query_selector(sel)
        if el:
            t = safe_text(await el.inner_text())
            if t and re.search(r"(criado|publicado|atualizado)", t, re.IGNORECASE):
                date_raw = t
                break

    # Fallback: procura em todas as sections
    if not date_raw:
        secs = await page.query_selector_all("section")
        for sec in secs:
            try:
                t = (await sec.inner_text()).strip()
                if re.search(r"(publicado|criado).{2,50}(atualizado|há)", t, re.IGNORECASE) and len(t) < 200:
                    date_raw = t
                    break
            except Exception:
                pass

    if date_raw:
        data["data_criacao"], data["data_atualizacao"] = parse_datas_anuncio(date_raw)

    # Último fallback via regex no HTML
    if data["data_criacao"] is None:
        html = await page.content()
        m = re.search(
            r"(An[uú]ncio\s+criado\s+em[^<]{5,100}|Publicado\s+h[aá][^<]{5,80})",
            html, re.IGNORECASE
        )
        if m:
            raw = re.sub(r"<[^>]+>", "", m.group(1))
            data["data_criacao"], data["data_atualizacao"] = parse_datas_anuncio(raw)

    # ── Foto (primeira imagem do carrossel) ──
    # O ZAP usa <picture><source srcset="..."><img></picture> — a <img> não tem src,
    # a URL real está no atributo srcset do <source>.
    foto_url = ""
    source_el = await page.query_selector(
        "[data-testid='carousel-container'] picture source"
    )
    if source_el:
        srcset = await source_el.get_attribute("srcset") or ""
        # srcset tem várias resoluções separadas por vírgula; pega a última (maior)
        entries = [e.strip() for e in srcset.split(",") if e.strip()]
        if entries:
            foto_url = entries[-1].split(" ")[0]
    # Fallback via HTML bruto
    if not foto_url:
        html = await page.content()
        m = re.search(r'srcset="([^"]+)"', html)
        if m:
            entries = [e.strip() for e in m.group(1).split(",") if e.strip()]
            if entries:
                foto_url = entries[-1].split(" ")[0]
    data["foto_url"] = foto_url

    # ── Anunciante nome ──
    # O ZAP usa data-testid="official-store-redirect-link" com um <span> interno
    anunciante_nome = ""
    for sel in [
        "[data-testid='official-store-redirect-link'] span",
        "[data-testid='official-store-redirect-link']",
        "section.carousel-advertiser-info p",
        "[data-testid='advertiser-info-header'] a span",
    ]:
        el = await page.query_selector(sel)
        if el:
            t = safe_text(await el.inner_text())
            if t:
                anunciante_nome = t
                break
    data["anunciante_nome"] = anunciante_nome

    # ── Anunciante tipo ──
    # Detecta pelo href do link do anunciante: /imobiliaria/, /proprietario/, /corretor/
    anunciante_tipo = ""
    link_el = await page.query_selector("[data-testid='official-store-redirect-link']")
    if link_el:
        href = await link_el.get_attribute("href") or ""
        if "/imobiliaria/" in href:
            anunciante_tipo = "Imobiliária"
        elif "/proprietario/" in href:
            anunciante_tipo = "Proprietário"
        elif "/corretor/" in href:
            anunciante_tipo = "Corretor"

    # Fallback: inferir pelo texto do bloco do anunciante
    if not anunciante_tipo:
        bloco_el = await page.query_selector("[data-testid='advertiser-info-container']")
        if bloco_el:
            bloco = (await bloco_el.inner_text()).lower()
            if "imobili" in bloco:
                anunciante_tipo = "Imobiliária"
            elif "propriet" in bloco or "dono" in bloco:
                anunciante_tipo = "Proprietário"
            elif "corretor" in bloco or "creci" in bloco:
                anunciante_tipo = "Corretor"
    data["anunciante_tipo"] = anunciante_tipo

    return data


# ── Paginação e links ─────────────────────────────────────────────────────────

async def setup_page(browser):
    context = await browser.new_context(
        user_agent=USER_AGENT,
        viewport={"width": 1366, "height": 768},
        locale="pt-BR",
        timezone_id="America/Sao_Paulo",
    )
    page = await context.new_page()
    if HAS_STEALTH:
        stealth = Stealth()  
        await stealth.apply_stealth_async(page)
    return context, page


async def get_total_pages(page) -> int:
    try:
        btns = await page.query_selector_all(
            "[class*='pagination'] button, [class*='pagination'] a, [class*='Pagination'] button"
        )
        nums = []
        for b in btns:
            t = await b.inner_text()
            m = re.fullmatch(r"\s*(\d+)\s*", t)
            if m:
                nums.append(int(m.group(1)))
        if nums:
            return max(nums)
    except Exception:
        pass

    try:
        all_btns = await page.query_selector_all("button, a")
        nums = []
        for b in all_btns:
            try:
                aria = await b.get_attribute("aria-label") or ""
                if "página" in aria.lower() or "page" in aria.lower():
                    m = re.search(r"\d+", aria)
                    if m:
                        nums.append(int(m.group()))
                t = (await b.inner_text()).strip()
                if re.fullmatch(r"\d+", t):
                    nums.append(int(t))
            except Exception:
                pass
        if nums:
            return max(nums)
    except Exception:
        pass

    print("[AVISO] Total de páginas não detectado. Usando 1.")
    return 1


async def get_listing_links(page) -> list[str]:
    links = set()
    all_a = await page.query_selector_all("a[href]")
    for el in all_a:
        href = await el.get_attribute("href")
        if href and "/imovel/" in href:
            # Remove parâmetros de tracking mas mantém a URL limpa
            url = href.split("?")[0]
            if url.startswith("http"):
                links.add(url)
            else:
                links.add("https://www.zapimoveis.com.br" + url)
    return list(links)


async def navigate_to_page(page, base_url: str, page_num: int) -> bool:
    sep = "&" if "?" in base_url else "?"
    url = base_url if page_num == 1 else f"{base_url}{sep}pagina={page_num}"
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
        await page.wait_for_timeout(2000)
        return True
    except Exception as e:
        print(f"  [ERRO] Falha ao navegar para página {page_num}: {e}")
        return False


# ── Main ──────────────────────────────────────────────────────────────────────

def print_resumo(
    all_records: list,
    errors: list,
    output_path: Path,
    stats: "ExecutionStats | None" = None,
) -> None:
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
            browser = await pw.chromium.launch(
                headless=HEADLESS,
                args=["--disable-blink-features=AutomationControlled"],
            )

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
                    backup_path = output_path.with_stem(output_path.stem + "_backup")
                    write_csv(backup_path, all_records, mode="w")
                    print(f"  [BACKUP] {len(all_records)} registos guardados em {backup_path.name}")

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
