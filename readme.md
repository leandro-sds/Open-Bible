# Open Bible

Add-on do **NVDA** para leitura da Bíblia Sagrada totalmente acessível.
Suporte a múltiplas versões em formato `.json`, com navegação por livro, capítulo e versículo, pesquisa, favoritos, anotações e muito mais.

[![Licença: GPL v2](https://img.shields.io/badge/Licença-GPL%20v2-blue.svg)](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html)

---

## Requisitos

- NVDA 2024.1 ou superior
- Windows 10 ou superior

---

## Instalação

1. Baixe o arquivo `.nvda-addon` na página de [releases](https://github.com/leandro-sds/Open_Bible/releases).
2. Abra o arquivo baixado; o NVDA solicitará confirmação de instalação.
3. Reinicie o NVDA se solicitado.
4. Pressione `Ctrl+Alt+B` para abrir o Open Bible.

O Open Bible já vem com 24 versões da Bíblia, revisadas: não é preciso baixar nada.

---

## Adicionar outras versões da Bíblia

Além das versões que já vêm com o Open Bible, você pode importar outras em formato `.json`:

1. Abra o Open Bible (`Ctrl+Alt+B`).
2. Pressione `Ctrl+G` para abrir o Gerenciador de Bíblias.
3. Clique em **Importar JSON** e selecione o arquivo.
4. A versão será carregada automaticamente.

O arquivo precisa ser uma lista de versículos, cada um com livro, capítulo, versículo e texto. Exemplos de nomes de arquivo: `01_ACF.json`, `02_NVI.json`.

---

## Navegação

A navegação segue a hierarquia: **Livros → Capítulos → Versículos**.

| Ação | Resultado |
|---|---|
| Setas | Mover entre itens da lista |
| Enter ou duplo clique | Abrir o item selecionado |
| Escape | Voltar ao nível anterior |
| Seta esquerda / direita | Capítulo anterior / próximo (e livro anterior/próximo nos extremos) |

Ao retornar ao índice de livros, um bip curto avisa que o próximo Escape fechará o programa.

---

## Recursos

- **Múltiplas versões:** 24 versões revisadas já incluídas; alterne entre elas com `Ctrl+T`.
- **Devocional do dia:** em parceria com a Rádio Maior Amor, o devocional do dia aparece na primeira vez que o Open Bible é aberto em cada dia (pode ser desligado no menu Exibição) e abre a qualquer hora com `Ctrl+D` ou pelo menu Arquivo.
- **Pesquisa:** busca por palavra ou frase em toda a Bíblia ou em um livro específico, com opção de palavra inteira e ignorar acentos (`Ctrl+P`).
- **Ir para referência:** navegue diretamente para qualquer referência bíblica, ex.: `Jo 3:16` (`Ctrl+R`).
- **Ir para número:** vá diretamente a um capítulo ou versículo pelo número (`F5`).
- **Favoritos:** adicione, liste e remova versículos favoritos, com paginação (`Ctrl+F` / `Ctrl+Shift+F`).
- **Anotações:** adicione notas a capítulos ou versículos específicos (`Ctrl+N`).
- **Copiar versículos:** copie o versículo atual, uma seleção múltipla ou resultados de busca (`Ctrl+C`).
- **Seleção múltipla:** marque vários versículos com Espaço e copie todos de uma vez.
- **Leitura contínua:** leitura automática sequencial do capítulo (`Ctrl+L`). Pausa e retoma a partir do versículo seguinte.
- **Comparar versões:** compare um versículo entre diferentes versões lado a lado (`Ctrl+Shift+C`).
- **Histórico de leitura:** marque capítulos como lidos e consulte o histórico (`Ctrl+M` / `Ctrl+Shift+M`).
- **Plano de leitura da Bíblia em 1 ano:** leia a Bíblia toda, de Gênesis a Apocalipse, em 365 dias, com 3 a 5 capítulos por dia (`Ctrl+Shift+P` ou menu Arquivo). Um popup mostra os 365 dias com a data de cada um, sem a quantidade de capítulos: abre, navega com as setas até o dia certo e mostra o detalhe dele na mesma tela, sem Enter; Enter numa leitura abre o capítulo. O Tab percorre: a linha do dia, o popup de dias, o botão de situação ("Em dia" se o leitor está em dia, ou "N dias perdidos" se está atrasado), a lista de leituras e o botão "Continuar". A situação conta só os dias que o leitor realmente leu: são os dias incompletos entre o dia em que o plano começou no complemento e o dia de hoje — o dia de hoje nunca conta como perdido, e dias anteriores ao começo do plano (lidos fora do complemento) não contam. Só olhar outro dia não muda onde o leitor está. Cada leitura mostra "incompleto" ou "concluído", conforme o capítulo já foi lido ou não. Na tela de um dia, só aparecem dois botões: o botão de situação e o "Continuar" (o botão "Ir para o dia do plano" não aparece nessa tela, e pular para outro dia só vai até ele para ver, sem mudar o dia atual do leitor); dentro de um capítulo do plano, os botões são "Próximo", "Capítulo anterior", "Copiar seleção" e "Adicionar nota", nesta ordem. O botão "Continuar" abre o primeiro capítulo ainda não lido do dia, e o botão "Próximo" vai para o próximo capítulo do dia. Ler um capítulo marca ele como lido automaticamente; no último capítulo do dia, o botão "Próximo" pergunta se conclui o dia, com as opções "Avançar para o dia seguinte" e "Concluir" — "Concluir" só confirma o dia como lido e fica nele, e só "Avançar" vai para o próximo dia. Na primeira vez, o programa pergunta em qual dia começar; depois de iniciado, abrir o Open Bible já mostra direto a tela do plano (o Esc volta para a lista de livros); para mudar de dia depois, use o popup ou o menu "Ir para o dia do plano" (o botão "Ir para o dia do plano" não aparece mais nessa tela — o popup faz o papel dele). O plano é o "Plano de Leitura da Bíblia em 1 Ano", de Mateus Eleutério. Na tela de detalhes da situação do plano há o botão "Lembrete": cada lembrete tem a sua própria caixa para ligar/desligar e a sua hora e o seu minuto em caixas de rolagem (setas para cima/baixo, sem precisar digitar; PageUp e PageDown avançam de 10 em 10, Home vai ao início e End vai ao fim) — o Open Bible avisa na hora com uma notificação do Windows e um anúncio do NVDA, só se o dia a ler for o dia de hoje e ainda não estiver concluído e só uma vez por dia em cada horário (e, se marcar "Repetir a cada 30 minutos" ou "Repetir a cada 60 minutos" — só uma das duas fica marcada — o aviso volta a cada 30 ou 60 minutos enquanto o dia não estiver concluído, para o caso de perder o primeiro aviso); se o computador estiver desligado ou o NVDA fechado na hora, o aviso não aparece. O botão "Lembrete" vem antes do "Restaurar plano para os padrões". As informações da tela de detalhes (nome do plano, dia e porcentagem, data de início e data do término) são lidas direto pelo NVDA ao abrir a tela. Abaixo delas, uma linha avisa: "Atenção: restaurar apaga todo o progresso do plano. Só faça se tiver certeza." Restaurar o plano não apaga os lembretes nem a repetição.
- **Versículo ao iniciar:** leitura automática de um favorito aleatório ao iniciar o NVDA (configurável em Exibição).
- **Tema escuro/claro:** alternância visual pelo menu Exibição.
- **Número dos versículos:** mostre ou esconda o número na frente de cada versículo, pelo menu Exibição.
- **Ajuste de fonte:** `Ctrl++` e `Ctrl+-`.
- **Backup e restauração:** salve e restaure configurações, favoritos, notas e histórico em ZIP (`Ctrl+B`).
- **Gerenciador de Bíblias:** importe, remova e defina a versão padrão (`Ctrl+G`).

---

## Atalhos

| Atalho | Função |
|---|---|
| `Ctrl+Alt+B` | Abrir o Open Bible |
| `Esc` | Voltar ao nível anterior / fechar |
| `Enter` | Abrir item / ouvir versículo |
| `Espaço` | Marcar/desmarcar versículo |
| `Ctrl+A` | Marcar todos os versículos |
| `Ctrl+Z` | Limpar seleção |
| `Ctrl+C` | Copiar versículo(s) |
| `Ctrl+E` | Editor de versículo (somente leitura) |
| `Ctrl+I` | Índice de livros |
| `Ctrl+L` | Iniciar/Parar leitura contínua |
| `Seta esquerda / direita` | Capítulo anterior / próximo |
| `Ctrl+Shift+C` | Comparar versículo entre versões |
| `PageUp / PageDown` | Página anterior / próxima (busca, favoritos, lidos) |
| `F5` | Ir para capítulo ou versículo por número |
| `F1` | Ajuda rápida com todos os atalhos |
| `Ctrl+P` | Pesquisar na Bíblia |
| `Ctrl+R` | Ir para referência (ex.: Jo 3:16) |
| `Ctrl+N` | Adicionar nota |
| `Ctrl+Del` | Remover nota selecionada |
| `Ctrl+F` | Adicionar favorito |
| `Ctrl+Shift+F` | Abrir lista de favoritos |
| `Ctrl+M` | Marcar/desmarcar capítulo como lido |
| `Ctrl+Shift+M` | Listar capítulos lidos |
| `Ctrl+Shift+P` | Plano de leitura da Bíblia em 1 ano |
| `Ctrl+T` | Alternar para a próxima versão (cíclico) |
| `Ctrl+G` | Gerenciar Bíblias |
| `Ctrl+B` | Backup e restauração |
| `Ctrl+D` | Devocional do dia |
| `Ctrl++` / `Ctrl+-` | Aumentar / diminuir fonte da área de leitura |
| `Alt+F4` | Fechar o Open Bible |

---

## Changelog

Veja o arquivo [changelog.md](changelog.md) para o histórico completo de alterações.

---

## Licença

Distribuído sob a [GNU General Public License v2.0](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html).

---

## Créditos

Desenvolvido por **Leandro Souza**.
GitHub: [github.com/leandro-sds/Open_Bible](https://github.com/leandro-sds/Open_Bible)
