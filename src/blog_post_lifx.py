# Статья 52 (09.12.2026): лампа LIFX Original (Kickstarter 2012, прошивка 1.5), которую не смог настроить ни один
# официальный клиент: логи onboarder (ломается до передачи SSID), TLS 1.0 без RFC 5746 и OpenSSL 3
# (UNSAFE_LEGACY_RENEGOTIATION_DISABLED), ручной SetAccessPoint, протокол v1 (ответ broadcast на 56700, site LIFXV2,
# старые типы сообщений), свой контроллер, мёртвый брокер bulb.broker.lifx.co, обновлятор с вшитым ключом (без значений).
# По брифу автора (LIFX_blog_brief.md); MAC/SSID/пути замаскированы, ключ не приводится. Языки: en, de, ru, uk.

LIFX_POST = {
    "slug": "lifx-original-bulb-2012-tls-1-0-onboarding-python-local-control",
    "date": "2026-12-09",
    "tags": ["IoT", "LIFX", "Python", "TLS", "Security"],
    "code": {
        "device": ("what the bulb itself reported", r"""model            vendor 1 / product 1 -> LIFX Original (first batch)   StateVersion (33)
firmware         1.5 (raw 65541 = 0x00010005)                         StateHostFirmware (15)
MAC              d0:73:d5:xx:xx:xx (OUI d0:73:d5 = LIFX)              packet headers
setup network    soft AP "LIFX Bulb xxxxxx", bulb 172.16.0.1, client 172.16.0.2/24
TLS in setup     TLSv1, cipher AES256-SHA, no RFC 5746 (secure renegotiation)
"site" header    ASCII "LIFXV2" (bytes 16-21)
in the home LAN  UDP 56700 only, TCP 56700 -> connection refused"""),
        "log": ("onboarder log (Linux) – the important lines", r"""Debug: (LinuxNetworkSwitcher) Assuming connection to Soft AP to 'LIFX Bulb xxxxxx' is successful
ERRO[0020] [5] Could not determine local IP. Have you connected to the device's WiFi network?
ERRO[0026] No devices discovered
ERRO[0029] listen udp 0.0.0.0:56700: bind: address already in use
...
Warn: (ViewModel) Error onboarding
OnboardingError(code=2)"""),
        "tls": ("python · the TLS settings without which nothing works", r"""# first attempt with Python defaults (OpenSSL 3):
#   TLS failed: SSLError: [SSL: UNSAFE_LEGACY_RENEGOTIATION_DISABLED] unsafe legacy renegotiation disabled

ctx.options |= ssl.OP_LEGACY_SERVER_CONNECT   # OpenSSL 3: allow servers without RFC 5746
ctx.minimum_version = ssl.TLSVersion.TLSv1
ctx.set_ciphers("DEFAULT:@SECLEVEL=0")

# second attempt:
#   TLS OK: TLSv1 AES256-SHA
#   Reply: 102 bytes, message type 308

# the same from the command line (packet.bin = the SetAccessPoint packet)
openssl s_client -connect 172.16.0.1:56700 -legacy_server_connect \
    -cipher 'DEFAULT:@SECLEVEL=0' -quiet < packet.bin"""),
        "header": ("LIFX LAN header (36 bytes, little-endian) and SetAccessPoint", r"""size u16 | protocol u16 (1024 | addressable 0x1000 | tagged 0x2000 | origin bits 14-15)
source u32 | target 8 bytes (MAC + 2 zero bytes) | reserved 6 (in v1 = "site") |
flags u8 | sequence u8 | reserved u64 | type u16 | reserved u16

SetAccessPoint (type 305), payload 98 bytes:
  interface u8 (2 = station) | ssid 32s | password 64s | security u8 (5 = WPA2 AES PSK)
  -> 134-byte packet, starts with 86 00 00 34 ... 31 01 00 00 02"""),
        "lamp": ("lifx-lamp.py · a controller for firmware 1.x", r"""lifx-lamp.py scan                     # find the bulb, cache IP/MAC/site in ~/.config/lifx-lamp.json
lifx-lamp.py info                     # version, firmware, power, colour
lifx-lamp.py on | off                 # SetPower (21), then GetPower (20) to confirm
lifx-lamp.py bri 40                   # brightness in %
lifx-lamp.py temp 2700 60             # colour temperature K [+ brightness %]
lifx-lamp.py color 210 80 50          # hue deg, saturation %, brightness %   LightSetColor (102)
lifx-lamp.py off --fade               # smooth transition
lifx-lamp.py info --debug             # raw packets
# the cache rewrites itself when the router hands out a new address"""),
        "dns": ("bash · why the app does not see the bulb", r"""getent hosts bulb.broker.lifx.co cloud.lifx.com
64:ff9b::23b8:ac80  v3.lifx.com cloud.lifx.com
# cloud.lifx.com answers (NAT64; inside: IPv4 35.184.172.128, Google Cloud)
# bulb.broker.lifx.co: no line at all - the name no longer resolves
# and this is the broker through which the old firmware registers in the cloud"""),
    },
    "links": [
        ("Python examples for this bulb on GitHub: LIFX_bulb (lifx-lamp.py, onboarding script, logs)", "https://github.com/DmitryPodyachev/LIFX_bulb"),
        ("LIFX LAN protocol: packet contents (header)", "https://lan.developer.lifx.com/docs/packet-contents"),
        ("LIFX LAN protocol: changing a device", "https://lan.developer.lifx.com/docs/changing-a-device"),
        ("lifxlan – Python library for the LIFX LAN protocol", "https://github.com/mclarkk/lifxlan"),
        ("Python ssl: OP_LEGACY_SERVER_CONNECT, minimum_version, set_ciphers", "https://docs.python.org/3/library/ssl.html"),
        ("OpenSSL 3: SSL_OP_LEGACY_SERVER_CONNECT and other options", "https://docs.openssl.org/3.0/man3/SSL_CTX_set_options/"),
        ("RFC 5746 – TLS Renegotiation Indication Extension", "https://www.rfc-editor.org/rfc/rfc5746"),
        ("Blog: Old Odoo 14 projects and vulnerabilities", "@blog:old-odoo-14-security-vulnerabilities-python-libraries-modules"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, dev_p, dev_ul, sym_p, sym_ul, log_p, log_ul, tls_p, tls_ul,
       proto_p, proto_ul, ctl_p, ctl_ol, cloud_p, cloud_ul, upd_p, upd_ul, lessons_p, lessons_ol, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", dev_p), ("code", "device"), ("ul", dev_ul),
        ("h", h[1]), ("p", sym_p), ("ul", sym_ul),
        ("h", h[2]), ("p", log_p), ("code", "log"), ("ul", log_ul),
        ("h", h[3]), ("p", tls_p), ("code", "tls"), ("ul", tls_ul),
        ("h", h[4]), ("p", proto_p), ("code", "header"), ("ul", proto_ul),
        ("h", h[5]), ("p", ctl_p), ("ol", ctl_ol), ("code", "lamp"),
        ("h", h[6]), ("p", cloud_p), ("code", "dns"), ("ul", cloud_ul),
        ("h", h[7]), ("p", upd_p), ("ul", upd_ul),
        ("h", h[8]), ("p", lessons_p), ("ol", lessons_ol),
        ("h", h[9]), ("p", closing),
        ("links", links)]}


LIFX_POST["t"]["en"] = _d(
    "A LIFX bulb from 2012 that no official app could set up – TLS 1.0, an old protocol and a dead cloud broker",
    "A LIFX Original from the Kickstarter era, never switched on, refuses to join Wi-Fi in 2026: the official onboarder on Linux and Windows and the Android app all fail. The router settings recommended by support do not matter – the logs show the process breaks before the bulb ever receives the SSID. The real causes: TLS 1.0 without secure renegotiation, which OpenSSL 3 silently rejects, the first version of the LAN protocol, and a cloud broker that no longer exists. The solution: three small Python scripts.",
    "The bulb was bought in the wave of the LIFX Kickstarter campaign in 2012 and stayed in its box. In 2026 it was finally screwed in – and nothing worked. The setup network of the bulb was visible, the official tools started, but every attempt ended with an error. This is the story of how we found out why, and how the bulb now runs without the manufacturer's app.",
    "Based on the author's notes and logs from 8–9 December 2026. All device values come from the bulb's own replies. MAC address, network names and paths are masked; things that are assumptions are marked as such.",
    ["The device", "Symptoms and the usual advice", "Step 1: read the logs before changing the router",
     "The real cause: TLS 1.0 and OpenSSL 3", "After Wi-Fi: the bulb answers – but not the way libraries expect",
     "A small controller of our own", "Why the app still does not see it: a dead cloud broker",
     "The firmware updater – and a secret that should not be there", "Lessons", "Summary"],
    "Everything in this table was reported by the bulb itself, not taken from a label:",
    ["On two version requests the bulb returned two different answers (product 1 and product 2) – possibly two radio modules inside. Not verified.",
     "The interesting values for the rest of the story: TLS 1.0 during setup, the header field \"site\" filled with `LIFXV2`, and UDP only on port 56700."],
    "What the user saw:",
    ["The desktop onboarder (Linux) finds the network `LIFX Bulb xxxxxx`, but fails at the Wi-Fi step. Same with the Android app.",
     "Tried: a phone as hotspot next to the bulb, a normal router, 2.4 GHz only.",
     "LIFX support and its chatbot sent the usual list: disable Airtime Fairness, WMM, QoS, 802.11ax-only, smart steering/mesh, WPA3-only, AP/client isolation. Nothing helped – and, as it turned out, nothing could.",
     "The Windows version of the onboarder crashed under Wine at startup (kernelbase.dll, 0xc06d007f) – unrelated to the bulb, a side track."],
    "The Linux onboarder writes a log. The key lines:",
    ["The application only *assumes* that it is connected to the bulb's access point.",
     "The bulb is not found on the first attempt, and every retry fails because port 56700 is still in use – in fact there was only one real attempt (looks like a socket leak in the native library – an assumption).",
     "**The important part: the process fails before the bulb receives the SSID and password.** So all the router advice could not have any effect on this error. Reading the log took five minutes and saved days of changing router settings."],
    "Manual check of the network first: firewall off, port 56700 free, connected to the bulb's network, address 172.16.0.2, ping to 172.16.0.1 without loss. The network was fine. Then a script sent the Wi-Fi settings to the bulb by hand – the SetAccessPoint message over TLS to 172.16.0.1:56700, a method known from community scripts tested on the LIFX Original and Color 1000:",
    ["**This is the real reason the official onboarder fails on current systems:** OpenSSL 3 by default refuses to talk to a server that does not support secure renegotiation (RFC 5746). RFC 5746 dates from 2010, but the bulb's firmware simply does not implement it – older OpenSSL versions tolerated that, OpenSSL 3 does not.",
     "In the application this does not appear as \"TLS rejected\" but as \"no devices discovered\" – the error gets lost on the way up.",
     "With three lines in the SSL context the bulb accepted the settings, left setup mode and got an address in the normal network.",
     "These settings weaken TLS – use them only for this one connection in the bulb's own setup network, never as a global default."],
    "The bulb was in the network and answered ping – but the popular Python library lifxlan could not control it: `Did not receive [Acknowledgement] … in response to LightSetPower`. A small diagnostic script showed why:",
    ["**Replies arrive only when you listen on UDP port 56700.** From an ephemeral port: zero replies. The old firmware answers by broadcast to 56700, while lifxlan listens on a random port.",
     "The bulb answers only GetService (StateService, type 3), with `source = 0` – it does not echo the sender's source id (protocol v1 behaviour).",
     "TCP and TLS on 56700 in the home network: connection refused.",
     "And lifxlan switches the bulb on with LightSetPower (117) – a message firmware 1.5 does not know."],
    "The solution was a controller of about 150 lines that speaks the old dialect. The differences to lifxlan:",
    ["listens on UDP 56700 and filters out its own broadcast requests by the origin bit (0x4000);",
     "takes the \"site\" from the bulb's reply (`LIFXV2`) and writes it into bytes 16–21 of the header;",
     "uses only the old messages: SetPower (21), GetPower (20), LightGet (101), LightSetColor (102), GetVersion (32), GetHostFirmware (14);",
     "after every command reads the state back to confirm it.",
     "Later added: automatic discovery with a cache of IP/MAC/site – normal commands take the IP from the cache and update it when the router assigns a new address. Changing the Wi-Fi from the running network did not work on firmware 1.5 over UDP; that needs a reset and onboarding again. The code is on GitHub: [LIFX_bulb](https://github.com/DmitryPodyachev/LIFX_bulb)."],
    "After a reset and onboarding to the home router the bulb was reachable – ping, local control – but the LIFX app did not show it, neither on Android nor on Ubuntu. DNS explained it:",
    ["Today's app finds devices through the cloud and the account. The broker through which this firmware registers in the cloud is switched off.",
     "So no matter how the network is configured, the app stays empty although the bulb is reachable in the LAN.",
     "The only way back into the app is a firmware update – the bulb then uses the new broker. The risk: an interrupted update on very old firmware.",
     "Local control does not use the broker and keeps working. The local protocol has outlived the cloud."],
    "LIFX support provides a separate firmware updater (Windows MSI and macOS DMG). We unpacked it but did not run it yet:",
    ["Inside is a Qt5 application. It talks to the bulb over the LAN (port 56700), so it can find the bulb despite the dead broker.",
     "User reports: on firmware 1.1–1.6 the update is unstable, the bulb must be in the same network, and the process needs a long time. One user on a Mac succeeded – the bulb appeared in the app and in Alexa.",
     "**Security note:** the updater's resources contain the LIFX TLS certificates and a private RSA key in plain text, plus the broker's host name. This is a long-known weakness of early LIFX devices – independent researchers found similar things in other LIFX firmware, including the Wi-Fi password in plain text. We do not publish the key, of course; the fact itself is the point.",
     "A backup of the current firmware is only possible physically via JTAG, by opening the bulb – with 230 V inside. We did not do that."],
    "What this case teaches beyond one light bulb:",
    ["**Logs before advice.** The logs showed at once that the process never reached the router. All the router tips were irrelevant.",
     "**Secure defaults silently cut off old hardware.** The error looks like \"device not found\", not like \"TLS rejected\".",
     "**An old IoT device lives as long as its protocol is understood.** About 150 lines of Python replaced an app that apparently no longer supports this model (an assumption, not officially confirmed).",
     "**Whether a device answers and where it answers are different questions** – broadcast to 56700 versus a reply to the sender's port.",
     "**A \"smart\" device outlives its cloud part only briefly.** The bulb works; the broker that leads it into the app is gone – and the app is blind."],
    "A 2012 bulb, firmware 1.5, TLS 1.0 and a cloud broker that no longer exists: the official tools fail without a useful error message, and support advice about router settings cannot help. Logs, a manual TLS connection with legacy settings and a small controller for the old protocol brought it back – locally, without the manufacturer's cloud. The same pattern applies to old ERP systems, payment terminals and industrial devices: modern libraries reject old protocols quietly, and the first step is always the log, not the settings.",
    "Links")


LIFX_POST["t"]["de"] = _d(
    "Eine LIFX-Lampe von 2012, die keine offizielle App einrichten konnte – TLS 1.0, ein altes Protokoll und ein toter Cloud-Broker",
    "Eine LIFX Original aus der Kickstarter-Zeit, nie eingeschaltet, verweigert 2026 die WLAN-Verbindung: Der offizielle Onboarder unter Linux und Windows und die Android-App scheitern. Die vom Support empfohlenen Router-Einstellungen spielen keine Rolle – die Logs zeigen, dass der Vorgang abbricht, bevor die Lampe überhaupt die SSID erhält. Die wahren Ursachen: TLS 1.0 ohne sichere Neuverhandlung, das OpenSSL 3 stillschweigend ablehnt, die erste Version des LAN-Protokolls und ein Cloud-Broker, den es nicht mehr gibt. Die Lösung: drei kleine Python-Skripte.",
    "Die Lampe wurde in der Welle der LIFX-Kickstarter-Kampagne 2012 gekauft und blieb im Karton. 2026 wurde sie endlich eingeschraubt – und nichts funktionierte. Das Einrichtungsnetz der Lampe war sichtbar, die offiziellen Werkzeuge starteten, aber jeder Versuch endete mit einem Fehler. Das ist die Geschichte, wie wir herausfanden warum – und wie die Lampe jetzt ohne die App des Herstellers läuft.",
    "Grundlage: Notizen und Logs des Autors vom 8.–9. Dezember 2026. Alle Gerätewerte stammen aus den Antworten der Lampe selbst. MAC-Adresse, Netzwerknamen und Pfade sind maskiert; Vermutungen sind als solche gekennzeichnet.",
    ["Das Gerät", "Symptome und die üblichen Ratschläge", "Schritt 1: Logs lesen, bevor man den Router ändert",
     "Die wahre Ursache: TLS 1.0 und OpenSSL 3", "Nach dem WLAN: Die Lampe antwortet – aber nicht so, wie Bibliotheken es erwarten",
     "Ein kleiner eigener Controller", "Warum die App sie trotzdem nicht sieht: ein toter Cloud-Broker",
     "Der Firmware-Updater – und ein Geheimnis, das dort nicht hingehört", "Lehren", "Fazit"],
    "Alles in dieser Tabelle hat die Lampe selbst gemeldet, nichts stammt von einem Etikett:",
    ["Auf zwei Versionsanfragen gab die Lampe zwei verschiedene Antworten (Produkt 1 und Produkt 2) – möglicherweise zwei Funkmodule. Nicht überprüft.",
     "Die für den weiteren Verlauf wichtigen Werte: TLS 1.0 bei der Einrichtung, das Header-Feld „site“ mit `LIFXV2` und nur UDP auf Port 56700."],
    "Was der Benutzer sah:",
    ["Der Desktop-Onboarder (Linux) findet das Netz `LIFX Bulb xxxxxx`, scheitert aber beim WLAN-Schritt. Ebenso die Android-App.",
     "Versucht: ein Telefon als Hotspot neben der Lampe, ein normaler Router, nur 2,4 GHz.",
     "Der LIFX-Support und sein Chatbot schickten die übliche Liste: Airtime Fairness, WMM, QoS, 802.11ax-only, Smart Steering/Mesh, WPA3-only, AP/Client-Isolation abschalten. Nichts half – und, wie sich zeigte, nichts konnte helfen.",
     "Die Windows-Version des Onboarders stürzte unter Wine beim Start ab (kernelbase.dll, 0xc06d007f) – ohne Bezug zur Lampe, ein Nebenpfad."],
    "Der Linux-Onboarder schreibt ein Log. Die entscheidenden Zeilen:",
    ["Die Anwendung *nimmt nur an*, dass sie mit dem Access Point der Lampe verbunden ist.",
     "Die Lampe wird beim ersten Versuch nicht gefunden, und jede Wiederholung scheitert, weil Port 56700 noch belegt ist – tatsächlich gab es nur einen echten Versuch (sieht nach einem Socket-Leck in der nativen Bibliothek aus – eine Vermutung).",
     "**Das Wichtigste: Der Vorgang scheitert, bevor die Lampe SSID und Passwort erhält.** Alle Router-Ratschläge konnten also keinerlei Wirkung auf diesen Fehler haben. Das Log zu lesen dauerte fünf Minuten und ersparte Tage mit Router-Einstellungen."],
    "Zuerst eine manuelle Prüfung des Netzes: Firewall aus, Port 56700 frei, mit dem Netz der Lampe verbunden, Adresse 172.16.0.2, Ping zu 172.16.0.1 ohne Verlust. Das Netz war in Ordnung. Dann schickte ein Skript die WLAN-Einstellungen von Hand an die Lampe – die Nachricht SetAccessPoint per TLS an 172.16.0.1:56700, eine aus Community-Skripten bekannte Methode, getestet mit LIFX Original und Color 1000:",
    ["**Das ist der eigentliche Grund, warum der offizielle Onboarder auf aktuellen Systemen scheitert:** OpenSSL 3 weigert sich standardmäßig, mit einem Server zu sprechen, der keine sichere Neuverhandlung (RFC 5746) unterstützt. RFC 5746 stammt von 2010, aber die Firmware der Lampe implementiert sie schlicht nicht – ältere OpenSSL-Versionen haben das toleriert, OpenSSL 3 nicht.",
     "In der Anwendung erscheint das nicht als „TLS abgelehnt“, sondern als „keine Geräte gefunden“ – der Fehler geht auf dem Weg nach oben verloren.",
     "Mit drei Zeilen im SSL-Kontext nahm die Lampe die Einstellungen an, verließ den Einrichtungsmodus und bekam eine Adresse im normalen Netz.",
     "Diese Einstellungen schwächen TLS – nur für diese eine Verbindung im Einrichtungsnetz der Lampe verwenden, nie als globale Voreinstellung."],
    "Die Lampe war im Netz und antwortete auf Ping – aber die beliebte Python-Bibliothek lifxlan konnte sie nicht steuern: `Did not receive [Acknowledgement] … in response to LightSetPower`. Ein kleines Diagnoseskript zeigte, warum:",
    ["**Antworten kommen nur an, wenn man auf UDP-Port 56700 lauscht.** Von einem ephemeren Port: null Antworten. Die alte Firmware antwortet per Broadcast an 56700, lifxlan lauscht aber auf einem zufälligen Port.",
     "Die Lampe antwortet nur auf GetService (StateService, Typ 3), mit `source = 0` – sie gibt die Source-ID des Absenders nicht zurück (Verhalten von Protokoll v1).",
     "TCP und TLS auf 56700 im Heimnetz: connection refused.",
     "Und lifxlan schaltet die Lampe mit LightSetPower (117) ein – eine Nachricht, die Firmware 1.5 nicht kennt."],
    "Die Lösung war ein Controller von etwa 150 Zeilen, der den alten Dialekt spricht. Die Unterschiede zu lifxlan:",
    ["lauscht auf UDP 56700 und filtert die eigenen Broadcast-Anfragen über das Origin-Bit (0x4000) heraus;",
     "übernimmt die „site“ aus der Antwort der Lampe (`LIFXV2`) und schreibt sie in die Bytes 16–21 des Headers;",
     "verwendet nur die alten Nachrichten: SetPower (21), GetPower (20), LightGet (101), LightSetColor (102), GetVersion (32), GetHostFirmware (14);",
     "liest nach jedem Befehl den Zustand zur Bestätigung zurück.",
     "Später ergänzt: automatische Suche mit einem Cache für IP/MAC/site – normale Befehle nehmen die IP aus dem Cache und aktualisieren ihn, wenn der Router eine neue Adresse vergibt. Das WLAN aus dem laufenden Netz zu wechseln, funktionierte auf Firmware 1.5 per UDP nicht; dafür braucht es einen Reset und erneutes Onboarding. Der Code liegt auf GitHub: [LIFX_bulb](https://github.com/DmitryPodyachev/LIFX_bulb)."],
    "Nach einem Reset und dem Onboarding am Heimrouter war die Lampe erreichbar – Ping, lokale Steuerung –, aber die LIFX-App zeigte sie nicht, weder unter Android noch unter Ubuntu. DNS erklärte es:",
    ["Die heutige App findet Geräte über die Cloud und das Konto. Der Broker, über den sich diese Firmware in der Cloud anmeldet, ist abgeschaltet.",
     "Egal wie das Netz eingestellt ist – die App bleibt leer, obwohl die Lampe im LAN erreichbar ist.",
     "Der einzige Weg zurück in die App ist ein Firmware-Update – danach nutzt die Lampe den neuen Broker. Das Risiko: ein abgebrochenes Update auf sehr alter Firmware.",
     "Die lokale Steuerung nutzt den Broker nicht und funktioniert weiter. Das lokale Protokoll hat die Cloud überlebt."],
    "Der LIFX-Support stellt einen separaten Firmware-Updater bereit (Windows-MSI und macOS-DMG). Wir haben ihn entpackt, aber noch nicht ausgeführt:",
    ["Darin steckt eine Qt5-Anwendung. Sie spricht mit der Lampe über das LAN (Port 56700) und kann sie deshalb trotz des toten Brokers finden.",
     "Erfahrungsberichte: Auf Firmware 1.1–1.6 ist das Update instabil, die Lampe muss im selben Netz sein, und der Vorgang braucht lange. Ein Benutzer mit Mac hatte Erfolg – die Lampe erschien in der App und in Alexa.",
     "**Sicherheitshinweis:** In den Ressourcen des Updaters liegen die TLS-Zertifikate von LIFX und ein privater RSA-Schlüssel im Klartext, dazu der Hostname des Brokers. Eine seit Langem bekannte Schwäche früher LIFX-Geräte – unabhängige Forscher fanden Ähnliches in anderer LIFX-Firmware, darunter das WLAN-Passwort im Klartext. Den Schlüssel veröffentlichen wir natürlich nicht; es geht um die Tatsache selbst.",
     "Eine Sicherung der aktuellen Firmware ist nur physisch über JTAG möglich, durch Öffnen der Lampe – mit 230 V im Inneren. Das haben wir nicht gemacht."],
    "Was dieser Fall über eine Glühbirne hinaus lehrt:",
    ["**Logs vor Ratschlägen.** Die Logs zeigten sofort, dass der Vorgang den Router nie erreichte. Alle Router-Tipps waren irrelevant.",
     "**Sichere Voreinstellungen schneiden alte Hardware stillschweigend ab.** Der Fehler sieht aus wie „Gerät nicht gefunden“, nicht wie „TLS abgelehnt“.",
     "**Ein altes IoT-Gerät lebt, solange sein Protokoll verstanden wird.** Rund 150 Zeilen Python ersetzten eine App, die dieses Modell offenbar nicht mehr unterstützt (eine Vermutung, nicht offiziell bestätigt).",
     "**Ob ein Gerät antwortet und wohin es antwortet, sind verschiedene Fragen** – Broadcast an 56700 gegenüber einer Antwort an den Port des Absenders.",
     "**Ein „smartes“ Gerät überlebt seinen Cloud-Teil nur kurz.** Die Lampe funktioniert; der Broker, der sie in die App führt, ist weg – und die App ist blind."],
    "Eine Lampe von 2012, Firmware 1.5, TLS 1.0 und ein Cloud-Broker, den es nicht mehr gibt: Die offiziellen Werkzeuge scheitern ohne brauchbare Fehlermeldung, und Support-Ratschläge zu Router-Einstellungen können nicht helfen. Logs, eine manuelle TLS-Verbindung mit Legacy-Einstellungen und ein kleiner Controller für das alte Protokoll haben sie zurückgebracht – lokal, ohne die Cloud des Herstellers. Dasselbe Muster gilt für alte ERP-Systeme, Zahlungsterminals und Industriegeräte: Moderne Bibliotheken lehnen alte Protokolle leise ab, und der erste Schritt ist immer das Log, nicht die Einstellungen.",
    "Links")


LIFX_POST["t"]["ru"] = _d(
    "Лампа LIFX из 2012 года, которую не смог настроить ни один официальный клиент: TLS 1.0, старый протокол и мёртвый облачный брокер",
    "LIFX Original времён Kickstarter, ни разу не включённая, в 2026 году не подключается к Wi-Fi: падают и официальный onboarder на Linux и Windows, и приложение на Android. Настройки роутера, которые советует поддержка, ни при чём – по логам процесс ломается раньше, чем лампа получает SSID. Настоящие причины: TLS 1.0 без secure renegotiation, который OpenSSL 3 молча отвергает, первая версия LAN-протокола и облачный брокер, которого больше нет. Решение – три небольших Python-скрипта.",
    "Лампу купили на волне Kickstarter-кампании LIFX в 2012 году, и она так и пролежала в коробке. В 2026-м её наконец вкрутили – и ничего не заработало. Сеть настройки лампы видна, официальные программы запускаются, но каждая попытка заканчивается ошибкой. Это история о том, как мы выяснили почему – и как лампа теперь работает без приложения производителя.",
    "По заметкам и логам автора за 8–9 декабря 2026 года. Все параметры устройства – из ответов самой лампы. MAC-адрес, имена сетей и пути замаскированы; предположения помечены как предположения.",
    ["Устройство", "Симптомы и обычные советы", "Шаг 1: читать логи, прежде чем трогать роутер",
     "Настоящая причина: TLS 1.0 и OpenSSL 3", "После Wi-Fi: лампа отвечает – но не так, как ждут библиотеки",
     "Свой маленький контроллер", "Почему приложение всё равно её не видит: мёртвый облачный брокер",
     "Обновлятор прошивки – и секрет, которому там не место", "Уроки", "Итог"],
    "Всё в этой таблице сообщила сама лампа, а не наклейка:",
    ["На два запроса версии лампа отдала два разных ответа (product 1 и product 2) – возможно, внутри два радиомодуля. Не проверено.",
     "Важное для дальнейшего: TLS 1.0 при настройке, поле заголовка «site» со значением `LIFXV2` и только UDP на порту 56700."],
    "Что видел пользователь:",
    ["Десктопный onboarder (Linux) видит сеть `LIFX Bulb xxxxxx`, но падает на шаге настройки Wi-Fi. Приложение на Android – так же.",
     "Пробовали: телефон как точку доступа рядом с лампой, обычный роутер, только 2,4 ГГц.",
     "Поддержка LIFX и её чат-бот прислали обычный список: выключить Airtime Fairness, WMM, QoS, 802.11ax-only, Smart Steering/mesh, WPA3-only, изоляцию клиентов. Ничего не помогло – и, как выяснилось, не могло помочь.",
     "Windows-версия onboarder под Wine падала на старте (kernelbase.dll, 0xc06d007f) – к лампе отношения не имеет, побочная ветка."],
    "Onboarder на Linux пишет лог. Ключевые строки:",
    ["Приложение лишь *предполагает*, что подключилось к точке доступа лампы.",
     "С первой попытки лампа не находится, а все повторы падают на занятом порту 56700 – реальная попытка была одна (похоже на утечку сокета в нативной библиотеке – предположение).",
     "**Главное: процесс ломается до того, как лампа получает SSID и пароль.** Значит, все советы про роутер на эту ошибку повлиять не могли. Чтение лога заняло пять минут и сэкономило дни перебора настроек роутера."],
    "Сначала ручная проверка сети: файрвол выключен, порт 56700 свободен, подключение к сети лампы, адрес 172.16.0.2, ping до 172.16.0.1 без потерь. С сетью всё в порядке. Затем скрипт вручную отправил лампе настройки Wi-Fi – сообщение SetAccessPoint по TLS на 172.16.0.1:56700; метод известен по скриптам сообщества, проверенным на LIFX Original и Color 1000:",
    ["**Вот настоящая причина, почему официальный onboarder не работает на современных системах:** OpenSSL 3 по умолчанию отказывается говорить с сервером без secure renegotiation (RFC 5746). RFC 5746 вышел ещё в 2010 году, но прошивка лампы его просто не реализует – старые версии OpenSSL это терпели, OpenSSL 3 – нет.",
     "В приложении это выглядит не как «TLS отклонён», а как «устройства не найдены» – ошибка теряется по дороге наверх.",
     "С тремя строками в SSL-контексте лампа приняла настройки, вышла из режима настройки и получила адрес в обычной сети.",
     "Эти настройки ослабляют TLS – только для одного соединения в сети настройки лампы, никогда не как глобальное умолчание."],
    "Лампа в сети и отвечает на ping – но популярная Python-библиотека lifxlan управлять ею не смогла: `Did not receive [Acknowledgement] … in response to LightSetPower`. Небольшой диагностический скрипт показал почему:",
    ["**Ответы приходят, только если слушать UDP-порт 56700.** С эфемерного порта – ноль ответов. Старая прошивка отвечает broadcast-ом на 56700, а lifxlan слушает случайный порт.",
     "Лампа отвечает только на GetService (StateService, тип 3), с `source = 0` – она не возвращает source id отправителя (поведение протокола v1).",
     "TCP и TLS на 56700 в домашней сети – connection refused.",
     "А ещё lifxlan включает лампу сообщением LightSetPower (117), которого прошивка 1.5 не знает."],
    "Решением стал контроллер примерно на 150 строк, который говорит на старом диалекте. Отличия от lifxlan:",
    ["слушает UDP 56700 и отфильтровывает свои broadcast-запросы по биту origin (0x4000);",
     "берёт «site» из ответа лампы (`LIFXV2`) и подставляет в байты 16–21 заголовка;",
     "использует только старые сообщения: SetPower (21), GetPower (20), LightGet (101), LightSetColor (102), GetVersion (32), GetHostFirmware (14);",
     "после каждой команды читает состояние для подтверждения.",
     "Позже добавлены автопоиск и кэш IP/MAC/site – обычные команды берут IP из кэша и сами его обновляют, когда роутер выдаёт новый адрес. Сменить Wi-Fi из рабочей сети на прошивке 1.5 по UDP не удалось – для этого нужен сброс и повторная настройка. Код выложен на GitHub: [LIFX_bulb](https://github.com/DmitryPodyachev/LIFX_bulb)."],
    "После сброса и настройки на домашний роутер лампа доступна – ping, локальное управление, – но приложение LIFX её не видит ни на Android, ни на Ubuntu. Объяснил DNS:",
    ["Современное приложение ищет устройства через облако и аккаунт. Брокер, через который эта прошивка регистрируется в облаке, выключен.",
     "Поэтому как ни настраивай сеть – в приложении пусто, хотя в локальной сети лампа доступна.",
     "Единственный путь обратно в приложение – обновление прошивки: после него лампа ходит на новый брокер. Риск – обрыв обновления на очень старой прошивке.",
     "Локальное управление брокер не использует и работает. Локальный протокол пережил облако."],
    "Поддержка LIFX даёт отдельный обновлятор прошивки (MSI для Windows и DMG для macOS). Мы его распаковали, но пока не запускали:",
    ["Внутри – приложение на Qt5. С лампой оно говорит по локальной сети (порт 56700), поэтому находит её, несмотря на мёртвый брокер.",
     "По отзывам: на прошивках 1.1–1.6 обновление работает нестабильно, лампа должна быть в той же сети, процессу надо дать долго отработать. У одного пользователя на Mac всё прошло – лампа появилась в приложении и в Alexa.",
     "**Про безопасность:** в ресурсах обновлятора лежат TLS-сертификаты LIFX и закрытый RSA-ключ в открытом виде, плюс имя брокера. Это давно известная слабость ранних устройств LIFX – независимые исследователи находили похожее в другой прошивке LIFX, в том числе пароль Wi-Fi открытым текстом. Ключ мы, разумеется, не публикуем – важен сам факт.",
     "Сделать резервную копию текущей прошивки можно только физически, через JTAG, разобрав лампу – а внутри 230 В. Этого мы не делали."],
    "Чему этот случай учит, если смотреть шире одной лампочки:",
    ["**Сначала логи, потом советы.** Логи сразу показали, что до роутера дело не доходит. Все советы про роутер были не по адресу.",
     "**Безопасные умолчания тихо отрезают старое железо.** Ошибка выглядит как «устройство не найдено», а не «TLS отклонён».",
     "**Старое IoT-устройство живо, пока понятен его протокол.** Около 150 строк на Python заменили приложение, которое, судя по всему, эту модель уже не поддерживает (предположение, официально не подтверждено).",
     "**Отвечает ли устройство и куда оно отвечает – разные вопросы**: broadcast на 56700 против ответа на порт отправителя.",
     "**«Умное» устройство ненадолго переживает свою облачную часть.** Лампа работает, брокер, через который она попадает в приложение, выключен – и приложение слепо."],
    "Лампа 2012 года, прошивка 1.5, TLS 1.0 и облачный брокер, которого больше нет: официальные программы падают без внятной ошибки, а советы поддержки про роутер помочь не могут. Логи, ручное TLS-соединение со старыми настройками и маленький контроллер для старого протокола вернули её к жизни – локально, без облака производителя. Тот же сценарий встречается со старыми ERP-системами, платёжными терминалами и промышленными устройствами: современные библиотеки тихо отвергают старые протоколы, и первый шаг – всегда лог, а не настройки.",
    "Ссылки")


LIFX_POST["t"]["uk"] = _d(
    "Лампа LIFX з 2012 року, яку не зміг налаштувати жоден офіційний клієнт: TLS 1.0, старий протокол і мертвий хмарний брокер",
    "LIFX Original часів Kickstarter, жодного разу не ввімкнена, у 2026 році не підключається до Wi-Fi: падають і офіційний onboarder на Linux і Windows, і застосунок на Android. Налаштування роутера, які радить підтримка, ні до чого – за логами процес ламається раніше, ніж лампа отримує SSID. Справжні причини: TLS 1.0 без secure renegotiation, який OpenSSL 3 мовчки відкидає, перша версія LAN-протоколу і хмарний брокер, якого більше немає. Рішення – три невеликі Python-скрипти.",
    "Лампу купили на хвилі Kickstarter-кампанії LIFX у 2012 році, і вона так і пролежала в коробці. У 2026-му її нарешті вкрутили – і нічого не запрацювало. Мережу налаштування лампи видно, офіційні програми запускаються, але кожна спроба закінчується помилкою. Це історія про те, як ми з'ясували чому – і як лампа тепер працює без застосунку виробника.",
    "За нотатками й логами автора за 8–9 грудня 2026 року. Усі параметри пристрою – з відповідей самої лампи. MAC-адресу, назви мереж і шляхи замасковано; припущення позначено як припущення.",
    ["Пристрій", "Симптоми і звичайні поради", "Крок 1: читати логи, перш ніж чіпати роутер",
     "Справжня причина: TLS 1.0 і OpenSSL 3", "Після Wi-Fi: лампа відповідає – але не так, як чекають бібліотеки",
     "Власний маленький контролер", "Чому застосунок усе одно її не бачить: мертвий хмарний брокер",
     "Оновлювач прошивки – і секрет, якому там не місце", "Уроки", "Підсумок"],
    "Усе в цій таблиці повідомила сама лампа, а не наліпка:",
    ["На два запити версії лампа віддала дві різні відповіді (product 1 і product 2) – можливо, всередині два радіомодулі. Не перевірено.",
     "Важливе для подальшого: TLS 1.0 під час налаштування, поле заголовка «site» зі значенням `LIFXV2` і лише UDP на порту 56700."],
    "Що бачив користувач:",
    ["Десктопний onboarder (Linux) бачить мережу `LIFX Bulb xxxxxx`, але падає на кроці налаштування Wi-Fi. Застосунок на Android – так само.",
     "Пробували: телефон як точку доступу поруч із лампою, звичайний роутер, лише 2,4 ГГц.",
     "Підтримка LIFX і її чат-бот надіслали звичний список: вимкнути Airtime Fairness, WMM, QoS, 802.11ax-only, Smart Steering/mesh, WPA3-only, ізоляцію клієнтів. Нічого не допомогло – і, як з'ясувалося, не могло допомогти.",
     "Windows-версія onboarder під Wine падала на старті (kernelbase.dll, 0xc06d007f) – до лампи стосунку не має, побічна гілка."],
    "Onboarder на Linux пише лог. Ключові рядки:",
    ["Застосунок лише *припускає*, що підключився до точки доступу лампи.",
     "З першої спроби лампа не знаходиться, а всі повтори падають на зайнятому порту 56700 – реальна спроба була одна (схоже на витік сокета в нативній бібліотеці – припущення).",
     "**Головне: процес ламається до того, як лампа отримує SSID і пароль.** Отже, жодна порада про роутер на цю помилку вплинути не могла. Читання логу забрало п'ять хвилин і зекономило дні перебору налаштувань роутера."],
    "Спершу ручна перевірка мережі: файрвол вимкнено, порт 56700 вільний, підключення до мережі лампи, адреса 172.16.0.2, ping до 172.16.0.1 без втрат. З мережею все гаразд. Потім скрипт вручну надіслав лампі налаштування Wi-Fi – повідомлення SetAccessPoint по TLS на 172.16.0.1:56700; метод відомий зі скриптів спільноти, перевірених на LIFX Original і Color 1000:",
    ["**Ось справжня причина, чому офіційний onboarder не працює на сучасних системах:** OpenSSL 3 за замовчуванням відмовляється говорити із сервером без secure renegotiation (RFC 5746). RFC 5746 вийшов ще 2010 року, але прошивка лампи його просто не реалізує – старі версії OpenSSL це терпіли, OpenSSL 3 – ні.",
     "У застосунку це виглядає не як «TLS відхилено», а як «пристроїв не знайдено» – помилка губиться дорогою нагору.",
     "З трьома рядками в SSL-контексті лампа прийняла налаштування, вийшла з режиму налаштування й отримала адресу у звичайній мережі.",
     "Ці налаштування послаблюють TLS – лише для одного з'єднання в мережі налаштування лампи, ніколи не як глобальне значення за замовчуванням."],
    "Лампа в мережі й відповідає на ping – але популярна Python-бібліотека lifxlan керувати нею не змогла: `Did not receive [Acknowledgement] … in response to LightSetPower`. Невеликий діагностичний скрипт показав чому:",
    ["**Відповіді надходять, лише якщо слухати UDP-порт 56700.** З ефемерного порту – нуль відповідей. Стара прошивка відповідає broadcast-ом на 56700, а lifxlan слухає випадковий порт.",
     "Лампа відповідає лише на GetService (StateService, тип 3), із `source = 0` – вона не повертає source id відправника (поведінка протоколу v1).",
     "TCP і TLS на 56700 у домашній мережі – connection refused.",
     "А ще lifxlan вмикає лампу повідомленням LightSetPower (117), якого прошивка 1.5 не знає."],
    "Рішенням став контролер приблизно на 150 рядків, який говорить старим діалектом. Відмінності від lifxlan:",
    ["слухає UDP 56700 і відфільтровує власні broadcast-запити за бітом origin (0x4000);",
     "бере «site» з відповіді лампи (`LIFXV2`) і підставляє в байти 16–21 заголовка;",
     "використовує лише старі повідомлення: SetPower (21), GetPower (20), LightGet (101), LightSetColor (102), GetVersion (32), GetHostFirmware (14);",
     "після кожної команди читає стан для підтвердження.",
     "Пізніше додано автопошук і кеш IP/MAC/site – звичайні команди беруть IP з кешу й самі його оновлюють, коли роутер видає нову адресу. Змінити Wi-Fi з робочої мережі на прошивці 1.5 по UDP не вдалося – для цього потрібні скидання і повторне налаштування. Код викладено на GitHub: [LIFX_bulb](https://github.com/DmitryPodyachev/LIFX_bulb)."],
    "Після скидання й налаштування на домашній роутер лампа доступна – ping, локальне керування, – але застосунок LIFX її не бачить ні на Android, ні на Ubuntu. Пояснив DNS:",
    ["Сучасний застосунок шукає пристрої через хмару й акаунт. Брокер, через який ця прошивка реєструється в хмарі, вимкнено.",
     "Тому хоч як налаштовуй мережу – у застосунку порожньо, хоча в локальній мережі лампа доступна.",
     "Єдиний шлях назад у застосунок – оновлення прошивки: після нього лампа ходить на новий брокер. Ризик – обрив оновлення на дуже старій прошивці.",
     "Локальне керування брокер не використовує і працює. Локальний протокол пережив хмару."],
    "Підтримка LIFX дає окремий оновлювач прошивки (MSI для Windows і DMG для macOS). Ми його розпакували, але поки не запускали:",
    ["Усередині – застосунок на Qt5. З лампою він говорить локальною мережею (порт 56700), тому знаходить її попри мертвий брокер.",
     "За відгуками: на прошивках 1.1–1.6 оновлення працює нестабільно, лампа має бути в тій самій мережі, процесу треба дати довго відпрацювати. В одного користувача на Mac усе пройшло – лампа з'явилася в застосунку та в Alexa.",
     "**Про безпеку:** у ресурсах оновлювача лежать TLS-сертифікати LIFX і закритий RSA-ключ у відкритому вигляді, плюс ім'я брокера. Це давно відома слабкість ранніх пристроїв LIFX – незалежні дослідники знаходили схоже в іншій прошивці LIFX, зокрема пароль Wi-Fi відкритим текстом. Ключ ми, звісно, не публікуємо – важливий сам факт.",
     "Зробити резервну копію поточної прошивки можна лише фізично, через JTAG, розібравши лампу – а всередині 230 В. Цього ми не робили."],
    "Чого цей випадок навчає, якщо дивитися ширше за одну лампочку:",
    ["**Спершу логи, потім поради.** Логи одразу показали, що до роутера справа не доходить. Усі поради про роутер були не за адресою.",
     "**Безпечні значення за замовчуванням тихо відрізають старе залізо.** Помилка виглядає як «пристрій не знайдено», а не «TLS відхилено».",
     "**Старий IoT-пристрій живий, поки зрозумілий його протокол.** Близько 150 рядків на Python замінили застосунок, який, судячи з усього, цю модель уже не підтримує (припущення, офіційно не підтверджено).",
     "**Чи відповідає пристрій і куди він відповідає – різні питання**: broadcast на 56700 проти відповіді на порт відправника.",
     "**«Розумний» пристрій ненадовго переживає свою хмарну частину.** Лампа працює, брокер, через який вона потрапляє в застосунок, вимкнено – і застосунок сліпий."],
    "Лампа 2012 року, прошивка 1.5, TLS 1.0 і хмарний брокер, якого більше немає: офіційні програми падають без зрозумілої помилки, а поради підтримки про роутер допомогти не можуть. Логи, ручне TLS-з'єднання зі старими налаштуваннями й маленький контролер для старого протоколу повернули її до життя – локально, без хмари виробника. Той самий сценарій трапляється зі старими ERP-системами, платіжними терміналами й промисловими пристроями: сучасні бібліотеки тихо відкидають старі протоколи, і перший крок – завжди лог, а не налаштування.",
    "Посилання")
