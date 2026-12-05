"""Optionaler Rauschteppich fuer den AMWaveSynth-Modulator (UDP Port 8890).

STANDARD: AUS. Solange der Haken "Rauschteppich aktiv" nicht gesetzt ist, sendet dieses Modul
KEIN Paket und aendert nichts am Verhalten des Simulators (auch nicht an der Schwelle).

WAS ES TUT
----------
Der Modulator addiert Gauss-Rauschen ueber das ganze erzeugte Band. Gesteuert wird er per UDP
8890 mit "<snr_db>[:<bw_khz>[:<tilt 0|1>]]" oder "off". Der SNR bezieht sich auf einen
unmodulierten Traeger bei Ext-Gain 1.0 in 9 kHz. Rauschen und Traeger-Gain sind im Modulator
unabhaengig (Gain skaliert nur den Traeger); ein per Port 8888 abgesenkter Sender verliert also
SNR, das Rauschen bleibt konstant.

KALIBRIERUNG (Kern dieses Moduls)
---------------------------------
Der Simulator rechnet in Feldstaerke (dBuV/m). Im Gain-Modus "Physikalisch" gilt
    gain = 10^((E - L_ref)/20),   L_ref = Schwelle + Fenster      (gain 1.0 <-> L_ref)
Damit ein Sender mit der Feldstaerke E den Traeger/Rausch-Abstand E - En hat (En = Rausch-
Feldstaerke am Empfaenger), muss dem Modulator
    SNR_ref = L_ref - En
mitgeteilt werden. En folgt aus dem externen Rauschfaktor Fa nach ITU-R P.372
(kurze vertikale Monopolantenne):
    En = Fa + 20*log10(f_MHz) + 10*log10(b) - 95.5            [dBuV/m]
Hier mit f = 1 MHz (Bezugsfrequenz des Modulators) und b = 9 kHz. Im Modus "Kompatibel"
((E - Schwelle)/40) ist die Gain-Skala nicht in dB; dort ist keine physikalisch konsistente
Kalibrierung moeglich, das Rauschen bleibt dann stumm (Statuszeile weist darauf hin).

RAUSCHMODELL
------------
Fa_gesamt = Leistungssumme aus Man-made-Rauschen (Standort) und atmosphaerischem Rauschen.
  * Man-made bei 1 MHz [P.372-13, Tabelle 1]: Stadt 76,8 | Wohngebiet 72,5 | Laendlich 67,2 |
    Ruhig laendlich 53,6 dB ueber kT0*b.
  * Atmosphaerisch [aus noise_generator.py des AMWaveSynth uebernommen, dort als
    Gestaltungswerte markiert; Spanne Tag->Nacht ca. 35-40 dB nach EXTASIS]: Tag 40 |
    Daemmerung 58 | Nacht 75 | Nacht in der Gewittersaison 85 dB.
Zwei Betriebsarten:
  * "Szenario":  Standort und Tageszeit werden fest gewaehlt.
  * "Gekoppelt": Fa_atm laeuft kontinuierlich mit Simulatorzeit und Sonnenhoehe am Empfaenger
    (weicher Uebergang zwischen Tag- und Nachtwert, Sonnenhoehe +3 Grad ... -10 Grad) plus ein
    kleiner Jahreszeitenanteil (Sommer der jeweiligen Hemisphaere +-3 dB). Alle diese Zahlen
    sind Gestaltungswerte fuer ein glaubwuerdiges Klangbild, keine Messwerte.
Der Standort (Stadt/Land ...) wird immer vom Benutzer gewaehlt.

SPEKTRALE NEIGUNG
-----------------
Optional ("P.372-Neigung") schaltet den Modulator auf sein 150/400-kHz-Filterpaar (tilt=1).
Default: weiss. Hinweis: Das Filter bildet die Frequenzabhaengigkeit von Fa (-27,7 dB/Dekade) ab.
Der Simulator rechnet in Feldstaerke; dort kommt wegen En = Fa + 20*log10(f) +20 dB/Dekade
hinzu (Man-made: nur ca. -7,7 dB/Dekade). 

SCHWELLE AUS RAUSCHEN (optional)
--------------------------------
"Schwelle aus Rauschen": sens = En + C/N_min. Die Schwelle (Schiebereglerwert) wird dann ignoriert;
Sender sind hoerbar, wenn sie C/N_min ueber dem Rauschen liegen. SNR_ref ist dann Fenster + C/N_min.
"""
import math
import random
import socket

PORT = 8890
REF_BW_KHZ = 9.0            # Bezugsbandbreite des Modulators
REF_F_MHZ = 1.0             # Bezugsfrequenz (Neigung des Modulators gilt bei 1 MHz)
P372_CONST = 95.5           # dB, En = Fa + 20 log f_MHz + 10 log b - 95.5  (kurze vertikale Monopol)
SNR_MAX = 99.0              # >= 100 dB schaltet der Modulator das Rauschen ab
SNR_MIN = -20.0             # Untergrenze im Modulator
TICK_MS = 500               # Sendetakt (wie noise_generator.py) - faengt auch Paketverlust/Modulator-Neustart ab

# Man-made-Rauschen bei 1 MHz, dB ueber kT0*b   [P.372-13, Tabelle 1]
ENVIRONMENTS = (("city", 76.8), ("residential", 72.5), ("rural", 67.2), ("quiet", 53.6))
# Atmosphaerisches Rauschen bei 1 MHz, dB ueber kT0*b   [ANNAHME]
TIMES = (("day", 40.0), ("dusk", 58.0), ("night", 75.0), ("storm", 85.0))
FA_DAY, FA_NIGHT = 40.0, 75.0       # [ANNAHME] Grenzwerte der Kopplung an die Sonnenhoehe
SUN_DAY_DEG, SUN_NIGHT_DEG = 3.0, -10.0   # [ANNAHME] Sonnenhoehe fuer "Tag" / "Nacht"
SEASON_DB = 3.0                     # [ANNAHME] Sommer-Mehrrauschen der jeweiligen Hemisphaere


# ---------------------------------------------------------------- reine Rechenfunktionen
def power_sum_db(*values_db):
    return 10.0 * math.log10(sum(10.0 ** (v / 10.0) for v in values_db))


def noise_field(fa_db, f_mhz=REF_F_MHZ, bw_khz=REF_BW_KHZ):
    """Rausch-Feldstaerke En (dBuV/m, rms in bw_khz) aus dem externen Rauschfaktor Fa (ITU-R P.372)."""
    return fa_db + 20.0 * math.log10(f_mhz) + 10.0 * math.log10(bw_khz * 1000.0) - P372_CONST


def night_factor(sun_alt_deg):
    """0 = Tag ... 1 = Nacht, weicher Uebergang (Smoothstep) zwischen SUN_DAY_DEG und SUN_NIGHT_DEG."""
    x = (SUN_DAY_DEG - sun_alt_deg) / (SUN_DAY_DEG - SUN_NIGHT_DEG)
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def season_term(n_day, lat):
    """+-SEASON_DB, Maximum im Sommer der Hemisphaere des Empfaengers (Nord: ~21.6., Sued: ~21.12.)."""
    s = math.cos(2.0 * math.pi * (n_day - 172) / 365.0)
    return SEASON_DB * s * (1.0 if lat >= 0 else -1.0)


# ---------------------------------------------------------------- Lokalisierung
NOISE_STRINGS = {
    "DE": {
        "nz_title": "Hintergrundrauschen (Modulator UDP 8890)", "nz_on": "Rauschteppich aktiv",
        "nz_mode": "Modus:", "nz_modes": ["Szenario (fest)", "Gekoppelt (Zeit/Sonne)"],
        "nz_env": "Standort:", "nz_envs": ["Stadt", "Wohngebiet", "Ländlich", "Ruhig ländlich"],
        "nz_time": "Tageszeit:", "nz_times": ["Tag", "Dämmerung", "Nacht", "Nacht, Gewittersaison"],
        "nz_tilt": "P.372-Neigung", "nz_drift": "Drift", "nz_atm": "Atm. Offset (dB):",
        "nz_auto": "Schwelle aus Rauschen", "nz_cn": "C/N min (dB):",
        "nz_st": "Rauschen {en:.1f} dBµV/m (9 kHz @ 1 MHz) | SNR-Ref {snr:.1f} dB | {dom}",
        "nz_st_sens": " | Schwelle {sens:.1f} dBµV/m",
        "nz_st_phys": "inaktiv: nur im Gain-Modus „Physikalisch“ möglich",
        "nz_st_wait": "wartet auf Simulationslauf",
        "nz_doms": ["Man-made", "atmosphärisch", "gemischt"],
    },
    "EN": {
        "nz_title": "Background noise (modulator UDP 8890)", "nz_on": "Noise floor active",
        "nz_mode": "Mode:", "nz_modes": ["Scenario (fixed)", "Coupled (time/sun)"],
        "nz_env": "Site:", "nz_envs": ["City", "Residential", "Rural", "Quiet rural"],
        "nz_time": "Time of day:", "nz_times": ["Day", "Twilight", "Night", "Night, thunderstorm season"],
        "nz_tilt": "P.372 tilt", "nz_drift": "Drift", "nz_atm": "Atm. offset (dB):",
        "nz_auto": "Threshold from noise", "nz_cn": "C/N min (dB):",
        "nz_st": "Noise {en:.1f} dBµV/m (9 kHz @ 1 MHz) | SNR ref {snr:.1f} dB | {dom}",
        "nz_st_sens": " | threshold {sens:.1f} dBµV/m",
        "nz_st_phys": "inactive: only possible in gain mode \"Physical\"",
        "nz_st_wait": "waiting for a simulation run",
        "nz_doms": ["man-made", "atmospheric", "mixed"],
    },
    "FR": {
        "nz_title": "Bruit de fond (modulateur UDP 8890)", "nz_on": "Plancher de bruit actif",
        "nz_mode": "Mode :", "nz_modes": ["Scénario (fixe)", "Couplé (heure/soleil)"],
        "nz_env": "Site :", "nz_envs": ["Ville", "Zone résidentielle", "Campagne", "Campagne calme"],
        "nz_time": "Moment :", "nz_times": ["Jour", "Crépuscule", "Nuit", "Nuit, saison d’orages"],
        "nz_tilt": "Pente P.372", "nz_drift": "Dérive", "nz_atm": "Décalage atm. (dB) :",
        "nz_auto": "Seuil déduit du bruit", "nz_cn": "C/N min (dB) :",
        "nz_st": "Bruit {en:.1f} dBµV/m (9 kHz @ 1 MHz) | SNR réf. {snr:.1f} dB | {dom}",
        "nz_st_sens": " | seuil {sens:.1f} dBµV/m",
        "nz_st_phys": "inactif : possible seulement en mode de gain « Physique »",
        "nz_st_wait": "en attente d’un calcul de simulation",
        "nz_doms": ["artificiel", "atmosphérique", "mixte"],
    },
    "IT": {
        "nz_title": "Rumore di fondo (modulatore UDP 8890)", "nz_on": "Rumore di fondo attivo",
        "nz_mode": "Modo:", "nz_modes": ["Scenario (fisso)", "Accoppiato (ora/sole)"],
        "nz_env": "Sito:", "nz_envs": ["Città", "Zona residenziale", "Campagna", "Campagna tranquilla"],
        "nz_time": "Ora:", "nz_times": ["Giorno", "Crepuscolo", "Notte", "Notte, stagione dei temporali"],
        "nz_tilt": "Pendenza P.372", "nz_drift": "Deriva", "nz_atm": "Offset atm. (dB):",
        "nz_auto": "Soglia dal rumore", "nz_cn": "C/N min (dB):",
        "nz_st": "Rumore {en:.1f} dBµV/m (9 kHz @ 1 MHz) | SNR rif. {snr:.1f} dB | {dom}",
        "nz_st_sens": " | soglia {sens:.1f} dBµV/m",
        "nz_st_phys": "inattivo: possibile solo in modalità gain «Fisica»",
        "nz_st_wait": "in attesa di un calcolo di simulazione",
        "nz_doms": ["antropico", "atmosferico", "misto"],
    },
    "JP": {
        "nz_title": "バックグラウンドノイズ (変調器 UDP 8890)", "nz_on": "ノイズフロア有効",
        "nz_mode": "モード:", "nz_modes": ["シナリオ (固定)", "連動 (時刻/太陽)"],
        "nz_env": "場所:", "nz_envs": ["都市", "住宅地", "田園", "静かな田園"],
        "nz_time": "時間帯:", "nz_times": ["昼", "薄暮", "夜", "夜・雷の季節"],
        "nz_tilt": "P.372 傾斜", "nz_drift": "ドリフト", "nz_atm": "大気ノイズ補正 (dB):",
        "nz_auto": "しきい値をノイズから導出", "nz_cn": "C/N 最小 (dB):",
        "nz_st": "ノイズ {en:.1f} dBµV/m (9 kHz @ 1 MHz) | SNR基準 {snr:.1f} dB | {dom}",
        "nz_st_sens": " | しきい値 {sens:.1f} dBµV/m",
        "nz_st_phys": "無効: ゲインモード「物理」でのみ可能",
        "nz_st_wait": "シミュレーション待ち",
        "nz_doms": ["人工", "大気", "混合"],
    },
}


class NoiseEngine:
    """Haelt Einstellungen, rechnet den Rauschpegel und sendet ihn an den Modulator.

    Alle Rechenmethoden sind UI-frei (nur die Methoden ab build_ui nutzen Tk)."""

    def __init__(self, app):
        self.app = app
        self.enabled = False            # IMMER aus beim Start (Einstellungen werden gemerkt, der Schalter nicht)
        self.mode = "coupled"           # "scenario" | "coupled"
        self.env_idx, self.time_idx = 1, 2
        self.tilt, self.drift = False, True
        self.atm_offset, self.auto_sens, self.cn_min = 0.0, False, 6.0
        self.ctx = None                 # (lat, lon, n_day, time_h, sun_alt) vom letzten Simulationslauf
        self.drift_off = 0.0
        self.built = False
        self._after = None
        self._sent_any = False          # wurde je ein Paket gesendet? (dann beim Abschalten "off")
        self._sent_off = False
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    # ------------------------------------------------------------ Rechnung
    def set_context(self, lat, lon, n_day, time_h, sun_alt):
        """Wird von PropagationEngine.run_simulation() bei jedem Lauf aufgerufen."""
        self.ctx = (lat, lon, n_day, time_h, sun_alt)
        if self.built and self.enabled:
            self._refresh_status()

    def compute(self):
        """Aktuelle Rauschwerte als dict; 'state' = 'ok' | 'phys' (falscher Gain-Modus) | 'wait'."""
        fam = ENVIRONMENTS[self.env_idx][1]
        if self.mode == "scenario":
            fa = TIMES[self.time_idx][1]
        else:
            if self.ctx is None:
                return {"state": "wait"}
            lat, _lon, n_day, _t, alt = self.ctx
            fa = FA_DAY + (FA_NIGHT - FA_DAY) * night_factor(alt) + season_term(n_day, lat)
        fa += self.atm_offset
        en = noise_field(power_sum_db(fam, fa))
        dom = 1 if fa > fam + 1.0 else (0 if fam > fa + 1.0 else 2)
        out = {"state": "ok", "fam": fam, "fa": fa, "en": en, "dom": dom}
        if getattr(self.app, "gain_mode", "compat") != "physical":
            out["state"] = "phys"
            return out
        sens = en + self.cn_min if self.auto_sens else float(self.app.sens_slider.get())
        l_ref = sens + float(getattr(self.app, "gain_window", 28))
        out.update(sens=sens, l_ref=l_ref, snr=max(SNR_MIN, min(SNR_MAX, l_ref - en)))
        return out

    def effective_sens(self, slider_value):
        """Schwelle fuer die Simulation. Aus -> exakt der Schieberegler (altes Verhalten)."""
        if not (self.enabled and self.auto_sens):
            return slider_value
        c = self.compute()
        return c["sens"] if c.get("state") == "ok" else slider_value

    def _step_drift(self, c):
        if not self.drift:
            self.drift_off = 0.0
            return
        scale = 3.0 if c["fa"] >= c["fam"] - 4.0 else 1.5      # wie noise_generator.py [ANNAHME]
        self.drift_off += 0.1 * (0.0 - self.drift_off) + random.gauss(0.0, scale * 0.15)
        self.drift_off = max(-3 * scale, min(3 * scale, self.drift_off))

    # ------------------------------------------------------------ Senden
    def _send(self, text):
        try:
            self._sock.sendto(text.encode(), (self.app.udp_ip, PORT))
            self._sent_any = True
        except OSError:
            pass

    def _tick(self):
        self._after = None
        if not self.enabled:
            return
        c = self.compute()
        self._refresh_status()          # Statuszeile folgt auch Aenderungen von Gain-Modus/Schwelle
        if c.get("state") == "ok":
            self._step_drift(c)
            snr = max(SNR_MIN, min(SNR_MAX, c["snr"] + self.drift_off))
            self._send(f"{snr:.2f}:{REF_BW_KHZ:g}:{1 if self.tilt else 0}")
            self._sent_off = False
        elif not self._sent_off:
            self._send("off")          # Modus passt nicht (Kompatibel): Modulator stumm halten
            self._sent_off = True
        self._after = self.app.root.after(TICK_MS, self._tick)

    def _restart_timer(self):
        if self._after is not None:
            try: self.app.root.after_cancel(self._after)
            except Exception: pass
            self._after = None
        if self.enabled:
            self._tick()

    def shutdown(self):
        """Beim Beenden des Programms: Modulator nicht mit Rauschen zuruecklassen."""
        if self._after is not None:
            try: self.app.root.after_cancel(self._after)
            except Exception: pass
            self._after = None
        if self.enabled and self._sent_any:
            self._send("off")
        self.enabled = False

    # ------------------------------------------------------------ Einstellungen
    def _load_settings(self):
        cfg = self.app.load_config()
        if cfg.get("noise_mode") in ("scenario", "coupled"): self.mode = cfg["noise_mode"]
        for key, attr, n in (("noise_env", "env_idx", len(ENVIRONMENTS)), ("noise_time", "time_idx", len(TIMES))):
            v = cfg.get(key)
            if isinstance(v, int) and 0 <= v < n: setattr(self, attr, v)
        self.tilt = bool(cfg.get("noise_tilt", self.tilt))
        self.drift = bool(cfg.get("noise_drift", self.drift))
        self.auto_sens = bool(cfg.get("noise_auto_sens", self.auto_sens))
        for key, attr, lo, hi in (("noise_atm_offset", "atm_offset", -15.0, 15.0), ("noise_cn_min", "cn_min", 0.0, 20.0)):
            try: setattr(self, attr, max(lo, min(hi, float(cfg.get(key, getattr(self, attr))))))
            except (TypeError, ValueError): pass

    def _save_settings(self):
        self.app.save_config(noise_mode=self.mode, noise_env=self.env_idx, noise_time=self.time_idx,
                             noise_tilt=self.tilt, noise_drift=self.drift, noise_auto_sens=self.auto_sens,
                             noise_atm_offset=self.atm_offset, noise_cn_min=self.cn_min)

    # ------------------------------------------------------------ UI
    def build_ui(self, parent, row):
        import tkinter as tk
        from tkinter import ttk
        self._load_settings()
        self.frame = tk.LabelFrame(parent, padx=6, pady=2)
        self.frame.grid(row=row, column=0, columnspan=8, sticky="we", padx=10, pady=(0, 5))
        r1 = tk.Frame(self.frame); r1.pack(fill="x")
        r2 = tk.Frame(self.frame); r2.pack(fill="x")

        self.var_on = tk.BooleanVar(master=self.frame, value=False)
        self.var_tilt = tk.BooleanVar(master=self.frame, value=self.tilt)
        self.var_drift = tk.BooleanVar(master=self.frame, value=self.drift)
        self.var_auto = tk.BooleanVar(master=self.frame, value=self.auto_sens)

        self.chk_on = tk.Checkbutton(r1, variable=self.var_on, command=self._on_toggle)
        self.chk_on.pack(side="left")
        self.lbl_mode = tk.Label(r1); self.lbl_mode.pack(side="left", padx=(12, 0))
        self.cmb_mode = ttk.Combobox(r1, state="readonly", width=22); self.cmb_mode.pack(side="left", padx=3)
        self.lbl_env = tk.Label(r1); self.lbl_env.pack(side="left", padx=(12, 0))
        self.cmb_env = ttk.Combobox(r1, state="readonly", width=16); self.cmb_env.pack(side="left", padx=3)
        self.lbl_time = tk.Label(r1); self.lbl_time.pack(side="left", padx=(12, 0))
        self.cmb_time = ttk.Combobox(r1, state="readonly", width=22); self.cmb_time.pack(side="left", padx=3)
        for w in (self.cmb_mode, self.cmb_env, self.cmb_time):
            w.bind("<<ComboboxSelected>>", self._on_change)

        self.chk_tilt = tk.Checkbutton(r2, variable=self.var_tilt, command=self._on_change); self.chk_tilt.pack(side="left")
        self.chk_drift = tk.Checkbutton(r2, variable=self.var_drift, command=self._on_change); self.chk_drift.pack(side="left")
        self.lbl_atm = tk.Label(r2); self.lbl_atm.pack(side="left", padx=(10, 0))
        self.sl_atm = tk.Scale(r2, from_=-15, to=15, orient="horizontal", length=120)
        self.sl_atm.set(self.atm_offset); self.sl_atm.pack(side="left")
        self.sl_atm.bind("<ButtonRelease-1>", self._on_change)
        self.chk_auto = tk.Checkbutton(r2, variable=self.var_auto, command=self._on_change); self.chk_auto.pack(side="left", padx=(12, 0))
        self.lbl_cn = tk.Label(r2); self.lbl_cn.pack(side="left")
        self.sl_cn = tk.Scale(r2, from_=0, to=20, orient="horizontal", length=100)
        self.sl_cn.set(self.cn_min); self.sl_cn.pack(side="left")
        self.sl_cn.bind("<ButtonRelease-1>", self._on_change)

        self.lbl_status = tk.Label(self.frame, fg="grey", anchor="w", justify="left")
        self.lbl_status.pack(fill="x")
        self.built = True
        self._update_states()

    def apply_language(self, T):
        if not self.built or "nz_title" not in T:
            return
        self.frame.config(text=T["nz_title"]); self.chk_on.config(text=T["nz_on"])
        self.lbl_mode.config(text=T["nz_mode"]); self.lbl_env.config(text=T["nz_env"]); self.lbl_time.config(text=T["nz_time"])
        self.cmb_mode.config(values=T["nz_modes"]); self.cmb_mode.current(1 if self.mode == "coupled" else 0)
        self.cmb_env.config(values=T["nz_envs"]); self.cmb_env.current(self.env_idx)
        self.cmb_time.config(values=T["nz_times"]); self.cmb_time.current(self.time_idx)
        self.chk_tilt.config(text=T["nz_tilt"]); self.chk_drift.config(text=T["nz_drift"])
        self.lbl_atm.config(text=T["nz_atm"]); self.chk_auto.config(text=T["nz_auto"]); self.lbl_cn.config(text=T["nz_cn"])
        self._refresh_status()

    def _read_widgets(self):
        self.mode = "coupled" if self.cmb_mode.current() == 1 else "scenario"
        self.env_idx = max(0, self.cmb_env.current()); self.time_idx = max(0, self.cmb_time.current())
        self.tilt, self.drift, self.auto_sens = self.var_tilt.get(), self.var_drift.get(), self.var_auto.get()
        self.atm_offset, self.cn_min = float(self.sl_atm.get()), float(self.sl_cn.get())

    def _update_states(self):
        self.cmb_time.config(state="readonly" if self.mode == "scenario" else "disabled")
        self.sl_cn.config(state="normal" if self.auto_sens else "disabled")
        # Bei aktiver Schwelle-aus-Rauschen ist der Schwelle-Regler wirkungslos -> sperren
        locked = self.enabled and self.auto_sens
        if hasattr(self.app, "sens_slider"):
            self.app.sens_slider.config(state="disabled" if locked else "normal")

    def _refresh_status(self):
        if not self.built:
            return
        T = self.app.LANGUAGES[self.app.cur_lang]
        if not self.enabled:
            self.lbl_status.config(text="", fg="grey"); return
        c = self.compute()
        if c["state"] == "wait":
            self.lbl_status.config(text=T["nz_st_wait"], fg="grey")
        elif c["state"] == "phys":
            self.lbl_status.config(text=T["nz_st_phys"], fg="red")
        else:
            txt = T["nz_st"].format(en=c["en"], snr=c["snr"], dom=T["nz_doms"][c["dom"]])
            if self.auto_sens: txt += T["nz_st_sens"].format(sens=c["sens"])
            self.lbl_status.config(text=txt, fg="blue")

    def _on_change(self, event=None):
        self._read_widgets(); self._save_settings(); self._update_states(); self._refresh_status()
        if self.enabled:
            self._restart_timer()
            self.app.run_simulation(True)      # Schwelle/Gain koennen sich geaendert haben

    def _on_toggle(self):
        self._read_widgets()
        self.enabled = bool(self.var_on.get())
        self._update_states()
        if self.enabled:
            self._sent_off = False
            self._restart_timer()
        else:
            if self._after is not None:
                try: self.app.root.after_cancel(self._after)
                except Exception: pass
                self._after = None
            if self._sent_any:
                self._send("off")
            self.drift_off = 0.0
        self._refresh_status()
        self.app.run_simulation(True)          # Schwelle zurueck auf Schieberegler bzw. auf Rauschwert
