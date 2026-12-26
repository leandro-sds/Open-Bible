# Changelog

Todas as mudanças notáveis neste projeto são documentadas neste arquivo.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/).

---

## [Não lançado]

### Adicionado

- **Plano de leitura da Bíblia em 1 ano** (`Ctrl+Shift+P` ou menu Arquivo): popup com os 365 dias do plano, cada um com a data, sem a quantidade de capítulos: abre, navega com as setas até o dia certo e mostra o detalhe dele na mesma tela, sem Enter; Enter numa leitura abre o capítulo. O Tab percorre: a linha do dia, o popup de dias, o botão de situação ("Em dia" se o leitor está em dia, ou "N dias perdidos" se está atrasado), a lista de leituras e o botão "Continuar". A situação conta só os dias que o leitor realmente leu: são os dias incompletos entre o dia em que o plano começou no complemento e o dia de hoje — o dia de hoje nunca conta como perdido, e dias anteriores ao começo do plano (lidos fora do complemento) não contam. Só olhar outro dia não muda onde o leitor está. O botão "Ir para o dia do plano" não aparece mais nessa tela — o popup faz o papel dele (o item de menu continua). Dentro de um capítulo do plano, os botões são "Próximo", "Capítulo anterior", "Copiar seleção" e "Adicionar nota", nesta ordem. Cada leitura mostra "incompleto" ou "concluído", conforme o capítulo já foi lido ou não. O botão "Continuar" abre o primeiro capítulo ainda não lido do dia, e o botão "Próximo" vai para o próximo capítulo do dia. Ler um capítulo marca ele como lido automaticamente; no último capítulo do dia, o botão "Próximo" pergunta se conclui o dia, com as opções "Avançar para o dia seguinte" e "Concluir". Na primeira vez, o programa pergunta em qual dia começar; depois de iniciado, abrir o Open Bible já mostra direto a tela do plano (o Esc volta para a lista de livros); para mudar de dia depois, use o popup ou o menu "Ir para o dia do plano". O plano é o "Plano de Leitura da Bíblia em 1 Ano", de Mateus Eleutério.

- **Lembrete do plano de leitura:** na tela de detalhes da situação do plano, o botão "Lembrete" configura até dois avisos por dia, cada um com a sua própria caixa para ligar/desligar e a sua hora e o seu minuto em caixas de rolagem (setas para cima/baixo, sem precisar digitar; PageUp e PageDown avançam de 10 em 10, Home vai ao início e End vai ao fim). Na hora, o Open Bible mostra uma notificação do Windows e anuncia no NVDA ("Hora da leitura de hoje — Dia N de 365"), só se o dia atual for o dia de hoje e ainda não estiver concluído e só uma vez por dia em cada horário; se o NVDA abrir depois da hora, avisa uma vez na carga. O botão "Lembrete" vem antes do "Restaurar plano para os padrões" na tela de detalhes. As informações dessa tela (nome do plano, dia e porcentagem, data de início e data do término) são lidas direto pelo NVDA ao abrir a tela. Abaixo delas, uma linha avisa: "Atenção: restaurar apaga todo o progresso do plano. Só faça se tiver certeza." Se marcar "Repetir a cada 30 minutos" ou "Repetir a cada 60 minutos" (só uma das duas fica marcada — marcar uma desmarca a outra), o aviso volta a cada 30 ou 60 minutos enquanto o dia não estiver concluído, para o caso de perder o primeiro aviso, e para quando o dia for concluído. Se o computador estiver desligado ou o NVDA fechado na hora, o aviso não aparece. Restaurar o plano não apaga os lembretes nem a repetição.

### Corrigido

- **Botão "Concluir" do dia do plano:** apertar só "Concluir" no diálogo do fim do dia avançava o dia atual para o próximo dia, igual ao "Avançar" — e o lembrete avisava de novo depois de reiniciar o NVDA, porque o dia seguinte ainda não estava lido. Agora "Concluir" só confirma o dia como lido e fica nele, com a lista no dia concluído; só "Avançar para o dia N+1" muda o dia atual para o próximo dia. O lembrete passa a olhar o dia efetivo (o dia atual, ou o próximo pendente quando o atual já foi concluído), então depois de concluir o dia ele não avisa mais por aquele dia, e o dia seguinte só é avisado na hora dele.

- **Diálogo "Ir para o dia do plano":** um dia válido fazia o diálogo abrir de novo sem parar (o `break` era código morto, depois do `continue`).

---

## [2026.12.23] — 2026-12-23

Traz para o complemento as novidades e correções da versão Windows.

### Adicionado

- **Devocional do dia**, em parceria com a Rádio Maior Amor. Aparece na primeira vez que o Open Bible é aberto em cada dia (opção "Mostrar devocional do dia ao abrir", no menu Exibição) e abre a qualquer hora com `Ctrl+D` ou pelo menu Arquivo. Na janela, cada seta para baixo lê um parágrafo inteiro; os botões são Ir para o versículo, Ler no site e Fechar. Depois de baixado, o devocional do dia abre mesmo sem internet.
- **Mostrar número dos versículos**, no menu Exibição: mostra ou esconde o número na frente de cada versículo.
- **Colabore com o desenvolvedor**, no menu Ajuda.
- **Duas Bíblias novas:** Almeida Revisada Imprensa Bíblica e Tradução do Novo Mundo (edição clássica). Agora são 24 versões.

### Alterado

- **Grande revisão das Bíblias:** versículos que faltavam foram completados; versículos cortados, grudados, fora de lugar ou com número errado foram corrigidos; e foram retirados títulos, referências, notas e sinais que tinham ficado no meio dos textos.
- **Almeida Corrigida Fiel:** agora com o texto verdadeiro da Almeida Corrigida Fiel. O texto que estava antes com esse nome continua no complemento com o nome certo, Almeida Revisada Imprensa Bíblica.
- **Botões do versículo primeiro no Tab:** saindo da lista com Tab, os primeiros botões são Copiar, Adicionar Nota e Remover Nota; depois vêm os do capítulo e os do livro.
- **Gerenciador de Bíblias sem o botão Baixar Bíblias**, que levava ao site antigo. As Bíblias já vêm com o complemento; continua sendo possível importar outras.

### Corrigido

- Favoritos, anotações e configurações agora são gravados de forma segura: não se perdem se o computador desligar no meio da gravação.
- Se a versão padrão da Bíblia não puder ser aberta, o Open Bible abre outra em vez de ficar com a lista vazia.
- Enter em capítulo marcado com Espaço não abria o capítulo.
- Importar um arquivo que não é Bíblia agora é recusado com uma explicação.
- Restaurar um backup com Bíblias danificadas não apaga mais a coleção atual.
- Busca sem acentos bem mais rápida a partir da segunda pesquisa.

---

## [2026.08.26] — 2026-08-26

Revisão geral trazendo a versão NVDA para o mesmo nível de recursos e
correções já presentes na versão Windows.

### Corrigido

- **Leitor de tela anunciava o botão errado ao entrar na área de leitura:** sem um rótulo próprio, o NVDA usava o nome do último botão criado antes dela como referência. Adicionado o rótulo "Leitura:".
- **Setas esquerda/direita sem bloqueio fora da lista de versículos:** em outras listas (livros, capítulos, busca...), essas setas aplicavam o comportamento padrão de navegação de coluna única do Windows, dando a impressão de estar "folheando" algo sem função real ali. Bloqueadas fora do contexto certo.
- **Botão "Marcar capítulo como lido" ficava habilitado nas telas de Busca e Favoritos:** sem sentido nesses contextos, já que não há um "capítulo atual" claro pra marcar. Corrigido.
- **Tema escuro/claro nunca era salvo:** o addon sempre reabria no tema escuro, ignorando a última escolha do usuário — bug presente em três pontos (inicialização, alternância pelo menu, e reaplicação após restaurar um backup). Corrigido com persistência de verdade no arquivo de configuração.
- **Diálogo "Continuar leitura" sem centralização:** faltava `CenterOnParent()`, o mesmo problema já identificado e corrigido antes na versão Windows.
- **Links desatualizados para o Google Drive:** trocados pela página oficial de Bíblias (openbible.com.br/windows/biblias).

### Adicionado

- **Bip discreto ao navegar por um capítulo já lido:** sinalização sutil (880 Hz, 15 ms) na lista de capítulos.
- **Backup e restauração agora incluem as Bíblias instaladas**, com opção de substituir a coleção inteira ao restaurar em vez de só somar arquivos por cima dos já existentes.
- **Duas opções novas no menu Exibição:** "Perguntar se deseja continuar a leitura ao abrir" e "Perguntar antes de fechar o Open Bible" — a lógica já existia internamente, mas não havia como o usuário alterar essas preferências.
- **Barra de status**, mostrando versão da Bíblia, livro/capítulo e versículo atual.
- **Formatação visual na área de leitura:** título do capítulo em destaque e números de versículo em negrito.
- **Pasta de Bíblias agora fica oculta no Explorer**, mesmo tratamento já aplicado na versão Windows.

### Alterado

- **Botões reorganizados em grupos visuais** (Navegação, Ações, Busca, Favoritos), com molduras que aparecem e somem conforme o contexto — mesma organização já usada na versão Windows.
- **Texto do "Sobre" reescrito**, com mais contexto sobre o propósito do programa.

---

## [2026.06.15] — 2026-06-15

### Corrigido

- **NVDA anunciava "Open" ao iniciar:** o campo de texto recebia `"Open Bible\n\nSelecione um livro."` e o NVDA lia o conteúdo ao focar. Texto removido.
- **`Ctrl+R` (Ir para referência) não funcionava:** erro de regex (`\\\\d+` em vez de `\\d+`) impedia qualquer referência de ser encontrada. Corrigido.
- **Janela "sem Bíblia" não era rastreada:** o frame era criado em variável local em vez de `self._frame`, impedindo reabertura e destruição corretas. Corrigido.
- **`_speakRandomFavorite` travava na inicialização:** chamada a `speech.speakMessage` sem proteção falhava se o NVDA ainda não estivesse pronto. Adicionado `try/except`.
- **Dispatch de timers impreciso:** comparação por identidade de objeto (`is`) substituída por comparação de ID, mais confiável no wxPython.
- **Frame destruído não era detectado:** `_iniciar_interface` só verificava `IsShown()`; se o frame tivesse sido destruído internamente, lançava exceção. Adicionado tratamento adequado com descarte e recriação.

### Alterado

- **Eliminado anúncio duplo de "painel":** o mecanismo de troca entre `ListCtrl` e `ListBox` (via `.Hide()/.Show()`) reorganizava o layout e fazia o NVDA perder o foco. Substituído por um único `ListBox` fixo.
- **"Selecione um livro" removido:** frase redundante eliminada da abertura e da navegação de volta para o índice. O NVDA já anuncia o título da janela e o foco na lista automaticamente. Mantida apenas na mensagem de troca de versão.
- **Delay de inicialização dinâmico:** o tempo de espera antes de anunciar "Selecione um livro" era fixo (800 ms). Agora é calculado pelo tamanho do nome da versão (`1200 ms + 60 ms/caractere`), evitando que o título da janela seja cortado.
- **Leitura contínua — início:** "Leitura contínua iniciada" e o primeiro versículo eram falados simultaneamente. Adicionado atraso de 700 ms antes do primeiro versículo.
- **Leitura contínua — pausa:** ao pausar, o verso em andamento continuava sendo falado. Adicionado `speech.cancelSpeech()` imediato, com "Leitura interrompida" após 150 ms.
- **Leitura contínua — retomada:** `CallLater` residual de sessões anteriores causava pulo de 1 ou 2 versículos ao retomar. Resolvido com sistema de token de sessão que invalida chamadas de sessões anteriores.
- **Leitura contínua — timing:** intervalo entre versículos ajustado para `400 ms base + 13 ms/caractere` (mínimo 800 ms, máximo 8 s), cobrindo melhor a velocidade real do NVDA.

### Adicionado

- **Bip ao retornar ao índice de livros:** ao pressionar Escape em capítulos, busca, favoritos ou lidos, um bip curto (440 Hz, 40 ms) avisa que o próximo Escape fechará o programa.

---

## [2026.05.01] — 2026-05-01

### Adicionado

- Compatibilidade com NVDA 2026.1.

---

## [2025.1.0] — 2025-01-01

- Versão inicial pública.
