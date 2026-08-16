# Migração v8.3 Native → v9.1 Author Transfer Native

Não é necessário mudar a forma de usar o Qwen Code. Continue abrindo a pasta e usando `/roteiro:novo`, `/roteiro:continuar`, etc.

Mudança conceitual principal:
- v8.3: `A → DNA resumido → Writer`.
- v9.1: `A → operational author model + A direto como referência de autoria → Writer`; B continua chegando apenas pelo ledger neutralizado.

Novo estágio entre Fidelity e Critic:
`AUTHORSHIP`.

Se uma run antiga existir em `.harness_v830_qwencode`, ela não é reutilizada automaticamente. A v9.1 usa `.harness_v910_qwencode_author_transfer` para evitar mistura de schemas/checkpoints.
