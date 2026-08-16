# Instalação — Roteirista Harness v9.2.0 no Qwen Code

## 1. Validar o Harness
Na pasta extraída, rode:

```bat
TESTAR_HARNESS_QWENCODE.bat
```

Esse script compila o Python, executa `doctor`, `selftest` e a suíte de regressão.

## 2. Instalar Qwen Code no Windows
Você pode usar:

```bat
INSTALAR_QWEN_CODE_OFICIAL.bat
```

O script usa o instalador oficial do Alibaba ModelStudio. Depois da primeira instalação, feche e reabra o terminal para atualizar o PATH.

## 3. Abrir o projeto
CLI:

```bat
ABRIR_QWEN_CODE.bat
```

Ou abra a pasta no VS Code:

```bat
ABRIR_NO_VSCODE_QWEN_CODE.bat
```

No VS Code, você pode usar a extensão oficial **Qwen Code Companion** ou abrir o terminal integrado e executar `qwen`.

## 4. Autenticar
Dentro do Qwen Code:

```text
/auth
```

Conecte o plano/API do Alibaba ModelStudio que disponibilize os modelos configurados no projeto. O arquivo `.qwen/settings.json` deste pacote não contém chave de API.

## 5. Conferir o runtime nativo

```text
/agents manage
```

Devem aparecer:
- rh-dna
- rh-normalizer
- rh-b-decompiler
- rh-architect
- rh-writer
- rh-fidelity
- rh-authorship
- rh-critic
- rh-challenger

Depois rode:

```text
/roteiro:doctor
```

## 6. Gerar um roteiro
Coloque os arquivos na pasta ou passe caminhos claros e execute:

```text
/roteiro:novo
```

Você também pode escrever os nomes/caminhos na mesma chamada, por exemplo:

```text
/roteiro:novo A=VIDEO_A.txt B=VIDEO_B.txt
```

O padrão é `CANON_VERIFIED`. Para preservar B sem correção externa, peça explicitamente `SOURCE_LOCKED`.

## 7. Retomar uma execução

```text
/roteiro:continuar
```

A máquina de estados reutiliza os checkpoints já aceitos em vez de refazer o pipeline inteiro.
