# Статья 51 (08.12.2026): docker compose vs podman (rootless) – пользователи изолированы и не видят контейнеры
# друг друга, образы качаются заново на каждого пользователя, тома: user namespaces/subuid (:U, keep-id,
# podman unshare), SELinux :z / :Z (оба rw), :O, а также почему примонтированная папка «не синхронизируется»
# после рестартов (inode, rprivate propagation, порядок старта, :O) и автозапуск без демона (linger, Quadlet).
# Сверено с docs.podman.io (podman-run --volume, --userns). Языки: en, de, ru, uk.

PODMAN_POST = {
    "slug": "docker-compose-vs-podman-rootless-volumes-selinux-z",
    "date": "2026-12-08",
    "tags": ["Docker", "Podman", "Linux", "Security", "Odoo"],
    "code": {
        "table": ("Docker Compose vs rootless Podman – the differences that bite", r"""                       Docker (daemon as root)              Podman rootless (per user)
who runs containers    dockerd, one per host                the user itself, no daemon
who sees what          everyone in group docker sees ALL    each user sees only his own
images                 one store /var/lib/docker            per user ~/.local/share/containers
                                                            -> every user pulls again
volumes                /var/lib/docker/volumes              per user, also invisible to others
UID in the container   = UID on the host (root = root)      root = the user, 101 -> 100100 (subuid)
SELinux :z / :Z        supported                            supported (Fedora/RHEL: required)
ports < 1024           yes                                  no (unless sysctl is changed)
restart after reboot   restart: always (dockerd starts)     systemd: Quadlet / podman-restart + linger
compose                docker compose (v2 plugin)           podman compose -> podman-compose or
                                                            docker-compose via podman.socket
group "docker"         = root on the host                   no such group"""),
        "isolation": ("bash · two users on one host", r"""# user alice
podman pull docker.io/library/postgres:17
podman ps -a                      # only alice's containers
podman info --format '{{.Store.GraphRoot}}'
# -> /home/alice/.local/share/containers/storage

# user bob: sees nothing of alice - and pulls the same image again (another ~150 MB)
podman ps -a                      # empty
podman images                     # empty
sudo podman ps -a                 # root is a third, separate world

# share an image without the registry: an archive
podman save -o /tmp/pg17.tar docker.io/library/postgres:17      # as alice
podman load -i /tmp/pg17.tar                                    # as bob
# from root's storage to a user on the same host (no sshd needed)
sudo podman image scp root@localhost::docker.io/library/postgres:17 bob@localhost::
# or read-only shared store: storage.conf -> additionalimagestores = ["/var/lib/shared-images"]"""),
        "compose": ("compose.yaml · Odoo with Podman", r"""services:
  db:
    image: docker.io/library/postgres:17          # full name: short names need registries.conf
    volumes:
      - ./pgdata:/var/lib/postgresql/data:Z       # private SELinux label, only this container
  odoo:
    image: docker.io/library/odoo:17
    ports:
      - "127.0.0.1:8069:8069"
    volumes:
      - ./addons:/mnt/extra-addons:ro,z           # shared label, read-only
      - ./filestore:/var/lib/odoo:Z,U             # U: chown to the container's odoo user (101)
      - ./odoo.conf:/etc/odoo/odoo.conf:ro,Z
# without :z/:Z on an SELinux host: "Permission denied" although the rights look fine
# :z and :Z are both read-write - add ro explicitly where needed"""),
        "uid": ("bash · who owns the files: subuid and podman unshare", r"""grep "^$USER:" /etc/subuid           # alice:100000:65536
# container root (0) -> alice (1000), container uid 101 (odoo) -> 100000+101-1 = 100100 on the host
ls -ln filestore/                      # 100100 100100 ... - not alice, she cannot delete them

podman unshare ls -ln filestore/       # inside the user namespace: 101 101 - as the container sees it
podman unshare chown -R 101:101 filestore/   # fix ownership the way the container expects
podman unshare rm -rf filestore/old          # delete files of "foreign" uids

# alternative: map your own uid into the container
podman run --userns=keep-id ...        # compose: userns_mode: keep-id"""),
        "sync": ("bash · why the mounted folder \"does not sync\"", r"""# 1. a single file is bind-mounted, the editor saves a NEW file (new inode)
podman run -d --name t -v ./odoo.conf:/etc/odoo/odoo.conf:ro,Z docker.io/library/odoo:17
vim odoo.conf                     # :w writes a new file and renames it over the old one
ls -i odoo.conf; podman exec t ls -i /etc/odoo/odoo.conf   # different inodes -> the container sees the OLD file
# fix: mount the directory, not the file (- ./config:/etc/odoo), or restart the container after edits

# 2. the folder was replaced by a deploy (rm -rf + cp, mv new old, git clone into a new dir)
#    the container keeps the deleted directory open - restart it, or sync into the existing dir (rsync)

# 3. something is mounted INTO the folder after the container started (NFS, disk, sshfs)
#    bind mounts are rprivate by default: host mounts made later are not visible inside
-v /mnt/data:/data:rslave         # propagate later host mounts into the container
# and start the container only after the mount: systemd RequiresMountsFor=/mnt/data

# 4. :O (overlay) - changes inside the container are discarded when it stops, by design"""),
        "boot": ("bash + Quadlet · start after reboot without a daemon", r"""sudo loginctl enable-linger alice     # user services run without a login session

# variant 1: containers with restart policy "always" are started by a user service
systemctl --user enable --now podman-restart.service

# variant 2 (recommended): Quadlet - ~/.config/containers/systemd/odoo.container
[Unit]
RequiresMountsFor=/home/alice/odoo/filestore
After=db.service
[Container]
Image=docker.io/library/odoo:17
Volume=/home/alice/odoo/filestore:/var/lib/odoo:Z
PublishPort=127.0.0.1:8069:8069
[Install]
WantedBy=default.target

systemctl --user daemon-reload && systemctl --user start odoo
journalctl --user -u odoo -f"""),
    },
    "links": [
        ("Podman: podman run – volume options :z, :Z, :U, :O, propagation, --userns=keep-id", "https://docs.podman.io/en/latest/markdown/podman-run.1.html"),
        ("Podman: rootless mode – shortcomings and setup", "https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md"),
        ("Podman: Quadlet – podman-systemd.unit", "https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html"),
        ("Podman: podman compose", "https://docs.podman.io/en/latest/markdown/podman-compose.1.html"),
        ("containers-storage.conf – additionalimagestores", "https://github.com/containers/storage/blob/main/docs/containers-storage.conf.5.md"),
        ("Docker: Rootless mode", "https://docs.docker.com/engine/security/rootless/"),
        ("Docker: the docker group grants root-level privileges", "https://docs.docker.com/engine/install/linux-postinstall/"),
        ("Blog: Odoo in docker-compose with extra addons and nginx", "@blog:odoo-docker-compose-extra-addons-nginx"),
        ("Blog: Odoo server security – logs, secrets, ports, encryption", "@blog:odoo-server-security-logs-secrets-ports-encryption"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, cmp_p, cmp_ul, iso_p, iso_ul, vol_p, vol_ul, uid_p, uid_ul,
       sync_p, sync_ul, boot_p, boot_ul, choose_p, choose_ul, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", cmp_p), ("code", "table"), ("ul", cmp_ul),
        ("h", h[1]), ("p", iso_p), ("code", "isolation"), ("ul", iso_ul),
        ("h", h[2]), ("p", vol_p), ("code", "compose"), ("ul", vol_ul),
        ("h", h[3]), ("p", uid_p), ("code", "uid"), ("ul", uid_ul),
        ("h", h[4]), ("p", sync_p), ("code", "sync"), ("ul", sync_ul),
        ("h", h[5]), ("p", boot_p), ("code", "boot"), ("ul", boot_ul),
        ("h", h[6]), ("p", choose_p), ("ul", choose_ul),
        ("h", h[7]), ("p", closing),
        ("links", links)]}


PODMAN_POST["t"]["en"] = _d(
    "Docker Compose vs Podman: isolated users, images pulled again, :z/:Z volumes and folders that do not sync",
    "Moving a docker-compose project to Podman looks like replacing one command with another – until the first surprises: other users do not see your containers, every user downloads the images again, files in volumes belong to strange UIDs, SELinux answers Permission denied, and a mounted folder suddenly shows old content after a restart. What changes and why, with commands for each case – on the example of Odoo and PostgreSQL.",
    "Podman runs the same OCI images as Docker and understands the same compose files. The big difference is architecture: no central daemon running as root, but containers that belong to the user who started them (rootless). That is a real security gain – and the reason why habits from Docker do not always work.",
    "Based on Podman 4/5 and Docker 27+ on Linux. Volume options and defaults are quoted from the podman-run documentation. On Ubuntu/Debian without SELinux the :z/:Z options are accepted but have no effect.",
    ["The differences at a glance", "Users are isolated – and images are pulled again", "Volumes: :z, :Z, :U and read-only",
     "Who owns the files: user namespaces", "\"The mounted folder does not sync after a restart\"",
     "Restart after reboot without a daemon", "Which one for which job", "Summary"],
    "The table lists what usually causes questions in the first days:",
    ["**The `docker` group is root.** Anyone who can run `docker` can mount `/` into a container and change anything on the host. With rootless Podman a user only ever has his own rights.",
     "Docker also has a rootless mode, but it is rarely used; most docker-compose installations run with the daemon as root.",
     "`podman compose` is only a wrapper: it calls `podman-compose` (Python) or `docker-compose` against the Podman socket. Most Odoo compose files work unchanged; differences show up with `depends_on: condition`, networks and profiles in older podman-compose versions."],
    "In rootless Podman each Linux user has his own container world: own images, containers, volumes, networks – stored in his home directory.",
    ["**Users do not see each other.** `podman ps` of bob does not show alice's containers, `sudo podman ps` shows neither. For administrators used to `docker ps` showing everything, monitoring and backups have to be set up per user.",
     "**Images are downloaded again for every user** – and stored again. Three users with Odoo 17 and PostgreSQL mean three copies of ~1.5 GB and three pulls (watch Docker Hub rate limits).",
     "Sharing: `podman save` / `podman load` via an archive, `podman image scp` from root's storage to a user, a local registry, or a read-only shared store via `additionalimagestores` in storage.conf.",
     "**Use full image names** (`docker.io/library/postgres:17`). Short names depend on registries.conf; in scripts without a terminal an ambiguous short name fails instead of asking."],
    "Bind mounts work the same way in principle, but two things are added: SELinux labels and UID mapping.",
    ["**`:z`** – shared SELinux label: several containers may read and write the folder (code, shared addons).",
     "**`:Z`** – private label: only this one container can access the folder (database, filestore). A second container with the same folder gets Permission denied.",
     "**Both are read-write.** `z`/`Z` say nothing about write access; for read-only combine them: `:ro,z`.",
     "**Never `:z`/`:Z` on system folders** (`/home`, `/etc`, `/usr`, `/var`): Podman relabels the content on the host, other services lose access. The documentation says it plainly: do not relabel system files and directories; use `--security-opt label=disable` for such containers instead.",
     "**`:U`** changes the owner of the folder on the host recursively to the UID/GID of the container – convenient for the filestore, but slow on large folders and it really modifies the host."],
    "A rootless container cannot use the real UIDs of the host. Podman maps them: root in the container is you, all other UIDs go into your range from /etc/subuid. The odoo user in the official image has UID 101 – on the host its files belong to something like 100100.",
    ["Symptom: files in the filestore cannot be deleted or backed up by the user himself – \"Operation not permitted\" although they are in his home directory.",
     "`podman unshare` runs a command inside the same user namespace: there the files show their container UIDs and can be changed or removed.",
     "`--userns=keep-id` maps your own UID into the container with the same number – useful for development containers that write into your source tree; it also overrides the image's USER, so check that the service still starts.",
     "Backups: copy as the user (or `podman unshare tar`), and restore the same way – a restore as root with the original UIDs produces files the container cannot read."],
    "A complaint we hear regularly after a migration: the folder is mounted, but the container shows old content – until it is restarted, or even after it. There are four typical causes, none of them a Podman bug:",
    ["**A single file is mounted** and the editor (vim, many deploy tools) saves by writing a new file and renaming it. The mount still points to the old inode. Mount the directory instead of the file.",
     "**The folder was replaced**, not changed – `rm -rf` and copy, `mv new old`, a fresh `git clone`. The container keeps the deleted directory. Use rsync into the existing folder, or restart the container.",
     "**Something is mounted into the folder later** – NFS, a second disk, sshfs, often exactly after a reboot when the container started first. Bind mounts are `rprivate` by default: later host mounts are not visible inside. Use `:rslave` and make systemd start the container after the mount (`RequiresMountsFor=`).",
     "**`:O` (overlay)** was used: by design all changes are discarded when the container stops.",
     "The same happens with Docker; with Podman it shows up more often because containers are started by user services at boot, without the ordering a system daemon has."],
    "Docker has a daemon that starts at boot and restarts containers with `restart: always`. Podman has no daemon – after a reboot nothing runs until systemd starts it:",
    ["`loginctl enable-linger <user>` – otherwise user services only run while the user is logged in, and containers stop on logout.",
     "`podman-restart.service` starts all containers with restart policy `always` – the closest equivalent of Docker's behaviour.",
     "Quadlet (Podman 4.4+): a `.container` file becomes a normal systemd unit – dependencies, `RequiresMountsFor`, logs in journald, `systemctl --user restart odoo`. For production this is the cleanest way."],
    "Our practical rule:",
    ["**Docker Compose** – a single-purpose server with one admin team, existing tooling, many compose files; protect access to the docker group like root access.",
     "**Podman rootless** – several users or customers on one host, security requirements (no root daemon), Fedora/RHEL with SELinux, systemd integration via Quadlet.",
     "**Mixed**: docker-compose against the Podman socket (`systemctl --user enable --now podman.socket`, `DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`) keeps the familiar CLI on a rootless engine."],
    "Podman is not \"Docker without the daemon\" – it is Docker with real per-user isolation, and that changes daily routines: every user has his own images (pulled again), his own containers (invisible to others), his own UID range (files with strange owners), SELinux labels on volumes (`:z` shared, `:Z` private, both rw) and no automatic start without systemd. Plan these points before the migration, mount directories instead of single files, order the start after network and disk mounts – and Odoo runs on Podman just as well as on Docker, with one root daemon less on the server.",
    "Links")


PODMAN_POST["t"]["de"] = _d(
    "Docker Compose vs. Podman: isolierte Benutzer, erneut geladene Images, :z/:Z-Volumes und Ordner, die nicht synchronisieren",
    "Ein docker-compose-Projekt auf Podman umzustellen sieht aus wie das Austauschen eines Befehls – bis zu den ersten Überraschungen: Andere Benutzer sehen Ihre Container nicht, jeder Benutzer lädt die Images erneut, Dateien in Volumes gehören fremden UIDs, SELinux antwortet mit Permission denied, und ein eingebundener Ordner zeigt nach einem Neustart plötzlich alte Inhalte. Was sich ändert und warum, mit Befehlen für jeden Fall – am Beispiel von Odoo und PostgreSQL.",
    "Podman startet dieselben OCI-Images wie Docker und versteht dieselben Compose-Dateien. Der große Unterschied ist die Architektur: kein zentraler Daemon als root, sondern Container, die dem Benutzer gehören, der sie gestartet hat (rootless). Das ist ein echter Sicherheitsgewinn – und der Grund, warum Gewohnheiten aus Docker nicht immer funktionieren.",
    "Grundlage: Podman 4/5 und Docker 27+ unter Linux. Volume-Optionen und Standardwerte zitiert aus der podman-run-Dokumentation. Unter Ubuntu/Debian ohne SELinux werden :z/:Z akzeptiert, haben aber keine Wirkung.",
    ["Die Unterschiede auf einen Blick", "Benutzer sind isoliert – und Images werden erneut geladen", "Volumes: :z, :Z, :U und read-only",
     "Wem gehören die Dateien: User Namespaces", "„Der eingebundene Ordner synchronisiert nach einem Neustart nicht“",
     "Start nach dem Reboot ohne Daemon", "Was wofür", "Fazit"],
    "Die Tabelle zeigt, was in den ersten Tagen meist Fragen auslöst:",
    ["**Die Gruppe `docker` ist root.** Wer `docker` ausführen darf, kann `/` in einen Container einbinden und alles auf dem Host ändern. Mit rootless Podman hat ein Benutzer immer nur seine eigenen Rechte.",
     "Auch Docker hat einen Rootless-Modus, er wird aber selten genutzt; die meisten docker-compose-Installationen laufen mit dem Daemon als root.",
     "`podman compose` ist nur ein Wrapper: Er ruft `podman-compose` (Python) oder `docker-compose` gegen den Podman-Socket auf. Die meisten Odoo-Compose-Dateien laufen unverändert; Unterschiede zeigen sich bei `depends_on: condition`, Netzwerken und Profilen in älteren podman-compose-Versionen."],
    "Bei rootless Podman hat jeder Linux-Benutzer seine eigene Container-Welt: eigene Images, Container, Volumes, Netzwerke – gespeichert in seinem Home-Verzeichnis.",
    ["**Benutzer sehen sich nicht.** `podman ps` von bob zeigt die Container von alice nicht, `sudo podman ps` zeigt keine von beiden. Wer gewohnt ist, dass `docker ps` alles zeigt, muss Monitoring und Backups pro Benutzer einrichten.",
     "**Images werden für jeden Benutzer erneut heruntergeladen** – und erneut gespeichert. Drei Benutzer mit Odoo 17 und PostgreSQL bedeuten drei Kopien von ~1,5 GB und drei Pulls (Rate Limits von Docker Hub beachten).",
     "Teilen: `podman save` / `podman load` über ein Archiv, `podman image scp` aus dem root-Speicher zu einem Benutzer, eine lokale Registry oder ein gemeinsamer Read-only-Store über `additionalimagestores` in der storage.conf.",
     "**Vollständige Image-Namen verwenden** (`docker.io/library/postgres:17`). Kurznamen hängen von der registries.conf ab; in Skripten ohne Terminal schlägt ein mehrdeutiger Kurzname fehl, statt nachzufragen."],
    "Bind-Mounts funktionieren im Prinzip genauso, es kommen aber zwei Dinge hinzu: SELinux-Labels und UID-Mapping.",
    ["**`:z`** – gemeinsames SELinux-Label: Mehrere Container dürfen den Ordner lesen und schreiben (Code, gemeinsame Addons).",
     "**`:Z`** – privates Label: Nur dieser eine Container hat Zugriff (Datenbank, Filestore). Ein zweiter Container mit demselben Ordner bekommt Permission denied.",
     "**Beide sind read-write.** `z`/`Z` sagen nichts über Schreibrechte; für read-only kombinieren: `:ro,z`.",
     "**Nie `:z`/`:Z` auf Systemordnern** (`/home`, `/etc`, `/usr`, `/var`): Podman labelt den Inhalt auf dem Host um, andere Dienste verlieren den Zugriff. Die Dokumentation sagt es deutlich: Systemdateien und -verzeichnisse nicht umlabeln; stattdessen für solche Container `--security-opt label=disable`.",
     "**`:U`** ändert den Eigentümer des Ordners auf dem Host rekursiv auf UID/GID des Containers – bequem für den Filestore, aber langsam bei großen Ordnern, und es verändert den Host tatsächlich."],
    "Ein Rootless-Container kann die echten UIDs des Hosts nicht verwenden. Podman bildet sie ab: root im Container sind Sie selbst, alle anderen UIDs landen in Ihrem Bereich aus /etc/subuid. Der Benutzer odoo im offiziellen Image hat UID 101 – auf dem Host gehören seine Dateien etwa 100100.",
    ["Symptom: Dateien im Filestore lassen sich vom Benutzer selbst nicht löschen oder sichern – „Operation not permitted“, obwohl sie in seinem Home-Verzeichnis liegen.",
     "`podman unshare` führt einen Befehl im selben User Namespace aus: Dort zeigen die Dateien ihre Container-UIDs und lassen sich ändern oder entfernen.",
     "`--userns=keep-id` bildet die eigene UID mit derselben Nummer in den Container ab – nützlich für Entwicklungscontainer, die in den Quellbaum schreiben; es überschreibt auch USER des Images, also prüfen, ob der Dienst noch startet.",
     "Backups: als der Benutzer kopieren (oder `podman unshare tar`) und genauso zurückspielen – ein Restore als root mit den ursprünglichen UIDs erzeugt Dateien, die der Container nicht lesen kann."],
    "Eine Beschwerde, die wir nach Migrationen regelmäßig hören: Der Ordner ist eingebunden, aber der Container zeigt alte Inhalte – bis zum Neustart oder sogar danach. Es gibt vier typische Ursachen, keine davon ist ein Podman-Fehler:",
    ["**Eine einzelne Datei ist eingebunden**, und der Editor (vim, viele Deploy-Werkzeuge) speichert, indem er eine neue Datei schreibt und umbenennt. Der Mount zeigt weiter auf die alte Inode. Den Ordner statt der Datei einbinden.",
     "**Der Ordner wurde ersetzt**, nicht geändert – `rm -rf` und kopieren, `mv neu alt`, ein frisches `git clone`. Der Container behält das gelöschte Verzeichnis. rsync in den bestehenden Ordner verwenden oder den Container neu starten.",
     "**In den Ordner wird später etwas eingebunden** – NFS, eine zweite Platte, sshfs, oft genau nach einem Reboot, wenn der Container zuerst gestartet ist. Bind-Mounts sind standardmäßig `rprivate`: Spätere Host-Mounts sind innen nicht sichtbar. `:rslave` verwenden und systemd den Container erst nach dem Mount starten lassen (`RequiresMountsFor=`).",
     "**`:O` (Overlay)** wurde verwendet: Alle Änderungen werden beim Stoppen des Containers absichtlich verworfen.",
     "Bei Docker passiert dasselbe; bei Podman tritt es häufiger auf, weil Container beim Booten von Benutzerdiensten gestartet werden, ohne die Reihenfolge, die ein Systemdaemon hat."],
    "Docker hat einen Daemon, der beim Booten startet und Container mit `restart: always` neu startet. Podman hat keinen Daemon – nach einem Reboot läuft nichts, bis systemd es startet:",
    ["`loginctl enable-linger <user>` – sonst laufen Benutzerdienste nur, solange der Benutzer angemeldet ist, und Container stoppen beim Abmelden.",
     "`podman-restart.service` startet alle Container mit Restart-Policy `always` – das nächste Äquivalent zum Docker-Verhalten.",
     "Quadlet (Podman 4.4+): Eine `.container`-Datei wird zu einer normalen systemd-Unit – Abhängigkeiten, `RequiresMountsFor`, Logs in journald, `systemctl --user restart odoo`. Für den Produktivbetrieb der sauberste Weg."],
    "Unsere Faustregel:",
    ["**Docker Compose** – ein Server mit einem Zweck und einem Admin-Team, vorhandene Werkzeuge, viele Compose-Dateien; den Zugang zur Gruppe docker schützen wie root-Zugang.",
     "**Podman rootless** – mehrere Benutzer oder Kunden auf einem Host, Sicherheitsanforderungen (kein root-Daemon), Fedora/RHEL mit SELinux, systemd-Integration über Quadlet.",
     "**Gemischt**: docker-compose gegen den Podman-Socket (`systemctl --user enable --now podman.socket`, `DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`) behält die gewohnte CLI auf einer Rootless-Engine."],
    "Podman ist nicht „Docker ohne Daemon“ – es ist Docker mit echter Isolation pro Benutzer, und das ändert den Alltag: Jeder Benutzer hat eigene Images (erneut geladen), eigene Container (für andere unsichtbar), einen eigenen UID-Bereich (Dateien mit seltsamen Eigentümern), SELinux-Labels auf Volumes (`:z` gemeinsam, `:Z` privat, beide rw) und keinen automatischen Start ohne systemd. Diese Punkte vor der Migration einplanen, Ordner statt einzelner Dateien einbinden, den Start nach Netzwerk und Mounts ordnen – dann läuft Odoo auf Podman genauso gut wie auf Docker, mit einem root-Daemon weniger auf dem Server.",
    "Links")


PODMAN_POST["t"]["ru"] = _d(
    "Docker Compose и Podman: изолированные пользователи, образы качаются заново, тома :z/:Z и папки, которые не синхронизируются",
    "Перенос docker-compose-проекта на Podman выглядит как замена одной команды другой – до первых сюрпризов: другие пользователи не видят ваши контейнеры, каждый пользователь заново качает образы, файлы в томах принадлежат странным UID, SELinux отвечает Permission denied, а примонтированная папка после рестарта вдруг показывает старое содержимое. Что меняется и почему, с командами на каждый случай – на примере Odoo и PostgreSQL.",
    "Podman запускает те же OCI-образы, что и Docker, и понимает те же compose-файлы. Главное отличие – архитектура: нет центрального демона от root, контейнеры принадлежат пользователю, который их запустил (rootless). Это реальный выигрыш в безопасности – и причина, по которой привычки из Docker работают не всегда.",
    "По Podman 4/5 и Docker 27+ на Linux. Опции томов и значения по умолчанию – по документации podman-run. На Ubuntu/Debian без SELinux опции :z/:Z принимаются, но ни на что не влияют.",
    ["Отличия коротко", "Пользователи изолированы – и образы качаются заново", "Тома: :z, :Z, :U и только чтение",
     "Чьи это файлы: user namespaces", "«Примонтированная папка не синхронизируется после рестарта»",
     "Запуск после перезагрузки без демона", "Что для чего", "Итог"],
    "В таблице – то, что обычно вызывает вопросы в первые дни:",
    ["**Группа `docker` – это root.** Кто может запускать `docker`, может примонтировать `/` в контейнер и поменять на хосте что угодно. С rootless Podman у пользователя всегда только его собственные права.",
     "У Docker тоже есть rootless-режим, но им редко пользуются; большинство установок docker-compose работают с демоном от root.",
     "`podman compose` – только обёртка: вызывает `podman-compose` (Python) или `docker-compose` через сокет Podman. Большинство compose-файлов Odoo работают без изменений; различия всплывают на `depends_on: condition`, сетях и профилях в старых версиях podman-compose."],
    "В rootless Podman у каждого пользователя Linux свой мир контейнеров: свои образы, контейнеры, тома, сети – в его домашнем каталоге.",
    ["**Пользователи не видят друг друга.** `podman ps` у bob не показывает контейнеры alice, `sudo podman ps` не показывает ни тех, ни других. Тем, кто привык, что `docker ps` показывает всё, мониторинг и бэкапы придётся настраивать на каждого пользователя.",
     "**Образы качаются заново для каждого пользователя** – и хранятся заново. Три пользователя с Odoo 17 и PostgreSQL – это три копии по ~1,5 ГБ и три скачивания (следите за лимитами Docker Hub).",
     "Как поделиться: `podman save` / `podman load` через архив, `podman image scp` из хранилища root пользователю, локальный registry или общее хранилище только для чтения через `additionalimagestores` в storage.conf.",
     "**Пишите полные имена образов** (`docker.io/library/postgres:17`). Короткие имена зависят от registries.conf; в скриптах без терминала неоднозначное короткое имя падает, а не спрашивает."],
    "Bind-монтирование в принципе работает так же, но добавляются две вещи: метки SELinux и отображение UID.",
    ["**`:z`** – общая метка SELinux: папку могут читать и писать несколько контейнеров (код, общие аддоны).",
     "**`:Z`** – приватная метка: доступ только у этого одного контейнера (база, filestore). Второй контейнер с той же папкой получит Permission denied.",
     "**Обе – на чтение и запись.** `z`/`Z` ничего не говорят о праве записи; для только чтения комбинируйте: `:ro,z`.",
     "**Никогда не ставьте `:z`/`:Z` на системные папки** (`/home`, `/etc`, `/usr`, `/var`): Podman перемаркирует содержимое на хосте, и другие сервисы теряют доступ. Документация прямо говорит: не перемаркировать системные файлы и каталоги; для таких контейнеров – `--security-opt label=disable`.",
     "**`:U`** рекурсивно меняет владельца папки на хосте на UID/GID контейнера – удобно для filestore, но медленно на больших папках, и это реально меняет хост."],
    "Rootless-контейнер не может использовать настоящие UID хоста. Podman их отображает: root в контейнере – это вы, все остальные UID попадают в ваш диапазон из /etc/subuid. У пользователя odoo в официальном образе UID 101 – на хосте его файлы принадлежат чему-то вроде 100100.",
    ["Симптом: файлы в filestore сам пользователь не может удалить или забэкапить – «Operation not permitted», хотя они лежат в его домашнем каталоге.",
     "`podman unshare` выполняет команду в том же user namespace: там файлы показывают UID контейнера, их можно поменять или удалить.",
     "`--userns=keep-id` отображает ваш UID в контейнер с тем же номером – полезно для контейнеров разработки, которые пишут в ваше дерево исходников; он же переопределяет USER образа, так что проверьте, что сервис всё ещё стартует.",
     "Бэкапы: копировать от имени пользователя (или `podman unshare tar`) и так же восстанавливать – восстановление от root с исходными UID даёт файлы, которые контейнер не прочитает."],
    "Жалоба, которую мы регулярно слышим после миграции: папка примонтирована, а контейнер показывает старое содержимое – до рестарта, а то и после него. Типичных причин четыре, и ни одна не баг Podman:",
    ["**Примонтирован отдельный файл**, а редактор (vim, многие инструменты деплоя) сохраняет, записывая новый файл и переименовывая его. Монтирование по-прежнему указывает на старый inode. Монтируйте каталог, а не файл.",
     "**Папку заменили**, а не изменили – `rm -rf` и копирование, `mv new old`, свежий `git clone`. Контейнер держит удалённый каталог. Используйте rsync в существующую папку или перезапускайте контейнер.",
     "**В папку позже что-то монтируется** – NFS, второй диск, sshfs, часто как раз после перезагрузки, когда контейнер стартовал раньше. Bind-монтирования по умолчанию `rprivate`: более поздние монтирования хоста внутри не видны. Используйте `:rslave` и пусть systemd запускает контейнер после монтирования (`RequiresMountsFor=`).",
     "**Использован `:O` (overlay)**: все изменения при остановке контейнера отбрасываются – так задумано.",
     "С Docker происходит то же самое; с Podman – чаще, потому что контейнеры при загрузке запускают пользовательские сервисы, без того порядка, который есть у системного демона."],
    "У Docker есть демон, который стартует при загрузке и перезапускает контейнеры с `restart: always`. У Podman демона нет – после перезагрузки ничего не работает, пока это не запустит systemd:",
    ["`loginctl enable-linger <user>` – иначе пользовательские сервисы работают, только пока пользователь залогинен, и контейнеры останавливаются при выходе.",
     "`podman-restart.service` запускает все контейнеры с политикой `always` – ближайший аналог поведения Docker.",
     "Quadlet (Podman 4.4+): файл `.container` превращается в обычный systemd-юнит – зависимости, `RequiresMountsFor`, логи в journald, `systemctl --user restart odoo`. Для прода – самый чистый путь."],
    "Наше практическое правило:",
    ["**Docker Compose** – сервер под одну задачу и одну команду админов, есть готовые инструменты, много compose-файлов; доступ к группе docker защищать как доступ root.",
     "**Podman rootless** – несколько пользователей или клиентов на одном хосте, требования безопасности (нет демона от root), Fedora/RHEL с SELinux, интеграция с systemd через Quadlet.",
     "**Смешанный вариант**: docker-compose через сокет Podman (`systemctl --user enable --now podman.socket`, `DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`) – привычный CLI на rootless-движке."],
    "Podman – это не «Docker без демона», а Docker с настоящей изоляцией по пользователям, и это меняет повседневную работу: у каждого пользователя свои образы (качаются заново), свои контейнеры (другим не видны), свой диапазон UID (файлы со странными владельцами), метки SELinux на томах (`:z` общая, `:Z` приватная, обе rw) и никакого автозапуска без systemd. Учтите эти пункты до миграции, монтируйте каталоги, а не отдельные файлы, запускайте контейнеры после сети и монтирований – и Odoo на Podman работает так же хорошо, как на Docker, только на сервере на один демон от root меньше.",
    "Ссылки")


PODMAN_POST["t"]["uk"] = _d(
    "Docker Compose і Podman: ізольовані користувачі, образи завантажуються знову, томи :z/:Z і теки, що не синхронізуються",
    "Перенесення docker-compose-проєкту на Podman виглядає як заміна однієї команди іншою – до перших сюрпризів: інші користувачі не бачать ваших контейнерів, кожен користувач знову завантажує образи, файли в томах належать дивним UID, SELinux відповідає Permission denied, а примонтована тека після рестарту раптом показує старий вміст. Що змінюється і чому, з командами на кожен випадок – на прикладі Odoo і PostgreSQL.",
    "Podman запускає ті самі OCI-образи, що й Docker, і розуміє ті самі compose-файли. Головна відмінність – архітектура: немає центрального демона від root, контейнери належать користувачу, який їх запустив (rootless). Це реальний виграш у безпеці – і причина, чому звички з Docker працюють не завжди.",
    "За Podman 4/5 і Docker 27+ на Linux. Опції томів і значення за замовчуванням – за документацією podman-run. На Ubuntu/Debian без SELinux опції :z/:Z приймаються, але ні на що не впливають.",
    ["Відмінності коротко", "Користувачі ізольовані – і образи завантажуються знову", "Томи: :z, :Z, :U і лише читання",
     "Чиї це файли: user namespaces", "«Примонтована тека не синхронізується після рестарту»",
     "Запуск після перезавантаження без демона", "Що для чого", "Підсумок"],
    "У таблиці – те, що зазвичай викликає питання в перші дні:",
    ["**Група `docker` – це root.** Хто може запускати `docker`, може примонтувати `/` у контейнер і змінити на хості що завгодно. З rootless Podman у користувача завжди лише його власні права.",
     "У Docker теж є rootless-режим, але ним рідко користуються; більшість установок docker-compose працюють із демоном від root.",
     "`podman compose` – лише обгортка: викликає `podman-compose` (Python) або `docker-compose` через сокет Podman. Більшість compose-файлів Odoo працюють без змін; відмінності спливають на `depends_on: condition`, мережах і профілях у старих версіях podman-compose."],
    "У rootless Podman у кожного користувача Linux свій світ контейнерів: свої образи, контейнери, томи, мережі – у його домашньому каталозі.",
    ["**Користувачі не бачать одне одного.** `podman ps` у bob не показує контейнери alice, `sudo podman ps` не показує ні тих, ні інших. Тим, хто звик, що `docker ps` показує все, моніторинг і бекапи доведеться налаштовувати на кожного користувача.",
     "**Образи завантажуються знову для кожного користувача** – і зберігаються знову. Три користувачі з Odoo 17 і PostgreSQL – це три копії по ~1,5 ГБ і три завантаження (стежте за лімітами Docker Hub).",
     "Як поділитися: `podman save` / `podman load` через архів, `podman image scp` зі сховища root користувачу, локальний registry або спільне сховище лише для читання через `additionalimagestores` у storage.conf.",
     "**Пишіть повні імена образів** (`docker.io/library/postgres:17`). Короткі імена залежать від registries.conf; у скриптах без терміналу неоднозначне коротке ім'я падає, а не питає."],
    "Bind-монтування в принципі працює так само, але додаються дві речі: мітки SELinux і відображення UID.",
    ["**`:z`** – спільна мітка SELinux: теку можуть читати й писати кілька контейнерів (код, спільні аддони).",
     "**`:Z`** – приватна мітка: доступ лише в цього одного контейнера (база, filestore). Другий контейнер з тією самою текою отримає Permission denied.",
     "**Обидві – на читання і запис.** `z`/`Z` нічого не кажуть про право запису; для лише читання комбінуйте: `:ro,z`.",
     "**Ніколи не ставте `:z`/`:Z` на системні теки** (`/home`, `/etc`, `/usr`, `/var`): Podman перемаркує вміст на хості, й інші сервіси втрачають доступ. Документація прямо каже: не перемаркувати системні файли й каталоги; для таких контейнерів – `--security-opt label=disable`.",
     "**`:U`** рекурсивно змінює власника теки на хості на UID/GID контейнера – зручно для filestore, але повільно на великих теках, і це справді змінює хост."],
    "Rootless-контейнер не може використовувати справжні UID хоста. Podman їх відображає: root у контейнері – це ви, усі інші UID потрапляють у ваш діапазон з /etc/subuid. У користувача odoo в офіційному образі UID 101 – на хості його файли належать чомусь на кшталт 100100.",
    ["Симптом: файли у filestore сам користувач не може видалити чи забекапити – «Operation not permitted», хоча вони лежать у його домашньому каталозі.",
     "`podman unshare` виконує команду в тому самому user namespace: там файли показують UID контейнера, їх можна змінити або видалити.",
     "`--userns=keep-id` відображає ваш UID у контейнер з тим самим номером – корисно для контейнерів розробки, які пишуть у ваше дерево вихідних кодів; він також перевизначає USER образу, тож перевірте, що сервіс усе ще стартує.",
     "Бекапи: копіювати від імені користувача (або `podman unshare tar`) і так само відновлювати – відновлення від root з початковими UID дає файли, які контейнер не прочитає."],
    "Скарга, яку ми регулярно чуємо після міграції: теку примонтовано, а контейнер показує старий вміст – до рестарту, а то й після нього. Типових причин чотири, і жодна не баг Podman:",
    ["**Примонтовано окремий файл**, а редактор (vim, багато інструментів деплою) зберігає, записуючи новий файл і перейменовуючи його. Монтування й далі вказує на старий inode. Монтуйте каталог, а не файл.",
     "**Теку замінили**, а не змінили – `rm -rf` і копіювання, `mv new old`, свіжий `git clone`. Контейнер тримає видалений каталог. Використовуйте rsync в наявну теку або перезапускайте контейнер.",
     "**У теку пізніше щось монтується** – NFS, другий диск, sshfs, часто якраз після перезавантаження, коли контейнер стартував раніше. Bind-монтування за замовчуванням `rprivate`: пізніші монтування хоста всередині не видно. Використовуйте `:rslave` і нехай systemd запускає контейнер після монтування (`RequiresMountsFor=`).",
     "**Використано `:O` (overlay)**: усі зміни при зупинці контейнера відкидаються – так задумано.",
     "З Docker відбувається те саме; з Podman – частіше, бо контейнери під час завантаження запускають користувацькі сервіси, без того порядку, який є в системного демона."],
    "У Docker є демон, який стартує під час завантаження і перезапускає контейнери з `restart: always`. У Podman демона немає – після перезавантаження нічого не працює, доки це не запустить systemd:",
    ["`loginctl enable-linger <user>` – інакше користувацькі сервіси працюють, лише поки користувач залогінений, і контейнери зупиняються при виході.",
     "`podman-restart.service` запускає всі контейнери з політикою `always` – найближчий аналог поведінки Docker.",
     "Quadlet (Podman 4.4+): файл `.container` стає звичайним systemd-юнітом – залежності, `RequiresMountsFor`, логи в journald, `systemctl --user restart odoo`. Для проду – найчистіший шлях."],
    "Наше практичне правило:",
    ["**Docker Compose** – сервер під одне завдання і одну команду адмінів, є готові інструменти, багато compose-файлів; доступ до групи docker захищати як доступ root.",
     "**Podman rootless** – кілька користувачів або клієнтів на одному хості, вимоги безпеки (немає демона від root), Fedora/RHEL із SELinux, інтеграція з systemd через Quadlet.",
     "**Змішаний варіант**: docker-compose через сокет Podman (`systemctl --user enable --now podman.socket`, `DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`) – звичний CLI на rootless-рушії."],
    "Podman – це не «Docker без демона», а Docker зі справжньою ізоляцією за користувачами, і це змінює щоденну роботу: у кожного користувача свої образи (завантажуються знову), свої контейнери (іншим не видно), свій діапазон UID (файли з дивними власниками), мітки SELinux на томах (`:z` спільна, `:Z` приватна, обидві rw) і жодного автозапуску без systemd. Врахуйте ці пункти до міграції, монтуйте каталоги, а не окремі файли, запускайте контейнери після мережі й монтувань – і Odoo на Podman працює так само добре, як на Docker, лише на сервері на один демон від root менше.",
    "Посилання")
