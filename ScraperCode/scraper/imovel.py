"""
Scraping de dados de um único imóvel.
"""
import re
from datetime import datetime

from config import FIELDNAMES, TIMEOUT_MS
from utils.text_cleaner import safe_text, clean_text, clean_descricao
from scraper.parser import clean_price, parse_datas_anuncio, parse_address


async def scrape_imovel(page, url: str) -> dict:
    """
    Extrai todos os dados de um único anúncio de imóvel.

    IMPORTANTE: Esta função contém toda a lógica de scraping.
    NÃO ALTERAR os seletores, regex ou comportamento de coleta.

    Args:
        page: Instância do Playwright Page
        url: URL do anúncio

    Returns:
        Dicionário com todos os dados extraídos do imóvel
    """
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
