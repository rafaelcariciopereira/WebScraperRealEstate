"""
Módulo para aplicar técnicas stealth no navegador (evitar detecção de bot).
"""
import sys

# Tenta importar playwright-stealth
try:
    from playwright_stealth.stealth import Stealth
    HAS_STEALTH = True
except ImportError:
    HAS_STEALTH = False
    print("[AVISO] playwright-stealth não encontrado. Continuando sem stealth.")


async def apply_stealth(page) -> None:
    """
    Aplica técnicas stealth na página para evitar detecção de bot.

    Args:
        page: Instância do Playwright Page
    """
    if HAS_STEALTH:
        stealth = Stealth()
        await stealth.apply_stealth_async(page)


def check_stealth_available() -> bool:
    """
    Verifica se o módulo playwright-stealth está disponível.

    Returns:
        True se playwright-stealth está disponível, False caso contrário
    """
    return HAS_STEALTH


def print_python_info() -> None:
    """Imprime informação sobre o Python em uso."""
    print("PYTHON EM USO:", sys.executable)
