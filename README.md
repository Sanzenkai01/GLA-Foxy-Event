# GLA Foxy Event

GLA Foxy Event e um aplicativo desktop Windows com os modos Foxy Quiz e Foxy Memory. Dois icones na lateral esquerda alternam entre eles. A moldura transparente delimita somente a area capturada; os controles ficam fora da area monitorada.

## Download

[Baixar GLA Foxy Event para Windows](https://github.com/Sanzenkai01/GLA-Foxy-Event/releases/latest/download/GLA.Foxy.Event.exe)

O executavel inclui o Tesseract OCR e os idiomas `por`, `eng` e `spa`; nao e necessario instalar esses componentes separadamente.

## Requisitos

Para usar o executavel compilado:

- Windows 10 ou 11. O Tesseract OCR e os idiomas `por`, `eng` e `spa` ja estao incluidos.

Para executar pelo codigo-fonte ou compilar:

- Python 3.11+
- Tesseract OCR instalado na maquina de desenvolvimento. Os idiomas ja estao em `resources/tessdata`.

## Instalacao

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
python main.py
```

Tesseract normalmente fica em `C:\Program Files\Tesseract-OCR\tesseract.exe`. Tambem pode ser configurado pela variavel `TESSERACT_CMD`.

## Foxy Quiz

1. Clique no icone de raposa na lateral esquerda. Arraste a moldura para mover ou suas bordas/alcas para redimensionar; arraste a barra ou um botao para mover o aplicativo. A moldura do Quiz e salva separadamente da moldura do Memory.
2. Clique em **Verificar** (ou pressione F6).
3. O resultado aparece na barra inferior como **VERDADEIRO**, **FALSO** ou **NÃO REGISTRADO**. O texto sem correspondencia registrada aparece como NÃO REGISTRADO; o texto OCR nao e exibido sobre a captura.
4. Clique em **Fechar** para sair.

## Foxy Memory

1. Clique no icone de morango na lateral esquerda. A moldura do modo Memory e independente da moldura do Quiz; arraste a barra para posicionar e use as bordas para redimensionar.
2. Ajuste a moldura para incluir o tabuleiro 4x3. Pode capturar somente o tabuleiro ou a tela inteira; o aplicativo localiza a grade dentro da captura e acompanha seu movimento. As linhas-guia ciano mostram a area encontrada. A captura e transparente a cliques no tabuleiro e a borda continua disponivel para ajustes.
3. Mantenha a grade visivel e clique em **Resetar** para comecar. O aplicativo combina as cores das casas com os templates de `data/images` para reconhecer as frutas, mostrar cada resultado e marcar os registros com bordas da cor de fundo correspondente, mesmo quando parte da grade fica obstruida.
4. As marcas permanecem ate clicar em **Resetar**. O reset limpa o historico e inicia um novo registro, incluindo as frutas que ja estiverem visiveis. A primeira fruta detectada em cada casa e marcada imediatamente; aparicoes posteriores na mesma casa nao substituem a primeira.

A base e preparada em memoria para acelerar verificacoes repetidas e recarregada apos uma atualizacao. Quando uma afirmacao muito semelhante troca um fato da resposta oficial, como Brasil por Argentina, ela e classificada como **FALSO**.

No modo Foxy Quiz, F6 continua capturando e verificando a afirmacao.

## Database

A database oficial e importada diretamente da pagina:
`https://wiki.gla.com.br/Foxy_Quiz_Answers`

A importacao usa o container JSON estruturado da propria pagina por meio da API MediaWiki. Nenhuma resposta e calculada ou criada manualmente. Uma importacao incompleta ou com falha nao substitui a database local valida.

## Testes

```powershell
pytest -q
```

## Gerar executavel

```powershell
python -m PyInstaller --noconfirm --distpath .\dist --workpath .\build '.\GLA Foxy Event.spec'
```

O resultado e um unico arquivo: `dist\GLA Foxy Event.exe`, com o icone de `data\icon.png` convertido para ICO e aplicado ao executavel e a janela. Para compilar, instale o Tesseract na maquina de desenvolvimento; por padrao, o spec usa `C:\Program Files\Tesseract-OCR\tesseract.exe`. Se estiver em outro local, defina `TESSERACT_BUILD_EXE` com o caminho completo para `tesseract.exe`. O executavel inclui o motor, as DLLs necessarias e os idiomas `por`, `eng` e `spa`, portanto os jogadores nao precisam instalar o Tesseract.
O banco, historico e preferencias continuam em `%LOCALAPPDATA%\ScreenCheck` para preservar os dados de instalacoes anteriores, e nao devem ser empacotados junto com o executavel.

## Limitacoes

- Capturas convencionais podem ser bloqueadas por fullscreen exclusivo, anti-cheat ou protecao do aplicativo.
- A moldura usa uma sobreposicao visual transparente e nao injeta codigo em outros processos.
- Captura em modo janela e borderless oferece maior compatibilidade.
