# Guia Rápido - Projeto Refatorado

## 🎯 O que mudou?

**Antes**: 1 arquivo com 773 linhas (`scraper.py`)
**Agora**: 13 arquivos organizados em 4 módulos

**⚠️ IMPORTANTE**: O scraper funciona **EXATAMENTE** como antes. Apenas a organização do código mudou.

---

## 🚀 Como Usar

### Passo 1: Instalar Dependências (se necessário)

```bash
pip install -r requirements.txt
playwright install chromium
```

### Passo 2: Executar o Scraper

```bash
python main.py
```

**É isso!** O comportamento é idêntico ao original.

---

## 📂 Estrutura Simplificada

```
ProjetoRemax/
│
├── main.py              # ← Execute este arquivo
├── config.py            # ← Modifique configurações aqui
│
├── browser/             # Configuração do navegador
├── scraper/             # Lógica de scraping
├── utils/               # Funções auxiliares
├── models/              # Estruturas de dados
│
├── data/                # CSVs gerados aqui
└── scraper_original.py  # Backup do código antigo
```

---

## ⚙️ Configurações Principais (config.py)

```python
# Mudar URL de busca
START_URL = "sua_url_aqui"

# Mudar nome do arquivo de saída
OUTPUT_CSV = "resultado.csv"

# Executar sem abrir navegador visível
HEADLESS = True

# Ajustar frequência de backups
BACKUP_EVERY = 20  # backup a cada 20 imóveis
```

---

## 📊 O que o Scraper Coleta?

Para cada imóvel:
- Título, preço, endereço completo, bairro, cidade
- Área (m²), quartos, banheiros, vagas
- Descrição completa
- Datas de criação e atualização
- URL, foto principal
- Nome e tipo do anunciante
- Data/hora da coleta

**Total**: 17 campos por imóvel

---

## 🔄 Recursos Principais

### Retry Automático
- Páginas vazias? → Refresh automático (até 2 vezes)
- Imóvel com erro? → Reload automático (até 2 vezes)

### Backups Automáticos
- A cada 10 imóveis (configurável)
- Ao pressionar CTRL+C
- No final da execução

### Salvamento Incremental
- Cada imóvel é salvo imediatamente no CSV
- Nenhum dado é perdido em caso de erro

---

## ⌨️ Comandos Durante Execução

**CTRL+C**: Parar e salvar todos os dados coletados até o momento

---

## 📋 Arquivos Gerados

```
data/
├── ilha_teste-1.csv         # Arquivo principal
└── ilha_teste-1_backup.csv  # Backup automático
```

**Formato**: CSV com separador `;` (compatível com Excel PT)
**Encoding**: UTF-8-BOM (abre corretamente no Excel)

---

## 🔍 Como Modificar o Scraper?

### Mudar URL de busca
→ Editar `config.py` → `START_URL`

### Adicionar novo campo ao CSV
1. Editar `config.py` → adicionar campo em `FIELDNAMES`
2. Editar `scraper/imovel.py` → adicionar lógica de extração
3. Pronto!

### Alterar delays entre requisições
→ Editar `config.py` → `PAGE_DELAY` e `IMOVEL_DELAY`

### Mudar número de retries
→ Editar `config.py` → `MAX_RETRIES`

### Ajustar timeout
→ Editar `config.py` → `TIMEOUT_MS`

---

## 🐛 Solução de Problemas

### "ModuleNotFoundError: No module named 'playwright'"
```bash
pip install playwright playwright-stealth
playwright install chromium
```

### "Nenhum link encontrado"
- Verificar se `START_URL` está correto
- Site pode ter mudado estrutura (verificar seletores em `scraper/listings.py`)

### "Timeout ao carregar página"
- Aumentar `TIMEOUT_MS` em `config.py`
- Verificar conexão com internet

### Imóveis com dados faltando
- Site pode ter mudado estrutura HTML
- Verificar seletores em `scraper/imovel.py`

---

## 📖 Mais Informações

- `README.md` - Documentação completa
- `VALIDACAO_REFATORACAO.md` - Checklist de validação
- `ESTRUTURA_PROJETO.txt` - Mapa detalhado do projeto

---

## ✅ Validação Funcional

Para garantir que tudo funciona:

1. Execute: `python main.py`
2. Aguarde coletar alguns imóveis
3. Pressione CTRL+C
4. Verifique:
   - CSV foi criado? ✅
   - Backup foi criado? ✅
   - Dados estão corretos? ✅

Se tudo funcionar, a refatoração está validada!

---

## 💡 Dicas

- Execute primeiro com `HEADLESS = False` para ver o navegador
- Use backups frequentes para não perder dados
- Monitore o log para detectar problemas
- CSV é salvo incrementalmente (dados nunca são perdidos)

---

## 🆚 Diferenças vs Código Original

| Aspecto | Original | Refatorado |
|---------|----------|------------|
| Execução | `python scraper.py` | `python main.py` |
| Configurações | Hardcoded | `config.py` |
| Organização | 1 arquivo | 4 módulos |
| **Comportamento** | **Idêntico** | **Idêntico** |
| **Output CSV** | **Idêntico** | **Idêntico** |

---

## ⚠️ Importante

**A lógica de scraping NÃO foi alterada:**
- Mesmos seletores CSS
- Mesmos regex de parsing
- Mesma ordem de tentativas
- Mesmas validações

**Apenas a organização do código mudou.**

Se funcionava antes, funciona agora! 🎉

---

## 🚀 Próximos Passos

Agora que o projeto está refatorado, você pode:

1. Executar o scraper normalmente
2. Modificar configurações facilmente
3. Adicionar novos recursos de forma organizada
4. Implementar API, banco de dados, etc.

O código está pronto para evoluir! 💪
