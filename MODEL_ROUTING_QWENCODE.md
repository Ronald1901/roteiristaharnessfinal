# Model Routing — Qwen Code Native v9.2.0

| Role | Modelo primário | Motivo |
|---|---|---|
| DNA | qwen3.8-max | extração profunda do author model |
| Normalizer | qwen3.7-plus | tarefa mais mecânica/econômica |
| B Decompiler | qwen3.8-max | decomposição semântica rigorosa |
| Architect | qwen3.8-max | reconstrução de decision trace |
| Writer | qwen3.8-max | geração principal |
| Fidelity | qwen3.8-max | cobertura/certainty/canon |
| Authorship | deepseek-v4-pro | juiz separado do Writer |
| Critic | deepseek-v4-pro | julgamento objetivo independente |
| Challenger | qwen3.8-max | ataque final em nova sessão |

Qwen Code gerencia capacidade por `modelFallbacks` em `.qwen/settings.json`. O Harness seleciona o papel lógico, não duplica agents por modelo.
