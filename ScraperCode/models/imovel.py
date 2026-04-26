"""
Modelos de dados para o scraper de imóveis.
"""
import time
from dataclasses import dataclass, field


@dataclass
class ExecutionStats:
    """Estatísticas de execução do scraper."""
    start_time: float = field(default_factory=time.time)
    end_time: float = 0.0
    pages_processed: int = 0
    pages_with_retry: int = 0
    pages_failed: int = 0
    imoveis_processed: int = 0
    imoveis_with_retry: int = 0
    imoveis_failed: int = 0

    def elapsed_str(self) -> str:
        """Retorna o tempo decorrido em formato legível (Xm Ys ou Ys)."""
        elapsed = (self.end_time or time.time()) - self.start_time
        mins, secs = divmod(int(elapsed), 60)
        return f"{mins}m {secs}s" if mins else f"{secs}s"
