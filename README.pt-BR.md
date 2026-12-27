# Traço Guia · Poses 3D para desenhar no Krita

[English](README.md) · **Português (Brasil)**

Monte uma pose ou uma cena com vários personagens em 3D. Escolha o ângulo da câmera, transforme a vista em uma guia e desenhe à mão em uma camada separada no Krita.

**[Baixar ZIP · v0.18.0](https://github.com/rafasr0/TracoGuia/raw/refs/heads/main/dist/TracoGuia-0.18.0.zip)** · [Instalar](#instalar) · [Primeira pose](#quatro-apoios)

![À esquerda, quatro manequins no editor 3D. À direita, os contornos da mesma cena como guia de desenho no Krita.](docs/pose-to-guide.pt-BR.png)

O plugin funciona offline e começa em inglês. No painel Traço Guia, abra **Guides → ⋯ → Português (Brasil)**. Para voltar ao inglês, escolha **Guias → ⋯ → English**. A troca é imediata e fica salva no perfil do Krita. [Veja o menu de idioma](docs/language.png).

Versão testada no Krita 5.3.5 com PyQt5 no Windows.

## Instalar

1. Baixe **TracoGuia-0.18.0.zip** pelo link acima e mantenha o arquivo compactado. O botão **Code → Download ZIP** do GitHub baixa o projeto inteiro, em um formato incompatível com o importador do Krita.
2. No Krita, escolha **Tools → Scripts → Import Python Plugin from File…** e selecione o ZIP. Habilite o plugin quando o Krita perguntar e reinicie o aplicativo.
3. Abra um desenho e use **Settings → Dockers → Traço Guia** ou **Tools → Scripts → Traço Guia — Open panel**.

Se o painel não aparecer, abra **Settings → Configure Krita → Python Plugin Manager**, marque **Traço Guia** e reinicie o Krita. O [manual do painel em HTML](tracoguia/Manual.html) acompanha o plugin.

## Começar pelo editor 3D

Abra **Guias → Novo estudo → Editar pose 3D**. Para desenhar sobre uma tela aberta, clique em **Usar tela**. Se já houver uma guia de corpo inteiro no documento, **Novo estudo** fica em **⋯**.

- Arraste um ponto com o botão esquerdo do mouse. Clique nele com o direito para fixar ou soltar. Arraste o fundo para girar a câmera.
- Na barra superior, escolha a pose inicial, o movimento e a vista. Na barra inferior, escolha uma articulação pelo nome ou use o cadeado.
- **Ferramentas** abre e fecha a lateral com a lista de manequins, **+ Adicionar** e as três abas abaixo.

| Aba | O que você pode fazer |
| --- | --- |
| **Pose** | Apoiar pés e mãos, salvar e aplicar poses. Abra **Ajustes da pose** para profundidade, colisões, espelhamento e reparo. |
| **Corpo** | Abrir **Meus manequins**, mudar o tipo de corpo e ajustar as proporções por região. |
| **Cena** | Posicionar, duplicar ou remover uma figura. Em **Câmera e exibição**, ajuste a vista de todas as figuras e esconda os pontos ou o chão. |

![Editor com a lateral aberta e o pulso esquerdo fixo.](docs/tools.pt-BR.png)

[Montar um chute](#como-montar-um-chute) · [Reutilizar uma pose](#usar-uma-pose-em-outro-personagem) · [Montar uma cena](#montar-uma-cena) · [Controles](#controles)

### Quatro vistas

Clique nos quatro quadrados ao lado de **Tela cheia** ou pressione **Q** com o foco na área do manequim. Para montar um chute, levante o tornozelo em **Frente**, ajuste o alcance da perna em **Perfil** e confira a direção do pé em **Topo**. Se dois pontos coincidirem, escolha a articulação pelo nome na barra inferior antes de arrastar.

![O mesmo tornozelo selecionado nas quatro vistas de um chute.](docs/quad.pt-BR.png)

- **Câmera** mostra a perspectiva que vai para a guia do Krita. Arraste o fundo para girá-la. As outras três vistas usam projeção paralela e mantêm o ângulo.
- Use a roda do mouse para aproximar e o botão do meio para deslocar cada vista. Nas vistas fixas, também dá para arrastar o fundo com o botão esquerdo. Dê dois cliques no fundo para reenquadrar. Esses ajustes ficam só no editor.
- Em cenas com mais figuras, arraste o corpo entre os pontos para mover o manequim inteiro. Nas três vistas fixas, o movimento segue os dois eixos visíveis. Durante o arraste, o editor simplifica os volumes e destaca a figura em movimento. Ao soltar, os detalhes voltam automaticamente.

Pressione **Q** novamente para voltar à vista única.

### Quatro apoios

Na barra superior, troque **Articulado** por **Realista**. Selecione **Pose inicial → Quatro apoios** para começar com as duas mãos e os dois joelhos no chão. O editor usa as medidas do personagem e seleciona o tórax. Puxe o ponto laranja para baixo e observe os cotovelos dobrarem.

Arraste o fundo para escolher o ângulo, clique em **Aplicar pose** e desenhe na camada **Meu traço**. Clique no olho ao lado de **Opacidade** para ver o desenho sozinho. Salve em **.kra** para voltar a editar a pose.

![Quatro apoios com as palmas e os joelhos no chão no modo Realista](docs/editor.pt-BR.png)

Para construir o gesto aos poucos, comece em **Pose inicial → De joelhos**.

1. Use **Escolher vista → Perfil** e arraste a **cintura** ou o **tórax** para baixo. A inclinação se distribui entre o quadril e a coluna. Para sentar um pouco mais sobre os calcanhares, mantenha os dois pés fixos e abaixe a **pélvis**.
2. Arraste cada **pulso** em direção ao chão. A palma se abre ao se aproximar da grade. Marque as mãos em **Apoios → Fixar mãos** para mantê-las no lugar ao mover o tronco.
3. Se preferir, use **Apoios → Mãos no chão**. A ação posiciona e fixa as mãos marcadas ou as duas se nenhuma estiver marcada. De joelhos, o tronco pode se inclinar para completar o alcance. Solte uma das mãos para mudar o apoio.

A pose inicial preserva a câmera. Se as articulações se sobrepuserem, gire a vista ou escolha o ponto na lista da barra inferior. Em proporções extremas, o editor pode indicar contato entre volumes ou avisar que as mãos não alcançam o chão.

### De joelhos

Na barra superior, escolha **Pose inicial → De joelhos**. Use **Escolher vista → Perfil** para ver as canelas. Arraste a cintura para inclinar o tronco. O molde usa as proporções da figura selecionada e mantém a câmera da cena.

![Manequim com os dois joelhos e o peito dos pés apoiados na grade](docs/kneeling.pt-BR.png)

Para montar a pose à mão, comece em **Em pé** e escolha o movimento **Realista**.

1. Em **Apoios**, deixe os dois pés fixos. Escolha a vista **Perfil**.
2. Mova a **pélvis** para baixo e para a frente, na direção do rosto, até os joelhos tocarem a grade.
3. Clique em **Pés no chão** para recolher os pés. Para levantar, suba a pélvis. Quando aparecer o aviso de pé recolhido, clique novamente em **Pés no chão** e continue a subida.

### Como montar um chute

![Pose de chute com o pé esquerdo apoiado no editor 3D](docs/kick.pt-BR.png)

1. Na barra superior, escolha **Realista**. Em **Ferramentas → Pose → Apoios → Fixar pés**, deixe só **Esq.** marcado. O anel verde identifica o tornozelo de apoio.
2. O pé fica onde já está. Se estiver no ar, clique em **Apoiar pé esquerdo** para levá-lo ao piso.
3. Em **Escolher vista**, use **Perfil**. Arraste o **tornozelo direito** para cima e para a frente. Se os pontos coincidirem, selecione o tornozelo na lista da barra inferior.
4. Mova a pélvis. O joelho de apoio dobra e a outra perna acompanha o quadril. Para chutar com a outra perna, troque os lados ou use **Ajustes da pose → Espelhar pose**.

Os nomes dos lados seguem a vista frontal e permanecem iguais quando a câmera gira. Cada manequim guarda seus apoios no KRA. Para impedir que o próprio tornozelo seja arrastado, clique com o botão direito no ponto.

## Usar uma pose em outro personagem

![A mesma pose de aceno em três corpos diferentes](docs/poses.pt-BR.png)

1. Selecione a figura no editor 3D. Abra **Pose inicial → Minhas poses** ou **Ferramentas → Pose → Minhas poses**. Dê um nome ao gesto e clique em **Salvar pose**. A imagem ao lado do campo de nome mostra a pose do editor que será salva, mesmo enquanto você compara outros gestos.
2. Selecione outro manequim, inclusive em outro desenho. Na galeria, clique numa miniatura de **Minhas poses** ou experimente uma das seis poses de **Exemplos**. À esquerda você vê a figura isolada pela câmera da cena. Em **Comparar**, escolha entre frente, perfil, costas, três quartos, de cima ou de baixo.
3. Dê dois cliques na miniatura ou clique em **Aplicar pose**. A figura mantém o nome, a roupa, a altura, as medidas, a posição e a rotação na cena. Os outros personagens continuam onde estavam. Use **Desfazer** se quiser voltar. Confirme a edição e salve o desenho em KRA.

![A galeria mostra o chute pela câmera da cena e de perfil.](docs/gallery.pt-BR.png)

O arquivo da pose guarda as direções dos segmentos, a orientação do tórax e da bacia e o contato das duas solas. O editor reconstrói o gesto com os comprimentos da figura selecionada e alinha a pose ao seu nível de apoio. Braços mais curtos podem alcançar um ponto diferente. Uma trava incompatível impede a aplicação. Trocar de pose solta o apoio das mãos e remove a mesa da figura.

Se um braço entrar no tronco por causa das novas medidas, o painel pode sugerir **Ajustar braços**. Alterne essa opção para comparar o resultado com o gesto original. A prévia avisa se ainda houver sobreposição.

Cada pose fica em um JSON na pasta `tracoguia/poses` dos dados do Krita. A miniatura é criada automaticamente em `poses/miniaturas`. A galeria recria imagens ausentes de poses antigas conforme você as visualiza. Passe o cursor sobre a mensagem no rodapé para conferir a pasta. A pose salva continua disponível mesmo se você cancelar a edição da cena. Excluir uma pose da biblioteca mantém os desenhos já feitos com ela.

## Controlar os movimentos

Na barra superior, use o seletor de movimento entre **Pose inicial** e **Escolher vista**.

- **Realista** limita a flexão e o sentido das dobras de braços e pernas. Também limita os movimentos dos ombros, dos quadris, do tronco, da cabeça, dos pulsos e das pontas dos pés. A palma livre acompanha o antebraço quando você move o pulso. Ao levantar o tornozelo, o pé acompanha a canela.
- **Articulado** mantém os comprimentos e dá mais liberdade para exagerar o gesto. Permite inverter dobras.
- **Livre (deformar)** permite alterar os comprimentos e posicionar cada ponto separadamente.

Um **anel azul** indica qual articulação chegou ao limite. Leia a dica na barra inferior. A opção **Evitar colisões** funciona de forma independente em Realista e Articulado.

O modo Realista usa aproximações para desenho. Atua ao mover os controles e preserva poses anteriores. Se um joelho ou cotovelo já estiver invertido, selecione a articulação e experimente **Corrigir dobra**. O painel lembra o modo Realista ao aplicar e reabrir o editor na mesma sessão. É possível voltar a Articulado a qualquer momento.

### Apoiar os pés no modo Realista

Para recuar a perna, arraste o **tornozelo**. Use a **ponta do pé** para ajustar a direção dos dedos. No agachamento, o limite azul acompanha a dobra do joelho e o giro da bacia. Ao levantar e baixar o tornozelo, o pé acompanha a canela.

O ângulo do tornozelo tem folga ao mover a perna e a pélvis. Para recuperar o limite mais rígido, marque **Pose → Ajustes da pose → Limitar tornozelos**. O painel lembra a opção ao aplicar a pose durante a sessão. O giro direto da **ponta do pé** continua limitado no modo **Realista**, inclusive quando você solta o botão do mouse e arrasta de novo. Se os dois pontos do pé ficarem muito próximos na tela, gire a câmera para enxergá-los de lado.

Ao arrastar a ponta ou o tornozelo em **Realista**, a sola pode deslizar sobre o piso até com os pés soltos, com a grade oculta ou com **Evitar colisões** desligado. Se o tornozelo já estiver abaixo da grade, levante-o ou clique em **Pés no chão** antes de girar a ponta. O botão distingue uma figura ajoelhada de uma perna levantada e preserva o sentido dos pés ao recuperar a altura.

Em **Pose → Apoios**, marque os dois lados de **Fixar pés** e clique em **Pés no chão**. O editor alinha o calcanhar e a frente do pé com o piso. Se faltar alcance, pode aproximar o pé do quadril ou ajustar a altura da bacia. Com a fixação desligada, o botão baixa ou levanta o corpo até o primeiro apoio e permite manter a outra perna no ar.

Se uma pose antiga estiver apoiada só nas pontas dos dedos ou com um pé virado para trás, experimente o botão novamente. Uma trava incompatível ou uma colisão sem solução mantém a pose como estava. **Desfazer** volta ao gesto anterior.

## Evitar colisões

A opção **Pose → Ajustes da pose → Evitar colisões** começa ligada em **Articulado** e **Realista**. Ao mover pontos com mouse, caneta, setas ou **Profundidade**, o editor testa o caminho em 3D. Também verifica a posição e o giro do corpo em relação às outras figuras. Um anel laranja e uma dica indicam onde o movimento parou.

Para cruzar os braços, traga um pulso para a frente em **Profundidade**, passe-o diante do peito e ajuste a ponta da mão. Passe o outro braço um pouco acima ou abaixo. Confira de perfil. O cotovelo livre pode girar para abrir espaço enquanto o pulso segue o movimento. Clique com o botão direito no cotovelo se preferir controlar esse giro.

A proteção usa volumes aproximados da cabeça, do tronco e dos membros. Roupas e mesa ficam fora desse cálculo. O apoio das solas no piso tem controle próprio em **Realista**. Nas junções dos membros, em poses extremas ou ao trocar medidas e poses prontas, ainda pode haver interseções. O editor permite afastar partes que já se sobrepõem. Para uma sobreposição intencional, desmarque **Evitar colisões**. Em **Livre (deformar)** a proteção fica suspensa.

## Reutilizar um personagem em outros desenhos

1. Em **Guias → Editar pose 3D** ou **Editar cena 3D**, selecione um manequim e abra **Ferramentas → Corpo → Meus manequins**.
2. Digite um nome e clique em **Salvar cópia**. A biblioteca guarda o tipo de corpo, as medidas, a roupa e a pose. O salvamento é imediato e independe do botão **Aplicar** do editor. Para guardar outra versão, dê um novo nome.
3. No próximo desenho, abra **Meus manequins**, selecione o nome e confira a prévia. O personagem começa em pé. Marque **Usar pose salva** para recuperar a pose original.
4. **Adicionar à cena** cria uma cópia independente. **Substituir atual** troca o manequim selecionado e conserva sua posição e rotação. Você pode desfazer a mudança no editor. A cópia entra com o corpo inteiro visível, sem mesa nem travas de articulações da cena anterior.

A biblioteca é local. Cada manequim fica em um arquivo JSON na pasta `tracoguia/manequins` dos dados do Krita. Passe o cursor sobre a mensagem abaixo do nome para ver o caminho completo. Faça uma cópia dessa pasta para levar os personagens para outro computador. **Excluir da biblioteca** pede confirmação e mantém as cópias já usadas nos desenhos.

## Fixar articulações

**Clique com o botão direito em um ponto** para fixá-lo. O quadrado roxo indica a trava. Clique de novo com o botão direito no mesmo ponto para soltá-lo. O comando funciona com a lateral aberta ou fechada, inclusive em tela cheia.

Para mover a mão sem deslocar o cotovelo, clique com o botão direito no **cotovelo** e arraste o **pulso** do mesmo lado com o botão esquerdo do mouse. No modo **Articulado**, o antebraço gira em arco. Arraste a ponta da mão para girar só a palma. Experimente também fixar o joelho e arrastar o tornozelo.

Você também pode usar **F** com o foco no manequim ou clicar no cadeado ao lado da articulação na barra inferior. **Ctrl+Z** desfaz uma trava. Para liberar todos os pontos do manequim selecionado, abra **Ferramentas → Pose → Apoios → Soltar pontos fixos**. Os apoios de pés e mãos têm controles separados.

Pode haver várias travas por manequim. Uma combinação incompatível limita o gesto ou impede a troca de pose. As travas mantêm o ponto em relação ao manequim durante a articulação. Mover, girar ou redimensionar o corpo inteiro leva as travas junto. Salve o desenho em KRA para mantê-las. As marcas roxas só aparecem no editor.

## Ajustar proporções

Abra **Guias → Editar pose 3D** ou **Editar cena 3D**. Selecione um manequim e abra **Ferramentas → Corpo → Proporções**. Arraste o controle ou digite um percentual no campo à direita. O valor 100% corresponde ao tamanho original da parte. O ajuste vale para os dois lados do corpo selecionado.

| Grupo | Medidas |
| --- | --- |
| **Cabeça e tronco** | Tamanho da cabeça, comprimento do pescoço e do tronco, larguras dos ombros, tórax, cintura e quadril |
| **Braços e mãos** | Comprimentos do braço e antebraço, largura dos braços e tamanho das mãos |
| **Pernas e pés** | Comprimentos da coxa e canela, largura das pernas e tamanho dos pés |

Marque **Vincular comprimentos** para aplicar a mesma porcentagem aos dois segmentos do braço ou da perna no próximo ajuste. Para experimentar, duplique uma figura em **Cena → Posição na cena**. Na cópia, aumente a cabeça para 140%, diminua os ombros para 85% e encurte o tronco para 90%. Gire a câmera para ver as proporções de perfil.

No modo articulado, os pulsos e tornozelos fixos limitam o alcance. Se um ajuste parar antes do valor escolhido, mude a pose ou solte o apoio correspondente. Ao redimensionar a própria mão ou o pé, a ponta pode se mover. As roupas acompanham as medidas, com possíveis sobreposições nas combinações extremas.

**Restaurar proporções** volta as 15 medidas a 100% e preserva os ajustes de **Tipo de corpo**. **Ctrl+Z** desfaz o último gesto. As medidas acompanham a figura ao trocar de pose, duplicar e salvar em KRA.

## Ajustar o tipo de corpo

Em **Guias → Editar pose 3D** ou **Editar cena 3D**, selecione um manequim, abra **Ferramentas → Corpo → Tipo de corpo** e escolha a base neutra, masculina ou feminina. Cada corpo tem três controles independentes.

| Controle | Efeito |
| --- | --- |
| **Altura** | Ajusta o tamanho proporcional de 25% a 200% ao redor do ponto de apoio. A elevação permanece a mesma. |
| **Gordura** | Altera o volume do abdômen, cintura, quadril e membros. Arraste para a esquerda para afinar. |
| **Musculatura** | Modifica o volume dos ombros, do tronco, braços e pernas. Arraste para a direita para acentuar os músculos. |

Gordura e musculatura são ajustes visuais de −100 a +100. O zero corresponde à base escolhida. Experimente **Base masculina**, **Altura 105%**, **Gordura −45** e **Musculatura +96**. Duplique o manequim em **Cena → Posição na cena** e mude apenas um controle para comparar as silhuetas. A câmera ajusta o enquadramento ao conjunto. Use o chão ou uma segunda figura como referência de altura.

**Restaurar corpo** volta à base neutra com altura de 100% e preserva a pose, os apoios, a roupa e a posição. O KRA guarda os ajustes de cada figura. Estudos antigos abrem com o corpo neutro original.

## Montar uma cena

1. Clique em **Novo estudo** ou em **Usar tela**. Para várias figuras lado a lado, experimente uma tela horizontal. Entre em **Guias → Editar pose 3D** e clique em **Ferramentas → + Adicionar**.
2. Clique em um corpo ou escolha o nome na lista. Só o selecionado mostra os pontos de articulação. Com os pontos visíveis, arraste o tronco entre eles para mover a figura pelo chão. Arraste um ponto para mudar a pose.
3. Abra **Cena → Posição na cena** para controlar **Lado**, **Distância**, **Elevação** e **Girar corpo**. Ali também é possível duplicar e remover a figura selecionada. **Ctrl+Z** desfaz o último ajuste.
4. Arraste o fundo para girar a câmera de todos. Experimente a vista **De cima** para separar as figuras e depois **De baixo** para ver a composição do chão. O enquadramento se ajusta ao conjunto.
5. Confirme em **Aplicar cena**. Escolha a roupa e os traços-guia do manequim selecionado no painel. Para editar outro, use **Editar cena 3D**, selecione a figura e aplique. A grade do chão e a opacidade da guia valem para o conjunto.
6. Desenhe em **Meu traço**. Salve em **KRA** para manter as figuras editáveis. A câmera muda a guia e preserva sua pintura. Escolha o ângulo antes de finalizar o desenho.

**Guias → ⋯ → Guardar cena em camada** cria uma cópia 2D da vista inteira no grupo **Guias da cena**. Use **Ctrl+T** para mover e redimensionar a cópia. Ela permanece fixa ao girar a câmera, assim como as poses guardadas em versões anteriores.

## Controles

- **F11** alterna a tela cheia. **Esc** volta à janela. **Cancelar** descarta os ajustes do editor.
- **Apoios** reúne pés, mãos e mesa. Para agachar, use a pose **Em pé** com os pés fixos e puxe a pélvis para baixo. Para dobrar os cotovelos, clique em **Apoiar na mesa** e puxe o tórax para baixo. O movimento para no limite do alcance. Cada figura tem seus próprios apoios.
- O seletor em **Guias** alterna entre **Corpo inteiro**, **Estrutura simples**, **Só roupa** e **Partes escolhidas**. Em **Partes escolhidas → Traços-guia**, marque os braços e pernas por lado. Antes de exportar, oculte a guia e o grupo de cópias 2D, se houver.
- **Referências** permite consultar imagens locais e colher cores. Em **Pincel**, compare **Básica** e **Estabilizador** com a caneta. A suavização muda o pincel livre do Krita e pode valer para outras telas.

## Como funciona

- A câmera permite um giro completo de 360° e uma inclinação de −85° a +85°. Há seis vistas prontas. Para deixar o editor mais limpo, desmarque **Mostrar pontos**. Os controles nunca aparecem na camada de construção.
- A perspectiva é calculada com volumes tridimensionais. A camada recebe as linhas da vista escolhida. A pose, a câmera e a escolha de fixar os pés ficam no KRA. Se você mudar de ângulo depois de desenhar, os seus traços permanecem no mesmo lugar.
- O editor oferece sete poses iniciais e 21 pontos, incluindo a cabeça, o pescoço, o tronco, os ombros, os cotovelos, os pulsos, as mãos, o quadril, os joelhos, os tornozelos e os pés. Não há controle individual dos dedos.
- **Mostrar chão** exibe no editor um piso cinza translúcido, com grade e sombras do corpo inteiro. A sombra é mais marcada junto à superfície e se suaviza conforme o corpo se afasta. Cada pose inicial define o nível de apoio. O chão continua na mesma altura ao mover o corpo. Com a fixação desligada, **Pés no chão** move a figura inteira até apoiar o pé mais baixo, dentro do espaço disponível. Com pés e mãos soltos, arraste a pélvis para mover a figura inteira, inclusive para cima ou para baixo da grade. Para incluir a grade no desenho, ative **Traços-guia → Chão em perspectiva**. A opção começa desligada na camada de construção.
- Os dois lados de **Fixar pés** começam marcados em **Articulado**. O centro da pélvis move o tronco e os dois controles laterais inclinam a bacia. O joelho de cada lado marcado se ajusta dentro do alcance da perna. Os tornozelos e pontas dos pés marcados conservam a posição, mesmo com o piso oculto. Um pé levantado continua no ar. Use **Pés no chão** para apoiar as duas solas no piso. Solte as mãos e os pés para deslocar o manequim inteiro pela pélvis ou montar um salto. Você sempre pode mover os controles dos pés diretamente.
- Em **Articulado**, o comprimento dos segmentos é preservado. Girar o pescoço ou um ombro inclina o conjunto superior sobre o tórax. Os quadris giram juntos em torno da pélvis. A flexão da coluna, do pescoço e a torção do tronco têm limites.
- Em **Articulado**, o pulso e o tornozelo dobram os dois segmentos do membro. O cotovelo e o joelho giram os segmentos a partir do ombro ou do quadril. A ponta da mão gira a partir do pulso. A ponta do pé gira a partir do tornozelo. A câmera mantém o enquadramento ao agachar enquanto a figura couber na tela. **Inverter dobra** inverte o cotovelo ou o joelho quando o membro está dobrado.
- Em **Livre (deformar)**, cada controle se move sozinho e pode esticar ou separar os segmentos. Voltar a Articulado conserva as medidas atuais. **Reparar pose** reconecta os membros usando as proporções escolhidas e tenta preservar suas direções. O editor volta ao modo Articulado. É possível desfazer a reconstrução antes de aplicar a pose.
- **Profundidade** desloca o ponto para a frente ou para trás na direção do corpo. Experimente com a câmera de perfil. Para pontos sobrepostos, escolha o nome na lista e use as setas. Segure Shift para mover mais. Dentro do editor, Ctrl+Z desfaz e Ctrl+Shift+Z refaz. O histórico da pose termina ao fechar o editor.
- Em **Roupa**, as peças disponíveis são regata, camiseta, manga longa, jaqueta, maiô, vestido, shorts, calça, saia curta e saia longa. Os contornos acompanham a pose em 3D. O recorte das roupas é aproximado quando os corpos se cruzam. Em poses extremas, costuras podem se cruzar. A prévia não simula tecido nem interpreta a imagem de referência.
- **Novo estudo** cria uma tela de 1800 × 2520 px com papel claro, guia bloqueada e camada de pintura. **Usar tela** adiciona a guia e uma camada transparente sobre o documento atual. Aceita RGB/Alfa de 8 bits, mínimo de 64 px por lado e até 16 milhões de pixels.
- Para preservar um estudo da versão 0.1, o arquivo mantém o busto original. Clique em **Novo estudo** para usar o corpo inteiro. O modelo 0.2 adquire profundidade ao confirmar **Editar pose 3D**. Se editar diretamente a camada de construção, o painel evita regravar seus pixels. Renomeie a camada antiga para iniciar outra com **Usar tela**.
- O plugin guarda no perfil os caminhos das referências locais. A distribuição não inclui imagens pessoais.

## Desenvolvimento

Com Python 3.12, execute `python -B -m unittest discover -s tests` e `python build.py`. Para verificar o ZIP com o importador oficial, execute `python -B tests/import_zip.py "<pasta de instalação do Krita>"`.

Para os testes de integração no Windows, crie a pasta `local` na raiz do projeto e defina `TRACOGUIA_TEST` com o caminho absoluto da raiz. Coloque `tests/tracoguia_prova.py` em `%APPDATA%\kritarunner\pykrita` e execute `kritarunner.com -s tracoguia_prova -f run` a partir dessa pasta com o Krita no PATH. Confira `local/runner.log`. O teste usa o perfil do KritaRunner e gera arquivos em `local`. Reserve essa pasta para os testes. Os exemplos das versões 0.1 e 0.2 são opcionais.

Após os testes, execute `python -B tests/starter.py --3d` na raiz para criar `dist/Cena 3D.kra` com quatro manequins editáveis. Use `--apoios` para criar `dist/Quatro apoios.kra` com palmas e joelhos apoiados, `--joelhos` para criar `dist/De joelhos.kra` com os dois joelhos apoiados, `--chute` para criar `dist/Chute.kra` com o pé esquerdo apoiado, `--poses` para o aceno em três corpos, `--cruzados` para os braços cruzados, `--cotovelo` para a pose com cotovelo fixo, `--proporcoes` para o estudo de três figuras, `--corpos` para o estudo de silhuetas, `--cena` para o exercício em cinco etapas com guias 2D, `--mesa` para o apoio das mãos ou `--agachamento` para o estudo de pernas. O script preserva modelos já existentes. Os arquivos de desenho e as referências locais ficam fora do repositório.
