"""
Configuração e inicialização do navegador Playwright.
"""
from config import USER_AGENT, HEADLESS
from browser.stealth import apply_stealth


async def create_browser(playwright):
    """
    Cria e configura a instância do navegador Chromium.

    Args:
        playwright: Instância do Playwright

    Returns:
        Browser configurado
    """
    browser = await playwright.chromium.launch(
        headless=HEADLESS,
        args=["--disable-blink-features=AutomationControlled"],
    )
    return browser


async def setup_page(browser):
    """
    Cria um novo contexto e página com configurações otimizadas para scraping.

    Args:
        browser: Instância do Browser

    Returns:
        Tupla (context, page) configurados
    """
    context = await browser.new_context(
        user_agent=USER_AGENT,
        viewport={"width": 1366, "height": 768},
        locale="pt-BR",
        timezone_id="America/Sao_Paulo",
    )
    page = await context.new_page()

    # Aplica técnicas stealth se disponível
    await apply_stealth(page)

    return context, page
