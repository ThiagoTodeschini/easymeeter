# EasyMeeter

*[Versão em português](README.md)*

<img src="docs/painel.png" width="230" align="right" alt="EasyMeeter window, with the voice color square, Gate, volume and buttons">

A Voicemeeter-style microphone strip for **Linux**.

Drag the red square and your voice changes right away: deeper, thinner, brighter or with echo. It works in Discord, OBS, games and any app that uses a microphone.

[Easy Effects](https://github.com/wwmm/easyeffects) does the audio work. EasyMeeter is the panel that controls it.

## Install

Open a terminal, paste this line and press Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/ThiagoTodeschini/easymeeter/main/install.sh | bash
```

If you don't have Easy Effects yet, it is installed too. The installer never asks for a password. If a system program is missing, it shows you the command to run first.

Rather download it? Get the [ZIP](https://github.com/ThiagoTodeschini/easymeeter/releases/latest/download/easymeeter.zip), extract it and run `bash install.sh` inside the folder.

## Use

1. Open **EasyMeeter** from your app menu.
2. In Discord, OBS or your game, pick **Easy Effects Source** as the microphone.
3. Click **A1** to hear yourself and drag the **red square** until you like your voice. Click A1 again to stop hearing yourself.
4. Background noise? Raise the **Gate** until it goes away when you stop talking. **4** is a good start.

That's it. You can close the window: your voice stays the way you left it.

## What each control does

| Control | What it does |
|---|---|
| **Red square** | Left: deeper. Right: thinner. Up: brighter. Above the middle line the echo comes in. |
| **Gate** | Cuts the noise when you stop talking. Lower it if quiet words get lost. |
| **Comp.** | Brings your quiet voice closer to your loud voice. |
| **Fader Gain** | Microphone volume. |
| **A1** | You hear yourself. |
| **B1** | Sends your voice to apps. Keep it lit. |
| **mono** | Merges both sides into one. |
| **Mute** | Mutes the microphone. |

A2, A3, B2 and solo only light up.

**Mouse shortcuts:** double-click resets a control. Right-click the volume, Comp. or Gate to type a value. Right-click the square to cut mains hum (50 or 60 Hz).

## Troubleshooting

- **Red message at the bottom of the window:** click it, it fixes the problem.
- **Nobody hears me:** check that B1 is lit, Mute is off and the app uses the **Easy Effects Source** microphone.
- **My voice sounds odd in Discord:** turn off noise suppression and automatic gain there.
- **I already use microphone effects:** EasyMeeter loads its own preset instead. Save yours as a preset in Easy Effects before opening it.
- **It stopped opening after a system upgrade:** run the install command again.
- **It doesn't open on X11:** on Ubuntu and Debian, run `sudo apt install libxcb-cursor0`.

Still stuck? [Tell us](https://github.com/ThiagoTodeschini/easymeeter/issues) what happened and which system you use.

## Update and remove

**It updates itself.** When a new version comes out here on GitHub, EasyMeeter downloads, checks and installs it in the background, and you get it the next time you open the window. If the new version doesn't work on your PC, it keeps the one you had. Your settings stay the same.

It checks GitHub at most once every 12 hours. To turn this off, right-click the square and uncheck **Update automatically**. You can also check for updates right there.

To remove:

```bash
curl -fsSL https://raw.githubusercontent.com/ThiagoTodeschini/easymeeter/main/install.sh | bash -s -- --uninstall
```

## Where it was tested

- **Fedora 45 with KDE and Easy Effects 8.3.3 from Flathub:** where it was made and is used.
- **Fresh Ubuntu 24.04, Arch and Fedora 45:** only the install and opening the app, in containers.

It needs Easy Effects 8 or newer. On version 8.2 the Gate closes slightly faster.

## Notice

Free, independent project, not affiliated with VB-Audio or Easy Effects. Voicemeeter is a trademark of VB-Audio, and there is no code or artwork from it here. On Windows, use the [original](https://vb-audio.com/Voicemeeter/).

[MIT](LICENSE) license.
