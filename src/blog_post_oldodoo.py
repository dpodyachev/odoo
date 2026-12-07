# Статья 48 (07.12.2026): безопасность старых проектов Odoo на примере Odoo 14 – что находит проверка уязвимостей
# (OSV + CISA KEV + EPSS) на хосте и в docker-контейнерах, почему старые библиотеки нельзя просто обновить,
# чем это грозит, порядок действий и проверка обновления модулей на копии базы. По реальным проверкам декабря 2026,
# без имён клиентов и хостов. Языки: en, de, ru, uk.

OLDODOO_POST = {
    "slug": "old-odoo-14-security-vulnerabilities-python-libraries-modules",
    "date": "2026-12-07",
    "tags": ["Odoo", "Security", "CVE", "Docker", "Python"],
    "code": {
        "report": ("summary of a real scan · Odoo 14 in docker, anonymised", """target      what                         pip with CVEs  high/critical  KEV  lifecycle
host        ubuntu 24.04, reboot pending        0              0          0    reboot required
odoo14      image odoo:14, debian 10              20             12          2    Debian 10 EOL, Python 3.7 EOL, Python 2.7 EOL
db          postgres:17 (14 months old)           0          13 (OS)        0    pull 17.x

Known exploited (CISA KEV):
  Pillow 9.5.0   CVE-2023-4863 (libwebp heap overflow)          fixed in 10.0.1 - does not install on Python 3.7
  brotli 1.2.0   CVE-2026-111497 (Brotli decoder overflow)       fixed in 1.2.1

pip packages with CVEs (excerpt): aiohttp 3.8.6, cryptography 45.0.7, tornado 6.2, urllib3 2.0.7,
  h11 0.14.0, anyio 3.7.1, dnspython 2.3.0, pip 24.0, requests 2.31.0 ...

odoo.conf: admin_passwd = plain text, list_db = default (True)
outside:   8069/8072 open to the internet (Odoo without nginx/TLS), /web/database/manager enabled"""),
        "collect": ("bash · what is installed – read-only, inside every container", """# OS packages (source package + version, what the Debian/Ubuntu advisories use)
docker exec odoo14 dpkg-query -W -f='${source:Package}\\t${source:Version}\\n' | sort -u

# Python packages without pip (works on 2.7/3.7 too): read *.dist-info / *.egg-info along sys.path
docker exec -i odoo14 python3 - <<'EOF'
import os, sys
for d in sys.path:
    if os.path.isdir(d):
        for e in os.listdir(d):
            if e.endswith((".dist-info", ".egg-info")):
                print(d, e)
EOF

# then match name + version against https://api.osv.dev/v1/querybatch (PyPI, Debian:10, Ubuntu:22.04:LTS ...)
# and the CVE ids against the CISA KEV list; only names and versions leave the server"""),
        "isolate": ("docker-compose.yml + odoo.conf + nginx · close what is open", """# docker-compose.yml – Odoo only on localhost, nginx is the only way in
    ports:
      - "127.0.0.1:8069:8069"
      - "127.0.0.1:8072:8072"

# odoo.conf
list_db = False                 # database manager off (create/drop/backup/restore)
dbfilter = ^erp$                # one database per instance
proxy_mode = True
# admin_passwd: set a long one via the database manager once - Odoo stores it as $pbkdf2-sha512$...

# nginx – belt and braces
location ~ ^/web/database { deny all; }"""),
        "upgtest": ("bash · module update on a copy of the database, before and after the patch", """# copy owned by a separate role: Odoo's list_dbs() only shows databases of its own user, so the
# running server (no db_name -> cron on every database) does not touch the copy
psql -c "create role upgtest nologin"
createdb -O upgtest erp_upgtest
pg_dump --no-owner erp | psql -q -d erp_upgtest
psql -d erp_upgtest -c "update ir_cron set active=false; update ir_mail_server set active=false"

odoo -c /etc/odoo/odoo.conf -d erp_upgtest -u all --stop-after-init --no-http --workers=0 \\
     --max-cron-threads=0 --log-level=info > upgtest-before.log 2>&1
grep -cE ' (ERROR|CRITICAL) ' upgtest-before.log        # -> 0
# ... patch (image, OS packages, pip) ...
# same run -> upgtest-after.log, compare error signatures, drop the copy"""),
    },
    "links": [
        ("Blog: Protecting the Odoo database manager with nginx or Apache", "@blog:nginx-apache-password-protect-odoo-database-manager"),
        ("Blog: list_db = False, db_name and queue_job", "@blog:odoo-list-db-false-db-name-queue-job-jobrunner"),
        ("Blog: Odoo server security – logs, secrets, ports, encryption", "@blog:odoo-server-security-logs-secrets-ports-encryption"),
        ("Blog: Updating Odoo modules safely (click-odoo-update)", "@blog:odoo-module-update-click-odoo-update"),
        ("Blog: Telegram bot for Odoo monitoring (the /security command lives there)", "@blog:telegram-bot-odoo-monitoring-deploy-stage-copy"),
        ("Odoo: supported versions", "https://www.odoo.com/documentation/17.0/administration/supported_versions.html"),
        ("OSV.dev – open vulnerability database and API", "https://osv.dev/"),
        ("CISA Known Exploited Vulnerabilities catalog", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
        ("FIRST EPSS – Exploit Prediction Scoring System", "https://www.first.org/epss/"),
        ("Python: status of versions (end of life)", "https://devguide.python.org/versions/"),
        ("Debian LTS – which releases still get security updates", "https://wiki.debian.org/LTS"),
        ("Open-source code: odoo-ops-bot with the /security scanner", "https://github.com/dpodyachev/odoo-ops-bot"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, found_p, found_ul, why_p, why_ul, risk_p, risk_ul, steps_p, steps_ol,
       test_p, test_ul, keep_p, keep_ul, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", found_p), ("code", "report"), ("ul", found_ul),
        ("h", h[1]), ("p", why_p), ("ul", why_ul),
        ("h", h[2]), ("p", risk_p), ("ul", risk_ul),
        ("h", h[3]), ("p", steps_p), ("ol", steps_ol), ("code", "isolate"),
        ("h", h[4]), ("p", test_p), ("code", "upgtest"), ("ul", test_ul),
        ("h", h[5]), ("p", keep_p), ("code", "collect"), ("ul", keep_ul),
        ("h", h[6]), ("p", closing),
        ("links", links)]}


OLDODOO_POST["t"]["en"] = _d(
    "Old Odoo 14 projects and vulnerabilities: what a scan finds and what to do",
    "An Odoo 14 instance that \"just works\" usually runs on an operating system and a Python version that no longer get security fixes, with libraries that have publicly exploited vulnerabilities – and often with the database manager open to the internet. What a vulnerability scan of such a server actually shows, why the libraries cannot simply be upgraded, what the real risks are and a safe order of work, including how to prove that module updates still pass.",
    "Many companies run an Odoo that was set up years ago and has worked ever since: Odoo 14, some custom modules, a few OCA modules, a docker-compose file or a systemd service. Nobody touches it because nothing is broken. In December 2026 we scanned several such servers – our own stage machines and customer systems – for known vulnerabilities: operating system packages and Python libraries, on the host and inside every container. The picture was remarkably similar everywhere.",
    "Based on scans from December 2026 with OSV.dev, the CISA KEV catalog and EPSS. Names, hosts and exact numbers are anonymised; the patterns are real. No exploits were run – the checks only read package lists and public pages.",
    ["What the scan finds on a typical Odoo 14 server", "Why you cannot just upgrade the libraries",
     "What this means in practice", "A safe order of work", "Prove that module updates still pass",
     "Keep watching: new CVEs appear every week", "Summary"],
    "This is the summary for one Odoo 14 container from such a scan (anonymised). The other servers looked alike: the same libraries, the same end-of-life warnings, the same open database manager.",
    ["**End of life everywhere.** Odoo 14 has been out of Odoo's support since late 2023 (only the three latest major versions get fixes). The official `odoo:14` image is based on Debian 10 (security support ended mid-2024) and Python 3.7 (end of life since June 2023); some images still contain Python 2.7. On EOL systems the scanner shows *fewer* findings, not because they are safe, but because nobody publishes advisories for them any more.",
     "**Known exploited vulnerabilities.** Pillow with the libwebp heap overflow CVE-2023-4863 (in the CISA KEV list: attacked in the wild) and a Brotli decoder flaw added to KEV in 2026. Odoo uses Pillow for every uploaded image and attachment preview.",
     "**Dozens of Python libraries with CVEs** installed via pip next to the distribution packages: aiohttp, cryptography, tornado, urllib3, requests, h11 – often pulled in by a single custom module years ago.",
     "**Configuration.** `admin_passwd` in plain text, `list_db` not set (so the database manager is on), Odoo ports 8069/8072 reachable directly from the internet, bypassing nginx and TLS.",
     "**Old database images.** `postgres:17` pulled 14 months ago: the same major version, but a dozen fixed minor releases behind (OpenSSL, PostgreSQL itself)."],
    "The obvious idea – `pip install -U` everything – breaks old Odoo very quickly. Every Odoo version is tied to a range of library versions:",
    ["**Python sets the ceiling.** Pillow 10 and later – the versions that fix CVE-2023-4863 – do not install on Python 3.7 at all. Many other libraries dropped 3.7 in 2023–2024 as well.",
     "**Odoo sets the API.** Odoo 14 expects Werkzeug 0.16 / 1.x; Werkzeug 2.x and 3.x change the request and routing API, and the server does not start. The same applies to older `lxml`, `reportlab`, `psycopg2` and others.",
     "**Custom and OCA modules pin their own versions** in `requirements.txt` or in the manifest's `external_dependencies` – often an old SDK of a payment provider, shipping service or marketplace whose API has long changed.",
     "**Distribution packages are patched differently.** `python3-pil` from Debian/Ubuntu keeps its old version number but gets backported fixes – so the version alone does not tell you whether it is vulnerable. A good scanner judges apt packages by the distribution's advisories and pip packages by PyPI advisories."],
    "None of this means the server will be hacked tomorrow. It means the protection depends on a few thin layers, and every layer is older than it looks:",
    ["**Data leak.** With the database manager on and a weak or plain-text master password, anyone who guesses it can download a complete backup – customers, prices, invoices, employee data – or drop the database.",
     "**Code execution through files.** Image and document libraries (Pillow, libwebp, reportlab, PDF parsers) process files that users and customers upload. Vulnerabilities there are exactly what KEV entries are made of.",
     "**No fixes, ever.** For Odoo 14, Debian 10 and Python 3.7, new vulnerabilities will not be fixed by anyone. Each month the gap grows.",
     "**Compliance.** GDPR Art. 32 requires security measures that reflect the state of the art; an EOL stack with known exploited vulnerabilities is hard to defend in an audit or after an incident. Cyber insurers increasingly ask about it as well.",
     "**The upgrade gets more expensive.** Migrating 14 → 17/18 means porting the custom modules; every year of waiting adds versions to skip and modules to rewrite."],
    "What we recommend – in this order, because the first steps cost little and remove most of the risk:",
    ["**Reduce the attack surface today.** Bind Odoo ports to `127.0.0.1`, let only nginx (with TLS) talk to the internet, `list_db = False` plus `dbfilter`, a long master password (stored as a hash), `/web/database` denied in nginx. Ideally: the old instance only via VPN or an IP allow list.",
     "**Patch what can be patched without touching Odoo.** OS packages on the host, a fresh database image within the same major version, the Odoo image rebuilt with `apt-get upgrade` on top (official images are not always rebuilt promptly), pip libraries upgraded *within* the range Odoo 14 and Python 3.7 accept (for example brotli 1.2.1 still ships wheels for 3.7).",
     "**Test every step on a copy** – see the next section. Only then roll it out, with a short maintenance window.",
     "**Plan the migration** to a supported Odoo on a current OS and Python: inventory of the custom and OCA modules, which ones still have a purpose, which have a standard replacement, what needs to be ported. This is the only step that really closes the gap.",
     "**Monitor** – a weekly scan that reports only what is new and what is actively exploited."],
    "Before and after every patch we run a full module update on a copy of each production database and compare the logs. If both runs are clean, the patch did not break any module's Python, XML or data. The steps:",
    ["**Pitfall we hit:** an Odoo server without `db_name` runs cron on every database it can see – including your fresh copy. The test then fails with deadlocks on `ir_module_module` that have nothing to do with the modules. Creating the copy owned by a separate `NOLOGIN` role hides it from `list_dbs()`.",
     "Disable cron and outgoing mail servers in the copy immediately, otherwise a copy of production may send real e-mails.",
     "Compare error signatures, not just the count. In our case all five databases gave 0 errors before and 0 after; the run took from 3 minutes (small site) to an hour (an Odoo 14 CRM with many modules).",
     "Production databases are only read (`pg_dump`); the copy is dropped at the end."],
    "Patching once is not enough – new CVEs for already installed versions are published every week. What works for us is a scan that only reads package lists, does the matching outside the server and reports the difference to the previous run:",
    ["Inventory with `dpkg-query` and the `*.dist-info` metadata – on the host, in systemd services and virtual environments, and in every docker container; no agent, nothing installed on the server.",
     "Matching against OSV.dev; priority by CISA KEV (exploited in the wild) and EPSS (probability of exploitation), then by CVSS.",
     "Separately: EOL of OS and Python, the Odoo configuration (master password hashed or not, `list_db`) without printing any values, and an external check of open ports and the database manager.",
     "In our setup this is the `/security` command of the Telegram monitoring bot – the code is open source (link below)."],
    "Old Odoo projects are rarely attacked because they run Odoo – they are attacked because they run software nobody has updated for years. The good news: the most dangerous part – an open database manager, directly reachable ports, a weak master password – is fixed in an afternoon. Patching the OS and images within the same version costs a maintenance window and a test on a copy. The migration to a supported Odoo is a project – but one that gets cheaper the earlier it starts. If you are not sure what your server looks like, a read-only scan takes a few minutes.",
    "Links")

OLDODOO_POST["t"]["de"] = _d(
    "Alte Odoo-14-Projekte und Sicherheitslücken: was ein Scan findet und was zu tun ist",
    "Ein Odoo 14, das „einfach läuft“, steht meist auf einem Betriebssystem und einer Python-Version ohne Sicherheitsupdates, mit Bibliotheken, deren Lücken aktiv ausgenutzt werden – und oft mit einem aus dem Internet erreichbaren Datenbankmanager. Was ein Schwachstellen-Scan auf so einem Server zeigt, warum man die Bibliotheken nicht einfach aktualisieren kann, welche Risiken real sind und eine sichere Reihenfolge – inklusive Nachweis, dass Modul-Updates weiter durchlaufen.",
    "Viele Unternehmen betreiben ein Odoo, das vor Jahren eingerichtet wurde und seitdem funktioniert: Odoo 14, eigene Module, ein paar OCA-Module, eine docker-compose-Datei oder ein systemd-Dienst. Niemand fasst es an, weil nichts kaputt ist. Im Dezember 2026 haben wir mehrere solcher Server – eigene Stage-Systeme und Kundensysteme – auf bekannte Schwachstellen geprüft: Betriebssystempakete und Python-Bibliotheken, auf dem Host und in jedem Container. Das Bild war überall erstaunlich ähnlich.",
    "Grundlage sind Scans vom Dezember 2026 mit OSV.dev, dem CISA-KEV-Katalog und EPSS. Namen, Hosts und genaue Zahlen sind anonymisiert, die Muster sind echt. Es wurden keine Exploits ausgeführt – die Prüfungen lesen nur Paketlisten und öffentliche Seiten.",
    ["Was der Scan auf einem typischen Odoo-14-Server findet", "Warum man die Bibliotheken nicht einfach aktualisiert",
     "Was das praktisch bedeutet", "Eine sichere Reihenfolge", "Nachweisen, dass Modul-Updates weiter durchlaufen",
     "Dranbleiben: jede Woche kommen neue CVEs", "Fazit"],
    "So sieht die Zusammenfassung für einen Odoo-14-Container aus (anonymisiert). Die anderen Server ähnelten sich: dieselben Bibliotheken, dieselben End-of-Life-Warnungen, derselbe offene Datenbankmanager.",
    ["**Überall End of Life.** Odoo 14 wird seit Ende 2023 nicht mehr unterstützt (Korrekturen gibt es nur für die drei neuesten Hauptversionen). Das offizielle Image `odoo:14` basiert auf Debian 10 (Sicherheitsupdates bis Mitte 2024) und Python 3.7 (End of Life seit Juni 2023); manche Images enthalten noch Python 2.7. Auf EOL-Systemen zeigt der Scanner *weniger* Funde – nicht weil sie sicher sind, sondern weil niemand mehr Advisories für sie veröffentlicht.",
     "**Aktiv ausgenutzte Lücken.** Pillow mit dem libwebp-Heap-Overflow CVE-2023-4863 (im CISA-KEV-Katalog: wird real angegriffen) und eine 2026 in KEV aufgenommene Lücke im Brotli-Decoder. Odoo verarbeitet jedes hochgeladene Bild und jede Anhangsvorschau mit Pillow.",
     "**Dutzende Python-Bibliotheken mit CVEs**, per pip neben den Distributionspaketen installiert: aiohttp, cryptography, tornado, urllib3, requests, h11 – oft vor Jahren von einem einzigen eigenen Modul mitgebracht.",
     "**Konfiguration.** `admin_passwd` im Klartext, `list_db` nicht gesetzt (Datenbankmanager also an), Odoo-Ports 8069/8072 direkt aus dem Internet erreichbar – an nginx und TLS vorbei.",
     "**Alte Datenbank-Images.** `postgres:17`, vor 14 Monaten gezogen: dieselbe Hauptversion, aber ein Dutzend korrigierter Minor-Releases zurück (OpenSSL, PostgreSQL selbst)."],
    "Die naheliegende Idee – alles mit `pip install -U` aktualisieren – bricht altes Odoo sehr schnell. Jede Odoo-Version ist an einen Bereich von Bibliotheksversionen gebunden:",
    ["**Python setzt die Obergrenze.** Pillow ab Version 10 – also genau die Versionen mit dem Fix für CVE-2023-4863 – lässt sich auf Python 3.7 gar nicht installieren. Viele andere Bibliotheken haben 3.7 in 2023–2024 ebenfalls fallen gelassen.",
     "**Odoo bestimmt die API.** Odoo 14 erwartet Werkzeug 0.16 / 1.x; Werkzeug 2.x und 3.x ändern die Request- und Routing-API, der Server startet nicht. Ähnlich bei älterem `lxml`, `reportlab`, `psycopg2` und anderen.",
     "**Eigene und OCA-Module pinnen eigene Versionen** in `requirements.txt` oder in `external_dependencies` des Manifests – oft ein altes SDK eines Zahlungsanbieters, Versanddienstleisters oder Marktplatzes, dessen API sich längst geändert hat.",
     "**Distributionspakete werden anders gepatcht.** `python3-pil` aus Debian/Ubuntu behält die alte Versionsnummer, bekommt aber zurückportierte Fixes – die Version allein sagt also nicht, ob es verwundbar ist. Ein guter Scanner bewertet apt-Pakete nach den Advisories der Distribution und pip-Pakete nach den PyPI-Advisories."],
    "Das heißt nicht, dass der Server morgen gehackt wird. Es heißt, dass der Schutz an wenigen dünnen Schichten hängt – und jede davon ist älter, als sie aussieht:",
    ["**Datenabfluss.** Mit aktivem Datenbankmanager und schwachem oder im Klartext gespeichertem Master-Passwort kann jeder, der es errät, ein komplettes Backup herunterladen – Kunden, Preise, Rechnungen, Mitarbeiterdaten – oder die Datenbank löschen.",
     "**Codeausführung über Dateien.** Bild- und Dokumentbibliotheken (Pillow, libwebp, reportlab, PDF-Parser) verarbeiten Dateien, die Benutzer und Kunden hochladen. Genau aus solchen Lücken bestehen KEV-Einträge.",
     "**Keine Fixes mehr.** Für Odoo 14, Debian 10 und Python 3.7 behebt niemand neue Lücken. Die Lücke wächst jeden Monat.",
     "**Compliance.** Art. 32 DSGVO verlangt Maßnahmen nach dem Stand der Technik; ein EOL-Stack mit aktiv ausgenutzten Lücken ist im Audit oder nach einem Vorfall schwer zu verteidigen. Auch Cyber-Versicherer fragen zunehmend danach.",
     "**Das Upgrade wird teurer.** Eine Migration 14 → 17/18 bedeutet, die eigenen Module zu portieren; jedes Jahr Warten fügt Versionen und umzuschreibende Module hinzu."],
    "Unsere Empfehlung – in dieser Reihenfolge, weil die ersten Schritte wenig kosten und den größten Teil des Risikos beseitigen:",
    ["**Angriffsfläche heute verkleinern.** Odoo-Ports an `127.0.0.1` binden, nur nginx (mit TLS) spricht mit dem Internet, `list_db = False` plus `dbfilter`, ein langes Master-Passwort (als Hash gespeichert), `/web/database` in nginx sperren. Ideal: das alte System nur über VPN oder IP-Freigabeliste.",
     "**Patchen, was ohne Eingriff in Odoo geht.** Betriebssystempakete auf dem Host, ein frisches Datenbank-Image derselben Hauptversion, das Odoo-Image mit `apt-get upgrade` neu bauen (offizielle Images werden nicht immer zeitnah neu gebaut), pip-Bibliotheken *innerhalb* des Bereichs aktualisieren, den Odoo 14 und Python 3.7 akzeptieren (brotli 1.2.1 gibt es z. B. noch für 3.7).",
     "**Jeden Schritt an einer Kopie testen** – siehe nächster Abschnitt. Erst dann ausrollen, mit kurzem Wartungsfenster.",
     "**Die Migration planen** auf ein unterstütztes Odoo mit aktuellem Betriebssystem und Python: Bestandsaufnahme der eigenen und OCA-Module, welche noch gebraucht werden, wofür es Standard gibt, was portiert werden muss. Nur dieser Schritt schließt die Lücke wirklich.",
     "**Überwachen** – ein wöchentlicher Scan, der nur Neues und aktiv Ausgenutztes meldet."],
    "Vor und nach jedem Patch führen wir auf einer Kopie jeder Produktivdatenbank ein vollständiges Modul-Update aus und vergleichen die Logs. Sind beide Läufe sauber, hat der Patch weder Python noch XML noch Daten eines Moduls gebrochen. Die Schritte:",
    ["**Falle, in die wir getappt sind:** ein Odoo-Server ohne `db_name` lässt Cron auf jeder sichtbaren Datenbank laufen – auch auf Ihrer frischen Kopie. Der Test scheitert dann an Deadlocks auf `ir_module_module`, die mit den Modulen nichts zu tun haben. Gehört die Kopie einer eigenen `NOLOGIN`-Rolle, taucht sie in `list_dbs()` nicht auf.",
     "Cron und ausgehende Mailserver in der Kopie sofort deaktivieren – sonst verschickt eine Kopie der Produktion echte E-Mails.",
     "Fehlersignaturen vergleichen, nicht nur die Anzahl. Bei uns hatten alle fünf Datenbanken vorher 0 Fehler und nachher 0 Fehler; ein Lauf dauerte von 3 Minuten (kleine Website) bis zu einer Stunde (Odoo-14-CRM mit vielen Modulen).",
     "Produktivdatenbanken werden nur gelesen (`pg_dump`), die Kopie wird am Ende gelöscht."],
    "Einmal patchen reicht nicht – für bereits installierte Versionen erscheinen jede Woche neue CVEs. Bewährt hat sich bei uns ein Scan, der nur Paketlisten liest, den Abgleich außerhalb des Servers macht und den Unterschied zum letzten Lauf meldet:",
    ["Bestandsaufnahme mit `dpkg-query` und den `*.dist-info`-Metadaten – auf dem Host, in systemd-Diensten und virtuellen Umgebungen und in jedem docker-Container; kein Agent, nichts wird auf dem Server installiert.",
     "Abgleich mit OSV.dev; Priorität nach CISA KEV (real ausgenutzt) und EPSS (Wahrscheinlichkeit der Ausnutzung), dann nach CVSS.",
     "Zusätzlich: EOL von Betriebssystem und Python, die Odoo-Konfiguration (Master-Passwort als Hash oder nicht, `list_db`) ohne Ausgabe von Werten, und eine externe Prüfung offener Ports und des Datenbankmanagers.",
     "Bei uns ist das der Befehl `/security` im Telegram-Monitoring-Bot – der Code ist Open Source (Link unten)."],
    "Alte Odoo-Projekte werden selten angegriffen, weil sie Odoo sind – sondern weil darauf Software läuft, die seit Jahren niemand aktualisiert hat. Die gute Nachricht: Der gefährlichste Teil – offener Datenbankmanager, direkt erreichbare Ports, schwaches Master-Passwort – ist an einem Nachmittag behoben. Betriebssystem und Images innerhalb derselben Version zu patchen kostet ein Wartungsfenster und einen Test an einer Kopie. Die Migration auf ein unterstütztes Odoo ist ein Projekt – aber eines, das umso günstiger wird, je früher es beginnt. Wenn Sie nicht sicher sind, wie Ihr Server aussieht: ein reiner Lese-Scan dauert wenige Minuten.",
    "Links")

OLDODOO_POST["t"]["ru"] = _d(
    "Старые проекты на Odoo 14 и уязвимости: что находит проверка и что делать",
    "Odoo 14, который «просто работает», обычно стоит на ОС и Python без обновлений безопасности, с библиотеками, уязвимости в которых реально эксплуатируются, и часто с открытым в интернет менеджером баз. Что показывает проверка уязвимостей такого сервера, почему библиотеки нельзя просто обновить, чем это грозит и безопасный порядок действий – включая проверку, что обновление модулей по-прежнему проходит.",
    "Во многих компаниях работает Odoo, настроенный несколько лет назад: Odoo 14, свои модули, немного OCA, docker-compose или systemd-сервис. Его никто не трогает – ведь ничего не сломано. В декабре 2026 мы проверили несколько таких серверов – свои stage-машины и системы клиентов – на известные уязвимости: пакеты ОС и Python-библиотеки, на хосте и внутри каждого контейнера. Картина везде оказалась удивительно похожей.",
    "По проверкам декабря 2026 года с OSV.dev, каталогом CISA KEV и EPSS. Имена, хосты и точные числа обезличены, закономерности – реальные. Никаких эксплойтов не запускалось: проверки только читают списки пакетов и публичные страницы.",
    ["Что находит проверка на типичном сервере Odoo 14", "Почему библиотеки нельзя просто обновить",
     "Чем это грозит на практике", "Безопасный порядок действий", "Доказать, что обновление модулей проходит",
     "Следить дальше: новые CVE выходят каждую неделю", "Итог"],
    "Так выглядит сводка по одному контейнеру Odoo 14 (обезличено). Остальные серверы были похожи: те же библиотеки, те же предупреждения об окончании поддержки, тот же открытый менеджер баз.",
    ["**Окончание поддержки везде.** Odoo 14 вне поддержки Odoo с конца 2023 года (исправления получают только три последние мажорные версии). Официальный образ `odoo:14` собран на Debian 10 (обновления безопасности закончились в середине 2024) и Python 3.7 (EOL с июня 2023); в некоторых образах ещё есть Python 2.7. На EOL-системах сканер показывает *меньше* находок – не потому что они безопасны, а потому что для них больше никто не публикует бюллетени.",
     "**Реально эксплуатируемые уязвимости.** Pillow с переполнением кучи в libwebp CVE-2023-4863 (в каталоге CISA KEV: атакуется в реальности) и уязвимость декодера Brotli, добавленная в KEV в 2026 году. Через Pillow Odoo обрабатывает каждое загруженное изображение и превью вложений.",
     "**Десятки Python-библиотек с CVE**, поставленных через pip рядом с пакетами дистрибутива: aiohttp, cryptography, tornado, urllib3, requests, h11 – часто их когда-то притащил один-единственный свой модуль.",
     "**Конфигурация.** `admin_passwd` открытым текстом, `list_db` не задан (значит, менеджер баз включён), порты Odoo 8069/8072 доступны прямо из интернета – мимо nginx и TLS.",
     "**Старые образы БД.** `postgres:17`, скачанный 14 месяцев назад: та же мажорная версия, но на десяток исправленных минорных релизов позади (OpenSSL, сам PostgreSQL)."],
    "Очевидная идея – обновить всё через `pip install -U` – ломает старый Odoo очень быстро. Каждая версия Odoo привязана к диапазону версий библиотек:",
    ["**Python задаёт потолок.** Pillow 10 и новее – именно те версии, где исправлена CVE-2023-4863 – на Python 3.7 вообще не ставятся. Многие другие библиотеки тоже отказались от 3.7 в 2023–2024 годах.",
     "**Odoo задаёт API.** Odoo 14 ждёт Werkzeug 0.16 / 1.x; в Werkzeug 2.x и 3.x изменился API запросов и маршрутизации – сервер не запустится. То же со старыми `lxml`, `reportlab`, `psycopg2` и другими.",
     "**Свои и OCA-модули фиксируют свои версии** в `requirements.txt` или в `external_dependencies` манифеста – часто это старый SDK платёжной системы, службы доставки или маркетплейса, чей API давно поменялся.",
     "**Пакеты дистрибутива латаются иначе.** `python3-pil` из Debian/Ubuntu сохраняет старый номер версии, но получает перенесённые исправления – по одной версии не понять, уязвим ли он. Хороший сканер оценивает apt-пакеты по бюллетеням дистрибутива, а pip-пакеты – по бюллетеням PyPI."],
    "Это не значит, что сервер взломают завтра. Это значит, что защита держится на нескольких тонких слоях, и каждый из них старше, чем кажется:",
    ["**Утечка данных.** При включённом менеджере баз и слабом или хранящемся открытым текстом мастер-пароле любой, кто его подберёт, скачает полную копию базы – клиенты, цены, счета, данные сотрудников – или удалит базу.",
     "**Выполнение кода через файлы.** Библиотеки изображений и документов (Pillow, libwebp, reportlab, PDF-парсеры) обрабатывают файлы, которые загружают пользователи и клиенты. Именно из таких уязвимостей и состоит каталог KEV.",
     "**Исправлений не будет.** Для Odoo 14, Debian 10 и Python 3.7 новые уязвимости никто не закроет. Разрыв растёт каждый месяц.",
     "**Требования закона.** Ст. 32 GDPR требует мер защиты на уровне современного состояния техники; EOL-стек с эксплуатируемыми уязвимостями трудно защитить на аудите или после инцидента. Об этом всё чаще спрашивают и страховщики киберрисков.",
     "**Миграция дорожает.** Переход 14 → 17/18 – это портирование своих модулей; каждый год ожидания добавляет версии, которые придётся перепрыгнуть, и модули, которые придётся переписать."],
    "Что мы рекомендуем – именно в таком порядке, потому что первые шаги стоят мало и снимают большую часть риска:",
    ["**Сократить поверхность атаки сегодня.** Порты Odoo привязать к `127.0.0.1`, в интернет смотрит только nginx (с TLS), `list_db = False` плюс `dbfilter`, длинный мастер-пароль (хранится как hash), `/web/database` закрыт в nginx. В идеале старая система доступна только через VPN или белый список IP.",
     "**Обновить то, что можно, не трогая Odoo.** Пакеты ОС на хосте, свежий образ БД в той же мажорной версии, образ Odoo, пересобранный с `apt-get upgrade` поверх (официальные образы пересобираются не всегда оперативно), pip-библиотеки *в пределах* того, что принимают Odoo 14 и Python 3.7 (например, brotli 1.2.1 ещё выпускается для 3.7).",
     "**Каждый шаг – сначала на копии**, см. следующий раздел. Только потом – на рабочий сервер, в короткое окно обслуживания.",
     "**Спланировать миграцию** на поддерживаемый Odoo с актуальными ОС и Python: инвентаризация своих и OCA-модулей – какие ещё нужны, что закрывается стандартом, что придётся портировать. Только этот шаг по-настоящему закрывает разрыв.",
     "**Мониторить** – еженедельная проверка, которая сообщает только новое и реально эксплуатируемое."],
    "До и после каждого обновления мы запускаем полное обновление модулей на копии каждой рабочей базы и сравниваем логи. Если оба прогона чистые, обновление не сломало ни Python, ни XML, ни данные модулей. Шаги:",
    ["**Грабли, на которые мы наступили:** сервер Odoo без `db_name` запускает cron на каждой базе, которую видит, – в том числе на вашей свежей копии. Тест тогда падает с deadlock на `ir_module_module`, к модулям не имеющим отношения. Если копия принадлежит отдельной роли `NOLOGIN`, `list_dbs()` её не показывает.",
     "Cron и исходящие почтовые серверы в копии выключать сразу – иначе копия рабочей базы может разослать настоящие письма.",
     "Сравнивать сигнатуры ошибок, а не только их число. У нас все пять баз дали 0 ошибок до и 0 после; прогон занимал от 3 минут (небольшой сайт) до часа (CRM на Odoo 14 с большим числом модулей).",
     "Рабочие базы только читаются (`pg_dump`), копия в конце удаляется."],
    "Обновиться один раз мало – новые CVE для уже установленных версий публикуются каждую неделю. У нас работает проверка, которая только читает списки пакетов, сравнивает их вне сервера и сообщает разницу с прошлым прогоном:",
    ["Инвентаризация через `dpkg-query` и метаданные `*.dist-info` – на хосте, в systemd-сервисах и виртуальных окружениях, в каждом docker-контейнере; без агента, на сервер ничего не ставится.",
     "Сравнение с OSV.dev; приоритет – по CISA KEV (эксплуатируется в реальности) и EPSS (вероятность эксплуатации), потом по CVSS.",
     "Отдельно: окончание поддержки ОС и Python, конфигурация Odoo (мастер-пароль в виде hash или нет, `list_db`) без вывода значений и внешняя проверка открытых портов и менеджера баз.",
     "У нас это команда `/security` в Telegram-боте мониторинга – код открыт (ссылка ниже)."],
    "Старые проекты на Odoo атакуют не потому, что это Odoo, а потому, что на них годами никто не обновлял софт. Хорошая новость: самое опасное – открытый менеджер баз, напрямую доступные порты, слабый мастер-пароль – исправляется за полдня. Обновление ОС и образов в пределах той же версии стоит одного окна обслуживания и теста на копии. Миграция на поддерживаемый Odoo – это проект, но он тем дешевле, чем раньше начат. Если не уверены, что у вас на сервере, – проверка только на чтение занимает несколько минут.",
    "Ссылки")

OLDODOO_POST["t"]["uk"] = _d(
    "Старі проєкти на Odoo 14 і вразливості: що знаходить перевірка і що робити",
    "Odoo 14, який «просто працює», зазвичай стоїть на ОС і Python без оновлень безпеки, з бібліотеками, вразливості в яких реально експлуатуються, і часто з відкритим в інтернет менеджером баз. Що показує перевірка вразливостей такого сервера, чому бібліотеки не можна просто оновити, чим це загрожує і безпечний порядок дій – включно з перевіркою, що оновлення модулів і далі проходить.",
    "У багатьох компаніях працює Odoo, налаштований кілька років тому: Odoo 14, власні модулі, трохи OCA, docker-compose або systemd-сервіс. Його ніхто не чіпає – адже нічого не зламано. У грудні 2026 ми перевірили кілька таких серверів – власні stage-машини та системи клієнтів – на відомі вразливості: пакети ОС і Python-бібліотеки, на хості та всередині кожного контейнера. Картина всюди виявилася напрочуд схожою.",
    "За перевірками грудня 2026 року з OSV.dev, каталогом CISA KEV та EPSS. Імена, хости й точні числа знеособлені, закономірності – реальні. Жодних експлойтів не запускалося: перевірки лише читають списки пакетів і публічні сторінки.",
    ["Що знаходить перевірка на типовому сервері Odoo 14", "Чому бібліотеки не можна просто оновити",
     "Чим це загрожує на практиці", "Безпечний порядок дій", "Довести, що оновлення модулів проходить",
     "Стежити далі: нові CVE виходять щотижня", "Підсумок"],
    "Так виглядає зведення по одному контейнеру Odoo 14 (знеособлено). Інші сервери були схожі: ті самі бібліотеки, ті самі попередження про завершення підтримки, той самий відкритий менеджер баз.",
    ["**Завершення підтримки всюди.** Odoo 14 поза підтримкою Odoo з кінця 2023 року (виправлення отримують лише три останні мажорні версії). Офіційний образ `odoo:14` зібраний на Debian 10 (оновлення безпеки закінчилися в середині 2024) і Python 3.7 (EOL з червня 2023); у деяких образах ще є Python 2.7. На EOL-системах сканер показує *менше* знахідок – не тому, що вони безпечні, а тому, що для них більше ніхто не публікує бюлетені.",
     "**Вразливості, які реально експлуатуються.** Pillow з переповненням купи в libwebp CVE-2023-4863 (у каталозі CISA KEV: атакується в реальності) і вразливість декодера Brotli, додана до KEV у 2026 році. Через Pillow Odoo обробляє кожне завантажене зображення та прев'ю вкладень.",
     "**Десятки Python-бібліотек із CVE**, встановлених через pip поруч із пакетами дистрибутива: aiohttp, cryptography, tornado, urllib3, requests, h11 – часто їх колись притягнув один-єдиний власний модуль.",
     "**Конфігурація.** `admin_passwd` відкритим текстом, `list_db` не задано (отже, менеджер баз увімкнений), порти Odoo 8069/8072 доступні прямо з інтернету – повз nginx і TLS.",
     "**Старі образи БД.** `postgres:17`, завантажений 14 місяців тому: та сама мажорна версія, але на десяток виправлених мінорних релізів позаду (OpenSSL, сам PostgreSQL)."],
    "Очевидна ідея – оновити все через `pip install -U` – ламає старий Odoo дуже швидко. Кожна версія Odoo прив'язана до діапазону версій бібліотек:",
    ["**Python задає стелю.** Pillow 10 і новіші – саме ті версії, де виправлено CVE-2023-4863 – на Python 3.7 взагалі не встановлюються. Багато інших бібліотек теж відмовилися від 3.7 у 2023–2024 роках.",
     "**Odoo задає API.** Odoo 14 очікує Werkzeug 0.16 / 1.x; у Werkzeug 2.x і 3.x змінився API запитів і маршрутизації – сервер не запуститься. Те саме зі старими `lxml`, `reportlab`, `psycopg2` та іншими.",
     "**Власні та OCA-модулі фіксують свої версії** в `requirements.txt` або в `external_dependencies` маніфесту – часто це старий SDK платіжної системи, служби доставки чи маркетплейсу, чий API давно змінився.",
     "**Пакети дистрибутива латаються інакше.** `python3-pil` з Debian/Ubuntu зберігає старий номер версії, але отримує перенесені виправлення – за самою версією не зрозуміти, чи він вразливий. Добрий сканер оцінює apt-пакети за бюлетенями дистрибутива, а pip-пакети – за бюлетенями PyPI."],
    "Це не означає, що сервер зламають завтра. Це означає, що захист тримається на кількох тонких шарах, і кожен із них старший, ніж здається:",
    ["**Витік даних.** За ввімкненого менеджера баз і слабкого або збереженого відкритим текстом майстер-пароля будь-хто, хто його підбере, завантажить повну копію бази – клієнти, ціни, рахунки, дані працівників – або видалить базу.",
     "**Виконання коду через файли.** Бібліотеки зображень і документів (Pillow, libwebp, reportlab, PDF-парсери) обробляють файли, які завантажують користувачі та клієнти. Саме з таких вразливостей і складається каталог KEV.",
     "**Виправлень не буде.** Для Odoo 14, Debian 10 і Python 3.7 нові вразливості ніхто не закриє. Розрив зростає щомісяця.",
     "**Вимоги закону.** Ст. 32 GDPR вимагає заходів захисту на рівні сучасного стану техніки; EOL-стек із вразливостями, що експлуатуються, важко захистити на аудиті чи після інциденту. Про це все частіше питають і страховики кіберризиків.",
     "**Міграція дорожчає.** Перехід 14 → 17/18 – це портування власних модулів; кожен рік очікування додає версії, які доведеться перестрибнути, і модулі, які доведеться переписати."],
    "Що ми радимо – саме в такому порядку, бо перші кроки коштують мало й знімають більшу частину ризику:",
    ["**Зменшити поверхню атаки сьогодні.** Порти Odoo прив'язати до `127.0.0.1`, в інтернет дивиться лише nginx (з TLS), `list_db = False` плюс `dbfilter`, довгий майстер-пароль (зберігається як hash), `/web/database` закритий у nginx. В ідеалі стара система доступна лише через VPN або білий список IP.",
     "**Оновити те, що можна, не чіпаючи Odoo.** Пакети ОС на хості, свіжий образ БД у тій самій мажорній версії, образ Odoo, перезібраний з `apt-get upgrade` поверх (офіційні образи перезбирають не завжди оперативно), pip-бібліотеки *в межах* того, що приймають Odoo 14 і Python 3.7 (наприклад, brotli 1.2.1 ще випускається для 3.7).",
     "**Кожен крок – спершу на копії**, див. наступний розділ. Лише потім – на робочий сервер, у коротке вікно обслуговування.",
     "**Спланувати міграцію** на підтримуваний Odoo з актуальними ОС і Python: інвентаризація власних і OCA-модулів – які ще потрібні, що закривається стандартом, що доведеться портувати. Лише цей крок справді закриває розрив.",
     "**Моніторити** – щотижнева перевірка, яка повідомляє лише нове й те, що реально експлуатується."],
    "До і після кожного оновлення ми запускаємо повне оновлення модулів на копії кожної робочої бази й порівнюємо логи. Якщо обидва прогони чисті, оновлення не зламало ні Python, ні XML, ні дані модулів. Кроки:",
    ["**Граблі, на які ми наступили:** сервер Odoo без `db_name` запускає cron на кожній базі, яку бачить, – зокрема на вашій свіжій копії. Тест тоді падає з deadlock на `ir_module_module`, що не мають стосунку до модулів. Якщо копія належить окремій ролі `NOLOGIN`, `list_dbs()` її не показує.",
     "Cron і вихідні поштові сервери в копії вимикати одразу – інакше копія робочої бази може розіслати справжні листи.",
     "Порівнювати сигнатури помилок, а не лише їхню кількість. У нас усі п'ять баз дали 0 помилок до і 0 після; прогін тривав від 3 хвилин (невеликий сайт) до години (CRM на Odoo 14 з великою кількістю модулів).",
     "Робочі бази лише читаються (`pg_dump`), копія наприкінці видаляється."],
    "Оновитися один раз замало – нові CVE для вже встановлених версій публікують щотижня. У нас працює перевірка, яка лише читає списки пакетів, порівнює їх поза сервером і повідомляє різницю з минулим прогоном:",
    ["Інвентаризація через `dpkg-query` і метадані `*.dist-info` – на хості, у systemd-сервісах і віртуальних оточеннях, у кожному docker-контейнері; без агента, на сервер нічого не встановлюється.",
     "Порівняння з OSV.dev; пріоритет – за CISA KEV (експлуатується в реальності) та EPSS (імовірність експлуатації), потім за CVSS.",
     "Окремо: завершення підтримки ОС і Python, конфігурація Odoo (майстер-пароль у вигляді hash чи ні, `list_db`) без виведення значень і зовнішня перевірка відкритих портів і менеджера баз.",
     "У нас це команда `/security` у Telegram-боті моніторингу – код відкритий (посилання нижче)."],
    "Старі проєкти на Odoo атакують не тому, що це Odoo, а тому, що на них роками ніхто не оновлював софт. Добра новина: найнебезпечніше – відкритий менеджер баз, напряму доступні порти, слабкий майстер-пароль – виправляється за пів дня. Оновлення ОС і образів у межах тієї самої версії коштує одного вікна обслуговування й тесту на копії. Міграція на підтримуваний Odoo – це проєкт, але він тим дешевший, чим раніше розпочатий. Якщо не впевнені, що у вас на сервері, – перевірка лише на читання займає кілька хвилин.",
    "Посилання")
