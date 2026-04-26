"""
Funções de parsing e extração de dados estruturados.
"""
import re
from utils.text_cleaner import safe_text


def clean_price(raw: str) -> str | None:
    """
    Extrai apenas o primeiro valor 'R$ X.XXX' do texto de preço.

    Args:
        raw: Texto bruto contendo o preço

    Returns:
        Preço formatado como 'R$ X.XXX' ou None
    """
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

    Args:
        texto: Texto contendo informações de data

    Returns:
        Tupla (data_criacao, data_atualizacao)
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

    Args:
        endereco: Texto do endereço completo

    Returns:
        Tupla (bairro, cidade)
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
    """
    Considera um registo válido se tiver pelo menos título ou preço.

    Args:
        record: Dicionário com os dados do imóvel

    Returns:
        True se o registro é válido, False caso contrário
    """
    return bool(record.get("titulo") or record.get("preco"))
