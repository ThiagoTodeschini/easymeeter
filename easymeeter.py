#!/usr/bin/env python3
"""EasyMeeter: uma faixa de microfone no estilo do Voicemeeter, comandando o Easy Effects no Linux.

Projeto independente, sem ligação com a VB-Audio (Voicemeeter) nem com o Easy Effects. Licença MIT.
"""
import array, hashlib, io, json, math, os, re, shutil, signal, socket, subprocess, sys, tarfile, tempfile, time, urllib.request

from PySide6.QtCore import QEvent, QLocale, QPointF, QProcess, QProcessEnvironment, QRectF, Qt, QTimer
from PySide6.QtGui import QActionGroup, QColor, QFont, QFontMetricsF, QIcon, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QInputDialog, QMenu, QMessageBox, QToolTip, QWidget

VERSAO = '1.1.0'
NOME, ID = 'EasyMeeter', 'easymeeter'
ULTIMA = 'https://api.github.com/repos/ThiagoTodeschini/easymeeter/releases/latest'
EE = 'com.github.wwmm.easyeffects'
CASA = os.path.expanduser('~')
DADOS = os.environ.get('XDG_DATA_HOME') or f'{CASA}/.local/share'
ESTADO = f"{os.environ.get('XDG_CONFIG_HOME') or f'{CASA}/.config'}/{ID}/estado.json"
SAIDA = 'easyeffects_source'
PT = QLocale.system().name().startswith('pt')
# a ordem dos efeitos: mono, Gate, cor, eco, Comp. e volume. O microfone manda o mesmo som nos dois lados,
# então o lado direito leva só o eco, já abafado, e o segundo stereo_tools soma os dois
PLUGINS = ('stereo_tools#0', 'gate#0', 'equalizer#0', 'delay#0', 'stereo_tools#1', 'compressor#0', 'limiter#0')

# Color Panel: x vai de -0,5 (Lo) a +0,5 (Hi) e y vai de 0 (embaixo, neutro) a 1 (em cima)
MEIO_Y = 0.5  # até aqui sobe o brilho; daqui para cima entra o "fx echo", a voz dobrada
FMIN, FMAX = -60.0, 12.0
NADA = -80.01  # para o Easy Effects, isto é silêncio total
COMP = dict(threshold=-42.0, attack=6.0, release=40.0)
PADRAO = dict(x=0.0, y=0.0, comp=0.0, gate=0.0, fader=0.0, zumbido=0,
              a1=False, a2=False, a3=False, b1=True, b2=False, mono=False, solo=False,
              atualizar=True, visto=0.0)  # atualizar sozinho, e quando foi a última consulta ao GitHub


def tr(pt, en):
    return pt if PT else en


def onde():
    """O Easy Effects em uso: (soquete, pasta dos perfis, comando para abrir), ou None se não houver nenhum."""
    abrir = ['--service-mode', '--hide-window']
    corrida = os.environ.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}'
    flatpak = (f'{corrida}/.flatpak/{EE}/tmp/EasyEffectsServer', f'{CASA}/.var/app/{EE}/data/easyeffects/input',
               ['flatpak', 'run', '--command=easyeffects', EE, *abrir])
    # instalado pela distribuição, o soquete fica na pasta da sessão ou, conforme a versão, na pasta temporária
    portas = [f'{d}/EasyEffectsServer' for d in (corrida, os.environ.get('TMPDIR') or '/tmp')]
    nativo = (next(filter(os.path.exists, portas), portas[0]), f'{DADOS}/easyeffects/input', ['easyeffects', *abrir])
    ha = []
    if os.path.exists(flatpak[0]) or any(os.path.isdir(f'{d}/app/{EE}') for d in ('/var/lib/flatpak', f'{DADOS}/flatpak')):
        ha.append(flatpak)
    if shutil.which('easyeffects'):
        ha.append(nativo)
    return next((j for j in ha if os.path.exists(j[0])), ha[0] if ha else None)


class ForaDoInstalador(Exception):
    pass


def numeros(versao):
    return tuple(int(n) for n in re.findall(r'\d+', versao)[:3])


def versao_no_disco():
    with open(os.path.realpath(__file__), encoding='utf-8') as f:
        return re.search(r"^VERSAO = '([\d.]+)'", f.read(), re.M)[1]


def baixa(url, limite):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': f'{NOME}/{VERSAO}'}), timeout=20) as r:
        dado = r.read(limite + 1)
    if len(dado) > limite:
        raise ValueError(tr('arquivo grande demais', 'file too large'))
    return dado


def atualiza():
    """Instala a última versão publicada no GitHub, se for mais nova. Devolve a versão nova, ou None se já for a última."""
    pasta = os.path.dirname(os.path.realpath(__file__))
    if pasta != os.path.realpath(f'{DADOS}/{ID}'):
        raise ForaDoInstalador(tr('esta cópia não foi posta pelo instalador, então não se atualiza sozinha',
                                  'this copy was not set up by the installer, so it does not update itself'))
    ultima = json.loads(baixa(ULTIMA, 1 << 20))
    versao = ultima['tag_name'].lstrip('v')
    if numeros(versao) <= numeros(versao_no_disco()):
        return None
    peca = next((a for a in ultima['assets'] if a['name'] == f'{ID}.tar.gz'), None)
    if not peca:
        raise ValueError(tr(f'a versão {versao} foi publicada sem o arquivo de instalação', f'version {versao} was published without its install file'))
    pacote = baixa(peca['browser_download_url'], 5 << 20)
    if peca.get('digest') != 'sha256:' + hashlib.sha256(pacote).hexdigest():
        raise ValueError(tr('o arquivo baixado não confere com o publicado', 'the download does not match the published file'))
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(pacote)) as t:
            for nome in (f'{ID}.py', f'{ID}.svg', 'install.sh'):  # só o que se espera, pelo nome
                with open(f'{tmp}/{nome}', 'wb') as f:
                    f.write(t.extractfile(f'{ID}/{nome}').read())
        atual, reserva = f'{pasta}/{ID}.py', f'{tmp}/anterior'
        shutil.copy2(atual, reserva)
        try:
            for comando in (['bash', f'{tmp}/install.sh', '--sem-easyeffects'], [sys.executable, atual, '--autoteste']):
                subprocess.run(comando, check=True, timeout=900, stdin=subprocess.DEVNULL, capture_output=True)
            if versao_no_disco() != versao:
                raise ValueError(tr('a versão instalada não é a publicada', 'the installed version is not the published one'))
        except Exception as erro:
            shutil.copy2(reserva, atual)  # deu errado: volta para a que funcionava
            raise ValueError(tr(f'a versão {versao} não funcionou aqui, então a sua foi mantida',
                                f'version {versao} did not work here, so yours was kept')) from erro
    return versao


def limita(v, a, b):
    return max(a, min(b, v))


def som(e):
    """Converte a posição dos botões em decibéis e tempos.

    Os números foram ajustados comparando entrada e saída com som de teste. Cor: três sinos em série (80 Hz, 1 kHz e
    10 kHz). Eco: uma repetição só, abafada. Comp.: a voz limpa somada a uma cópia achatada em -40 dB. Gate: abre em
    -51+3g dB e segura o som por um tempo antes de fechar.
    """
    x, y, c, g = e['x'], e['y'], e['comp'], e['gate']
    ganhos = dict(grave=-36 * x, medio=24 * x, agudo=24 * min(y, MEIO_Y))
    qs = {k + '_q': q0 / 10 ** (abs(ganhos[k]) / 40) for k, q0 in (('grave', 0.70), ('medio', 0.75), ('agudo', 0.375))}
    eco = 0.9 * max(0.0, y - MEIO_Y)
    reforco = 10 ** (2 - 2 / (1 + 0.3 * c))
    limpa = (1 - reforco / 100) / 0.99
    abre = -51 + 3 * g
    return dict(ganhos, **qs, eco=20 * math.log10(eco) if eco > 1e-4 else NADA, eco_ms=math.floor(1920 * y) / 48,
                gate_corte=abre, espera=200 - 10 * g, some=10.9 * (957.5 - 75 * g) / (max(-20, abre + 9) - abre + 4.5),
                comp_limpa=20 * math.log10(limpa), comp_achatada=20 * math.log10(max(reforco - limpa, 1e-3)),
                volume=max(e['fader'], -36.0), volume_extra=min(0.0, e['fader'] + 36.0))


def propriedades(e):
    s, d = som(e), {}
    d['stereo_tools:0:bypass'] = 'false' if e['mono'] else 'true'
    d['gate:0:bypass'] = 'true' if e['gate'] < 0.05 else 'false'
    d['gate:0:curveThreshold'] = f"{s['gate_corte']:.2f}"
    d['gate:0:hold'], d['gate:0:release'] = f"{s['espera']:.1f}", f"{s['some']:.1f}"
    d['gate:0:hpfMode'] = '2' if e['zumbido'] else '0'
    for lado in ('left', 'right'):
        b = f'equalizer:0:{lado}:band'
        d[b + '0Type'], d[b + '0Frequency'] = '6' if e['zumbido'] else '0', str(e['zumbido'] or 60)
        for i, k in ((1, 'grave'), (2, 'medio'), (3, 'agudo')):
            d[f'{b}{i}Gain'], d[f'{b}{i}Q'] = f'{s[k]:.3f}', f"{s[k + '_q']:.4f}"
    d['delay:0:wetR'], d['delay:0:timeR'] = f"{s['eco']:.2f}", f"{s['eco_ms']:.3f}"
    d['compressor:0:bypass'] = 'true' if e['comp'] < 0.05 else 'false'
    d.update({f'compressor:0:{k}': f'{v:.2f}' for k, v in COMP.items()})
    d['compressor:0:dry'], d['compressor:0:makeup'] = f"{s['comp_limpa']:.2f}", f"{s['comp_achatada']:.2f}"
    d['limiter:0:inputGain'], d['limiter:0:outputGain'] = f"{s['volume']:.2f}", f"{s['volume_extra']:.2f}"
    return d


def perfil(e):
    s = som(e)

    def banda(tipo, freq, ganho=0.0, q=0.7, modo='APO (DR)'):
        return dict(type=tipo, mode=modo, slope='x1', solo=False, mute=False, gain=round(ganho, 3),
                    frequency=float(freq), q=round(q, 4), width=4.0)
    bandas = {'band0': banda('Notch' if e['zumbido'] else 'Off', e['zumbido'] or 60, q=6.0, modo='RLC (BT)')}
    for i, f, k in ((1, 80, 'grave'), (2, 1000, 'medio'), (3, 10000, 'agudo')):
        bandas[f'band{i}'] = banda('Bell', f, s[k], s[k + '_q'])
    # o abafado do eco é y = (x + y anterior) / 2, que é o mesmo que esta prateleira de agudos
    abafado = banda('Hi-shelf', 8000, -9.542, 0.4817)
    return {'input': {
        'blocklist': [], 'plugins_order': list(PLUGINS),
        # mono é L = L+R e R = L+R; o plugin faz a média, por isso os 6 dB
        'stereo_tools#0': {'bypass': not e['mono'], 'input-gain': 0.0, 'output-gain': 6.02,
                           'mode': 'LR > L+R (Mono Sum L+R)'},
        'gate#0': {'bypass': e['gate'] < 0.05, 'input-gain': 0.0, 'output-gain': 0.0, 'mode': 'Downward',
                   'attack': 10.0, 'hold': round(s['espera'], 1), 'release': round(s['some'], 1),
                   'curve-threshold': round(s['gate_corte'], 2), 'curve-zone': -6.0,
                   'hysteresis': True, 'hysteresis-threshold': -3.0, 'hysteresis-zone': -3.0,
                   'reduction': -60.0, 'makeup': 0.0, 'stereo-split': False,
                   'hpf-mode': '24 dB/oct' if e['zumbido'] else 'Off', 'hpf-frequency': 100.0,
                   'sidechain': {'type': 'Internal', 'mode': 'RMS', 'source': 'Middle', 'preamp': 0.0,
                                 'reactivity': 10.0, 'lookahead': 5.0}},
        'equalizer#0': {'bypass': False, 'input-gain': 0.0, 'output-gain': 0.0, 'mode': 'IIR', 'num-bands': 5,
                        'split-channels': True, 'balance': 0.0, 'pitch-left': 0.0, 'pitch-right': 0.0,
                        'left': dict(bandas, band4=banda('Off', 8000)), 'right': dict(bandas, band4=abafado)},
        'delay#0': {'bypass': False, 'input-gain': 0.0, 'output-gain': 0.0, 'dry-l': 0.0, 'dry-r': NADA,
                    'wet-l': NADA, 'wet-r': round(s['eco'], 2), 'time-l': 0.0, 'time-r': round(s['eco_ms'], 3),
                    'invert-phase-l': False, 'invert-phase-r': False},
        'stereo_tools#1': {'bypass': False, 'input-gain': 0.0, 'output-gain': 6.02,
                           'mode': 'LR > L+R (Mono Sum L+R)'},
        'compressor#0': {'bypass': e['comp'] < 0.05, 'input-gain': 0.0, 'output-gain': 0.0, 'mode': 'Downward',
                         **COMP, 'ratio': 100.0, 'knee': 0.0, 'dry': round(s['comp_limpa'], 2), 'wet': 0.0, 'makeup': round(s['comp_achatada'], 2)},
        'limiter#0': {'bypass': False, 'input-gain': round(s['volume'], 2), 'output-gain': round(s['volume_extra'], 2),
                      'threshold': -1.0, 'gain-boost': False}}}


def grava(caminho, dado):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho + '.novo', 'w') as f:
        json.dump(dado, f, indent=4, ensure_ascii=False)
    os.replace(caminho + '.novo', caminho)


def le_estado():
    e = dict(PADRAO)
    try:
        with open(ESTADO) as f:
            lido = json.load(f)
        e.update({k: type(PADRAO[k])(lido[k]) for k in PADRAO if k in lido})
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    e['x'], e['y'] = limita(e['x'], -0.5, 0.5), limita(e['y'], 0.0, 1.0)
    e['comp'], e['gate'] = limita(e['comp'], 0.0, 10.0), limita(e['gate'], 0.0, 10.0)
    e['fader'] = limita(e['fader'], FMIN, FMAX)
    e['zumbido'] = e['zumbido'] if e['zumbido'] in (0, 50, 60) else 0
    e['visto'] = limita(e['visto'], 0.0, time.time())
    return e


class Motor:
    """Fala com o Easy Effects pelo soquete local dele."""

    def __init__(self):
        self.enviado = {}

    def fala(self, linhas, resposta=False):
        ee = onde()
        if not ee:
            raise OSError('Easy Effects não encontrado')
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(0.4)
            s.connect(ee[0])
            s.sendall(''.join(l + '\n' for l in linhas).encode())
            return s.recv(4096).decode(errors='replace').strip() if resposta else ''

    def ativo(self):
        try:
            return self.fala(['get_last_loaded_preset:input'], True)
        except OSError:
            return None

    def completo(self):
        """O perfil carregado é mesmo o desta versão do painel?"""
        if self.fala(['get_property:input:equalizer:0:splitChannels'], True) != 'true':
            return False
        return all('error' not in self.fala([f"get_property:input:{p.replace('#', ':')}:bypass"], True) for p in PLUGINS)

    def solta(self, e):
        """O Easy Effects só relê um perfil que já está ativo depois de passar por outro."""
        ponte = f'{onde()[1]}/{ID}-ponte.json'
        grava(ponte, {'input': {'blocklist': [], 'plugins_order': []}})
        self.fala([f'load_preset:input:{ID}-ponte'])
        QTimer.singleShot(3000, lambda: os.path.exists(ponte) and os.remove(ponte))

    def carrega(self, e):
        ee = onde()
        if not ee:
            raise OSError('Easy Effects não encontrado')
        grava(f'{ee[1]}/{NOME}.json', perfil(e))
        self.fala([f'load_preset:input:{NOME}'])
        self.enviado = {}

    def aplica(self, e, tudo=False):
        novo = propriedades(e)
        muda = [f'set_property:input:{k}:{v}' for k, v in novo.items() if tudo or self.enviado.get(k) != v]
        if muda:
            self.fala(muda)
            self.enviado = novo


# ---- medidas do desenho: 3 unidades = 1 pixel na janela de tamanho normal
L, A = 480, 1549
FONTE = 'Liberation Sans'
COR = QRectF(26, 85, 429, 381)
MEIO, LADO = 240.0, 174.0  # centro do quadrado em x = 0 e quanto ele anda para cada lado
BAIXO, ALTO = 420.0, 156.0  # centro do quadrado em y = 0 e em y = 1; em 0,5 ele encosta na linha por baixo
NOBS = {'comp': QPointF(146, 622), 'gate': QPointF(326, 622)}
RAIO = 72
MED = QRectF(24, 738, 117, 747)
TUBO = QRectF(198, 737, 64, 750)
ZERO, POR_DB = 922.0, 8.2  # altura da bola em 0 dB e quanto ela anda por dB
BOT = {n: QRectF(319, y, 125, h) for n, y, h in (
    ('a1', 739, 77), ('a2', 826, 76), ('a3', 913, 77), ('b1', 1016, 76), ('b2', 1102, 77),
    ('mono', 1219, 72), ('solo', 1321, 73), ('mudo', 1411, 72))}
AVISO = QRectF(6, 1494, 468, 44)
C = {n: QColor(v) for n, v in dict(
    fundo='#2c3d4d', escuro='#122029', claro='#202d35', quadrado='#f8634d', neutro='#6f8ca0', intelli='#748597',
    pan='#5a6b7b', voice='#5e6e7d', painel='#738496', eco='#667788', brilho='#3c4d5e', lohi='#3c4d5e', rotulo='#6f8ca0',
    audib='#748597', chave='#394c5b', aro='#4a6072', aro_on='#5d9f84', num='#5f7889', ponto='#d7dade',
    moldura='#2a3740', cheio='#70c399', tubo='#70c399', letra='#286442',
    cheio_alto='#f8634d', tubo_alto='#e95f4d', letra_alto='#a01607', apagado='#5f7889', aceso='#70c399',
    mono='#68e6f8', solo='#e8b15f', mudo='#f66051').items()}
LEDS = [tuple(map(QColor, c)) for c in [('#ff3b30', '#1f1715')] * 6 + [('#1efe5b', '#191b1b')] * 12 + [('#8dbdc9', '#191b1b')] * 21]  # 2 dB cada
DICA = {'cor': tr('Color Panel: esquerda = mais grave, direita = mais agudo, cima = mais brilho.\n'
                  'Passando do meio entra o eco (voz dobrada). Duplo clique zera.',
                  'Color Panel: left = deeper, right = thinner, up = brighter.\n'
                  'Above the middle line the echo (doubled voice) comes in. Double-click resets.'),
        'comp': tr('Compressor. Duplo clique zera.', 'Compressor. Double-click resets.'),
        'gate': tr('Gate: corta o ruído quando você para de falar. Duplo clique zera.',
                   'Gate: cuts the noise when you stop talking. Double-click resets.'),
        'fader': tr('Volume do microfone. Duplo clique volta a 0 dB. Botão direito digita o valor.',
                    'Microphone volume. Double-click goes back to 0 dB. Right-click to type a value.'),
        'a1': tr('Ouvir a própria voz no fone.', 'Hear your own voice in your headphones.'),
        'b1': tr('Envia a voz para o Discord e os outros programas.', 'Sends your voice to Discord and other apps.'),
        'mono': tr('Junta os dois lados em um só.', 'Merges both sides into one.'),
        'solo': tr('Só esta faixa (não há outras aqui).', 'Only this strip (there are no others here).'),
        'mudo': tr('Silencia o microfone.', 'Mutes the microphone.')}
DICA['a2'] = DICA['a3'] = tr('Só acende: não há segunda saída.', 'Just lights up: there is no second output.')
DICA['b2'] = tr('Só acende: não há segundo destino.', 'Just lights up: there is no second destination.')


def rotulo(q, txt, x, y, larg, tam, cor, negrito=False, meio=False):
    """Escreve com a largura pedida. x é a esquerda (ou o centro) e y é o meio das maiúsculas."""
    f = QFont(FONTE)
    f.setPixelSize(tam)
    f.setBold(negrito)
    m = QFontMetricsF(f)
    larg = larg or m.horizontalAdvance(txt)
    q.save()
    q.setFont(f)
    q.setPen(cor)
    q.translate(x - larg / 2 if meio else x, y + m.capHeight() / 2)
    q.scale(larg / m.horizontalAdvance(txt), 1)
    q.drawText(QPointF(0, 0), txt)
    q.restore()


def altura(db):
    """Linha do medidor onde começa a parte acesa: 3 pixels por dB, com 0 dB no sétimo LED."""
    return round(limita(876 - 9 * db, 762, 1464) / 3) * 3


def caminho(*pontos):
    p = QPainterPath()
    p.addPolygon(QPolygonF([QPointF(*a) for a in pontos]))
    p.closeSubpath()
    return p


class Painel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(NOME)
        self.setMinimumSize(186, 600)
        alto = min(1000, int(self.screen().availableGeometry().height() * 0.86))
        self.resize(round(alto * L / A), alto)
        self.setFocusPolicy(Qt.StrongFocus)
        self.e, self.motor = le_estado(), Motor()
        self.pega, self.mudo, self.entrada, self.mic_mudo, self.clique = None, False, None, False, 0.0
        self.mic = None
        self.nivel, self.segura, self.resto, self.leds = [-90.0, -90.0], [0.0, 0.0], b'', None
        self.situacao = 'conectando'
        self.medidor = QProcess(self)
        self.medidor.readyReadStandardOutput.connect(self.mede)
        self.ouvinte = QProcess(self)  # avisa quando o volume ou o mudo de algum microfone muda
        self.ouvinte.readyReadStandardOutput.connect(self.ouviu)
        self.t_consulta = QTimer(self, interval=150, singleShot=True, timeout=self.consulta_tudo)
        self.t_envio = QTimer(self, interval=30, singleShot=True, timeout=self.envia)
        self.t_grava = QTimer(self, interval=500, singleShot=True, timeout=self.salva)
        self.t_tela = QTimer(self, interval=40, timeout=self.anima)
        self.t_vigia = QTimer(self, interval=1500, timeout=self.vigia)
        self.t_vigia.start()
        self.nova, self.pediu = None, False
        self.atualizador = QProcess(self)
        self.atualizador.finished.connect(self.atualizou)
        self.t_versao = QTimer(self, interval=3600_000, timeout=self.procura_sozinho)
        self.t_versao.start()
        QTimer.singleShot(8000, self.procura_sozinho)
        try:
            self.e['a1'] = self.motor.fala(['get_microphone_monitoring'], True) == '1'
        except OSError:
            self.e['a1'] = False
        self.vigia()

    # ---- ligação com o Easy Effects
    def vigia(self):
        nome, antes = self.motor.ativo(), self.situacao
        if nome is None:
            self.situacao = 'fechado' if onde() else 'falta'
        elif nome == NOME:
            if antes != 'ok':
                self.confere()
        elif antes in ('conectando', 'fechado', 'falta'):
            self.assume()
        elif antes == 'ok':
            self.situacao = 'outro'
        self.liga_ouvinte()
        if self.isVisible() and not self.isMinimized():
            self.liga_medidor(True)
        if self.situacao != antes:
            self.update()

    def liga_ouvinte(self):
        if self.ouvinte.state() == QProcess.NotRunning:
            self.ouvinte.setProcessEnvironment(self.ambiente())
            self.ouvinte.start('pactl', ['subscribe'])
            self.t_consulta.start()

    def ouviu(self):
        if b' on source #' in bytes(self.ouvinte.readAllStandardOutput()) and not self.t_consulta.isActive():
            self.t_consulta.start()

    def consulta_tudo(self):
        self.consulta(['get-source-mute', SAIDA], self.viu_mudo)
        self.consulta(['get-default-source'], self.viu_padrao)

    def confere(self):
        try:
            if self.motor.completo():
                self.situacao = 'ok'
                self.envia(True)
                self.salva()
            else:
                self.motor.solta(self.e)
                QTimer.singleShot(500, self.assume)
        except OSError:
            self.situacao = 'fechado'

    def assume(self):
        try:
            self.motor.carrega(self.e)
            self.situacao = 'ok'
        except OSError:
            self.situacao = 'fechado'
        self.update()

    def envia(self, tudo=False):
        if self.situacao != 'ok':
            return
        try:
            self.motor.aplica(self.e, tudo)
        except OSError:
            self.situacao = 'fechado'
            self.update()

    def salva(self):
        grava(ESTADO, self.e)
        ee = onde()
        if ee:
            grava(f'{ee[1]}/{NOME}.json', perfil(self.e))

    def mudou(self):
        if not self.t_envio.isActive():
            self.t_envio.start()
        self.t_grava.start()
        self.update()

    @staticmethod
    def ambiente():
        amb = QProcessEnvironment.systemEnvironment()
        amb.insert('LC_ALL', 'C')
        return amb

    def consulta(self, args, volta):
        p = QProcess(self)
        p.setProcessEnvironment(self.ambiente())
        p.finished.connect(lambda *_: (volta(bytes(p.readAllStandardOutput()).decode(errors='replace')), p.deleteLater()))
        p.start('pactl', args)

    def viu_mudo(self, t):
        if time.monotonic() - self.clique < 2 or 'Mute' not in t:
            return
        fora = 'yes' in t
        if fora == (self.mudo or not self.e['b1']):
            return
        self.mudo = fora  # alguém mudou por fora do painel
        self.e['b1'] = True
        self.update()

    def viu_padrao(self, t):
        nome = t.strip()  # o Easy Effects ouve o microfone padrão do sistema
        self.mic = nome if nome and nome != SAIDA and not nome.endswith('.monitor') else None
        if self.mic:
            self.consulta(['get-source-mute', self.mic], self.viu_mic_mudo)
            self.consulta(['get-source-volume', self.mic], self.viu_entrada)
        else:
            self.viu_mic_mudo('')
            self.viu_entrada('')

    def viu_mic_mudo(self, t):
        if ('yes' in t) != self.mic_mudo:
            self.mic_mudo = 'yes' in t
            self.update()

    def viu_entrada(self, t):
        m = re.search(r'(\d+)%', t)
        novo = int(m[1]) if m else None
        if novo != self.entrada:
            self.entrada = novo
            self.update()

    # ---- atualização: outro processo baixa e instala, e a versão nova vale quando a janela for reaberta
    def procura_sozinho(self):
        if self.e['atualizar'] and not self.nova and time.time() - self.e['visto'] > 12 * 3600:
            self.procura()

    def procura(self, pediu=False):
        self.pediu = pediu
        if self.atualizador.state() == QProcess.NotRunning:
            self.atualizador.start(sys.executable, [os.path.realpath(__file__), '--update'])

    def atualizou(self, codigo, _=None):
        fala = bytes(self.atualizador.readAllStandardOutput()).decode(errors='replace').strip()
        self.e['visto'] = time.time()
        self.salva()
        if codigo == 10:
            self.nova = versao_no_disco()
        if not self.pediu:
            return
        self.pediu = False
        if codigo == 10:
            self.oferece_reabrir()
        else:
            QMessageBox.information(self, NOME, fala)

    def oferece_reabrir(self):
        texto = tr(f'A versão {self.nova} está instalada. Reabrir agora para usar?', f'Version {self.nova} is installed. Reopen now to use it?')
        if QMessageBox.question(self, NOME, texto) == QMessageBox.Yes:
            self.salva()
            for p in (self.medidor, self.ouvinte):
                p.kill()
                p.waitForFinished(500)
            os.execv(sys.executable, [sys.executable, os.path.realpath(__file__)])

    # ---- medidor
    def liga_medidor(self, sim):
        if sim and self.medidor.state() == QProcess.NotRunning:
            self.resto = b''
            self.medidor.start('parec', ['-d', SAIDA, '--raw', '--format=s16le', '--rate=16000', '--channels=2',
                                         '--latency-msec=30', f'--client-name={NOME}'])
            self.t_tela.start()
        elif not sim:
            self.t_tela.stop()
            self.medidor.terminate()

    def mede(self):
        b = self.resto + bytes(self.medidor.readAllStandardOutput())
        n = len(b) // 4 * 4
        self.resto = b[n:]
        a = array.array('h')
        a.frombytes(b[:n])
        for i in (0, 1):
            c = a[i::2]
            if c:
                v = max(max(c), -min(c))
                db = 20 * math.log10(v / 32768) if v else -90.0
                if db >= self.nivel[i]:
                    self.nivel[i], self.segura[i] = db, time.monotonic() + 0.15

    def anima(self):
        agora = time.monotonic()  # a luz segura 0,15 s e desce 12,5 dB por segundo
        self.nivel = [max(-90.0, v - 0.5) if agora > s else v for v, s in zip(self.nivel, self.segura)]
        leds = [altura(v) for v in self.nivel]
        if leds != self.leds:
            self.leds = leds
            self.update(self.area_medidor())

    def area_medidor(self):
        k, dx, dy = self.escala()
        return QRectF(MED.x() * k + dx, MED.y() * k + dy, MED.width() * k, MED.height() * k).toAlignedRect()

    def showEvent(self, ev):
        self.liga_medidor(True)

    def hideEvent(self, ev):
        self.liga_medidor(False)

    def changeEvent(self, ev):
        if ev.type() == QEvent.WindowStateChange:
            self.liga_medidor(not self.isMinimized())

    def closeEvent(self, ev):
        self.salva()
        self.escuta(False)
        self.t_vigia.stop()
        self.liga_medidor(False)
        self.ouvinte.terminate()
        self.medidor.waitForFinished(500)
        self.ouvinte.waitForFinished(500)

    def mostrar(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ---- ações
    def escuta(self, sim):
        try:
            self.motor.fala(['microphone_monitoring:' + ('1' if sim else '0')])
        except OSError:
            pass

    def rota(self):
        """Mute corta tudo; B1 apagado corta só o que vai para os programas."""
        self.clique = time.monotonic()
        self.escuta(self.e['a1'] and not self.mudo)
        QProcess.startDetached('pactl', ['set-source-mute', SAIDA, '0' if self.e['b1'] and not self.mudo else '1'])
        QTimer.singleShot(2200, self.consulta_tudo)

    def clica(self, alvo):
        if alvo == 'mudo':
            self.mudo = not self.mudo
            self.rota()
            self.update()
        elif alvo in BOT:
            self.e[alvo] = not self.e[alvo]
            if alvo in ('a1', 'b1'):
                self.rota()
            self.mudou()
        elif alvo == 'aviso':
            ee = onde()
            if self.situacao == 'fechado' and ee:
                QProcess.startDetached(ee[2][0], ee[2][1:])
            elif self.situacao == 'outro':
                self.assume()
            elif self.mic and self.mic_mudo:
                QProcess.startDetached('pactl', ['set-source-mute', self.mic, '0'])
            elif self.mic and self.entrada and self.entrada > 105:
                QProcess.startDetached('pactl', ['set-source-volume', self.mic, '100%'])

    def menu(self, lugar):
        m = QMenu(self)
        grupo = QActionGroup(m)
        for hz, nome in ((0, tr('Zumbido da tomada: não cortar', 'Mains hum: leave it')),
                         (60, tr('Cortar zumbido de 60 Hz (Brasil, EUA)', 'Cut 60 Hz hum (Americas)')),
                         (50, tr('Cortar zumbido de 50 Hz (Europa)', 'Cut 50 Hz hum (Europe, most of the world)'))):
            a = grupo.addAction(m.addAction(nome))
            a.setCheckable(True)
            a.setChecked(self.e['zumbido'] == hz)
            a.triggered.connect(lambda _=False, hz=hz: (self.e.update(zumbido=hz), self.mudou()))
        m.addSeparator()
        a = m.addAction(tr('Atualizar sozinho', 'Update automatically'))
        a.setCheckable(True)
        a.setChecked(self.e['atualizar'])
        a.toggled.connect(lambda v: (self.e.update(atualizar=v), self.mudou()))
        if self.nova:
            m.addAction(tr(f'Reabrir na versão {self.nova}', f'Reopen in version {self.nova}')).triggered.connect(self.oferece_reabrir)
        else:
            m.addAction(tr(f'Procurar atualização (versão {VERSAO})', f'Check for updates (version {VERSAO})')
                        ).triggered.connect(lambda: self.procura(True))
        m.exec(lugar)

    def digita(self, nome):
        baixo, alto = (FMIN, FMAX) if nome == 'fader' else (0.0, 10.0)
        titulo = {'fader': 'Fader Gain (dB)', 'comp': 'Comp.', 'gate': 'Gate'}[nome]
        v, ok = QInputDialog.getDouble(self, NOME, titulo, self.e[nome], baixo, alto, 1)
        if ok:
            self.e[nome] = v
            self.mudou()

    # ---- mouse e teclado
    def escala(self):
        k = min(self.width() / L, self.height() / A)
        return k, (self.width() - L * k) / 2, (self.height() - A * k) / 2

    def ponto(self, p):
        k, dx, dy = self.escala()
        return QPointF((p.x() - dx) / k, (p.y() - dy) / k)

    def alvo(self, p):
        if COR.contains(p):
            return 'cor'
        for n, c in NOBS.items():
            if math.hypot(p.x() - c.x(), p.y() - c.y()) <= RAIO + 6:
                return n
        if TUBO.adjusted(-40, 0, 40, 0).contains(p):
            return 'fader'
        for n, r in BOT.items():
            if r.contains(p):
                return n
        return 'aviso' if AVISO.contains(p) else None

    def move_cor(self, p):
        self.e['x'] = round(limita((p.x() - MEIO) / (2 * LADO), -0.5, 0.5), 3)
        self.e['y'] = round(limita((BAIXO - p.y()) / (BAIXO - ALTO), 0.0, 1.0), 3)
        self.mudou()

    def move_fader(self, p):
        self.e['fader'] = round(limita((ZERO - p.y()) / POR_DB, FMIN, FMAX), 1)
        self.mudou()

    def mousePressEvent(self, ev):
        p = self.ponto(ev.position())
        a = self.alvo(p)
        if ev.button() == Qt.RightButton:
            if a in ('fader', 'comp', 'gate'):
                self.digita(a)
            elif a == 'cor' or p.y() < COR.top():
                self.menu(ev.globalPosition().toPoint())
        if ev.button() != Qt.LeftButton:
            return
        self.pega = (a, p, self.e.get(a))
        if a == 'cor':
            self.move_cor(p)
        elif a == 'fader':
            y = ZERO - self.e['fader'] * POR_DB
            if abs(p.y() - y) > RAIO:
                self.move_fader(p)
                y = p.y()
            self.pega = (a, QPointF(p.x(), p.y() - y), None)  # a bola não pula quando você a segura fora do centro
        elif a in BOT or a == 'aviso':
            self.clica(a)

    def mouseMoveEvent(self, ev):
        if not self.pega:
            return
        a, ini, val = self.pega
        p = self.ponto(ev.position())
        if a == 'cor':
            self.move_cor(p)
        elif a == 'fader':
            self.move_fader(p - ini)
        elif a in NOBS:
            passo = 0.2 if ev.modifiers() & Qt.ShiftModifier else 1
            self.e[a] = round(limita(val + (ini.y() - p.y()) / 24 * passo, 0.0, 10.0), 1)
            self.mudou()

    def mouseReleaseEvent(self, ev):
        self.pega = None

    def mouseDoubleClickEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        a = self.alvo(self.ponto(ev.position()))
        if a == 'cor':
            self.e['x'], self.e['y'] = 0.0, 0.0
        elif a in ('comp', 'gate', 'fader'):
            self.e[a] = 0.0
        else:
            if a in BOT:
                self.clica(a)
            return
        self.pega = None
        self.mudou()

    def wheelEvent(self, ev):
        a, d = self.alvo(self.ponto(ev.position())), (1 if ev.angleDelta().y() > 0 else -1)
        if a in NOBS:
            self.e[a] = round(limita(self.e[a] + 0.1 * d, 0.0, 10.0), 1)
        elif a == 'fader':
            self.e[a] = round(limita(self.e[a] + 0.5 * d, FMIN, FMAX), 1)
        else:
            return
        self.mudou()

    def keyPressEvent(self, ev):
        dx, dy = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, 1), Qt.Key_Down: (0, -1)}.get(ev.key(), (0, 0))
        if not (dx or dy):
            return super().keyPressEvent(ev)
        self.e['x'] = round(limita(self.e['x'] + 0.01 * dx, -0.5, 0.5), 3)
        self.e['y'] = round(limita(self.e['y'] + 0.01 * dy, 0.0, 1.0), 3)
        self.mudou()

    def event(self, ev):
        if ev.type() == QEvent.ToolTip:
            QToolTip.showText(ev.globalPos(), DICA.get(self.alvo(self.ponto(ev.pos())), ''), self)
            return True
        return super().event(ev)

    # ---- desenho
    def paintEvent(self, ev):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.fillRect(ev.rect(), C['fundo'])
        k, dx, dy = self.escala()
        q.translate(dx, dy)
        q.scale(k, k)
        if self.area_medidor().contains(ev.rect()):
            self.pinta_medidor(q)
        else:
            self.pinta(q)

    def pinta(self, q):
        rotulo(q, 'INTELLI', 142, 39, 127, 34, C['intelli'], True)
        rotulo(q, 'PAN', 270, 39, 69, 34, C['pan'])
        self.pinta_cor(q)
        rotulo(q, 'Comp.', 36, 509, 87, 33, C['rotulo'])
        rotulo(q, 'AUDIBILITY', 154, 507, 192, 35, C['audib'], True)
        rotulo(q, 'Gate', 374, 509, 68, 33, C['rotulo'])
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(C['chave'], 3))
        q.drawPolyline(QPolygonF([QPointF(*p) for p in ((123, 533), (36, 533), (36, 623), (74, 623))]))
        q.drawPolyline(QPolygonF([QPointF(*p) for p in ((374, 533), (453, 533), (453, 623), (407, 623))]))
        for n, c in NOBS.items():
            self.pinta_nob(q, self.e[n], c)
        self.pinta_medidor(q)
        self.pinta_fader(q)
        for n, txt, x, larg in (('a1', 'A1', 367, 55), ('a2', 'A2', 367, 60), ('a3', 'A3', 367, 60), ('b1', 'B1', 367, 55),
                                ('b2', 'B2', 367, 60), ('mono', 'mono', 336, 98), ('solo', 'solo', 346, 74),
                                ('mudo', 'Mute', 339, 86)):
            self.pinta_botao(q, n, txt, x, larg)
        aviso = {'falta': tr('instale o Easy Effects 8 ou mais novo', 'install Easy Effects 8 or newer'),
                 'fechado': tr('Easy Effects fechado: clique para abrir', 'Easy Effects is closed: click to open'),
                 'outro': tr('outro perfil está ativo: clique para voltar', 'another preset is active: click to return'),
                 }.get(self.situacao)
        if not aviso and self.mic_mudo:
            aviso = tr('o microfone está mudo: clique para ligar', 'the microphone is muted: click to unmute')
        if not aviso and self.entrada and self.entrada > 105:
            aviso = tr(f'microfone em {self.entrada}%, pode estourar: clique', f'mic at {self.entrada}%, may clip: click')
        if aviso:
            rotulo(q, aviso, L / 2, 1516, None, 25, C['mudo'], meio=True)

    def pinta_cor(self, q):
        forma = QPainterPath()
        forma.addRoundedRect(COR, 22, 22)
        q.fillPath(forma, C['escuro'])
        q.fillPath(forma.intersected(caminho((26, 85), (231, 85), (133, 466), (26, 466))), C['claro'])
        q.setPen(QPen(QColor(255, 255, 255, 42), 3, Qt.SolidLine, Qt.FlatCap))
        q.drawLine(QPointF(54, 262.5), QPointF(426, 262.5))
        for a, b in ((148, 172), (206, 217), (247, 261), (264, 433)):
            q.drawLine(QPointF(238.5, a), QPointF(238.5, b))
        q.fillPath(caminho((238.5, 132), (228, 148), (249, 148)), QColor(255, 255, 255, 58))
        rotulo(q, 'VOICE', 50, 113, 97, 39, C['voice'])
        rotulo(q, 'Color Panel', 273, 116, 161, 37, C['painel'], True)
        rotulo(q, 'fx echo', 191, 191, 95, 37, C['eco'])
        rotulo(q, 'brightness', 173, 231, 137, 37, C['brilho'])
        rotulo(q, 'Lo', 51, 422, 35, 36, C['lohi'])
        rotulo(q, 'Hi', 404, 422, 29, 36, C['lohi'])
        x, y = MEIO + 2 * LADO * self.e['x'], BAIXO - self.e['y'] * (BAIXO - ALTO)
        q.setPen(Qt.NoPen)
        q.setBrush(C['quadrado'] if self.e['x'] or self.e['y'] else C['neutro'])
        q.drawRoundedRect(QRectF(x - 24, y - 24, 48, 48), 5, 5)

    def pinta_nob(self, q, v, c):
        aceso = v > 0.04
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(C['aro_on'] if aceso else C['aro'], 7))
        q.drawEllipse(c, RAIO - 3.5, RAIO - 3.5)
        ang = math.radians(225 - 27 * v)
        q.setPen(Qt.NoPen)
        q.setBrush(C['ponto'])
        q.drawEllipse(QPointF(c.x() + 43 * math.cos(ang), c.y() - 43 * math.sin(ang)), 9, 9)
        rotulo(q, f'{v:.1f}' if aceso else '0', c.x(), c.y(), None, 31, C['aro_on'] if aceso else C['num'], meio=True)

    def pinta_medidor(self, q):
        q.setPen(Qt.NoPen)
        q.setBrush(QColor('#3c4c58'))
        q.drawRoundedRect(MED, 12, 12)
        q.setBrush(C['moldura'])
        q.drawRoundedRect(MED.adjusted(0, 0, -3, -3), 12, 12)
        q.fillRect(QRectF(36, 753, 90, 717), QColor('black'))
        for c, x in ((0, 45), (1, 87)):
            y = altura(self.nivel[c])
            for i, (acesa, apagada) in enumerate(LEDS):
                cima, baixo = 762 + 18 * i, 777 + 18 * i
                corte = limita(y, cima, baixo)
                q.fillRect(QRectF(x, cima, 33, corte - cima), apagada)
                q.fillRect(QRectF(x, corte, 33, baixo - corte), acesa)

    def pinta_fader(self, q):
        v = self.e['fader']
        cor = '_alto' if v > 0.04 else ''  # acima de 0 dB fica vermelho
        c = QPointF(TUBO.center().x(), ZERO - v * POR_DB)
        forma, cheio = QPainterPath(), QPainterPath()
        forma.addRoundedRect(TUBO.adjusted(2, 2, -2, -2), 30, 30)
        cheio.addRect(QRectF(TUBO.left(), c.y(), TUBO.width(), TUBO.bottom() - c.y()))
        q.fillPath(forma.intersected(cheio), C['cheio' + cor])
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(C['tubo' + cor], 4.5))
        q.drawPath(forma)
        q.save()
        q.translate(c.x(), 1437)
        q.rotate(-90)
        rotulo(q, 'Fader Gain', 0, 0, 282, 50, C['letra' + cor], True)
        q.restore()
        bola = QPainterPath()
        bola.addEllipse(c, 68, 68)
        q.fillPath(bola, QColor(126, 137, 147, 222))
        q.fillPath(bola.intersected(caminho((c.x() + 36, c.y() - 72), (c.x() + 80, c.y() - 72), (c.x() + 80, c.y() + 72),
                                            (c.x() - 6, c.y() + 72))), QColor(70, 92, 108, 90))
        faixa = QPainterPath()
        faixa.addRoundedRect(QRectF(c.x() - 54, c.y() - 24, 108, 50), 8, 8)
        q.fillPath(faixa.intersected(bola), QColor(86, 101, 114))
        q.setPen(QPen(C['tubo' + cor], 8))
        q.setBrush(Qt.NoBrush)
        q.drawEllipse(c, 68, 68)
        rotulo(q, '0dB' if abs(v) < 0.05 else f'{v:.1f}', c.x(), c.y() + 1, None, 34, QColor('white'), True, True)

    def pinta_botao(self, q, nome, txt, x, larg):
        r, sim = BOT[nome], self.mudo if nome == 'mudo' else self.e[nome]
        cor = C['apagado'] if not sim else C[nome] if nome in C else C['aceso']
        q.setBrush(Qt.NoBrush)
        q.setPen(QPen(cor, 4.5))
        q.drawRoundedRect(r.adjusted(2.2, 2.2, -2.2, -2.2), 21, 21)
        y = r.center().y()
        if nome[0] in 'ab':
            q.fillPath(caminho((339, y - 17), (359, y), (339, y + 17)), cor)
        rotulo(q, txt, x, y, larg, 49, cor)


def main():
    global onde
    if '--version' in sys.argv[1:]:
        print(NOME, VERSAO)
        return 0
    if '--update' in sys.argv[1:]:  # sai com 10 se instalou uma versão nova
        try:
            nova = atualiza()
        except ForaDoInstalador as erro:
            print(NOME + ':', erro)
            return 3
        except Exception as erro:
            print(tr('Não deu para atualizar agora:', 'Could not update right now:'), erro)
            return 1
        print(tr(f'EasyMeeter {nova} instalado.', f'EasyMeeter {nova} installed.') if nova else
              tr(f'Você já está na versão mais nova ({versao_no_disco()}).', f'You already have the newest version ({versao_no_disco()}).'))
        return 10 if nova else 0
    if '--autoteste' in sys.argv[1:]:  # desenha a janela sem mostrar e sem tocar no som
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
        onde = lambda: None
        app = QApplication(sys.argv[:1])
        return 0 if Painel().grab().width() > 0 else 1
    app = QApplication(sys.argv)
    app.setApplicationName(NOME)
    app.setDesktopFileName(ID)
    app.setWindowIcon(QIcon.fromTheme(ID))
    outro = QLocalSocket()  # se já houver um aberto, traz para a frente em vez de abrir outro
    outro.connectToServer(ID)
    if outro.waitForConnected(200):
        return 0
    QLocalServer.removeServer(ID)
    porta = QLocalServer()
    porta.listen(ID)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    w = Painel()
    porta.newConnection.connect(w.mostrar)
    w.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
