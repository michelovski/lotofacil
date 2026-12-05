# IA das Loterias — Base de dados da Lotofácil

Este repositório mantém o histórico da Lotofácil em `historico.json` para consumo pelo Simulador IA das Loterias PRO.

## Arquivos

- `historico.json`: base histórica consumida pelo simulador.
- `atualizar.py`: valida o histórico e acrescenta os concursos que surgirem depois do último armazenado.
- `.github/workflows/atualizar.yml`: executa a rotina diariamente, após alteração do JSON ou manualmente.

## Carga histórica inicial

Envie para a raiz do repositório o arquivo `historico.json` com a base histórica completa, começando no concurso 1. A primeira carga preparada para este projeto possui 3.846 concursos e foi validada quanto à sequência, duplicidade e consistência das 15 dezenas.

O arquivo precisa seguir esta estrutura:

```json
{
  "loteria": "Lotofácil",
  "versao": 1,
  "ultimoConcurso": 3846,
  "atualizadoEm": "2026-12-05",
  "concursos": [
    {
      "concurso": 3846,
      "dezenas": [1, 2, 6, 8, 10, 11, 12, 15, 16, 17, 20, 21, 22, 23, 24]
    }
  ]
}
```

O exemplo acima mostra apenas um registro; o arquivo real deve conter todos os concursos.

## Atualização automática

O GitHub Actions executa a rotina diariamente às **22h30 no horário de Brasília**. Também existe execução manual em **Actions → Atualizar histórico da Lotofácil → Run workflow**.

Quando `historico.json` for enviado ou atualizado na branch `main`, a rotina também será disparada automaticamente.

O atualizador:

1. Confere se a sequência histórica começa no concurso 1 e não possui lacunas.
2. Consulta o concurso mais recente no serviço de resultados do Portal Loterias CAIXA.
3. Busca, um por um, os concursos que ainda não estão no JSON.
4. Valida exatamente 15 dezenas distintas entre 1 e 25.
5. Preserva o histórico se detectar falhas, lacunas ou divergência de resultado.

## Fonte e limitação

O script consulta os endpoints públicos usados pelo Portal Loterias CAIXA:

- Último resultado: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil`
- Concurso específico: `https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil/{numero}`

O endpoint JSON não possui documentação pública nem garantia formal de estabilidade. A tentativa de baixar a planilha histórica diretamente pelo portal retornou HTTP 403 no ambiente do GitHub Actions; por isso, a carga inicial será enviada uma única vez pelo arquivo JSON validado. As consultas individuais serão testadas na primeira execução depois do envio.

## URL do JSON para o simulador

`https://raw.githubusercontent.com/michelovski/lotofacil/main/historico.json`
