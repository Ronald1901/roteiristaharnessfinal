# Validation Report — v9.1.0 Author Transfer / Qwen Code Native

Data da validação: 2026-08-14

## Resultado geral
**PASS**

## Doctor
Todos os checks PASS:
- runtime gravável;
- diretório final presente;
- perfil fixo `qwencode-native`;
- `QWEN.md` presente;
- 9 agents nativos presentes;
- `rh-authorship` presente;
- sem camada Kilo;
- `.qwen/settings.json` presente;
- modelo primário/fallbacks configurados;
- spec e golden failure presentes.

## Selftest
Todos os checks PASS, incluindo:
- Author Identity stage obrigatório;
- Writer com A direto e sem B bruto;
- Writer Ledger desordenado;
- Dual Evidence;
- Canon Normalizer;
- global rewrite para identidade autoral;
- banda absoluta de A;
- release preflight/challenge;
- quality score floor.

## Golden failure
Esperado: `REJECT`  
Obtido: `REJECT`

O fixture ruim foi rejeitado por violações determinísticas, incluindo anti-copy de A e contrato de formato.

## Unit tests
```text
Ran 63 tests
OK (skipped=8)
```

0 falhas. Os 8 SKIPs correspondem a testes condicionais de backends antigos Direct/Proxy; não são aplicáveis ao runtime nativo Qwen Code.

## Testes novos críticos
- Writer task contém `a_reference_file` e nunca `b_file`.
- Fidelity precede Authorship.
- Authorship precede Critic.
- Authorship FAIL força global rewrite.
- Release falha sem Authorship PASS.
- Mismatch absoluto com A vira hard fail mesmo quando não há dependência suficiente da comparação relativa A vs B.
- 9º agent nativo e modelo independente do Writer validados.
