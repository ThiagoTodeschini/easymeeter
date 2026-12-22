# EasyMeeter

*[English version](README.en.md)*

<img src="docs/painel.png" width="230" align="right" alt="Janela do EasyMeeter, com o quadrado da cor da voz, Gate, volume e botões">

Uma faixa de microfone no estilo do Voicemeeter, para **Linux**.

Arraste o quadrado vermelho e sua voz muda na hora: mais grave, mais aguda, com mais brilho ou com eco. Funciona no Discord, no OBS, nos jogos e em qualquer programa que use microfone.

Quem trata o som é o [Easy Effects](https://github.com/wwmm/easyeffects). O EasyMeeter é o painel que comanda ele.

## Instalar

Abra o terminal, cole esta linha e aperte Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/ThiagoTodeschini/easymeeter/main/install.sh | bash
```

Se você ainda não tem o Easy Effects, ele é instalado junto. O instalador não pede senha. Se faltar algum programa do sistema, ele mostra o comando para você rodar antes.

Prefere baixar? Pegue o [ZIP](https://github.com/ThiagoTodeschini/easymeeter/releases/latest/download/easymeeter.zip), extraia e rode `bash install.sh` dentro da pasta.

## Usar

1. Abra o **EasyMeeter** no menu de aplicativos.
2. No Discord, no OBS ou no jogo, escolha **Easy Effects Source** como microfone.
3. Clique em **A1** para se ouvir no fone e arraste o **quadrado vermelho** até gostar da voz. Clique em A1 de novo para parar de se ouvir.
4. Tem ruído de fundo? Suba o **Gate** até ele sumir quando você para de falar. **4** é um bom começo.

Pronto. Pode fechar a janela: a voz continua do jeito que você deixou.

## O que cada controle faz

| Controle | O que faz |
|---|---|
| **Quadrado vermelho** | Esquerda: mais grave. Direita: mais agudo. Para cima: mais brilho. Acima da linha do meio entra o eco. |
| **Gate** | Corta o ruído quando você para de falar. Se sumirem palavras ditas baixinho, abaixe. |
| **Comp.** | Aproxima a voz baixa da voz alta. |
| **Fader Gain** | Volume do microfone. |
| **A1** | Você se ouve no fone. |
| **B1** | Envia a voz para os programas. Deixe aceso. |
| **mono** | Junta os dois lados em um só. |
| **Mute** | Silencia o microfone. |

A2, A3, B2 e solo só acendem.

**Atalhos do mouse:** duplo clique zera um controle. Botão direito no volume, no Comp. ou no Gate deixa digitar o valor. Botão direito no quadrado tem a opção de cortar o zumbido da tomada (60 Hz no Brasil).

## Se algo não funcionar

- **Aviso vermelho embaixo da janela:** clique nele, que ele resolve.
- **Ninguém me ouve:** confira se o B1 está aceso, se o Mute está apagado e se o programa usa o microfone **Easy Effects Source**.
- **A voz sai estranha no Discord:** desligue lá a supressão de ruído e o ganho automático.
- **Já uso efeitos no microfone:** o EasyMeeter carrega o perfil dele no lugar. Antes de abrir, salve o seu como perfil no Easy Effects.
- **Parou de abrir depois de atualizar o sistema:** rode o comando de instalar de novo.
- **Não abre no X11:** no Ubuntu e no Debian, rode `sudo apt install libxcb-cursor0`.

Nada disso resolveu? [Conte aqui](https://github.com/ThiagoTodeschini/easymeeter/issues) o que aconteceu e qual é o seu sistema.

## Atualizar e remover

**Ele se atualiza sozinho.** Quando sai uma versão nova aqui no GitHub, o EasyMeeter baixa, confere e instala em segundo plano, e ela passa a valer na próxima vez que você abrir a janela. Se a versão nova não funcionar no seu PC, ele continua com a que você já tinha. Suas configurações não mudam.

A consulta ao GitHub acontece no máximo a cada 12 horas. Para desligar, clique com o botão direito no quadrado e desmarque **Atualizar sozinho**. Ali também dá para procurar uma atualização na hora.

Para remover:

```bash
curl -fsSL https://raw.githubusercontent.com/ThiagoTodeschini/easymeeter/main/install.sh | bash -s -- --remover
```

## Onde foi testado

- **Fedora 45 com KDE e Easy Effects 8.3.3 do Flathub:** onde ele foi criado e é usado.
- **Ubuntu 24.04, Arch e Fedora 45 recém-instalados:** só a instalação e a abertura do programa, em contêiner.

Precisa do Easy Effects 8 ou mais novo. Na versão 8.2, o Gate fecha um pouco mais rápido.

## Aviso

Projeto gratuito e independente, sem ligação com a VB-Audio nem com o Easy Effects. Voicemeeter é uma marca da VB-Audio, e aqui não há código nem imagens dele. No Windows, use o [original](https://vb-audio.com/Voicemeeter/).

Licença [MIT](LICENSE).
