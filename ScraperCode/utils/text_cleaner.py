"""
Utilitários para limpeza e normalização de texto.
"""
import re


def safe_text(t) -> str | None:
    """Remove espaços e retorna None se vazio."""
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
