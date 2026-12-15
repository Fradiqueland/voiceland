# Voiceland 1.2.23

[← Página inicial](../README.md) · [Transferências](https://github.com/Fradiqueland/voiceland/releases/latest) · [Manual ilustrado em 10 idiomas](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Tutorial.pdf)

Aplicação de ambiente de trabalho para traduzir ficheiros e gravações. Criado por Antonio Fradique. A janela usa Qt. A análise, a tradução, a distinção dos intervenientes e a síntese correm no computador, com processamento local.

No menu lateral, abre **Outras versões** e escolhe Linux, Windows Portable, Mac Universal ou Windows. A ligação abre no navegador predefinido.

## Reprodução, tema e leitura de números

Clica ou arrasta o marcador da barra para avançar e recuar, mesmo em pausa. Com a barra selecionada, as setas deslocam a reprodução cinco segundos. No modo SRT, desativa **Saltar intervalos** se quiseres ouvir também as pausas. Durante uma gravação ou processamento a barra só indica o progresso.

O botão da lua ou do sol ao lado do logótipo muda entre o tema claro e o escuro. A escolha fica guardada nesta instalação. Ao importar legendas, usa **Ver opções de legendas e áudio** para escolher o passo seguinte.

A aplicação escreve os números por extenso apenas para a voz. Preserva os algarismos no editor, nos tempos e nos ficheiros exportados. Em português, por exemplo, 1.2.22 lê-se “um ponto dois ponto vinte e dois”. A leitura tem em conta o idioma e o contexto de versão. Em datas, códigos, abreviaturas e outros casos ambíguos, escreve por extenso a leitura pretendida. O bengali aparece como BD nos menus e no nome sugerido para os ficheiros. O código interno do modelo continua a ser bn.

## Instalar

Reserva pelo menos 10 GB livres. Para síntese de alta fidelidade recomenda-se 16 GB de RAM ou mais. A primeira instalação requer internet para descarregar o Python privado, as bibliotecas e os modelos de IA (cerca de 6 GB de modelos instalados). O arranque normal de Voiceland.exe abre diretamente a janela da aplicação. O instalador mostra o progresso numa consola. Deixa-a aberta até terminar. Se a ligação falhar, volta a executar o instalador. Os modelos já descarregados são reutilizados. As bibliotecas são procuradas no PyPI e os modelos no Hugging Face, Argos e GitHub.

* **Windows 10/11 x64** — descarrega o [instalador em ZIP](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Windows-x64-Setup.zip), extrai o ficheiro e abre `Voiceland-Windows-x64-Setup.exe`. O programa cria atalhos no ambiente de trabalho e no menu Iniciar e instala os componentes na pasta local do utilizador. É necessário o curl fornecido com as versões modernas do Windows. Se o sistema indicar que falta uma DLL do Microsoft Visual C++, instala o [runtime oficial x64](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist).
* **Windows portátil x64** — extrai o ZIP completo para uma pasta curta com permissão de escrita e abre Voiceland.exe. Não executes a partir do ZIP. Leva a pasta completa, incluindo Data, ao mudares de computador. O programa usa o seu próprio Python, sem registo ou instalação global. A configuração inicial requer ligação à internet.
* **Linux x86-64** — extrai o ficheiro tar.gz e executa ./Voiceland.sh num terminal gráfico. Requer glibc 2.34 ou posterior, curl, uma sessão gráfica e bibliotecas Qt para X11 ou Wayland. Em Debian/Ubuntu, se o módulo xcb não carregar, verifica libxcb-cursor0, libxkbcommon-x11-0 e libgl1. Os dados ficam em ~/.local/share/Voiceland ou dentro de XDG_DATA_HOME.
* **macOS 14 ou posterior** — usa o ZIP Universal, compatível com Intel e Apple Silicon. Extrai o ZIP, move Voiceland.app para Aplicações e abre a aplicação. A preparação abre o Terminal. Os dados ficam em ~/Library/Application Support/Voiceland. Para gravação, permite o acesso ao microfone quando o sistema pedir.

Os pacotes não têm assinatura comercial nem notarização da Apple. Os sistemas podem mostrar avisos ou bloquear a abertura. Verifica a origem e os resumos SHA-256 antes de instalar. Não desatives as proteções do sistema.

## Atualizar

A partir da versão 1.2.23, a Voiceland consulta o GitHub ao abrir e de seis em seis horas enquanto estiver aberta. Se ainda usas a 1.2.22 ou anterior, instala primeiro a nova versão. No Windows Portable, fecha a aplicação e extrai o ZIP sobre a pasta atual, mantendo a pasta Data.

Quando aparecer uma nova versão, clica em **Atualizar Voiceland**. A barra acompanha a transferência e a validação. Guarda o trabalho antes de escolher **Reiniciar agora**. Podes também reabrir a aplicação mais tarde. A atualização mantém os modelos, as definições e as vozes clonadas. Se escolheres **Mais tarde**, o aviso volta no próximo arranque. A atualização da aplicação tem prioridade sobre o aviso de componentes.

Ao abrir a aplicação, manualmente ou no arranque do sistema, a Voiceland procura em segundo plano novas versões compatíveis das bibliotecas privadas. A consulta utiliza o PyPI e não envia os teus ficheiros. Podes ignorar o aviso com **Mais tarde**. Para instalar, consulta a lista de versões, clica em **Atualizar** e reabre a aplicação quando terminar. O aviso volta no próximo arranque se adiares a atualização. A abertura sem internet continua disponível após a primeira configuração. A aplicação não ativa o arranque automático do Windows.

Durante a instalação ou reinstalação, a aplicação compara as bibliotecas privadas com as versões mais recentes compatíveis com o sistema e os intervalos em requirements.txt. Quando encontra diferenças, mostra os nomes e as versões antes de instalar, grava updates.txt na pasta de dados e testa as importações antes de ativar a nova pasta. Não altera o Python, o Electron nem outros componentes globais. O Python privado e o utilitário uv têm versões fixadas no pacote.

Podes repetir a verificação com a aplicação fechada. No Windows, executa Update.cmd na pasta da aplicação. No Linux, executa ./Voiceland.sh --install. No Mac, abre o conteúdo de Voiceland.app e executa Contents/Resources/Update.command. Para uma instalação Windows normal, podes também voltar a abrir o instalador.

## Criar áudio sem tempos

1. Na janela inicial, clica em **Texto para voz** (**Text to speech** em inglês) e escreve ou cola o texto. Para usar um ficheiro, clica em **Abrir ficheiro** ou arrasta um ficheiro .txt para a janela. Recomenda-se UTF-8. Os textos colados ficam na memória durante a sessão. Os ficheiros importados são copiados para a pasta de importações.
2. Escolhe **Ler sem traduzir** e o idioma em que o texto está escrito. Se preferires uma tradução, indica também o idioma de origem. Abre **Escolher voz** para ouvir demonstrações no idioma selecionado ou escolher um perfil em **As minhas vozes**. Confirma com **Usar voz**. Ao lado do botão podes escolher **Modo rápido** para testar o texto ou **Alta fidelidade** para aproximar a voz da referência. O botão direito no texto abre o menu de edição no idioma da aplicação.
3. Clica em **Rever texto**. A aplicação divide o texto em falas. Se pediste uma tradução, abre **Editar vozes e tempos** no ecrã de opções para aceder ao editor. Podes corrigir cada frase e escolher uma voz. Para um diálogo, adiciona pessoas e atribui as falas a cada uma.
4. Clica em **Gerar áudio**. A Voiceland respeita o ritmo natural de cada voz e acrescenta pequenas pausas. A duração do áudio define os tempos de cada fala. Se alterares o texto ou a voz, gera o áudio novamente.
5. Usa **Guardar WAV** para exportar a narração estéreo de 48 kHz e 24 bits. Para guardar também as legendas, escolhe SRT no menu de texto e guarda o ficheiro na janela de transcrição. A importação de ficheiros .srt continua a usar os tempos do original.

Enquanto o projeto está aberto, a Voiceland reutiliza em memória até 96 MiB de falas recentes. Podes ouvir uma fala e depois gerar o áudio completo, corrigir uma frase ou alterar o tom e a velocidade sem voltar a sintetizar as falas que continuam em memória. Mudar a voz, o idioma ou o modo de qualidade exige nova síntese para essa combinação. A memória das falas é libertada quando sais do projeto, atualizas os perfis ou fechas a aplicação. Os ficheiros guardados permanecem nas respetivas pastas.

## Gravar com um microfone

Clica em **Gravar**, escolhe uma entrada de áudio e confirma em **Gravar**. A gravação começa apenas depois desta confirmação. Usa **Pausa** para suspender a captação e **Retomar** para continuar a mesma gravação. O contador só avança enquanto gravas. Podes repetir a pausa quantas vezes quiseres. O ficheiro junta os trechos sem inserir silêncio. Para terminar, clica em **Parar**, mesmo durante uma pausa. Na clonagem, só o áudio gravado conta para o limite de 30 segundos da amostra.

Se não houver entradas, liga um microfone e usa **Voltar a procurar**. No Windows, verifica **Definições de som** (Entrada) e **Acesso ao microfone** (aplicações de ambiente de trabalho). Uma saída de auscultadores ou de colunas não serve como microfone. Se a entrada deixar de enviar áudio, a aplicação para e conserva a parte válida da gravação.

Para guardar a **gravação original**, depois de parar clica em **Guardar WAV** junto a **Ouvir** no ecrã inicial. O original só fica no disco se o guardares. No editor, **Guardar WAV** exporta o áudio sintetizado.

## Clonar uma voz

1. Clica em **Clonar voz**. Escolhe **Abrir ficheiro**, **Usar áudio aberto** ou **Gravar**. A gravação deste painel termina ao fim de 30 segundos. O projeto aberto fica intacto.
2. Usa 10 a 30 segundos de fala clara de uma única pessoa, sem música, eco ou outras vozes. A aplicação requer pelo menos 3 segundos de fala detetada. Para ficheiros maiores usa os primeiros 30 segundos de fala. Aceita os mesmos formatos de áudio e vídeo da janela principal, sem limite fixo de duração ou de tamanho em MB.
3. Dá um nome à voz, confirma que é tua ou tens permissão para a clonar e clica em **Criar voz**. A instalação tenta obter os modelos OpenVoice V2 (cerca de 161 MB) do Hugging Face e verifica a sua integridade. Se necessário, a aplicação tenta novamente na primeira utilização. O áudio da amostra não é enviado. Depois podes usar a funcionalidade offline.
4. Ouve uma frase de teste em **As minhas vozes**. O idioma da pré-escuta é o idioma de destino. Em **Editar áudio e texto**, escolhe o perfil marcado com uma estrela para cada pessoa, gera o áudio e guarda o WAV. Funciona com legendas SRT e com traduções de áudio ou vídeo.
5. O perfil é uma aproximação do timbre aplicada a uma voz sintetizada. O sotaque, o ritmo e a expressão podem diferir do original. Identifica o áudio como sintético quando o partilhares.

Para usar **Alta fidelidade** em novos perfis, ativa a opção de guardar até 10 segundos de áudio. Essa passagem fica guardada no perfil local até o apagares. Sem esta opção, a aplicação conserva apenas o timbre e usa o OpenVoice. Os perfis antigos continuam disponíveis no modo rápido. Para passarem a usar a nova síntese, cria um perfil com a gravação original e ativa a opção.

Os perfis de voz são dados pessoais. As duas instalações usam ficheiros JSON locais em Música → Voiceland → Vozes clonadas. Se autorizaste guardar um excerto para alta fidelidade, também faz parte do perfil. Os perfis anteriores são copiados de Data/voice-profiles. Evita partilhar estas pastas ou sincronizá-las com serviços externos. Por predefinição, a gravação de referência feita diretamente no painel é temporária. Os ficheiros externos abertos no painel são copiados para a pasta de importações. Usa **Apagar voz** para remover um perfil. Os WAV já exportados permanecem no disco.

## Criar áudio a partir de legendas

1. Abre ou arrasta um ficheiro SRT com até 2 MB e 550 caracteres por legenda. A duração e o número de legendas não têm limite fixo. Usa de preferência UTF-8. Cada bloco pode começar por um nome como “Ana:” ou “[Rui]” para distinguir até 55 pessoas.
2. Escolhe **Ler sem traduzir** e indica o idioma do texto no seletor de destino. Para traduzir o SRT, escolhe os dois idiomas.
3. Depois de processar o ficheiro, clica em **Gerar e ouvir** ou em **Ouvir tradução**. Para ajustar o texto, as vozes ou o tempo de uma fala, usa **Editar vozes e tempos**. Regressa a **Opções** para **Guardar áudio**. A duração é determinada pelo fim da última legenda.

## Escolher uma voz

1. Clica em **Escolher voz**. A biblioteca de origem tem dez vozes femininas e dez masculinas. Com os pacotes pessoais adicionais, o seletor pode apresentar até 25 de cada grupo. O separador **Vozes clássicas** reúne Sara, Dii, Dora, Nicole, Lily, George, Tugão, Alex, Omega e Onyx. Em **Vozes de personagem** podes experimentar Luna e Leo (infantis), Amélia e Artur (seniores), Vera e Bruno (graves), Íris e Tomás (agudas), Clara (suave) e Hugo (quente). As idades descrevem o efeito pretendido em vozes sintéticas. O botão **Demo** reproduz a mesma frase para cada voz no idioma escolhido. Em português de Portugal, ouves «Olá! Podes usar a minha voz no Voiceland.» A frase aparece no topo do seletor. A primeira reprodução é sintetizada localmente e pode demorar. Uma barra animada e o tempo decorrido mostram que o trabalho continua. A reprodução começa assim que o áudio fica pronto. Se repetires a mesma demonstração, com o mesmo idioma e qualidade, a Voiceland reutiliza o resultado em memória. A aplicação guarda até 24 destas amostras durante a sessão. Os perfis pessoais clonados são sintetizados a cada pedido.
2. Seleciona o timbre, escolhe o idioma em **Traduzir para** e clica em **Usar voz**. Podes repetir a demonstração no novo idioma antes de confirmar. As vozes clonadas aparecem separadamente em **As minhas vozes**.
3. No editor, clica no nome da voz de cada pessoa para a alterar. Para português, escolhe **Português de Portugal (PT-PT)** ou **Português do Brasil (PT-BR)** na saída. A escolha aplica-se às demonstrações, à leitura de texto e de legendas e à dobragem de áudio e vídeo. A origem **Português (PT)** é comum. As duas variantes partilham a transcrição e a tradução de texto. A mudança de sotaque preserva o texto introduzido. A pronúncia, o sotaque e a semelhança do timbre podem variar quando mudas o idioma.

4. A Voiceland usa os modelos locais Piper e Kokoro nas vozes de origem. Nos pares sem um modelo nativo correspondente, o OpenVoice aplica uma referência de timbre sintético à voz no idioma escolhido.

### Alta fidelidade

**A velocidade depende da placa gráfica, do processador e da qualidade escolhida.** O comprimento das falas e o número de intervenientes também influenciam o tempo total. A primeira geração carrega os modelos e pode demorar mais.

No menu lateral, **Alta fidelidade** indica se o descodificador de voz do Chatterbox usa o CPU ou a GPU. A Voiceland procura CUDA em computadores NVIDIA com Windows ou Linux, DirectML em placas compatíveis com Windows e Core ML nos Mac Apple Silicon. O modo rápido e etapas como a análise do áudio, a tradução e a preparação das vozes continuam no processador.

Durante a instalação, a aplicação tenta preparar os componentes compatíveis numa pasta privada. Em NVIDIA a transferência pode ultrapassar 1 GB. Reserva espaço adicional para cada cópia. O programa mantém os controladores do sistema intactos. Se faltar algum componente, podes usar **Instalar** no menu de alta fidelidade. O CPU continua disponível mesmo sem ligação à internet.

A versão instalada e a portátil guardam em separado a escolha de processamento. A mudança aplica-se à próxima geração em alta fidelidade. O áudio já gerado continua disponível.

- **Automático (recomendado)** usa a GPU se passar as verificações de qualidade e reduzir em pelo menos 10% o tempo de descodificação.
- **CPU · Processador** liberta a placa gráfica e evita o teste automático.
- **GPU · Placa gráfica** permite usar uma placa compatível mesmo quando o CPU ganhou a comparação. Antes da primeira utilização, a aplicação verifica a duração, a amplitude e a evolução do volume do áudio.

Usa **Testar** para comparar os tempos de descodificação do mesmo trecho de demonstração após o aquecimento. A comparação mantém a tua escolha e guarda o resultado localmente. Os tempos medidos dizem respeito apenas à descodificação. A duração total depende também do texto, da voz e do processador. O teste não envia ficheiros, texto ou vozes para servidores.

Se a GPU falhar durante a geração, a Voiceland avisa e repete essa etapa no CPU com a mesma voz e o mesmo modo de qualidade. Usa **Testar** para tentar de novo. Se voltares a abrir a aplicação depois de uma falha, o primeiro trabalho em alta fidelidade volta a testar a placa, exceto quando escolhes CPU.

Durante a geração, a barra avança da esquerda para a direita. A percentagem mede o trabalho concluído e inclui etapas dentro de cada fala de alta fidelidade. Quando ainda não há um total conhecido, um indicador percorre a barra para a direita e o relógio mostra o tempo decorrido.

Em **Escolher voz**, ativa **Alta fidelidade**. A definição aplica-se a todas as pessoas do projeto. Funciona nas 13 opções de saída dos 12 idiomas de áudio, incluindo as duas variantes de português. A primeira geração pode demorar dezenas de segundos por frase em CPU. Se faltar o modelo Chatterbox, executa a atualização com ligação à internet para descarregar cerca de 1,56 GB. Para uma pré-escuta mais rápida, desativa a opção.

* Em PT-PT, bengali e indonésio, o motor local pronuncia o texto e o Chatterbox converte essa fala para o timbre escolhido. Em português de Portugal usa-se a leitura europeia da Dii. A conversão processa falas longas em trechos sobrepostos com transições suaves.
* Em inglês, português do Brasil, espanhol, francês, hindi, árabe, chinês, russo, alemão e italiano, o Chatterbox sintetiza diretamente a partir do texto e do áudio de referência. O modelo direto usa um único código de português e pode variar no sotaque. O modo rápido de PT-BR usa as bases brasileiras do Kokoro.
* As vozes de origem usam uma amostra sintetizada no próprio computador. Os pacotes pessoais usam as referências privadas. Para alta fidelidade num perfil clonado, ativa a opção de guardar uma amostra durante a criação do perfil. Os perfis guardados apenas com o timbre usam OpenVoice. A pronúncia, a expressão e a semelhança com o original variam com o modelo e a referência. Revê nomes, números e datas.

Ao fechar, a Voiceland liberta a memória das demonstrações e remove os ficheiros de demonstração de versões anteriores em Data/cache/voice-previews. A limpeza das demonstrações preserva as definições, os perfis de voz e os modelos. Na sessão seguinte, a aplicação volta a gerar cada demo quando a pedires.

### Pacotes pessoais de vozes

As duas versões do Windows usam a mesma biblioteca em Música → Voiceland → Vozes clonadas. Os pacotes na pasta anterior, Ficheiros importados, continuam a funcionar. Com a aplicação fechada, coloca em Vozes clonadas o pacote **Voiceland-M.zip** ou **Voiceland-F.zip** sem o descompactar. Cada pacote válido substitui dez opções do género correspondente no próximo arranque. Move o ZIP para fora dessa pasta e volta a abrir a aplicação para recuperar as vozes de origem. O instalador geral não contém os teus MP3.

Os pacotes opcionais **Voiceland-M-Extra.zip** e **Voiceland-F-Extra.zip** acrescentam vozes sem substituir as anteriores. A biblioteca suporta ainda um segundo suplemento por grupo, com o sufixo **-Extra2.zip**. O total dos suplementos de cada grupo pode chegar a 15 vozes. Os suplementos aparecem em novos separadores com os botões de demonstração habituais. Mantém estes pacotes ZIP privados. Os programas de instalação não incluem as amostras pessoais.

O pacote opcional **Voiceland-Child.zip** acrescenta cinco timbres de personagem no separador **Infantil**, sem divisão por género. A biblioteca completa passa a ter 55 vozes. Ouve a demonstração de cada timbre antes de o escolher. Os nomes do separador são nomes de apresentação.

No seletor, **Demo** reproduz a frase sintetizada. Os ficheiros MP3 dos pacotes servem apenas de referência para a síntese local e os nomes dos ficheiros ficam ocultos. A demonstração mantém a seleção atual. Clica no nome e em **Usar voz** para confirmar. Usa apenas vozes que tenhas autorização para utilizar.


## Traduzir

1. Escolhe o idioma do menu no canto superior. A primeira utilização começa em inglês. O idioma do menu e o idioma da tradução são independentes.
2. Escolhe o idioma de origem ou a deteção automática. Seleciona o destino. A interface tem dez idiomas e o áudio também suporta alemão e italiano.
3. Abre ou arrasta um MP3, WAV, MP4, M4A, OGG, FLAC ou WebM. Podes usar o microfone ou o exemplo incluído. A leitura é feita por blocos, sem limite fixo de duração ou de tamanho em MB. A gravação normal continua até clicares em **Parar** ou a entrada de som ser interrompida. Projetos longos exigem mais memória, espaço temporário e tempo de processamento. O formato WAV clássico suporta até 4 GiB por ficheiro. Nos vídeos é utilizada a primeira faixa de áudio. Quando a duração do vídeo é conhecida, o som traduzido inclui o silêncio antes e depois da faixa.
4. Clica em **Traduzir áudio**. Quando a tradução estiver pronta, escolhe o que fazer a seguir.

* **Ouvir tradução** gera o áudio e inicia a reprodução. O mesmo botão permite pausar e retomar.
* **Guardar áudio** pede o destino do WAV. Se for preciso, gera o áudio antes de o guardar. Cancelar a escolha do destino evita iniciar a síntese.
* **Ver texto sem tempos** mostra apenas as falas traduzidas, que podes copiar ou guardar.
* **Ver SRT com tempos** apresenta as legendas. Clica num tempo para ouvir a partir desse ponto.
* **Editar vozes e tempos** abre o editor. Usa um duplo clique para corrigir o texto ou os tempos, ou seleciona uma voz para cada pessoa. Podes também ajustar a velocidade e o tom. Clica em **Opções** para voltar às seis ações com as tuas alterações.
* **Exportar texto** permite guardar diretamente um ficheiro TXT, SRT, Markdown, PDF ou CSV.

A leitura do texto e a exportação de uma tradução com tempos de origem dispensam a geração do áudio. Se traduziste texto sem tempos, a Voiceland gera a narração para calcular os tempos quando pedes um formato que precise deles. O WAV é reutilizado até alterares o projeto.

Guarda o áudio e os ficheiros de texto que queiras manter antes de clicar em **Voltar** no ecrã de opções ou fechar a janela. A exportação contém apenas a fala sintetizada. O vídeo, a música e os sons de fundo não são exportados. A velocidade é ajustada ao intervalo e pode ser necessário encurtar o texto. Com ruído ou sobreposição, a transcrição e a separação de vozes podem exigir correções. Pares sem inglês passam pelo inglês.

## Acompanhar o progresso

A barra aparece durante a importação, a análise, a associação de vozes, a síntese e a gravação dos ficheiros. Também aparece no seletor de vozes, na clonagem e na janela das legendas. Durante a reprodução acompanha a posição no áudio e, se saltares para outra legenda, acompanha o salto.

A percentagem refere-se à etapa indicada. Durante a transcrição, a contagem mostra os segundos já percorridos no áudio original. Durante a dobragem, mostra quantas falas estão prontas. Uma fala longa pode demorar mais do que várias falas curtas. O relógio indica o tempo decorrido desde o início da tarefa. Quando o motor não comunica um total, a barra mantém-se em movimento até chegar à etapa seguinte.

## Atribuição automática em conversas e filmes

Ao abrir uma gravação ou um vídeo com uma biblioteca pessoal, podes deixar **Associar vozes por timbre nas conversas** ativo. A aplicação agrupa as falas por interveniente e compara pequenos trechos com as vozes disponíveis no computador. Procura timbres e registos semelhantes e mantém a mesma escolha quando a pessoa volta a falar. A referência mais próxima indica em qual dos três grupos procurar uma voz. Os grupos são feminino, masculino e infantil. O grupo infantil usa apenas a semelhança acústica e reúne timbres de personagem. Uma voz aguda adulta pode soar semelhante. Revê a sugestão no editor. A sexta personagem deste grupo recebe o timbre infantil menos usado. As legendas sem áudio permitem a escolha manual do timbre infantil. Dentro desse grupo, atribui vozes distintas até esgotar as opções. A partir daí só reutiliza a voz com menos tempo de fala no mesmo grupo, mesmo que ainda existam vozes livres no outro. Por exemplo, com 25 vozes femininas e 25 masculinas, a 26.ª personagem com timbre feminino recebe a voz feminina menos utilizada. Se o timbre não permitir escolher um grupo e não houver vozes livres, o botão **Escolher voz** fica disponível para essa pessoa. Escolhe uma voz antes de gerar o áudio.

Conta todas as falas das personagens já atribuídas, incluindo o regresso em cenas posteriores. Em caso de empate, prefere menos intervenções e, por fim, o timbre mais próximo. Recalcula o total após cada atribuição e recomeça a contagem em cada projeto. A associação não cria perfis dos intervenientes. As características das referências são guardadas na memória até ao fecho da aplicação.

Se escolheres uma voz manualmente, a primeira pessoa recebe essa voz. Para voltar a incluir a primeira pessoa na escolha automática, desmarca e volta a marcar a opção. Se desativares a associação, a deteção de intervenientes mantém-se e as vozes são distribuídas pela ordem da biblioteca. Nos ficheiros SRT, a aplicação usa os nomes indicados nas legendas, uma vez que não há áudio para comparar.

Antes de gerar, revê as falas com música, ruído, pessoas a falar ao mesmo tempo ou mudanças de cena. No editor, muda o número da pessoa numa fala para corrigir a atribuição. Clica no nome da voz para alterar o timbre em todas as falas dessa pessoa. Podes adicionar manualmente até 55 pessoas. A classificação descreve as vozes disponíveis. Não confirma o género, a idade ou a identidade de quem fala.

Para um filme de duas horas, um WAV estéreo de 48 kHz e 24 bits ocupa cerca de 2,07 GB a 1×. Reserva também espaço para a cópia importada e a descodificação. Para prever o tempo de processamento, mede uma cena representativa com o idioma e o modo pretendidos. As falas são sintetizadas individualmente, incluindo quando a mesma voz é usada mais de uma vez.

## Pausar a reprodução

Clica em **Ouvir** para começar. O mesmo botão passa a **Pausa** e depois a **Retomar**. Podes assim continuar no mesmo ponto, sem voltar a sintetizar o áudio. Funciona nas gravações, nos ficheiros abertos, no áudio gerado, na clonagem e no leitor de legendas. No editor, usa **Parar** para voltar ao início.

## Ouvir e exportar o texto

Em **Editar áudio e texto**, escolhe um formato em **Texto ao gerar áudio**. Depois de clicares em **Gerar áudio**, abre-se a pré-visualização do formato escolhido. **Só áudio** mantém a pré-visualização fechada. **Ver texto** permite rever, copiar ou guardar o texto editado sem sintetizar de novo. O áudio é guardado separadamente em **Guardar WAV**.

* **Texto simples** contém só as falas, sem tempos.
* **Legendas** guarda os tempos e o texto em SRT. Clica num tempo para ouvir a partir dessa legenda. Na primeira vez, a Voiceland gera a voz se necessário. As setas permitem saltar de legenda sem parar a reprodução. **Saltar intervalos** omite as pausas entre legendas apenas na audição. Desmarca a opção para seguir a linha temporal original.
* **Markdown** e **PDF** incluem as pessoas e os tempos. **CSV** inclui ainda o texto original ao lado da tradução.

## Velocidade e tom

No editor, escolhe **Velocidade** e **Tom** para todo o projeto. Usa os botões − e + ou escreve os valores. Ouve uma fala no botão ▶ da linha e clica em **Gerar áudio** para aplicar os ajustes ao projeto. **Repor** recupera a velocidade normal e o tom de origem.

* **Velocidade** vai de 0,50× a 2,00× e mantém a altura da voz. A 1,25×, uma gravação de 10 segundos passa a durar 8 segundos. Para manter a sincronização com o vídeo original, usa 1,00×. No editor, os tempos da gravação ou do SRT permanecem os da fonte. A pré-visualização do texto e as exportações acompanham a velocidade escolhida.
* **Tom** vai de −12 a +12 semitons, com passos de meio semitom nos botões. Os valores negativos tornam a voz mais grave e os positivos tornam-na mais aguda, sem alterar a duração. Para resultados mais naturais começa por ajustar um ou dois semitons. Valores extremos podem introduzir distorção.

## Qualidade e sincronização

**Guardar WAV · HQ** exporta o resultado em PCM estéreo de 24 bits a 48 kHz. A síntese de base é mono, à frequência de cada modelo. A mistura aplica equalização, equilibra os volumes e cria um espaço estéreo discreto. Uma voz fica ao centro. Num diálogo, as pessoas têm posições ligeiramente diferentes. A conversão para 48 kHz não recupera pormenores ausentes na fonte.

A duração segue a gravação ou o ficheiro importado, arredondada à amostra mais próxima a 48 kHz. Em SRT, cada fala respeita a janela da legenda e o áudio termina no fim da última legenda. O ajuste do ritmo evita cortar a frase. Uma fala curta pode deixar uma pausa e uma fala demasiado longa pode exigir edição. Em gravações e vídeos os tempos de fala são estimados automaticamente. Revê-os no editor se precisares de ajustar o alinhamento de certas palavras.

Uma hora de saída ocupa cerca de 1,04 GB. O WAV clássico suporta até 4 GiB por ficheiro. Para durações superiores a cerca de 4 h 8 min, divide o projeto antes da geração.

## Pasta dos ficheiros

Para importar áudio, vídeo ou texto, usa **Abrir ficheiro** no ecrã inicial. O botão **Ficheiros guardados** abre **Música → Voiceland** no gestor de ficheiros para consultares e organizares as cópias locais. As versões instalada e portátil usam as mesmas três subpastas na conta atual. A aplicação escolhe os nomes pelo idioma do sistema operativo, com inglês como alternativa. Alterar o idioma do menu mantém as pastas existentes.

* **Ficheiros importados** (Uploads) contém cópias dos ficheiros externos abertos ou arrastados, incluindo as referências importadas no painel de clonagem. **Abrir ficheiro** começa aqui. A gravação original também é guardada aqui quando clicas em **Guardar WAV** no ecrã inicial.
* **Áudios gerados** (Generated audio) é o destino sugerido ao guardar o WAV do editor e os ficheiros de texto. Podes escolher outro destino. A aplicação sugere números quando os nomes já existem.

* **Vozes clonadas** (Cloned voices) guarda os perfis até escolheres **Apagar voz**. A seta ao lado de **Ficheiros guardados** dá acesso direto à pasta.

Ao fechar, as novas cópias temporárias das importações são apagadas se o original ainda existir e a cópia não tiver sido alterada. O áudio apenas gerado em memória é libertado. Por defeito, **Guardar** mantém os ficheiros. Para incluir os ficheiros antigos e as exportações, abre a seta junto de **Ficheiros guardados** e escolhe **Enviar ficheiros de trabalho para a Reciclagem ao sair**. Confirma uma vez por instalação. Guarda noutro local o que pretendes manter. Esta opção só afeta os formatos de trabalho diretamente nas duas primeiras pastas. Não percorre subpastas e ignora ZIP, perfis e atalhos. Se a Reciclagem não estiver disponível, esses ficheiros permanecem na pasta.

O conteúdo dos ficheiros não é enviado para serviços de tradução. Uma vez configurado, o processamento funciona offline. Os links do menu abrem o navegador do sistema apenas quando os selecionas. O [tutorial](https://raw.githubusercontent.com/Fradiqueland/voiceland/refs/heads/latest/Voiceland-Tutorial.pdf) também está disponível no GitHub.

## Componentes e licenças

* Tabelas de leitura de números com dados ICU 76. Consulta app/static/numerals-LICENSE.txt.

* [Qt for Python](https://doc.qt.io/qtforpython-6/), [miniaudio](https://github.com/irmen/pyminiaudio), [PyAV](https://pyav.org/) e [uv](https://github.com/astral-sh/uv). O uv 0.13.9 é incluído com as licenças MIT e Apache. Os restantes componentes são instalados separadamente.
* [Faster Whisper Small](https://huggingface.co/Systran/faster-whisper-small), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), segmentação pyannote 3.0 e 3D-Speaker CampPlus.
* [Argos Translate](https://github.com/argosopentech/argospm-index) e CTranslate2 com modelos OPUS-MT de Jörg Tiedemann e Santhosh Thottingal, OPUS-MT — Building open translation services for the World, EAMT 2020. Consulta o README de cada modelo instalado.
* [Chatterbox Multilingual](https://huggingface.co/onnx-community/chatterbox-multilingual-ONNX), © 2025 Resemble AI, licença MIT. Consulta app/static/Chatterbox-LICENSE.txt.
* [OpenVoice V2](https://github.com/myshell-ai/OpenVoice), © 2024 MyShell.ai, licença MIT. [Conversão ONNX](https://huggingface.co/Hinotsuba/OpenVoice-ONNX-v2) por Hinotsuba. A licença acompanha os modelos.
* [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) com pesos quantizados pelo projeto sherpa-onnx, Apache 2.0.
* [Piper](https://github.com/OHF-Voice/piper1-gpl), [Piper Voices](https://huggingface.co/rhasspy/piper-voices) e [Phoonnx Dii pt-PT](https://huggingface.co/Phoonnx/pipertts_pt-PT_dii). As vozes têm licenças próprias. Dii está sob CC BY-NC-ND 4.0. Antes de promover, distribuir ou usar comercialmente, revê as licenças e substitui modelos incompatíveis com o uso pretendido.
* DM Sans e Noto sob SIL Open Font License. Ícones das redes de [Simple Icons](https://simpleicons.org/) 11.15.0. As marcas pertencem aos respetivos titulares.

Para executar a partir do código em Python 3.12, instala as dependências de requirements.txt num ambiente virtual, executa python setup_models.py e depois python -m app. Para instalar os modelos de voz de referência no ambiente de desenvolvimento, usa `python -c "from app import engine, cloning, reference_models; cloning.install(engine.ROOT); reference_models.install(engine.ROOT)"`. Os testes de integração usam python -m unittest -v.
