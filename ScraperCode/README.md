# ZAP Imóveis Scraper - Projeto Refatorado

## Estrutura do Projeto

```
ProjetoRemax/
│
├── main.py                          # Orquestrador principal (ponto de entrada)
├── config.py                        # Configurações centralizadas
│
├── browser/                         # Módulo de configuração do navegador
│   ├── __init__.py
│   ├── setup.py                     # Criação e configuração do browser/context/page
│   └── stealth.py                   # Técnicas anti-detecção (playwright-stealth)
│
├── scraper/                         # Módulo de scraping
│   ├── __init__.py
│   ├── listings.py                  # Navegação entre páginas e coleta de links
│   ├── imovel.py                    # Scraping de um único imóvel
│   └── parser.py                    # Funções de parsing (preço, endereço, datas)
│
├── utils/                           # Utilitários gerais
│   ├── __init__.py
│   ├── csv_writer.py                # Escrita e backup de CSV
│   └── text_cleaner.py              # Limpeza e normalização de texto
│
├── models/                          # Modelos de dados
│   ├── __init__.py
│   └── imovel.py                    # ExecutionStats e outras dataclasses
│
├── data/                            # Pasta para arquivos de saída
│   ├── *.csv                        # Arquivos CSV gerados
│   └── backup/                      # Backups automáticos
│
├── logs/                            # Pasta para logs (futuro)
│
├── scraper_original.py              # Backup do código original
└── README.md                        # Este arquivo

```

## Como Executar

```bash
python main.py
```

## Funcionalidades

### Fluxo de Execução

1. **Fase 1**: Abre o navegador e acessa a listagem principal
2. **Fase 2**: Coleta links de todas as páginas de listagem (com retry automático)
3. **Fase 3**: Itera sobre cada imóvel coletando dados detalhados (com retry automático)
4. **Salvamento**: CSV incremental + backups automáticos a cada 10 imóveis

### Recursos

- **Retry automático**: Até 2 tentativas com refresh para páginas e imóveis que falharem
- **Backup automático**: A cada 10 imóveis coletados + backup final ao terminar
- **Interrupção segura**: CTRL+C salva todos os dados coletados até o momento
- **Anti-detecção**: playwright-stealth para evitar bloqueios
- **CSV compatível**: Separador `;` e encoding UTF-8-BOM para Excel PT

## Configurações (config.py)

- `START_URL`: URL da busca no ZAP Imóveis
- `OUTPUT_CSV`: Nome do arquivo CSV de saída
- `HEADLESS`: True/False para executar navegador invisível
- `MAX_RETRIES`: Número de tentativas em caso de falha
- `BACKUP_EVERY`: Frequência de backups automáticos

## Estrutura dos Dados Coletados

Cada imóvel contém:
- Título, preço, endereço completo, bairro, cidade
- Área (m²), quartos, banheiros, vagas
- Descrição completa
- Datas de criação e atualização do anúncio
- URL, foto principal
- Nome e tipo do anunciante (imobiliária/corretor/proprietário)
- Data/hora da coleta

## Dependências

```bash
pip install playwright playwright-stealth
playwright install chromium
```

## Melhorias da Refatoração

### Código Original vs Refatorado

- **Antes**: 1 arquivo com 773 linhas
- **Depois**: 13 arquivos organizados em 4 módulos

### Benefícios

1. **Modularidade**: Cada módulo tem responsabilidade única
2. **Manutenibilidade**: Fácil localizar e modificar funcionalidades
3. **Testabilidade**: Funções independentes podem ser testadas isoladamente
4. **Escalabilidade**: Estrutura preparada para evolução (API, banco de dados, paralelismo)
5. **Reusabilidade**: Componentes podem ser reutilizados em outros projetos

### Garantias

- ✅ **Lógica funcional preservada**: Nenhum seletor, regex ou comportamento foi alterado
- ✅ **Output idêntico**: CSV gerado tem a mesma estrutura e dados
- ✅ **Comportamento de retry**: Sistema de retry mantido intacto
- ✅ **Logging original**: Todas as mensagens de log preservadas

## Próximos Passos (Sugestões)

1. **Logging estruturado**: Implementar logging com níveis (INFO, WARNING, ERROR)
2. **Banco de dados**: Migrar de CSV para SQLite/PostgreSQL
3. **API REST**: Expor dados através de FastAPI
4. **Paralelismo**: Scraping de múltiplos imóveis em paralelo
5. **Monitoramento**: Dashboard com estatísticas em tempo real
6. **Testes**: Unit tests com pytest
7. **Docker**: Containerização para facilitar deployment

## Notas Importantes

- O scraper respeita delays entre requisições para não sobrecarregar o site
- Backups são criados automaticamente para prevenir perda de dados
- CTRL+C pode ser pressionado a qualquer momento para parar e salvar
- O arquivo original foi preservado como `scraper_original.py`
