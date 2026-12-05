# IA das Loterias — Base de dados da Lotofácil

Este repositório mantém o histórico da Lotofácil em `historico.json` para consumo pelo Simulador IA das Loterias PRO.

## Arquivos

- `historico.json`: base histórica consumida pelo simulador.
- `atualizar.py`: consulta resultados, valida dezenas e acrescenta concursos.
- `.github/workflows/atualizar.yml`: executa a rotina diariamente e permite execução manual.

## Carga histórica inicial

A primeira carga de `historico.json` será importada da planilha histórica validada. A rotina automática **não cria uma base vazia**: enquanto o JSON completo não for enviado, o processo é interrompido com uma mensagem explicativa. Isso evita publicar um histórico incompleto.

Cada concurso terá este formato:

```json
{
  "concurso": 3846,
  "data": "DD/MM/AAAA",
  "dezenas": [1, 2, 6, 8, 10, 11, 12, 15, 16, 17, 20, 21, 22, 23, 24]
}
```

## Atualização automática

O GitHub Actions está programado para executar diariamente às **22h30 no horário de Brasília**. Também é possível executar manualmente em **Actions → Atualizar histórico da Lotofácil → Run workflow**.

A rotina:

1. Consulta o concurso mais recente no serviço de resultados do Portal Loterias CAIXA.
2. Busca todos os concursos que estiverem faltando.
3. Valida número do concurso, data e exatamente 15 dezenas distintas entre 1 e 25.
4. Confere a sequência e interrompe se detectar lacunas ou resultados divergentes.
5. Acrescenta os novos registros sem apagar o histórico anterior.

## Fonte de dados e limitação

A rotina utiliza o endpoint público usado pelo Portal Loterias CAIXA:

- Último resultado: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil`
- Concurso específico: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{numero}`

Esse endpoint não possui documentação pública de API nem garantia formal de estabilidade. Se a Caixa mudar o endereço, o formato ou bloquear a consulta, a execução falhará sem substituir o JSON existente. Os resultados devem ser conferidos com a publicação oficial da Caixa.

## URL do JSON para o simulador

Depois de publicada a carga histórica inicial:

`https://raw.githubusercontent.com/michelovski/lotofacil/main/historico.json`

