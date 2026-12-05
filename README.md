# IA das Loterias — Base de dados da Lotofácil

Este repositório mantém o histórico da Lotofácil em `historico.json` para consumo pelo Simulador IA das Loterias PRO.

## Arquivos

- `historico.json`: base histórica consumida pelo simulador (será criada na primeira execução automática).
- `atualizar.py`: baixa a base histórica inicial e depois consulta somente os concursos novos.
- `.github/workflows/atualizar.yml`: executa a rotina diariamente e permite execução manual.

## Como funciona a primeira execução

Se `historico.json` ainda não existir, o script baixa a planilha histórica pelo endpoint de download do Portal Loterias CAIXA e cria a base JSON. A carga inicial só é salva depois de validar:

- presença de concurso e das colunas Bola1 a Bola15;
- exatamente 15 dezenas distintas entre 1 e 25 por concurso;
- ausência de concursos duplicados;
- sequência contínua começando no concurso 1.

Nas execuções seguintes, a rotina consulta o último resultado e busca os concursos que faltarem.

## Atualização automática

O GitHub Actions está programado para executar diariamente às **22h30 no horário de Brasília**. Também é possível executar manualmente em **Actions → Atualizar histórico da Lotofácil → Run workflow**.

A rotina não apaga dados existentes. Se detectar falha da fonte, lacunas ou resultados divergentes, a execução é interrompida e o JSON atual é preservado.

## Fonte de dados

O script utiliza endpoints públicos utilizados pelo Portal Loterias CAIXA:

- Último resultado: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil`
- Concurso específico: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{numero}`
- Download da planilha histórica: `https://servicebus2.caixa.gov.br/portaldeloterias/api/resultados/download?modalidade=Lotof%C3%A1cil`

A consulta JSON não possui documentação pública nem garantia formal de estabilidade. Se a Caixa alterar o serviço, a rotina falhará sem substituir o histórico. Os resultados devem ser conferidos com a publicação oficial.

## URL do JSON para o simulador

Após a primeira execução concluída:

`https://raw.githubusercontent.com/michelovski/lotofacil/main/historico.json`


A automação também é executada após alterações enviadas à branch `main`, além do agendamento diário e da execução manual.
