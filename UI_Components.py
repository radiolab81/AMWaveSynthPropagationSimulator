import osm_fix
import tkinter as tk
from tkinter import ttk, simpledialog
import os, glob, csv, sqlite3, time, socket, threading, random, json
from datetime import datetime, timedelta
from tkintermapview import TkinterMapView
from geopy.geocoders import ArcGIS

# Import der Engines
from Propagation_Engine import PropagationEngine
from propagation_models import available_models
from Storm_Simulation import StormEngine
from Noise_Engine import NoiseEngine, NOISE_STRINGS

# Import der RX-Antennencharakteristik
from tkinter import filedialog
from Antenna_Engine import AntennaEngine

# --- LOKALISIERUNGSDATEN (Inkl. Gewitter-Erweiterungen) ---
LANGUAGES = {
    "DE": {
        "pm_model": "Ausbreitungsmodell:", "gm_label": "Gain-Modus:", "gm_compat": "Kompatibel (linear in dB)", "gm_phys": "Physikalisch (20·log)", "gm_win": "Fenster (dB):",
        "tx_scene": "Senderlandschaft:", "tx_reload": "Ordner neu einlesen", "tx_none": "(keine Landschaft gefunden)", "tx_loading": "Lade {} ...",
        "title": "Ausbreitungssimulator für HF-Modulator Steuerung (UDP 8888)",
        "date": "Datum (TT.MM):", "time": "Uhrzeit (UTC):", "sens": "Schwelle (dBµV/m):",
        "sun": "Sonne (RX):", "pot_head": "Potential (Nacht)", "cur_head": "AKTUELLER Empfang",
        "list_hdr": "dB | Hz | Name | Modus | ms", "fast": "⏩ Fast-Forward",
        "fast_stop": "■ Stop Fast", "real": "▶ Echtzeit Start", "real_stop": "■ Echtzeit Stop",
        "rec_marker": "🏠 Empfänger", "rec_menu": "Empfänger hierher",
        "mod_menu": "Modulator", "mod_off": "Alle AUS (0.0)", "mod_max": "Alle MAX (1.0)", "mod_custom": "Gain Wert setzen...",
        "sf_title": "⛈ Gewitter-Zelle", "sf_place": "⛈ Gewitter setzen", "sf_click": "👉 Klick in Karte...",
        "sf_on": "QRN Start", "sf_off": "QRN Stop", "sf_dir": "Richtung (°):", "sf_spd": "Speed (km/h):",
        "sf_amp": "Basis-Power:", "sf_rate": "Häufigkeit:",
        "rx_ant_load" : "📡 Antenne laden...", "rx_ant_type" : "Rundstrahler (Omni)", "rx_ant_dir" : "Ausrichtung RX-Antenne:",
        "net_menu": "Netzwerk", "net_change_ip": "Ziel-IP ändern...", "net_dlg_title": "Netzwerk Einstellungen",
        "net_dlg_prompt": "Geben Sie die Ziel-IP-Adresse des Modulators ein:\n(Aktuell: {})", "net_err_title": "Fehler", "net_err_msg": "Ungültige IP-Adresse eingegeben!"
    },
    "EN": {
        "pm_model": "Propagation model:", "gm_label": "Gain mode:", "gm_compat": "Compatible (linear in dB)", "gm_phys": "Physical (20·log)", "gm_win": "Window (dB):",
        "tx_scene": "Transmitter scenario:", "tx_reload": "Rescan folders", "tx_none": "(no scenario found)", "tx_loading": "Loading {} ...",
        "title": "HF Modulator Propagation Simulator Control (UDP 8888)",
        "date": "Date (DD.MM):", "time": "Time (UTC):", "sens": "Threshold (dBµV/m):",
        "sun": "Sun (RX):", "pot_head": "Potential (Night)", "cur_head": "CURRENT Reception",
        "list_hdr": "dB | Hz | Name | Mode | ms", "fast": "⏩ Fast-Forward",
        "fast_stop": "■ Stop Fast", "real": "▶ Start Realtime", "real_stop": "■ Stop Realtime",
        "rec_marker": "🏠 Receiver", "rec_menu": "Receiver here",
        "mod_menu": "Modulator", "mod_off": "All OFF (0.0)", "mod_max": "All MAX (1.0)", "mod_custom": "Set Gain Value...",
        "sf_title": "⛈ Storm Cell", "sf_place": "⛈ Place Storm", "sf_click": "👉 Click Map...",
        "sf_on": "QRN Start", "sf_off": "QRN Stop", "sf_dir": "Dir (°):", "sf_spd": "Speed (km/h):",
        "sf_amp": "Base Power:", "sf_rate": "Frequency:",
        "rx_ant_load" : "📡 Load RX Antenna ...", "rx_ant_type" : "Omnidirectional (Omni)", "rx_ant_dir" : "RX Antenna Alignment:",
        "net_menu": "Network", "net_change_ip": "Change Target IP...", "net_dlg_title": "Network Settings",
        "net_dlg_prompt": "Enter the target IP address of the modulator:\n(Current: {})", "net_err_title": "Error", "net_err_msg": "Invalid IP address entered!"
    },
    "FR": {
        "pm_model": "Modèle de propagation :", "gm_label": "Mode de gain :", "gm_compat": "Compatible (linéaire en dB)", "gm_phys": "Physique (20·log)", "gm_win": "Fenêtre (dB) :",
        "tx_scene": "Paysage d'émetteurs :", "tx_reload": "Relire les dossiers", "tx_none": "(aucun paysage trouvé)", "tx_loading": "Chargement {} ...",
        "title": "Simulateur de propagation HF (UDP 8888)",
        "date": "Date (JJ.MM):", "time": "Heure (UTC):", "sens": "Seuil (dBµV/m):",
        "sun": "Soleil (RX):", "pot_head": "Potentiel (Nuit)", "cur_head": "Réception ACTUELLE",
        "list_hdr": "dB | Hz | Nom | Mode | ms", "fast": "⏩ Avance rapide",
        "fast_stop": "■ Arrêter", "real": "▶ Temps réel", "real_stop": "■ Arrêter",
        "rec_marker": "🏠 Récepteur", "rec_menu": "Récepteur ici",
        "mod_menu": "Modulateur", "mod_off": "Tous OFF (0.0)", "mod_max": "Tous MAX (1.0)", "mod_custom": "Régler le Gain...",
        "sf_title": "⛈ Orage", "sf_place": "⛈ Placer l'orage", "sf_click": "👉 Cliquer sur carte",
        "sf_on": "Démarrer QRN", "sf_off": "Arrêter QRN", "sf_dir": "Dir (°):", "sf_spd": "Vitesse (km/h):",
        "sf_amp": "Puissance:", "sf_rate": "Fréquence:",
        "rx_ant_load" : "📡 Charger l'antenne RX...", "rx_ant_type" : "Omnidirectionnelle (Omni)", "rx_ant_dir" : "Alignement de l'antenne RX :",
        "net_menu": "Réseau", "net_change_ip": "Modifier l'IP cible...", "net_dlg_title": "Paramètres réseau",
        "net_dlg_prompt": "Entrez l'adresse IP cible du modulateur :\n(Actuelle : {})", "net_err_title": "Erreur", "net_err_msg": "Adresse IP saisie invalide !",
        "net_menu": "Réseau", "net_change_ip": "Modifier l'IP cible...", "net_dlg_title": "Paramètres réseau",
        "net_dlg_prompt": "Entrez l'adresse IP cible du modulateur :\n(Actuelle : {})", "net_err_title": "Erreur", "net_err_msg": "Adresse IP saisie invalide !"

    },
    "IT": {
        "pm_model": "Modello di propagazione:", "gm_label": "Modalità gain:", "gm_compat": "Compatibile (lineare in dB)", "gm_phys": "Fisica (20·log)", "gm_win": "Finestra (dB):",
        "tx_scene": "Scenario trasmettitori:", "tx_reload": "Rileggi cartelle", "tx_none": "(nessuno scenario trovato)", "tx_loading": "Caricamento {} ...",
        "title": "Simulatore di propagazione HF (UDP 8888)",
        "date": "Data (GG.MM):", "time": "Ora (UTC):", "sens": "Soglia (dBµV/m):",
        "sun": "Sole (RX):", "pot_head": "Potenziale (Notte)", "cur_head": "Ricezione ATTUALE",
        "list_hdr": "dB | Hz | Nome | Modo | ms", "fast": "⏩ Avanti veloce",
        "fast_stop": "■ Ferma", "real": "▶ Tempo reale", "real_stop": "■ Ferma",
        "rec_marker": "🏠 Ricevitore", "rec_menu": "Ricevitore qui",
        "mod_menu": "Modulatore", "mod_off": "Tutto OFF (0.0)", "mod_max": "Tutto MAX (1.0)", "mod_custom": "Imposta Gain...",
        "sf_title": "⛈ Temporale", "sf_place": "⛈ Piazza temporale", "sf_click": "👉 Clicca sulla mappa",
        "sf_on": "Avvia QRN", "sf_off": "Ferma QRN", "sf_dir": "Dir (°):", "sf_spd": "Velocità:",
        "sf_amp": "Potenza:", "sf_rate": "Frequenza:",
        "rx_ant_load" : "📡 Carica antenna RX...", "rx_ant_type" : "Omnidirezionale (Omni)", "rx_ant_dir" : "Allineamento antenna RX :",
         "net_menu": "Rete", "net_change_ip": "Cambia IP di destinazione...", "net_dlg_title": "Impostazioni di rete",
        "net_dlg_prompt": "Inserisci l'indirizzo IP di destinazione del modulatore:\n(Attuale: {})", "net_err_title": "Errore", "net_err_msg": "Indirizzo IP inserito non valido!"

    },
    "JP": {
        "pm_model": "伝搬モデル:", "gm_label": "ゲインモード:", "gm_compat": "互換 (dBで線形)", "gm_phys": "物理 (20·log)", "gm_win": "ウィンドウ (dB):",
        "tx_scene": "送信所シナリオ:", "tx_reload": "フォルダを再読込", "tx_none": "(シナリオなし)", "tx_loading": "{} を読み込み中 ...",
        "title": "HFモジュレーター伝搬シミュレーター (UDP 8888)",
        "date": "日付 (日.月):", "time": "時刻 (UTC):", "sens": "しきい値 (dBµV/m):",
        "sun": "太陽 (RX):", "pot_head": "ポテンシャル (夜間)", "cur_head": "現在の受信状態",
        "list_hdr": "dB | Hz | 放送局名 | モード | ms", "fast": "⏩ 早送り",
        "fast_stop": "■ 停止", "real": "▶ リアルタイム開始", "real_stop": "■ 停止",
        "rec_marker": "🏠 受信機", "rec_menu": "受信機をここに設置",
        "mod_menu": "変調器", "mod_off": "全オフ (0.0)", "mod_max": "全最大 (1.0)", "mod_custom": "ゲイン値を設定...",
        "sf_title": "⛈ 雷雨セル", "sf_place": "⛈ 雷雨を配置", "sf_click": "👉 地図をクリック...",
        "sf_on": "QRN 開始", "sf_off": "QRN 停止", "sf_dir": "方向 (°):", "sf_spd": "速度 (km/h):",
        "sf_amp": "基本電力:", "sf_rate": "頻度:",
        "rx_ant_load" : "📡 RXアンテナを読み込む...", "rx_ant_type" : "無指向性 (オムニ)", "rx_ant_dir" : "RXアンテナ方向:",
        "net_menu": "ネットワーク", "net_change_ip": "ターゲットIPを変更...", "net_dlg_title": "ネットワーク設定",
        "net_dlg_prompt": "モジュレーターのターゲットIPアドレスを入力してください:\n(現在: {})", "net_err_title": "エラー", "net_err_msg": "無効なIPアドレスが入力されました！"
    }
}

# Titel der Bedienrahmen im Simulationsfenster
FRAME_STRINGS = {
    "DE": {"fr_time": "Simulationszeit", "fr_rx": "Empfänger", "fr_src": "Senderlandschaft & Modell", "fr_out": "Modulator-Ausgabe"},
    "EN": {"fr_time": "Simulation time", "fr_rx": "Receiver", "fr_src": "Transmitters & model", "fr_out": "Modulator output"},
    "FR": {"fr_time": "Temps de simulation", "fr_rx": "Récepteur", "fr_src": "Émetteurs et modèle", "fr_out": "Sortie modulateur"},
    "IT": {"fr_time": "Tempo di simulazione", "fr_rx": "Ricevitore", "fr_src": "Trasmettitori e modello", "fr_out": "Uscita modulatore"},
    "JP": {"fr_time": "シミュレーション時刻", "fr_rx": "受信機", "fr_src": "送信所とモデル", "fr_out": "変調器出力"},
}
for _code, _strings in FRAME_STRINGS.items():
    if _code in LANGUAGES: LANGUAGES[_code].update(_strings)

# Texte des optionalen Rauschteppichs in die Sprachtabellen einhaengen
for _code, _strings in NOISE_STRINGS.items():
    if _code in LANGUAGES: LANGUAGES[_code].update(_strings)

class RadioMapApp:
    def __init__(self, root):
        self.root = root
        self.cur_lang = "DE"
        self.LANGUAGES = LANGUAGES
        
        # Engines initialisieren
        self.prop_engine = PropagationEngine(self)
        self.storm_engine = StormEngine(self)
        self.antenna_engine = AntennaEngine(self)
        self.noise_engine = NoiseEngine(self)   # optional, Standard: aus
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # UDP Setup für externen Modulator (Gain & Sferics Split)
        #self.udp_ip = "127.0.0.1"; self.udp_port_gain = 8888; self.udp_port_sferics = 8889
        # Konfiguration laden
        self.config_file = "app_config.json"
        self.udp_ip = self.load_ip_config()
        self.tx_root = "tx_sites"               # Basisordner; Unterordner = Senderlandschaften
        self.current_scene = self.load_config().get("tx_scene")

        # UDP Setup für externen Modulator (Gain & Sferics Split)
        self.udp_port_gain = 8888; self.udp_port_sferics = 8889
        self.sock_gain = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock_sferics = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        # GPS Empfang / new RX Location over UDP 8886
        self.gps_udp_port = 8886
        threading.Thread(target=self.udp_gps_listener, daemon=True).start()

        # --- UDP Antennen-Steuerung (Port 8887) ---
        self.udp_heading_port = 8887
        self.target_heading = 0.0   # Der Wert, der vom Netzwerk kommt
        self.current_heading = 0.0  # Der Wert, der aktuell in der UI gezeichnet ist
        threading.Thread(target=self.udp_heading_listener, daemon=True).start()
        self.root.after(50, self.process_udp_heading) # Den Taktgeber für die flüssige UI-Aktualisierung starten (50ms = 20 FPS)

        self.is_realtime_running = False; self.is_fast_running = False; self.last_pc_minute = -1

        # 1. Datenbank & Geocoder Initialisierung
        self.db_path = "geocache_radio.db"
        self.conn = sqlite3.connect(self.db_path); self.cursor = self.conn.cursor()
        self.cursor.execute('CREATE TABLE IF NOT EXISTS locations (key TEXT PRIMARY KEY, lat REAL, lon REAL)')
        self.conn.commit()
        self.geolocator = ArcGIS(timeout=10)

        # 2. Karten-Widget Setup
        self.map_widget = TkinterMapView(self.root, width=1200, height=900)
        self.map_widget.pack(fill="both", expand=True)
        osm_fix.setup_map(self.map_widget)  # OSM-Policy: Tile-URL + Attribution
        # --- FIXIERTER BLITZ-BUTTON UNTEN LINKS IN MAP_WND---
        self.btn_map_sferics = tk.Button(
            self.map_widget, 
            text="⚡", 
            font=("Arial", 20, "bold"),
            bg="#f0f0f0",
            fg="orange",
            width=2,
            height=1,
            relief="raised",
            command=self.toggle_storm_panel # Öffnet das neue Kindfenster
        )
        # Positionierung: 20 Pixel vom linken Rand, 20 Pixel vom unteren Rand
        self.btn_map_sferics.place(relx=0, rely=1.0, x=20, y=-20, anchor="sw")

        self.receiver_coords = (52.52, 13.40); self.receiver_marker = None
        self.map_widget.set_position(52.52, 13.40); self.map_widget.set_zoom(5)
        self.map_widget.add_left_click_map_command(self.storm_engine.place_storm_callback)
        
        self.setup_menu()
        self.open_simulation_window()
        self.refresh_scenes(load=True)
        self.change_language("DE")


    def load_config(self):
        """Liest die komplette Konfiguration (leeres Dict, falls nicht vorhanden/defekt)."""
        try:
            with open(self.config_file, 'r') as f:
                cfg = json.load(f)
                return cfg if isinstance(cfg, dict) else {}
        except Exception:
            return {}

    def save_config(self, **updates):
        """Schreibt Werte in die Config, ohne andere Einträge zu überschreiben."""
        cfg = self.load_config()
        cfg.update(updates)
        try:
            with open(self.config_file, 'w') as f:
                json.dump(cfg, f, indent=2)
        except Exception as e:
            print(f"Config konnte nicht gespeichert werden: {e}")

    def load_ip_config(self):
        """Lädt die IP aus der Config-Datei oder gibt localhost zurück."""
        return self.load_config().get("udp_ip", "127.0.0.1")

    def save_ip_config(self, new_ip):
        self.save_config(udp_ip=new_ip)

    def change_target_ip(self):
        """Öffnet einen Dialog zur Eingabe einer neuen IP-Adresse."""
        T = self.LANGUAGES[self.cur_lang] # Aktuelle Sprache laden
        new_ip = simpledialog.askstring(
            T["net_dlg_title"], 
            T["net_dlg_prompt"].format(self.udp_ip),
            initialvalue=self.udp_ip,
            parent=self.root
        )
        
        if new_ip:
            new_ip = new_ip.strip()
            # Einfache Validierung (verhindert Abstürze bei Quatsch-Eingaben)
            try:
                socket.inet_aton(new_ip) # Prüft, ob es eine gültige IPv4 Struktur hat
                self.udp_ip = new_ip
                self.save_ip_config(new_ip)
                
                # Fenstertitel updaten, damit man sofort sieht, wohin gesendet wird
                self.update_window_titles()
                
            except socket.error:
                tk.messagebox.showerror(T["net_err_title"], T["net_err_msg"])

    def update_window_titles(self):
        """Aktualisiert die Titelzeile mit der aktuellen IP."""
        T = self.LANGUAGES[self.cur_lang]
        # Ersetzt "(UDP 8888)" dynamisch mit der IP
        base_title = T["title"].replace("(UDP 8888)", f"({self.udp_ip} : UDP 8888)")
        self.root.title(base_title)
        if hasattr(self, 'sim_win') and self.sim_win.winfo_exists():
            self.sim_win.title(base_title)


    def udp_gps_listener(self):
        """Lauscht auf Port 8886 auf Koordinaten vom Navi."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("0.0.0.0", self.gps_udp_port))
        
        while True:
            try:
                data, _ = sock.recvfrom(1024)
                # Format: "lat,lon" (z.B. "50.5200,11.4000")
                coords_str = data.decode('utf-8').strip().split(',')
                if len(coords_str) == 2:
                    lat = float(coords_str[0])
                    lon = float(coords_str[1])
                    
                    # Update an den Haupt-Thread übergeben
                    self.root.after_idle(self.set_receiver, (lat, lon))
            except:
                pass

    def udp_heading_listener(self):
        """Lauscht auf Port 8887. Verarbeitet HDG-Steuerung und sendet MSI/ANT-Antenenncharakteristik sowie Senderdaten an Trainee App."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("0.0.0.0", self.udp_heading_port))
        
        while True:
            try:
                # 'addr' enthält ein Tupel: (IP-Adresse, Port) des Schüler-PCs
                data, addr = sock.recvfrom(2048) 
                message = data.decode('utf-8').strip()
                
                # FALL 1: Schüler bittet um das aktuelle Antennendiagramm
                if message == "GET_CONFIG":
                    if hasattr(self, 'antenna_engine') and self.antenna_engine.is_active:
                        # Wir nehmen das genordete 360°-Diagramm aus der Engine
                        pattern_data = self.antenna_engine.horizontal_pattern
                        
                        # Wir verpacken das Dictionary als JSON-String und senden es zurück
                        response = json.dumps({
                            "status": "OK",
                            "filename": os.path.basename(self.antenna_engine.filename),
                            "pattern": pattern_data
                        })
                        sock.sendto(response.encode('utf-8'), addr)
                    else:
                        # Falls der Ausbilder noch keine Antenne geladen hat
                        response = json.dumps({"status": "NO_ANTENNA_LOADED"})
                        sock.sendto(response.encode('utf-8'), addr)


                # FALL 2: Schüler bittet um die Liste aller Senderstandorte
                elif message == "GET_TRANSMITTERS":
                    tx_list = []
                    
                    # Wir iterieren über alle Marker, die aktuell auf der Karte gezeichnet sind
                    for marker in self.map_widget.canvas_marker_list:
                        # Wir prüfen, ob der Marker ein 'data' Attribut hat (filtert den blauen RX-Marker heraus)
                        if hasattr(marker, 'data') and isinstance(marker.data, dict) and "freq" in marker.data:
                            tx_list.append({
                                "lat": marker.position[0],
                                "lon": marker.position[1],
                                "freq": marker.data.get("freq")
                                #"kw": marker.data.get("kw"),
                                #"prog": marker.data.get("prog")
                            })
                    
                    # Alles als JSON verpacken
                    response = json.dumps({
                        "status": "OK",
                        "transmitters": tx_list
                    })
                    sock.sendto(response.encode('utf-8'), addr)
                
                # FALL 3: Schüler sendet einen neuen Drehwinkel (z.B. "HDG:145.5")
                elif message.startswith("HDG:"):
                    try:
                        val_str = message.split(":")[1]
                        new_heading = float(val_str) % 360.0
                        self.target_heading = new_heading
                    except (IndexError, ValueError):
                        pass # Fehlerhaftes Format ignoriert
                        
            except Exception as e:
                print(f"Fehler im UDP-Kombilistener: {e}")



    def process_udp_heading(self):
        """Puffert die Hardware-Inputs und updatet UI & Engine max 20x pro Sekunde."""
        # Wir führen das Update nur aus, wenn überhaupt eine Antenne geladen ist
        if hasattr(self, 'antenna_engine') and self.antenna_engine.is_active:
            
            # Hat sich der Wert seit dem letzten Tick verändert?
            if self.target_heading != self.current_heading:
                self.current_heading = self.target_heading
                
                # 1. UI Slider visuell nachführen
                self.sl_ant_dir.set(self.current_heading)
                
                # 2. Bestehende Logik triggern (berechnet Dämpfung, zeichnet Polygon, sendet UDP 8888)
                self.update_antenna_heading(self.current_heading)
                
        # Schleife fortsetzen (Pumpt alle 50ms)
        self.root.after(50, self.process_udp_heading)


    def setup_menu(self):
        self.menubar = tk.Menu(self.root)

        # 1. Sprachen-Menü
        lang_menu = tk.Menu(self.menubar, tearoff=0)
        for c, n in [("DE","Deutsch"),("EN","English"),("FR","Français"),("IT","Italiano"),("JP","日本語")]:
            lang_menu.add_command(label=n, command=lambda code=c: self.change_language(code))
        self.menubar.add_cascade(label="Language", menu=lang_menu)

        # 2. Modulator-Menü
        self.mod_menu = tk.Menu(self.menubar, tearoff=0)
        self.menubar.add_cascade(menu=self.mod_menu)

        # 3. Netzwerk-Menü
        self.net_menu = tk.Menu(self.menubar, tearoff=0)
        self.net_menu.add_command(label="Ziel-IP ändern...", command=self.change_target_ip)
        self.menubar.add_cascade(label="Netzwerk", menu=self.net_menu)

        self.root.config(menu=self.menubar)

    def update_sferics_button_color(self):
        if hasattr(self, 'storm_engine') and self.storm_engine.storm_active:
            self.btn_map_sferics.config(bg="yellow", fg="red")
        else:
            self.btn_map_sferics.config(bg="#f0f0f0", fg="orange")

    def change_language(self, code):
        self.cur_lang = code
        T = LANGUAGES[code]

        # UI-Updates im Simulationsfenster
        #self.root.title(T["title"]); self.sim_win.title(T["title"])
        self.update_window_titles()
        self.frm_time.config(text=T["fr_time"]); self.frm_rx.config(text=T["fr_rx"])
        self.frm_src.config(text=T["fr_src"]); self.frm_out.config(text=T["fr_out"])
        self.lbl_date_desc.config(text=T["date"]); self.lbl_time_desc.config(text=T["time"])
        self.lbl_scene_desc.config(text=T["tx_scene"])
        self.lbl_model_desc.config(text=T["pm_model"]); self.lbl_gm_desc.config(text=T["gm_label"])
        self.lbl_gm_win.config(text=T["gm_win"])
        self.cmb_gain_mode.config(values=[T["gm_compat"], T["gm_phys"]])
        self.cmb_gain_mode.current(1 if self.gain_mode == "physical" else 0)
        self.lbl_sens_desc.config(text=T["sens"]); self.lbl_pot_title.config(text=T["pot_head"])
        self.lbl_cur_title.config(text=f"{T['cur_head']} ({T['list_hdr']})")

        # Gewitter-UI Updates
        self.sf_frame.config(text=T["sf_title"]); self.lbl_sf_dir.config(text=T["sf_dir"])
        self.lbl_sf_spd.config(text=T["sf_spd"]); self.lbl_sf_amp.config(text=T["sf_amp"])
        self.lbl_sf_rate.config(text=T["sf_rate"])

        if hasattr(self, 'storm_win'):
            self.storm_win.title(T["sf_title"])

        if not self.storm_engine.storm_placement_mode:
            self.btn_place_storm.config(text=T["sf_place"])

        self.btn_sferics.config(text=T["sf_off"] if self.storm_engine.storm_active else T["sf_on"])

        # Antennencharakteristik
        self.btn_load_ant.config(text=T["rx_ant_load"])
        self.lbl_ant_dir.config(text=T["rx_ant_dir"])

        # Prüfen: Ist der Clear-Button deaktiviert? Dann ist KEINE Antenne geladen.
        if str(self.btn_clear_ant["state"]) == "disabled":
            self.lbl_ant_status.config(text=T["rx_ant_type"], fg="grey")
        else:
            # Falls doch, behalten wir zwingend den blau geschriebenen Dateinamen!
            if hasattr(self, 'antenna_engine') and hasattr(self.antenna_engine, 'filename'):
                self.lbl_ant_status.config(text=self.antenna_engine.filename, fg="blue")
        # Button-Texte
        self.btn_fast.config(text=T["fast_stop"] if self.is_fast_running else T["fast"])
        self.btn_realtime.config(text=T["real_stop"] if self.is_realtime_running else T["real"])

        # --- FIX FÜR RECHTSKLICK-MENÜ ---
        self.map_widget.right_click_menu_commands = [] 
        self.map_widget.add_right_click_menu_command(label=T["rec_menu"], command=self.set_receiver, pass_coords=True)

        # --- MODULATOR MENÜ AKTUALISIEREN ---
        self.mod_menu.delete(0, tk.END)
        self.mod_menu.add_command(label=T["mod_off"], command=lambda: self.set_global_gain_value(0.0))
        self.mod_menu.add_command(label=T["mod_max"], command=lambda: self.set_global_gain_value(1.0))
        self.mod_menu.add_command(label=T["mod_custom"], command=self.set_global_gain_dialog)
        # Setzt den Titel des 2. Menü-Eintrags
        self.menubar.entryconfig(2, label=T["mod_menu"])

        # Netzwerk-Menü aktualisieren
        self.net_menu.delete(0, tk.END)
        self.net_menu.add_command(label=T["net_change_ip"], command=self.change_target_ip)
        self.menubar.entryconfig(3, label=T["net_menu"])

        # Marker-Text anpassen        
        if self.receiver_marker: self.receiver_marker.set_text(T["rec_marker"])

        self.noise_engine.apply_language(T)
        self.run_simulation()

    # --- AUSBREITUNGSMODELL / GAIN-MODUS (Umschalten zur Laufzeit, kein Neustart noetig) ---
    def on_model_change(self, event=None):
        name = self.cmb_model.get()
        self.prop_engine.set_model(name)
        self.save_config(prop_model=name)
        self.run_simulation(True)   # alte, nun stumme Sender bekommen per Diff-Logik Gain 0.0

    def on_gain_mode_change(self, event=None):
        self.gain_mode = "physical" if self.cmb_gain_mode.current() == 1 else "compat"
        self.sl_gain_win.config(state="normal" if self.gain_mode == "physical" else "disabled")
        self.save_config(gain_mode=self.gain_mode)
        self.run_simulation(True)

    def on_gain_window_change(self, event=None):
        self.gain_window = int(self.sl_gain_win.get())
        self.save_config(gain_window=self.gain_window)
        self.run_simulation(True)

    def on_close(self):
        """Beim Beenden einen evtl. aktiven Rauschteppich im Modulator abschalten."""
        try: self.noise_engine.shutdown()
        except Exception: pass
        self.root.destroy()

    # --- WRAPPER FÜR ENGINES ---
    def run_simulation(self, send_udp=False): self.prop_engine.run_simulation(send_udp)
    def toggle_sferics(self): self.storm_engine.toggle_sferics()
    def apply_storm_profile(self, event=None): self.storm_engine.apply_storm_profile(event)

    def set_receiver(self, coords):
        self.receiver_coords = coords
        #if self.receiver_marker: self.receiver_marker.delete() 
        if self.receiver_marker is None:
            self.receiver_marker = self.map_widget.set_marker(
                *coords, 
                text=self.LANGUAGES[self.cur_lang]["rec_marker"], 
                marker_color_outside="blue"
            )
        self.receiver_marker.set_position(*coords)
        self.map_widget.set_position(*coords)
        self.run_simulation()

    def open_simulation_window(self):
        self.sim_win = tk.Toplevel(self.root);
        self.sim_win.protocol("WM_DELETE_WINDOW", lambda: None)
        self.sim_win.geometry("1200x860")

        ctrl = tk.Frame(self.sim_win, pady=10); ctrl.pack(fill="x")
        ctrl.columnconfigure(0, weight=1, uniform="grp"); ctrl.columnconfigure(1, weight=1, uniform="grp")

        # --- VIER THEMEN-RAHMEN (Titel werden in change_language gesetzt) ---
        #   Simulationszeit | Empfänger
        #   Senderlandschaft & Modell | Modulator-Ausgabe
        #   Hintergrundrauschen (eigener Rahmen in Noise_Engine, volle Breite)
        def _group(r, c):
            f = tk.LabelFrame(ctrl, padx=6, pady=4); f.grid(row=r, column=c, sticky="nsew", padx=10, pady=(0, 6)); return f
        self.frm_time = _group(0, 0); self.frm_rx = _group(0, 1)
        self.frm_src = _group(1, 0);  self.frm_out = _group(1, 1)

        # ---------------- Rahmen "Simulationszeit" ----------------
        # UI Elemente für Lokalisation als Instanzvariablen
        ft = self.frm_time
        self.lbl_date_desc = tk.Label(ft)
        self.lbl_date_desc.grid(row=0, column=0, sticky="e")

        self.ent_date = tk.Entry(ft, width=10)
        # alt: self.ent_date.insert(0, "15.10.");
        # Startdatum = Systemdatum (nur Tag.Monat); 29.02. -> 28.02., da intern mit Nicht-Schaltjahr 1975 gerechnet wird
        _now = datetime.now()
        self.ent_date.insert(0, "28.02." if (_now.month, _now.day) == (2, 29) else _now.strftime("%d.%m."))
        self.ent_date.grid(row=0, column=1, padx=3)

        self.lbl_time_desc = tk.Label(ft); self.lbl_time_desc.grid(row=0, column=2, padx=(10, 0))
        self.lbl_time_val = tk.Label(ft, text="12:00", font=("Arial", 10, "bold"), width=6)
        self.lbl_time_val.grid(row=0, column=3)

        self.time_slider = tk.Scale(ft, from_=0, to=23.99, resolution=0.01, orient="horizontal", length=160, showvalue=0, command=self.update_time_label)
        self.time_slider.set(12.0); self.time_slider.grid(row=0, column=4)
        self.time_slider.bind("<ButtonRelease-1>", lambda e: self.run_simulation())

        self.lbl_sun = tk.Label(ft, font=("Arial", 10)); self.lbl_sun.grid(row=1, column=0, columnspan=5, sticky="w", pady=2)

        # Realtime Button
        self.btn_realtime = tk.Button(ft, command=self.toggle_realtime, width=14)
        self.btn_realtime.grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))

        # Fast-Forward Button
        self.btn_fast = tk.Button(ft, command=self.toggle_fastforward, width=14)
        self.btn_fast.grid(row=2, column=2, columnspan=3, sticky="w", padx=(10, 0), pady=(2, 0))

        # ---------------- Rahmen "Empfänger" (Antenne + Schwelle) ----------------
        fr = self.frm_rx
        self.btn_load_ant = tk.Button(fr, text="📡 Antenne laden...", command=self.load_antenna_dialog, width=22)
        self.btn_load_ant.grid(row=0, column=0, sticky="ew", pady=2)

        self.btn_clear_ant = tk.Button(fr, text="❌", command=self.clear_antenna, state="disabled", width=3, fg="red")
        self.btn_clear_ant.grid(row=0, column=1, padx=4, pady=2)

        self.lbl_ant_status = tk.Label(fr, text="Rundstrahler (Omni)", fg="grey")
        self.lbl_ant_status.grid(row=0, column=2, sticky="w", padx=5)

        self.lbl_ant_dir = tk.Label(fr, text="Ausrichtung RX-Antenne:")
        self.lbl_ant_dir.grid(row=1, column=0, sticky="e")

        self.sl_ant_dir = tk.Scale(fr, from_=0, to=359, orient="horizontal", length=200, state="disabled", command=self.update_antenna_heading)
        self.sl_ant_dir.set(0)
        self.sl_ant_dir.grid(row=1, column=1, columnspan=2, sticky="w")

        self.lbl_sens_desc = tk.Label(fr)
        self.lbl_sens_desc.grid(row=2, column=0, sticky="e")

        self.sens_slider = tk.Scale(fr, from_=10, to=90, orient="horizontal", length=200)
        self.sens_slider.set(44)
        self.sens_slider.grid(row=2, column=1, columnspan=2, sticky="w")
        self.sens_slider.bind("<ButtonRelease-1>", lambda e: self.run_simulation())

        # ---------------- Rahmen "Senderlandschaft & Modell" ----------------
        fs_ = self.frm_src
        self.lbl_scene_desc = tk.Label(fs_); self.lbl_scene_desc.grid(row=0, column=0, sticky="e")
        self.cmb_scene = ttk.Combobox(fs_, state="readonly", width=24)
        self.cmb_scene.grid(row=0, column=1, padx=3, pady=2)
        self.cmb_scene.bind("<<ComboboxSelected>>", lambda e: self.load_scene(self.cmb_scene.get()))
        self.btn_scene_reload = tk.Button(fs_, text="⟳", command=lambda: self.refresh_scenes(load=True), width=2)
        self.btn_scene_reload.grid(row=0, column=2)
        self.lbl_scene_status = tk.Label(fs_, fg="grey"); self.lbl_scene_status.grid(row=0, column=3, sticky="w", padx=4)

        # --- AUSBREITUNGSMODELL ---
        cfg = self.load_config()
        self.lbl_model_desc = tk.Label(fs_); self.lbl_model_desc.grid(row=1, column=0, sticky="e")
        models = available_models()
        self.cmb_model = ttk.Combobox(fs_, state="readonly", width=30, values=models)
        start_model = cfg.get("prop_model") if cfg.get("prop_model") in models else models[0]
        self.cmb_model.set(start_model); self.prop_engine.set_model(start_model)
        self.cmb_model.grid(row=1, column=1, columnspan=3, sticky="w", padx=3, pady=2)
        self.cmb_model.bind("<<ComboboxSelected>>", self.on_model_change)

        # ---------------- Rahmen "Modulator-Ausgabe" (Gain-Modus + Fenster) ----------------
        fo = self.frm_out
        self.gain_mode = cfg.get("gain_mode", "compat") if cfg.get("gain_mode") in ("compat", "physical") else "compat"
        # Fenster > 32 dB schneidet am Modulator die Modulationstiefe schwacher Sender ab
        # (total_gain_int = (int)(agc * gain * 64) wird 0).
        try: self.gain_window = max(20, min(32, int(cfg.get("gain_window", 28))))
        except (TypeError, ValueError): self.gain_window = 28
        self.lbl_gm_desc = tk.Label(fo); self.lbl_gm_desc.grid(row=0, column=0, sticky="e")
        self.cmb_gain_mode = ttk.Combobox(fo, state="readonly", width=24)
        self.cmb_gain_mode.grid(row=0, column=1, sticky="w", padx=3, pady=2)
        self.cmb_gain_mode.bind("<<ComboboxSelected>>", self.on_gain_mode_change)
        self.lbl_gm_win = tk.Label(fo); self.lbl_gm_win.grid(row=1, column=0, sticky="e")
        self.sl_gain_win = tk.Scale(fo, from_=20, to=32, orient="horizontal", length=160, showvalue=1)
        self.sl_gain_win.set(self.gain_window); self.sl_gain_win.grid(row=1, column=1, sticky="w")
        self.sl_gain_win.bind("<ButtonRelease-1>", self.on_gain_window_change)
        self.sl_gain_win.config(state="normal" if self.gain_mode == "physical" else "disabled")

        # ---------------- Rahmen "Hintergrundrauschen" (volle Breite, Standard: aus) ----------------
        self.noise_engine.build_ui(ctrl, row=2)

        # --- EIGENES KIND-FENSTER FÜR STORM PANEL ---
        #self.btn_toggle_storm = tk.Button(self.sim_win, text="⛈ Sferics Fenster öffnen", command=self.toggle_storm_panel, bg="#d5dbdb")
        #self.btn_toggle_storm.pack(fill="x", padx=10, pady=2)

        # Neues Fenster erstellen, aber sofort verstecken
        self.storm_win = tk.Toplevel(self.root)
        self.storm_win.geometry("600x180")
        self.storm_win.resizable(False, False)
        # Wenn der User auf das 'X' drückt, wird das Fenster nur versteckt, nicht zerstört!
        self.storm_win.protocol("WM_DELETE_WINDOW", self.toggle_storm_panel)
        self.storm_win.withdraw() 

        # sf_frame nutzt jetzt storm_win als Parent anstatt sim_win
        self.sf_frame = tk.LabelFrame(self.storm_win, pady=5, padx=10)
        self.sf_frame.pack(fill="both", expand=True, padx=10, pady=10)

        r1 = tk.Frame(self.sf_frame); r1.pack(fill="x")
        self.btn_place_storm = tk.Button(r1, command=self.storm_engine.enable_storm_placement, width=18); self.btn_place_storm.pack(side="left")
        self.btn_sferics = tk.Button(r1, command=self.toggle_sferics, width=12, state="disabled"); self.btn_sferics.pack(side="left")
        tk.Label(r1, text="ITU-Profil:").pack(side="left")
        self.storm_profile = ttk.Combobox(r1, values=["Manual", "ITU Weak", "ITU Medium", "ITU Strong"], state="readonly", width=10); 
        self.storm_profile.current(0);
        self.storm_profile.bind("<<ComboboxSelected>>", self.apply_storm_profile); self.storm_profile.pack(side="left")

        # Richtung/Speed
        r2 = tk.Frame(self.sf_frame); r2.pack(fill="x")
        self.lbl_sf_dir = tk.Label(r2); self.lbl_sf_dir.pack(side="left")
        self.sl_sf_dir = tk.Scale(r2, from_=0, to=360, orient="horizontal", length=150); self.sl_sf_dir.set(90); self.sl_sf_dir.pack(side="left")
        self.lbl_sf_spd = tk.Label(r2); self.lbl_sf_spd.pack(side="left")
        self.sl_sf_spd = tk.Scale(r2, from_=0, to=100, orient="horizontal", length=150); self.sl_sf_spd.set(50); self.sl_sf_spd.pack(side="left")

        # Power/Rate
        r3 = tk.Frame(self.sf_frame); r3.pack(fill="x")
        self.lbl_sf_amp = tk.Label(r3); self.lbl_sf_amp.pack(side="left")
        self.sl_sf_amp = tk.Scale(r3, from_=50, to=5000, orient="horizontal", length=250); self.sl_sf_amp.set(2500); self.sl_sf_amp.pack(side="left")
        self.lbl_sf_rate = tk.Label(r3); self.lbl_sf_rate.pack(side="left")
        self.sl_sf_rate = tk.Scale(r3, from_=1, to=20, orient="horizontal", length=250); self.sl_sf_rate.set(6); self.sl_sf_rate.pack(side="left")

        # --- LISTEN-BEREICH ---
        lf = tk.Frame(self.sim_win); lf.pack(expand=True, fill="both", padx=10)
        self.lbl_pot_title = tk.Label(lf); self.lbl_pot_title.grid(row=0, column=0)
        self.lbl_cur_title = tk.Label(lf); self.lbl_cur_title.grid(row=0, column=1)

        fs = ("MS Gothic", 9) if os.name == 'nt' else ("Courier", 9)
        self.list_max = tk.Listbox(lf, width=45, font=fs); self.list_max.grid(row=1, column=0, sticky="nsew")
        self.list_now = tk.Listbox(lf, width=80, font=fs); self.list_now.grid(row=1, column=1, sticky="nsew")
        lf.rowconfigure(1, weight=1); lf.columnconfigure(1, weight=2)

    def toggle_realtime(self):
        self.is_realtime_running = not self.is_realtime_running
        self.change_language(self.cur_lang)

        # WICHTIG: Den Anker auf -1 setzen, damit er beim 
        # nächsten Check sofort die aktuelle Minute als Basis nimmt.
        if self.is_realtime_running: self.last_pc_minute = -1; self.realtime_tick()
        self.run_simulation(True)

    def realtime_tick(self):
        if self.is_realtime_running and self.sim_win.winfo_exists():
            now = datetime.now()
  
            # PRÜFUNG: Hat die PC-Uhr gerade auf eine neue Minute gewechselt?
            if now.minute != self.last_pc_minute:
                if self.last_pc_minute != -1:
                    # Synchronisieren, falls der User den Slider manuell verschoben hat
                    current_slider = float(self.time_slider.get())
                    if not hasattr(self, '_last_slider_val') or current_slider != self._last_slider_val:
                        self._realtime_hours_precise = current_slider

                    # Exakt eine Minute (1/60 Stunde) auf den präzisen, ungerundeten Wert addieren
                    _prev = self._realtime_hours_precise
                    self._realtime_hours_precise = (_prev + (1/60)) % 24
                    nv = self._realtime_hours_precise
                    if nv < _prev: self.advance_day()   # Mitternacht -> naechster Tag

                    # Slider und Label aktualisieren
                    self.time_slider.set(nv)
                    self._last_slider_val = float(self.time_slider.get()) # Speichert den vom Slider gerundeten Ist-Wert
                    self.update_time_label(nv)

                    # Simulation neu berechnen
                    self.run_simulation(True)

                     # GEWITTER-LEBENSDAUER REDUZIEREN
                    if self.storm_engine.storm_active:
                        self.storm_engine.storm_life_minutes -= 1.0
                        #print("sferice_active_for: \n",self.storm_engine.storm_life_minutes)
                        if self.storm_engine.storm_life_minutes <= 0: self.toggle_sferics() # Schaltet QRN aus und löscht Icons/Pfeile
                        #print("⛈ Gewitter hat sich aufgelöst.")
                else:
                    # Initialisierung beim ersten Startlauf von Realtime
                    self._realtime_hours_precise = float(self.time_slider.get())
                    self._last_slider_val = self._realtime_hours_precise

            # Wir prüfen häufig (alle 0.5s), damit wir den Moment 
            # des Umspringens präzise (max. 0.5s Verzögerung) erwischen.
                self.last_pc_minute = now.minute
            self.root.after(500, self.realtime_tick)

    def toggle_fastforward(self):
        self.is_fast_running = not self.is_fast_running
        self.change_language(self.cur_lang);
        self.fast_tick()

    def fast_tick(self):
        if self.is_fast_running and self.sim_win.winfo_exists():
            _prev = float(self.time_slider.get())
            nv = (_prev + (1/60)) % 24
            if nv < _prev: self.advance_day()   # Mitternacht -> naechster Tag
            self.time_slider.set(nv);
            self.update_time_label(nv);
            self.run_simulation(True)
            self.root.after(1000, self.fast_tick)

    def advance_day(self):
        """Datum im Eingabefeld um einen Tag erhoehen (Jahr 1975 intern, daher kein 29.02.)."""
        raw = self.ent_date.get().strip().rstrip('.')
        if len(raw.split('.')) == 2: raw += ".1975"
        try: d = datetime.strptime(raw, "%d.%m.%Y") + timedelta(days=1)
        except ValueError: return
        self.ent_date.delete(0, tk.END)
        self.ent_date.insert(0, d.strftime("%d.%m."))

    def update_time_label(self, val):
        v = float(val); self.lbl_time_val.config(text=f"{int(v):02d}:{int((v*60)%60):02d}")

    def toggle_storm_panel(self):
        """Öffnet oder versteckt das Gewitter-Kindfenster."""
        # Sicherheitscheck, falls das Fenster noch nicht existiert
        if not hasattr(self, 'storm_win'):
            return

        # Prüfen, ob das Fenster aktuell versteckt ist
        if self.storm_win.state() == "withdrawn":
            self.storm_win.deiconify()  # Fenster einblenden
            self.storm_win.lift()       # In den Vordergrund holen
            
            # Button auf der Karte optisch ändern, wenn das Fenster offen ist:
            self.btn_map_sferics.config(relief="sunken", bg="#d5dbdb")
        else:
            self.storm_win.withdraw()   # Fenster verstecken
            
            # Button wieder in normalen Zustand versetzen
            self.btn_map_sferics.config(relief="raised", bg="#f0f0f0")
            
            # WICHTIG: Falls ein Gewitter läuft, soll die Farbe erhalten bleiben
            self.update_sferics_button_color()

    def load_antenna_dialog(self):
        filepath = filedialog.askopenfilename(
            title="Antennendatei wählen",
            filetypes=(("Antenna Files", "*.msi *.ant"),),
            parent=self.sim_win
        )
        if filepath:
            if self.antenna_engine.load_file(filepath):
                self.lbl_ant_status.config(text=f"{self.antenna_engine.filename}", fg="blue")
                self.sl_ant_dir.config(state="normal")
                self.btn_clear_ant.config(state="normal") # <-- Aktiviert den X-Button
                # RECHNERISCH + VISUELL AKTUALISIEREN
                self.antenna_engine.update_visuals() 
                self.run_simulation(True)

    def update_antenna_heading(self, val):
        if hasattr(self, 'antenna_engine'):
            self.antenna_engine.antenna_heading = float(val)
            # send_udp=True (bzw. True) sorgt dafür, dass bei JEDEM 
            # Zucken des Sliders die Daten berechnet und direkt per UDP verschickt werden!
            # RECHNERISCH + VISUELL LIVE IN DER MAP ROTIEREN BEIM SLIDEN
            self.antenna_engine.update_visuals()
            self.run_simulation(True)

    def clear_antenna(self):
        """Verwirft das Diagramm, setzt die UI zurück und funkt den Omni-Status an den Modulator."""
        if hasattr(self, 'antenna_engine'):
            # 1. Engine zurücksetzen
            self.antenna_engine.reset()
            
            # 2. UI-Elemente zurücksetzen und sperren
            current_omni_text = self.LANGUAGES[self.cur_lang]["rx_ant_type"]
            self.lbl_ant_status.config(text=current_omni_text, fg="grey")
            self.sl_ant_dir.set(0)
            self.sl_ant_dir.config(state="disabled")
            self.btn_clear_ant.config(state="disabled") # <-- Deaktiviert sich selbst
            
            # 3. SOFORTIGE NEUBERECHNUNG UND LIVE-VERSAND ÜBER UDP
            self.run_simulation(True)

    def set_global_gain_dialog(self):
        v = simpledialog.askfloat("Gain", "0.0 - 1.0:", minvalue=0.0, maxvalue=1.0, parent=self.root)
        if v is not None: self.set_global_gain_value(v)

    def set_global_gain_value(self, val):
        freqs = set(range(100000, 1701000, 1000))
        # Zusätzlich die exakten Frequenzen der geladenen Sender: der Modulator ordnet nur auf <1 Hz genau zu,
        # Sender mit Hz-Offset (z.B. 683.001 kHz zur Gleichkanal-Trennung) liegen nicht im kHz-Raster.
        for m in self.map_widget.canvas_marker_list:
            d = getattr(m, "data", None)
            if isinstance(d, dict) and "freq" in d:
                try: freqs.add(int(round(float(d["freq"]) * 1000)))
                except (TypeError, ValueError): pass
        for f in sorted(freqs):
            try: self.sock_gain.sendto(f"{f}:{round(float(val), 6)}".encode(), (self.udp_ip, self.udp_port_gain))
            except: pass

    # ------------------------------------------------------------------
    # SENDERLANDSCHAFTEN: tx_sites/<Name>/*.csv
    # ------------------------------------------------------------------
    ROOT_SCENE = "(tx_sites)"   # Altbestand: CSV-Dateien direkt in tx_sites/

    def list_scenes(self):
        """Alle Unterordner von tx_sites, die mindestens eine CSV enthalten."""
        os.makedirs(self.tx_root, exist_ok=True)
        scenes = []
        for n in sorted(os.listdir(self.tx_root), key=str.lower):
            p = os.path.join(self.tx_root, n)
            if n[0] in "._" or not os.path.isdir(p): continue
            if glob.glob(os.path.join(p, "*.csv")): scenes.append(n)
        if glob.glob(os.path.join(self.tx_root, "*.csv")):
            scenes.insert(0, self.ROOT_SCENE)
        return scenes

    def scene_path(self, name):
        return self.tx_root if name == self.ROOT_SCENE else os.path.join(self.tx_root, name)

    def refresh_scenes(self, load=False):
        """Liest die Ordnerliste neu ein. load=True: aktuelle (bzw. erste) Landschaft laden."""
        scenes = self.list_scenes()
        self.cmb_scene.config(values=scenes)
        if not scenes:
            self.cmb_scene.set(self.LANGUAGES[self.cur_lang]["tx_none"]); self.clear_transmitters()
            self.run_simulation(True); return
        if self.current_scene not in scenes:
            self.current_scene = scenes[0]; load = True
        self.cmb_scene.set(self.current_scene)
        if load: self.load_scene(self.current_scene)

    def clear_transmitters(self):
        """Entfernt NUR Sender-Marker (Empfänger-, Gewitter-Marker bleiben)."""
        for m in list(self.map_widget.canvas_marker_list):
            d = getattr(m, 'data', None)
            if isinstance(d, dict) and "freq" in d: m.delete()

    def load_scene(self, name):
        """Schaltet auf eine andere Senderlandschaft um - ohne Neustart."""
        if name not in self.list_scenes(): return
        self.current_scene = name
        T = self.LANGUAGES[self.cur_lang]
        self.lbl_scene_status.config(text=T["tx_loading"].format(name))
        for w in (self.root, self.sim_win): w.config(cursor="watch")
        self.root.update_idletasks()
        try:
            self.clear_transmitters()
            n, failed = self.load_all_from_folder(self.scene_path(name))
            self.save_config(tx_scene=name)
            self.lbl_scene_status.config(text=f"{n} TX" + (f"  ⚠ {failed}" if failed else ""),
                                         fg="red" if failed else "grey")
            # send_udp=True: Sender der alten Landschaft, die nun fehlen, bekommen
            # dadurch automatisch einmalig Gain 0.0 (Diff-Logik der PropagationEngine).
            self.run_simulation(True)
        finally:
            for w in (self.root, self.sim_win): w.config(cursor="")

    MAX_LABEL_LINES = 6   # max. Sender pro Standort-Beschriftung, Rest wird als "+n" zusammengefasst

    def load_all_from_folder(self, folder):
        """Liest alle CSVs eines Ordners, löst Orte über den zentralen Cache/ArcGIS auf.
        Sender am selben Standort bekommen EINE gemeinsame Beschriftung (der erste Marker
        trägt den Text, die übrigen bleiben ohne Text). Jeder Sender behält seinen eigenen
        Marker mit .data - Propagation und GET_TRANSMITTERS bleiben unverändert.
        Rückgabe: (Anzahl gesetzter Sender, Anzahl nicht auflösbarer Zeilen)."""
        failed = 0
        sites = {}   # (lat, lon) gerundet -> Liste von (pos, freq, kw, prog)
        for file in sorted(glob.glob(os.path.join(folder, "*.csv"))):
            with open(file, mode='r', encoding='utf-8-sig') as f:
                for row in csv.reader(f):
                    if len(row) < 5: continue
                    stadt, land, freq, kw, prog = [item.strip() for item in row[:5]]
                    cache_key = f"{stadt},{land}".upper()
                    self.cursor.execute("SELECT lat, lon FROM locations WHERE key=?", (cache_key,))
                    res = self.cursor.fetchone()
                    if not res:
                        try:
                            loc = self.geolocator.geocode(f"{stadt}, {land}")
                            if loc:
                                res = (loc.latitude, loc.longitude)
                                self.cursor.execute("INSERT OR REPLACE INTO locations VALUES (?,?,?)", (cache_key, *res))
                                self.conn.commit()
                            self.root.update_idletasks()
                        except Exception:
                            pass
                    if res:
                        sites.setdefault((round(res[0], 4), round(res[1], 4)), []).append((res, freq, kw, prog))
                    else:
                        failed += 1

        ok = 0
        for entries in sites.values():
            def fkey(e):
                try: return float(e[1])
                except ValueError: return 0.0
            entries.sort(key=fkey)
            if len(entries) == 1:
                label = f"{entries[0][3]}\n{entries[0][1]} kHz"
            else:
                lines = [f"{fr} kHz  {pr}" for _, fr, _, pr in entries[:self.MAX_LABEL_LINES]]
                if len(entries) > self.MAX_LABEL_LINES:
                    lines.append(f"... +{len(entries) - self.MAX_LABEL_LINES}")
                label = "\n".join(lines)
            for i, (pos, freq, kw, prog) in enumerate(entries):
                m = self.map_widget.set_marker(*pos, text=label if i == 0 else "")
                m.data = {"freq": freq, "kw": kw, "prog": prog}
                ok += 1
        return ok, failed
