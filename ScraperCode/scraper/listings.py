"""
Navegação e coleta de links de listagens de imóveis.
"""
import re
from config import TIMEOUT_MS


async def get_total_pages(page) -> int:
    """
    Detecta o número total de páginas de listagem.

    Args:
        page: Instância do Playwright Page

    Returns:
        Número total de páginas detectado (mínimo 1)
    """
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
    """
    Extrai todos os links de imóveis da página atual.

    Args:
        page: Instância do Playwright Page

    Returns:
        Lista de URLs de imóveis encontrados na página
    """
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
    """
    Navega para uma página específica da listagem.

    Args:
        page: Instância do Playwright Page
        base_url: URL base da listagem
        page_num: Número da página para navegar (1-indexed)

    Returns:
        True se a navegação foi bem-sucedida, False caso contrário
    """
    sep = "&" if "?" in base_url else "?"
    url = base_url if page_num == 1 else f"{base_url}{sep}pagina={page_num}"
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
        await page.wait_for_timeout(2000)
        return True
    except Exception as e:
        print(f"  [ERRO] Falha ao navegar para página {page_num}: {e}")
        return False
