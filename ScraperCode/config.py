"""
Configurações centralizadas do scraper de imóveis ZAP.
"""

# ── URLs e Endpoints ──────────────────────────────────────────────────────────
START_URL = (
    "https://www.zapimoveis.com.br/venda/imoveis/rj+rio-de-janeiro+zona-norte+jd-guanabara/?onde=%2CRio+de+Janeiro%2CRio+de+Janeiro%2CZona+Norte%2CJardim+Guanabara%2C%2C%2Cneighborhood%2CBR%3ERio+de+Janeiro%3ENULL%3ERio+de+Janeiro%3EZona+Norte%3EJardim+Guanabara%2C-22.807979%2C-43.207008%2C"
)

# ── Configurações de Output ───────────────────────────────────────────────────
OUTPUT_CSV = "jardim_guanabara_5.csv"
CSV_SEP = ";"          # ponto e vírgula para abrir corretamente no Excel PT
BACKUP_EVERY = 10      # guardar backup a cada N imóveis

# ── Configurações do Browser ──────────────────────────────────────────────────
HEADLESS = False
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/123.0.0.0 Safari/537.36"
)

# ── Delays e Timeouts ─────────────────────────────────────────────────────────
PAGE_DELAY = (2, 5)        # delay entre páginas de listagem (min, max)
IMOVEL_DELAY = (1, 3)      # delay entre scraping de imóveis (min, max)
TIMEOUT_MS = 45_000        # timeout para operações do Playwright (ms)

# ── Configurações de Retry ────────────────────────────────────────────────────
MAX_RETRIES = 2            # número máximo de refreshes por página/imóvel
RETRY_DELAY = (2, 5)       # delay aleatório entre retries (segundos)

# ── Estrutura do CSV ──────────────────────────────────────────────────────────
FIELDNAMES = [
    "titulo", "preco", "endereco", "bairro", "cidade", "area_m2",
    "quartos", "banheiros", "vagas", "descricao",
    "data_criacao", "data_atualizacao",
    "url", "data_coleta",
    "foto_url", "anunciante_nome", "anunciante_tipo",
]
