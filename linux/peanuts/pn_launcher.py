# Peanuts Native's additions to Banana Native's game window (linux/appimage/launcher.py), loaded by one line that linux/peanuts/build-appimage.sh adds to
# the staged copy (install(globals()) before its main block). Banana Native's file stays as upstream has it; what changes is done here by wrapping its
# functions and Window methods:
#   - .nsp / .xci / .nsz / .xcz files (any case) under ~/Games and removable media, and any chosen with Add a game file, are games too. Their titles are
#     read with nximport_cli (in the AppImage) and the player's own prod.keys: the file the player chose in the window (Choose prod.keys…, kept in
#     ~/.config/peanutsnative/keys.path), else NX_KEYS, else ~/.switch/prod.keys (Peanuts' builder's default). Nothing searches for, downloads or ships keys.
#     A file that could not be read is remembered with the keys file it was tried with, so it is not read again at every refresh. The window's refresh
#     reads new files in the background (a card says so) and lists their games when done; Add a game file and Prepare wait for the answer.
#   - Prepare of a title with its base game file runs Peanuts' builder (scripts/peanuts_build.py in the pack tools' source) on all of its files:
#     base + update + DLC → a .nup in ~/Games/PeanutsNative → the pack, as the Android app's Build does (peanuts-docs/development/BUILDER.md). The builder reuses the
#     .nup it made while no input is newer; when the set of files changed since the last Prepare (an update or DLC added), it makes the .nup again.
#     A title with only update / DLC files and no .nup says that its base game is missing.
#   - Only Switch 1 games (title IDs 01…) this AppImage has a host or a pack for are listed (Banana Native game files in ~/Games, Switch 2 titles, are not).
#   - Firmware… (the window's header): the console's shared fonts read from the player's own firmware (.zip or folder of its .nca files) with their prod.keys
#     by nximport_cli fonts into ~/.local/share/peanutsnative/fonts, as the Android app's Settings › Library › Firmware does; AppRun gives games that folder
#     (DM_FONT_DIR) when it has standard.ttf, else the stand-ins. Games that need a character the stand-in lacks stop at launch without it (Echoes of Wisdom).
#   - The base window's jobs run in a process group of their own (setsid), so Stop ends the whole job (the builder, the importer, the packer) and only it;
#     and its style sheet gets text colours where it sets light backgrounds, so a dark desktop theme leaves the window readable.
import os, re, shutil, signal, subprocess

PROBE_FILE = re.compile(r'^(?P<path>.+)  \((?P<n>\d+) titles?, [0-9.]+s\)$')   # as peanuts_build.py
PROBE_TITLE = re.compile(r'^\s+title (?P<title>[0-9A-Fa-f]{16})\s+app (?P<app>[0-9A-Fa-f]{16})\s+kind (?P<kind>\S+)\s+version (?P<version>\d+)\s+name "(?P<name>.*)"\s+publisher ".*"\s*$')
EXTS = ('.xci', '.nsp', '.xcz', '.nsz')   # compared lower-case
GAME_FILTER = ('Game files (*.xci *.nsp *.xcz *.nsz *.nup *.XCI *.NSP *.XCZ *.NSZ *.NUP);;All files (*)')
# The base window's style sheet sets light backgrounds (the window, the cards, the help box, the buttons) and no text colour: on a dark desktop theme the
# text took the theme's light colour. Text colours on those surfaces only (the window's own labels: `>`, so a message box, a child of the window,
# keeps the theme's colours on the theme's background)
STYLE_TEXT = """
QWidget#root > QLabel, QFrame#card QLabel, QFrame#help QLabel, QFrame#card QCheckBox, QFrame#card QRadioButton { color: #1d2330; }
QWidget#root > QLabel#detail, QFrame#card QLabel#detail { color: #5b6473; }
QWidget#root > QLabel#ok, QFrame#card QLabel#ok { color: #1f7a3a; }
QWidget#root > QLabel#todo, QFrame#card QLabel#todo { color: #9a5b00; }
QWidget#root > QLabel#bad, QFrame#card QLabel#bad { color: #a12828; }
QPushButton { color: #1d2330; }
QPushButton:disabled { color: #8a919c; }
QPushButton#primary { color: white; }
QPushButton#flat { color: #2f6fde; }
"""


def install(g):
    APPDIR, CONF, GAMES, PE, PACKS = g['APPDIR'], g['CONF'], g['GAMES'], g['PE'], g['PACKS']
    glob, QMessageBox, QFileDialog, shq, SRC = g['glob'], g['QMessageBox'], g['QFileDialog'], g['shq'], g['SRC']
    Window, hosts, ID_RE, yes = g['Window'], g['hosts'], g['ID_RE'], g['yes']
    IMPORTER = os.path.join(APPDIR, 'usr/bin/nximport_cli')
    NUPDIR = os.path.join(GAMES, 'PeanutsNative')
    PROBES = os.path.join(CONF, 'probe.tsv')
    EXTRA = os.path.join(CONF, 'game-files.txt')   # game files chosen with Add a game file outside the folders searched
    g['STYLE'] = g['STYLE'] + STYLE_TEXT

    def keys_file():
        try:
            with open(os.path.join(CONF, 'keys.path')) as r: p = r.read().strip()
            if p: return p if os.path.isfile(p) else None
        except OSError: pass
        p = os.environ.get('NX_KEYS') or os.path.expanduser('~/.switch/prod.keys')
        return p if os.path.isfile(p) else None

    def keys_stamp(keys):   # a failed read is remembered with the keys file it was tried with: other keys, another try
        try: st = os.stat(keys); return f'{keys}:{st.st_size}:{int(st.st_mtime)}'
        except (OSError, TypeError): return ''

    def is_game(f): return f.lower().endswith(EXTS)

    def extra_files():
        try:
            with open(EXTRA, encoding='utf-8') as r: return [l.rstrip('\n') for l in r if l.strip() and os.path.isfile(l.rstrip('\n'))]
        except OSError: return []

    def game_files():
        out = []
        for root, depth in [(GAMES, 2)] + [(m, 3) for m in glob.glob('/run/media/*/*') + glob.glob('/media/*/*')]:
            for k in range(1, depth + 1):
                out += [f for f in glob.glob(os.path.join(root, *(['*'] * k))) if is_game(f) and os.path.isfile(f)]
        return sorted(set(out + extra_files()))

    def probe_read(out, todo, ran, stamp):
        """the importer's probe output → path → [(app, kind, version, name)], written to the cache (a file it ran on and could not read: 'unread')"""
        res, cur = {}, None
        for line in out.splitlines():
            m = PROBE_FILE.match(line)
            if m: cur = m.group('path'); res.setdefault(cur, []); continue
            m = PROBE_TITLE.match(line)
            if m and cur is not None: res[cur].append((m.group('app').upper(), m.group('kind'), int(m.group('version')), m.group('name')))
        try:
            os.makedirs(CONF, exist_ok=True)
            with open(PROBES, 'a', encoding='utf-8') as w:
                for f, k in todo:
                    if res.get(f):
                        for t in res[f]: w.write('\t'.join(k + (t[0], t[1], str(t[2]), t[3].replace('\t', ' '))) + '\n')
                    elif ran: w.write('\t'.join(k + ('-', 'unread', '0', stamp)) + '\n')
        except OSError: pass
        return res

    bg = {'proc': None, 'files': []}   # the background probe of the window's refresh (one at a time)
    def probe_in_background(win, todo, keys, stamp):
        """the window's refresh does not wait for the importer (up to 120 s on many new files): it reads them in a QProcess and refreshes when done"""
        if bg['proc'] is not None: return
        QP = g['QProcess']; p = QP(win); p.setProcessChannelMode(QP.ProcessChannelMode.MergedChannels)
        bg['proc'], bg['files'] = p, [f for f, _ in todo]
        def done(ran):
            if bg['proc'] is not p: return
            out = bytes(p.readAll()).decode('utf-8', 'replace') if ran else ''
            bg['proc'], bg['files'] = None, []
            probe_read(out, todo, ran, stamp); win.refresh()
        p.finished.connect(lambda code, st: done(st == QP.ExitStatus.NormalExit))
        p.errorOccurred.connect(lambda err: err == QP.ProcessError.FailedToStart and done(False))
        p.start(IMPORTER, ['--keys', keys, 'probe'] + bg['files'])

    def probes(files, keys, win=None):
        """path → [(app, kind, version, name)], the files that could not be read, and the files being read in the background (win: the window, whose
        refresh does not wait); cached by path, size and time in ~/.config/peanutsnative/probe.tsv (a file that could not be read: a row of kind 'unread'
        with the keys file it was tried with)"""
        cache, failed = {}, {}
        try:
            with open(PROBES, encoding='utf-8') as r: rows = r.read().splitlines()
            for l in rows:
                p = l.split('\t')
                if len(p) != 7: continue
                if p[4] == 'unread': failed[(p[0], p[1], p[2])] = p[6]
                else:
                    t, c = (p[3], p[4], int(p[5]), p[6]), cache.setdefault((p[0], p[1], p[2]), [])
                    if t not in c: c.append(t)   # (a file read twice, by the window's background read and by Prepare: one row kept)
        except OSError: pass
        res, todo, unread, stamp = {}, [], [], keys_stamp(keys)
        for f in files:
            try: st = os.stat(f)
            except OSError: continue
            k = (f, str(st.st_size), str(int(st.st_mtime)))
            if k in cache: res[f] = cache[k]
            elif stamp and failed.get(k) == stamp: unread.append(f)
            else: todo.append((f, k))
        if todo and keys and os.access(IMPORTER, os.X_OK):
            if win is not None and g.get('QProcess') is not None:
                probe_in_background(win, todo, keys, stamp)
                return {f: ts for f, ts in res.items() if ts}, unread, [f for f, _ in todo]
            try: out, ran = subprocess.run([IMPORTER, '--keys', keys, 'probe'] + [f for f, _ in todo], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120).stdout, True
            except (OSError, subprocess.SubprocessError): out, ran = '', False   # (not remembered as unreadable: the next refresh tries again)
            res.update(probe_read(out, todo, ran, stamp))
        return {f: ts for f, ts in res.items() if ts}, unread + [f for f, _ in todo if not res.get(f)], []

    # Packs: Banana Native's pack search walks all of ~/Games, so it found Banana Native's own packs (~/Games/BananaNative/packs, another shader chain:
    # they cannot run here) and listed their games. A pack counts when it is in this AppImage's packs folder or was made with its shader chain
    bn_pack_dirs = g['pack_dirs']
    def pack_dirs():
        own, chain = os.path.realpath(PACKS) + os.sep, SRC.get('chain')
        def ours(d):
            if os.path.realpath(d).startswith(own): return True
            m = re.search(r'v-([0-9a-f]+)/', g['tsv'](os.path.join(d, 'pack.tsv')).get('shaders', ''))
            return bool(chain and m and m.group(1) == chain)
        return [d for d in bn_pack_dirs() if ours(d)]
    g['pack_dirs'] = pack_dirs

    bn_games = g['games']
    refreshing = {'win': None}   # set while the window refreshes: its games() reads new files in the background
    def games(win=None):   # (win: the window, whose refresh does not wait for new files to be read; the base window calls games() in its refresh)
        gs = bn_games()
        files = game_files(); keys = keys_file()
        found, unread, reading = probes(files, keys, win or refreshing['win'])
        names = {}
        for f, ts in found.items():
            for app, kind, ver, name in ts:
                e = gs.setdefault(app, {})
                if f not in e.setdefault('pn_files', []): e['pn_files'].append(f)
                if kind == 'base': e.setdefault('name', name); e.setdefault('pn_base', f)
                names.setdefault(app, name)
        hs = hosts()
        for i in list(gs):   # this AppImage's games only (a pack made by it stays listed), and Switch 1 games only (title IDs 01…; Switch 2's are 04…)
            if not i.startswith('01') or (i not in hs and not gs[i].get('pack')): del gs[i]
        for i, e in gs.items():
            if not e.get('pn_files'): continue
            e.setdefault('name', names.get(i, i))
            if e.get('pn_base'): e['nup'] = e['pn_base']; e['pn_import'] = True   # always through the builder: it reuses its .nup while nothing is newer
            elif not e.get('nup'): e['pn_nobase'] = True                           # an update or DLC alone: no base game to import
            else: e['pn_unused'] = e['pn_files']                                    # a .nup made before; these files need their base game file to go in
        if reading: gs['~reading'] = {'name': 'Reading new game files', 'pn_reading': reading}
        if unread: gs['~keys'] = {'name': 'Games that need your prod.keys', 'pn_keys': unread, 'pn_have_keys': bool(keys)}
        return gs
    g['games'] = games

    pn_card = Window.card
    def card(self, i, e, runnable, chain):
        from PyQt6.QtWidgets import QLabel, QPushButton
        if e.get('pn_nobase'):
            c = pn_card(self, i, {'name': e['name']}, False, chain)
            labels = c.findChildren(QLabel)
            if len(labels) >= 3:
                labels[1].setText('The base game is missing')
                labels[2].setText(f'Title ID {i}<br>Found only its update or DLC: ' + ', '.join(os.path.basename(f) for f in e['pn_files'][:4]) +
                                  '<br>Put the base game\'s file (.xci, .nsp, .xcz or .nsz) in ~/Games beside them, or choose it with “Add a game file…”.')
            return c
        if e.get('pn_reading'):
            c = pn_card(self, i, {'name': e['name']}, False, chain)
            labels = c.findChildren(QLabel); n = len(e['pn_reading'])
            if len(labels) >= 3:
                labels[1].setText(f'Reading {n} new game file{"s" if n > 1 else ""} with your keys…'); labels[1].setObjectName('todo')
                labels[2].setText('<br>'.join(os.path.basename(f) for f in e['pn_reading'][:6]) + ('<br>…' if n > 6 else '') +
                                  '<br>Their games are listed when this is done (only the first time: what is read is remembered).')
            return c
        if not e.get('pn_keys'):
            c = pn_card(self, i, e, runnable, chain)
            if e.get('pn_unused'):
                labels = c.findChildren(QLabel)
                if len(labels) >= 3:
                    labels[2].setText(labels[2].text() + '<br>Not included (their base game file is not there): ' +
                                      ', '.join(os.path.basename(f) for f in e['pn_unused'][:4]))
            return c
        c = pn_card(self, i, {'name': e['name']}, False, chain)   # Banana Native's card frame, its text replaced below
        labels = c.findChildren(QLabel)
        n = len(e['pn_keys'])
        if len(labels) >= 3:
            labels[1].setText(('The importer could not read ' if e['pn_have_keys'] else 'To read ') + f'{n} game file{"s" if n > 1 else ""}' +
                              (' with the keys file you chose' if e['pn_have_keys'] else ', Peanuts Native needs your own prod.keys'))
            labels[2].setText('<br>'.join(os.path.basename(f) for f in e['pn_keys'][:6]) + ('<br>…' if n > 6 else ''))
        b = QPushButton('Choose prod.keys…'); b.setMinimumWidth(190); b.setObjectName('primary'); b.clicked.connect(lambda: self.pn_choose_keys())
        c.layout().itemAt(1).layout().addWidget(b)
        return c
    Window.card = card

    def pn_choose_keys(self):
        f, _ = QFileDialog.getOpenFileName(self, 'Your prod.keys', os.path.expanduser('~'), 'Keys (*.keys);;All files (*)')
        if not f: return
        os.makedirs(CONF, exist_ok=True)
        with open(os.path.join(CONF, 'keys.path'), 'w') as w: w.write(f + '\n')
        try: os.remove(PROBES)
        except OSError: pass
        self.refresh()
    Window.pn_choose_keys = pn_choose_keys

    # Add a game file / Choose the game file: .xci, .nsp, .xcz, .nsz too. A .nup goes the base window's way ([title ID] in its name); another file is
    # remembered in game-files.txt when it is outside the folders searched, and its title is read like the others
    def pn_add_file(self, f, ask=True):
        if not is_game(f):
            m = ID_RE.search(os.path.basename(f))
            if not m: QMessageBox.warning(self, 'PeanutsNative', 'Its name has no [title ID] (16 hexadecimal digits in square brackets).'); return
            i = m.group(1).upper(); os.makedirs(CONF, exist_ok=True)
            with open(os.path.join(CONF, i + '.nup'), 'w') as w: w.write(f + '\n')
            self.refresh()
            if ask and i in hosts() and yes(self, 'Prepare it now? (15-40 minutes)'): self.prepare(f)
            return
        if f not in game_files():
            os.makedirs(CONF, exist_ok=True)
            with open(EXTRA, 'a', encoding='utf-8') as w: w.write(f + '\n')
        if not keys_file(): self.refresh(); return   # (its card asks for the keys)
        gs = games(); self.refresh()   # (read here, waiting for it: the refresh then finds it in the cache)
        i = next((k for k, e in gs.items() if f in e.get('pn_files', [])), None)
        if not i: QMessageBox.warning(self, 'PeanutsNative', f'{os.path.basename(f)}: its title could not be read with your keys.'); return
        e = gs[i]
        if ask and e.get('pn_base') and i in hosts() and yes(self, f'{e.get("name", i)}: prepare it now? (15-40 minutes)'): self.prepare(e['nup'])
    Window.pn_add_file = pn_add_file

    def add_nup(self):
        f, _ = QFileDialog.getOpenFileName(self, 'A game file to prepare', GAMES, GAME_FILTER)
        if f: self.pn_add_file(f)
    Window.add_nup = add_nup

    def choose_nup(self, i):
        f, _ = QFileDialog.getOpenFileName(self, 'The game file', GAMES, GAME_FILTER)
        if not f: return
        if is_game(f): return self.pn_add_file(f, ask=False)
        os.makedirs(CONF, exist_ok=True)
        with open(os.path.join(CONF, i + '.nup'), 'w') as w: w.write(f + '\n')
        self.refresh()
    Window.choose_nup = choose_nup

    def file_words(w):   # the base window's texts that name only .nup as a game file
        from PyQt6.QtWidgets import QLabel
        for l in w.findChildren(QLabel):
            t = l.text()
            if '.nup' in t:
                l.setText(t.replace('the game file (<i>.nup</i>)', 'the game file (<i>.xci</i>, <i>.nsp</i>, <i>.xcz</i>, <i>.nsz</i> or <i>.nup</i>)')
                           .replace('Put a game file (.nup) in ~/Games', 'Put a game file (.xci, .nsp, .xcz, .nsz or .nup) in ~/Games'))

    FONTS = os.path.join(os.path.dirname(PE), 'fonts')   # the fonts of the player's firmware (AppRun's DM_FONT_DIR when standard.ttf is there)
    def fonts_mine(): return os.path.isfile(os.path.join(FONTS, 'standard.ttf'))

    bn_init = Window.__init__
    def init(self):
        bn_init(self)
        from PyQt6.QtWidgets import QPushButton
        self.pn_fw = QPushButton(); self.pn_fw.clicked.connect(lambda: self.pn_choose_firmware()); self.pn_fw_text()
        top = self.layout().itemAt(0).layout(); top.insertWidget(top.count() - 3, self.pn_fw)   # before Banana Native's three header buttons
        file_words(self)
    Window.__init__ = init

    bn_refresh = Window.refresh
    def refresh(self):
        refreshing['win'] = self
        try: bn_refresh(self)
        finally: refreshing['win'] = None
        file_words(self.area.widget())
    Window.refresh = refresh

    def pn_fw_text(self):
        self.pn_fw.setText('Firmware fonts: yours' if fonts_mine() else 'Firmware…')
        self.pn_fw.setToolTip('The console\'s shared fonts, read from your own firmware. Some games stop at launch with the stand-in font (Echoes of Wisdom).')
    Window.pn_fw_text = pn_fw_text

    def pn_choose_firmware(self):
        from PyQt6.QtWidgets import QMessageBox as MB
        from PyQt6.QtCore import QProcess
        m = MB(self); m.setWindowTitle('PeanutsNative'); m.setIcon(MB.Icon.Question)
        m.setText('Some games need the console\'s shared fonts: with the stand-in font (Noto Sans) they can stop at launch (Echoes of Wisdom). '
                  'PeanutsNative reads them from your own firmware, a .zip or a folder of its .nca files, with your prod.keys.\n\n' +
                  ('The fonts of your firmware are in use now.' if fonts_mine() else 'Games get the stand-in font now.'))
        z = m.addButton('Firmware .zip…', MB.ButtonRole.AcceptRole); d = m.addButton('Firmware folder…', MB.ButtonRole.AcceptRole)
        back = m.addButton('Use the stand-in font', MB.ButtonRole.DestructiveRole) if fonts_mine() else None
        m.addButton(MB.StandardButton.Cancel); m.exec(); b = m.clickedButton()
        if back is not None and b is back: shutil.rmtree(FONTS, ignore_errors=True); self.pn_fw_text(); return
        if b is z: fw = QFileDialog.getOpenFileName(self, 'Your firmware (.zip)', os.path.expanduser('~'), 'Firmware (*.zip);;All files (*)')[0]
        elif b is d: fw = QFileDialog.getExistingDirectory(self, 'Your firmware folder (its .nca files)', os.path.expanduser('~'))
        else: return
        if not fw: return
        keys = keys_file()
        if not keys:
            QMessageBox.information(self, 'PeanutsNative', 'The firmware\'s font archives are encrypted: choose your prod.keys first.')
            self.pn_choose_keys(); keys = keys_file()
            if not keys: return
        new = FONTS + '.new'; shutil.rmtree(new, ignore_errors=True); os.makedirs(new, exist_ok=True)
        # in the background (QProcess, as Prepare): the window stays usable while a large firmware .zip is read
        p = QProcess(self); p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels); self.pn_fw_proc = p
        self.pn_fw.setEnabled(False); self.pn_fw.setText('Reading your firmware…')
        p.finished.connect(lambda code, st: self.pn_fw_done(fw, new, code == 0 and st == QProcess.ExitStatus.NormalExit))
        p.errorOccurred.connect(lambda err: err == QProcess.ProcessError.FailedToStart and self.pn_fw_done(fw, new, False))
        p.start(IMPORTER, ['--keys', keys, 'fonts', fw, new])
    Window.pn_choose_firmware = pn_choose_firmware

    def pn_fw_done(self, fw, new, ok):
        p = getattr(self, 'pn_fw_proc', None); self.pn_fw_proc = None
        out = bytes(p.readAll()).decode('utf-8', 'replace') if p else ''
        self.pn_fw.setEnabled(True)
        if not ok or not os.path.isfile(os.path.join(new, 'standard.ttf')):
            shutil.rmtree(new, ignore_errors=True); self.pn_fw_text()
            why = '\n'.join(out.strip().splitlines()[-6:]) or 'the importer did not start'
            QMessageBox.warning(self, 'PeanutsNative', f'No fonts were read from {os.path.basename(fw)}.\n\n{why}'); return
        shutil.rmtree(FONTS, ignore_errors=True); os.rename(new, FONTS); self.pn_fw_text()
        QMessageBox.information(self, 'PeanutsNative', 'Games now get the fonts of your firmware (' + ', '.join(sorted(os.listdir(FONTS))) + ').')
    Window.pn_fw_done = pn_fw_done

    # The base window's jobs (Getting the pack tools, Prepare): its start() with the job in a process group of its own. Banana Native's stop() ends
    # os.getpgid(pid), and a QProcess child is in the window's own group, so Stop could end the window; and stop_now() (closing the window while
    # preparing) ended only pack_android.py by name, not peanuts_build.py or nximport_cli
    QProcess = g['QProcess']
    def start(self, script, done):
        self.proc = QProcess(self); self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.logf = open(self.log, 'a'); self.proc.readyReadStandardOutput.connect(self.output)
        self.proc.finished.connect(lambda code, st: done(code == 0 and st == QProcess.ExitStatus.NormalExit))
        inh = ['kde-inhibit', '--power', '--screenSaver'] if shutil.which('kde-inhibit') else (['systemd-inhibit', '--what=idle:sleep', '--why=PeanutsNative'] if shutil.which('systemd-inhibit') else [])
        args = (['setsid'] if shutil.which('setsid') else []) + inh + ['sh', '-c', script]; self.proc.start(args[0], args[1:])
    Window.start = start

    def end_job(self):   # the job's own process group, never the window's
        pid = self.proc.processId() if self.proc else 0
        try:
            if pid and os.getpgid(pid) == pid and pid != os.getpgrp(): os.killpg(pid, signal.SIGTERM); return
        except OSError: pass
        if self.proc: self.proc.kill()
        subprocess.run(['pkill', '-TERM', '-f', '[s]cripts/pack_android.py'])

    def stop(self):
        if self.proc and QMessageBox.question(self, 'PeanutsNative', 'Stop preparing? The game keeps its current pack.') == QMessageBox.StandardButton.Yes:
            self.proc.finished.disconnect(); end_job(self)
            shutil.rmtree(self.out + '.new', ignore_errors=True); self.busy = None; self.proc = None; self.refresh()
    Window.stop = stop

    def stop_now(self):
        try: self.proc.finished.disconnect()
        except TypeError: pass
        end_job(self)
    Window.stop_now = stop_now

    bn_prepare = Window.prepare
    def prepare(self, nup, *args, **kw):   # (Banana Native's prepare takes nup, and in later launchers a 'full' choice too: passed on as given)
        if is_game(nup):
            gs = games()
            i = next((k for k, e in gs.items() if nup in e.get('pn_files', [])), None)
            if not i: QMessageBox.warning(self, 'PeanutsNative', f'{os.path.basename(nup)}: its title could not be read.'); return
            if not keys_file(): QMessageBox.warning(self, 'PeanutsNative', 'Choose your prod.keys first.'); return
            if not gs[i].get('pn_base'): QMessageBox.warning(self, 'PeanutsNative', f'{gs[i].get("name", i)}: the base game file is missing.'); return
            self.pn_files = sorted(gs[i]['pn_files'])
            # the files of the last Prepare of this title: a set that changed (an update or DLC added, one removed) makes the .nup again, whatever the files' times
            self.pn_record = os.path.join(CONF, i + '.inputs')
            try:
                with open(self.pn_record, encoding='utf-8') as r: before = r.read().splitlines()
            except OSError: before = None
            self.pn_force = before is not None and before != self.pn_files
            nup = nup + f'#[{i}]'   # (Banana Native's prepare reads the title from the name)
        else: self.pn_files = None
        return bn_prepare(self, nup, *args, **kw)
    Window.prepare = prepare

    bn_pack_done = Window.pack_done
    def pack_done(self, ok):
        files, rec = getattr(self, 'pn_files', None), getattr(self, 'pn_record', None)
        r = bn_pack_done(self, ok)
        if ok and files and rec and os.path.isfile(os.path.join(self.out, 'pack.tsv')):
            try:
                with open(rec, 'w', encoding='utf-8') as w: w.write('\n'.join(files) + '\n')
            except OSError: pass
        return r
    Window.pack_done = pack_done

    # Getting the pack tools counts as done only when they are there: kde-inhibit (Plasma 6) exits 0 whatever its command did, so a failed download
    # (a 404, no network) went on to the import, which then stopped on a missing venv/bin/python
    bn_tools_done = Window.tools_done
    def tools_done(self, ok):
        there = all(os.access(p, os.X_OK) for p in (os.path.join(self.src, 'linux/tools/linux-pack.sh'), os.path.join(PE, 'venv/bin/python'),
                                                    os.path.join(PE, 'dotnet/dotnet')))
        return bn_tools_done(self, ok and there)
    Window.tools_done = tools_done

    bn_run_pack = Window.run_pack
    def run_pack(self):
        if not getattr(self, 'pn_files', None): return bn_run_pack(self)
        shutil.rmtree(self.out + '.new', ignore_errors=True); self.bar.setRange(0, 0); self.step.setText('Reading the game files (your keys)…')
        os.makedirs(NUPDIR, exist_ok=True)
        script = (f'"{self.src}/linux/tools/linux-pack.sh" setup >/dev/null 2>&1 || true; '
                  f'export DM_TABLES_STORE="{PE}/tables"; "{self.src}/linux/tools/linux-pack.sh" tables {os.path.basename(self.out)} || exit 1; '   # (not in the source)
                  f'echo "stage: importing the game into a .nup (several minutes)"; '
                  f'DM_SPLIT_DIRECT=1 DMSH_VK_ZSTD_LEVEL=6 DOTNET_ROOT="{PE}/dotnet" '
                  f'"{PE}/venv/bin/python" "{self.src}/scripts/peanuts_build.py" ' + ' '.join(shq(f) for f in self.pn_files) +
                  f' --keys {shq(keys_file())} --importer {shq(IMPORTER)} --nup {shq(NUPDIR)}' + (' --force-nup' if getattr(self, 'pn_force', False) else '') +
                  f' -- -j 4 -J 6 --made-by "AppImage {SRC["commit"]}" --out "{self.out}.new"'
                  + ('' if getattr(self, 'full', True) else ' --no-shaders'))   # (no Quick choice in Banana Native 0.3.43's launcher: every shader)
        open(self.log, 'w').close(); self.start(f'NX_PACK_ENV="{PE}"; export NX_PACK_ENV; ' + script, self.pack_done)
    Window.run_pack = run_pack
