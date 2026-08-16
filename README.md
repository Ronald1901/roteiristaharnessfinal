# Roteirista Harness v9.2.0 — Author Transfer / Qwen Code Native

Harness para reescrever o **conteúdo de B como se tivesse sido pensado, escrito e falado pelo autor de A**, sem copiar frases de A nem preservar a construção retórica de B.

## O que mudou em relação à v8.3 Native
A v8.3 abstraía A em um DNA e escondia A do Writer. Isso protegia contra cópia, mas também descartava nuances finas de autoria. A v9.1 mantém o DNA operacional, porém autoriza o Writer a consultar A diretamente **apenas como referência de autoria/formato**, enquanto B bruto continua isolado.

Foi criado um estágio separado `AUTHORSHIP` que pergunta apenas: “a mesma mente que produziu A plausivelmente produziu este draft sobre outro assunto?”. Similaridade superficial não basta.

## Pipeline
`DNA → NORMALIZER → B DECOMPILER → AUTHOR-NATIVE ARCHITECT → WRITER → AUDIT → FIDELITY → AUTHORSHIP → CRITIC → CHALLENGER → PREFLIGHT → RELEASE`

## Uso rápido
1. Abra a pasta no VS Code/Qwen Code.
2. Rode `/roteiro:doctor`.
3. Coloque/indique os arquivos A e B.
4. Rode `/roteiro:novo`.
5. O Orquestrador seguirá `next → Agent foreground → next` até release ou bloqueio.

Também é possível usar CLI:
```bash
python rh7_cli.py bootstrap
python rh7_cli.py start --a-file "VIDEO A.txt" --b-file "VIDEO B.txt"
python rh7_cli.py next RUN_ID
```

## Release rigoroso
- conteúdo/certainty/polarity/canon de B preservados;
- B scaffold removido;
- anti-copy de A;
- distância estilística relativa A vs B;
- **banda estilística absoluta de A**;
- `AUTHORSHIP_PASS`: 12 dimensões >=8.8, overall >=9.2, same-author probability >=0.88;
- opening/middle/ending >=8.8 cada;
- Critic e Challenger independentes;
- preflight e manifest de release.

`100% do DNA` não é uma grandeza observável perfeita a partir de uma única amostra A. O Harness trata o objetivo operacional como **same-author plausibility**, que é um critério muito mais forte do que “parecido com A”.
