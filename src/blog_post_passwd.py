# Статья 49 (08.12.2026): пароли в odoo.conf – admin_passwd (мастер-пароль, plain vs $pbkdf2-sha512$),
# auth_admin_passkey_password (OCA server-auth, sha512 с 16.0, ignore_totp с 17.0), генерация (openssl rand,
# sha512sum без следа в истории), сброс пароля пользователя и 2FA через psql. Сверено с кодом Odoo 17
# (tools/config.py, base/models/res_users.py) и OCA auth_admin_passkey 14.0–18.0. Языки: en, de, ru, uk.

PASSWD_POST = {
    "slug": "odoo-conf-admin-passwd-master-password-passkey-reset-psql",
    "date": "2026-12-08",
    "tags": ["Odoo", "Security", "PostgreSQL", "Passwords"],
    "code": {
        "gen": ("bash · generate a password and its SHA-512", """# 32 random bytes as base64 (44 characters)
openssl rand -base64 32
# note: openssl rand does not read stdin - "echo -n text | openssl rand -base64 32"
# ignores the text and prints the same kind of random string

# letters and digits only (no + / = - easier to paste into configs and URLs)
openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c 32; echo

# SHA-512 hex of a password - without leaving it in the shell history
read -rs -p 'passkey: ' P; echo
printf '%s' "$P" | sha512sum | cut -d' ' -f1      # 128 hex chars, without the trailing "  -"
unset P
# "echo -n" and printf give the same hash; plain "echo" adds a newline -> a different hash"""),
        "master": ("bash + odoo.conf · admin_passwd as a hash", """# variant 1: /web/database/manager -> "Set Master Password"
#   Odoo writes admin_passwd = $pbkdf2-sha512$... into odoo.conf itself
#   (the file must be writable by the odoo user - in docker /etc/odoo is often read-only)

# variant 2: hash it with Odoo's own passlib inside the container
docker exec -it odoo python3 -c "import getpass; from passlib.context import CryptContext; \\
print(CryptContext(['pbkdf2_sha512'], pbkdf2_sha512__rounds=600000).hash(getpass.getpass('master password: ')))"
# -> $pbkdf2-sha512$600000$<salt>$<hash>

# odoo.conf
[options]
; pasted as is, no quotes ($ is fine). No comments at the end of a line:
; Odoo's parser would make them part of the value
admin_passwd = $pbkdf2-sha512$600000$...
list_db = False
# then restart Odoo"""),
        "passkey": ("odoo.conf · OCA auth_admin_passkey", """[options]
; one passkey that logs in as ANY user (the user's login + passkey instead of the password)
; value: 128 hex chars from sha512sum
auth_admin_passkey_password = <sha512 hex of the passkey>
; 16.0+, in 14.0 and 15.0 the value is plain text only
auth_admin_passkey_password_sha512_encrypted = True
; e-mail to the user whose account was used, and a copy to the administrator
auth_admin_passkey_send_to_user = True
auth_admin_passkey_sysadmin_email = it@example.com
; 17.0+: True would skip 2FA - leave False
auth_admin_passkey_ignore_totp = False"""),
        "psql": ("bash + psql · reset a user's password and 2FA", """# docker: docker exec -it db psql -U odoo -d erp
# 1. which account? since Odoo 12: id 1 = __system__ (OdooBot), id 2 = the first admin
psql -d erp -c "select id, login, active from res_users where id = 2 or login = 'admin'"

# 2a. quick: a temporary password in plain text - Odoo accepts it and replaces it
#     with a pbkdf2 hash at the next login (and on -u base); change it in the UI right after
psql -d erp -c "update res_users set password = 'Temp-change-me-2026' where login = 'admin'"

# 2b. better: write the hash straight away (no plain text in WAL, logs and backups)
H=$(docker exec -it odoo python3 -c "import getpass; from passlib.context import CryptContext; \\
print(CryptContext(['pbkdf2_sha512'], pbkdf2_sha512__rounds=600000).hash(getpass.getpass()))" | tr -d '\\r')
psql -d erp -c "update res_users set password = '$H', active = true where login = 'admin'"

# 3. phone with the authenticator app lost too (auth_totp)
psql -d erp -c "update res_users set totp_secret = null where login = 'admin'"

# 4. master password: it is not in the database - edit admin_passwd in odoo.conf, restart"""),
    },
    "links": [
        ("Blog: Protecting the Odoo database manager with nginx or Apache", "@blog:nginx-apache-password-protect-odoo-database-manager"),
        ("Blog: list_db = False, db_name and queue_job", "@blog:odoo-list-db-false-db-name-queue-job-jobrunner"),
        ("Blog: Password leaks, brute force and 2FA in Odoo", "@blog:password-leaks-brute-force-2fa-odoo"),
        ("Blog: Old Odoo 14 projects and vulnerabilities", "@blog:old-odoo-14-security-vulnerabilities-python-libraries-modules"),
        ("Blog: Odoo server security – logs, secrets, ports, encryption", "@blog:odoo-server-security-logs-secrets-ports-encryption"),
        ("Odoo documentation: configuration file and database manager security", "https://www.odoo.com/documentation/17.0/administration/on_premise/deploy.html#database-manager-security"),
        ("OCA server-auth: auth_admin_passkey", "https://github.com/OCA/server-auth/tree/17.0/auth_admin_passkey"),
        ("passlib: pbkdf2_sha512", "https://passlib.readthedocs.io/en/stable/lib/passlib.hash.pbkdf2_digest.html"),
        ("OpenSSL: openssl rand", "https://docs.openssl.org/3.0/man1/openssl-rand/"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, three_p, three_ul, gen_p, gen_ul, master_p, master_ul,
       passkey_p, passkey_ul, psql_p, psql_ul, check_p, check_ol, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", three_p), ("ul", three_ul),
        ("h", h[1]), ("p", gen_p), ("code", "gen"), ("ul", gen_ul),
        ("h", h[2]), ("p", master_p), ("code", "master"), ("ul", master_ul),
        ("h", h[3]), ("p", passkey_p), ("code", "passkey"), ("ul", passkey_ul),
        ("h", h[4]), ("p", psql_p), ("code", "psql"), ("ul", psql_ul),
        ("h", h[5]), ("p", check_p), ("ol", check_ol),
        ("h", h[6]), ("p", closing),
        ("links", links)]}


PASSWD_POST["t"]["en"] = _d(
    "Passwords in odoo.conf: admin_passwd, the OCA passkey and resetting a password with psql",
    "How to set the Odoo master password (admin_passwd) properly – as a pbkdf2 hash and not in plain text; what auth_admin_passkey_password from OCA does and when its SHA-512 option exists; how to generate passwords with openssl and sha512sum without the typical mistakes; and how to reset a user's password and 2FA directly in PostgreSQL when nobody can log in.",
    "Odoo has two passwords that live in the configuration file and not in the database: the master password `admin_passwd` and, if the OCA module `auth_admin_passkey` is installed, `auth_admin_passkey_password`. In security scans we regularly find them in plain text, short, or missing altogether – and a missing `admin_passwd` does not mean \"no password\", it means the password is `admin`. Here is how to set both correctly, how to generate them, and what to do when you are locked out.",
    "Checked against the Odoo 17 source code (`odoo/tools/config.py`, `base/models/res_users.py`) and the OCA module `auth_admin_passkey` for 14.0–18.0. Odoo 14–16 behave the same way, only with fewer hashing rounds.",
    ["Three different passwords", "Generating a password", "admin_passwd: the master password as a hash",
     "auth_admin_passkey_password: one key for every account", "Locked out: resetting a password with psql",
     "Checklist", "Summary"],
    "They are often mixed up, but they protect different things:",
    ["**`admin_passwd` (master password)** – in odoo.conf. Protects the database manager: create, duplicate, back up, restore and **drop** databases. It is not the password of the `admin` user and does not log you into Odoo.",
     "**`auth_admin_passkey_password`** – in odoo.conf, only with the OCA module `auth_admin_passkey`. With it, an administrator can log in as *any* user: the user's login plus the passkey instead of the user's password. Handy for support, dangerous if it leaks.",
     "**User passwords** – in the database, table `res_users`, column `password`, as a `$pbkdf2-sha512$…` hash. The `admin` user is just a user like any other."],
    "A good password for odoo.conf is long and random – nobody types it in by hand, it goes into a password manager. Two commands are enough:",
    ["`openssl rand` does not read standard input. `echo -n \"passwdXXX\" | openssl rand -base64 32` looks like \"derive something from my text\", but the text is ignored – the output is just 32 random bytes. That is fine as a password, just do not expect the same result twice.",
     "`sha512sum` prints the hash followed by `  -`; for odoo.conf you need only the 128 hex characters – hence `cut`.",
     "`echo -n \"my secret\" | sha512sum` leaves the secret in `~/.bash_history`. `read -rs` asks for it without echo and without a history entry.",
     "With `echo` without `-n` the newline becomes part of the hashed string – the hash will not match the password you type in the login form."],
    "Odoo verifies the master password with passlib: the value in odoo.conf can be plain text or a `$pbkdf2-sha512$…` hash, both work. Plain text is marked deprecated – Odoo even re-hashes it in memory after a successful check, but only writes it back to the file when the password is set through the database manager. So a plain-text value stays in the file (and in every backup and copy of it) until you replace it:",
    ["**Missing line = password `admin`.** That is Odoo's built-in default. Anyone who knows it can drop your databases if the database manager is reachable.",
     "**An empty value (`admin_passwd =`) or `False` blocks all database manager operations** – Odoo refuses any password. A good option on production together with `list_db = False`.",
     "**Do not put the output of `sha512sum` into `admin_passwd`.** Odoo does not recognise a bare hex string as a hash and treats it as plain text – the master password then *is* those 128 characters.",
     "Through the UI, Odoo writes the hash to odoo.conf itself. In docker the config is often mounted read-only – then the button fails, and variant 2 (generate the hash, paste it, restart) is the way.",
     "The hash includes its own salt and number of rounds – a hash generated with Odoo 17 also works in Odoo 14 and vice versa."],
    "The OCA module (repository `server-auth`) adds a second check after the normal one: if the user's password is wrong but equals the passkey, the login succeeds and e-mails are sent. Configuration:",
    ["**14.0 and 15.0: plain text only.** The option `auth_admin_passkey_password_sha512_encrypted` appeared in 16.0. On 14/15 protect the file itself (permissions, not in git, not in tickets).",
     "**SHA-512 is compared as `sha512(password).hexdigest()`** – lowercase hex of the UTF-8 string, exactly what `printf '%s' \"$P\" | sha512sum` gives.",
     "SHA-512 without salt is fast to brute-force. That is fine for 32 random characters, not for a word or a date – generate the passkey with `openssl rand`.",
     "**`auth_admin_passkey_ignore_totp`** (17.0+) lets the passkey bypass two-factor authentication. Leave it `False` unless you have a very good reason.",
     "Keep the notifications on: the user and the administrator learn about every passkey login. Use a different value than the master password."],
    "When nobody can log in any more – the only administrator left, the password is lost, the reset e-mail does not work – you can set a password directly in the database. Odoo explicitly supports this: in `res_users.py` there is a comment \"allow setting plaintext passwords via SQL and have them automatically encrypted\".",
    ["A plain-text password written with SQL works immediately: Odoo verifies it, then replaces it with a pbkdf2 hash at the first login. Until then it sits in the database, in WAL and in backups – so set a temporary one and change it in the UI right away, or write the hash directly (2b).",
     "No restart is needed for the new password. Existing sessions of that user are tied to the old password hash; to be sure everyone is logged out, restart Odoo.",
     "An archived user (`active = false`) cannot log in even with the right password – hence `active = true`.",
     "The master password cannot be reset in PostgreSQL – it lives only in odoo.conf.",
     "On Odoo Online (SaaS) there is no psql access – there only the \"Reset password\" e-mail or Odoo support help."],
    "What we check on every Odoo server:",
    ["`admin_passwd` is set, long and random, stored as `$pbkdf2-sha512$…` – or empty/`False` on production where nobody needs the database manager.",
     "`list_db = False`, `dbfilter` set, `/web/database` denied in nginx.",
     "The passkey only where it is really needed: SHA-512 from 16.0 on, notifications on, `ignore_totp = False`, a value different from the master password.",
     "odoo.conf readable only by root and the Odoo user (`chmod 640`), not in git, not in tickets or chats; passwords in a password manager.",
     "Change both values when people with access leave the team – it takes two minutes and a restart."],
    "Two lines in odoo.conf decide who can download or delete all your databases and who can log in as any of your users. Generate them with `openssl rand`, store the master password as a pbkdf2 hash and the passkey as SHA-512, switch the database manager off where it is not needed – and if you are ever locked out, one `update res_users` in psql is enough. Our `/security` scan reports the state of `admin_passwd` (hashed, plain, short, missing) without ever printing the value.",
    "Links")


PASSWD_POST["t"]["de"] = _d(
    "Passwörter in der odoo.conf: admin_passwd, OCA-Passkey und Passwort-Reset mit psql",
    "Wie man das Master-Passwort von Odoo (admin_passwd) richtig setzt – als pbkdf2-Hash statt im Klartext; was auth_admin_passkey_password aus OCA macht und ab welcher Version es SHA-512 gibt; wie man Passwörter mit openssl und sha512sum ohne typische Fehler erzeugt; und wie man Passwort und 2FA eines Benutzers direkt in PostgreSQL zurücksetzt, wenn sich niemand mehr anmelden kann.",
    "Odoo kennt zwei Passwörter, die in der Konfigurationsdatei stehen und nicht in der Datenbank: das Master-Passwort `admin_passwd` und – wenn das OCA-Modul `auth_admin_passkey` installiert ist – `auth_admin_passkey_password`. Bei Sicherheitsprüfungen finden wir sie regelmäßig im Klartext, zu kurz oder gar nicht gesetzt – und ein fehlendes `admin_passwd` heißt nicht \"kein Passwort\", sondern das Passwort ist `admin`. So setzt man beide richtig, so erzeugt man sie, und das hilft, wenn man sich ausgesperrt hat.",
    "Geprüft am Quellcode von Odoo 17 (`odoo/tools/config.py`, `base/models/res_users.py`) und am OCA-Modul `auth_admin_passkey` für 14.0–18.0. Odoo 14–16 verhalten sich genauso, nur mit weniger Hash-Runden.",
    ["Drei verschiedene Passwörter", "Ein Passwort erzeugen", "admin_passwd: das Master-Passwort als Hash",
     "auth_admin_passkey_password: ein Schlüssel für alle Konten", "Ausgesperrt: Passwort-Reset mit psql",
     "Checkliste", "Fazit"],
    "Sie werden oft verwechselt, schützen aber verschiedene Dinge:",
    ["**`admin_passwd` (Master-Passwort)** – in der odoo.conf. Schützt den Datenbankmanager: Datenbanken anlegen, duplizieren, sichern, wiederherstellen und **löschen**. Es ist nicht das Passwort des Benutzers `admin` und meldet nicht bei Odoo an.",
     "**`auth_admin_passkey_password`** – in der odoo.conf, nur mit dem OCA-Modul `auth_admin_passkey`. Damit meldet sich ein Administrator als *beliebiger* Benutzer an: Login des Benutzers plus Passkey statt dessen Passwort. Praktisch für den Support, gefährlich bei einem Leck.",
     "**Benutzerpasswörter** – in der Datenbank, Tabelle `res_users`, Spalte `password`, als Hash `$pbkdf2-sha512$…`. Der Benutzer `admin` ist ein Benutzer wie jeder andere."],
    "Ein gutes Passwort für die odoo.conf ist lang und zufällig – niemand tippt es von Hand, es gehört in einen Passwortmanager. Zwei Befehle genügen:",
    ["`openssl rand` liest keine Standardeingabe. `echo -n \"passwdXXX\" | openssl rand -base64 32` sieht aus wie \"leite etwas aus meinem Text ab\", der Text wird aber ignoriert – heraus kommen einfach 32 Zufallsbytes. Als Passwort ist das in Ordnung, nur ist das Ergebnis jedes Mal anders.",
     "`sha512sum` gibt den Hash und dahinter `  -` aus; für die odoo.conf braucht man nur die 128 Hex-Zeichen – daher `cut`.",
     "`echo -n \"mein Geheimnis\" | sha512sum` hinterlässt das Geheimnis in `~/.bash_history`. `read -rs` fragt es ohne Anzeige und ohne Verlaufseintrag ab.",
     "Mit `echo` ohne `-n` wird der Zeilenumbruch mitgehasht – der Hash passt dann nicht zu dem Passwort, das man im Anmeldeformular eingibt."],
    "Odoo prüft das Master-Passwort mit passlib: Der Wert in der odoo.conf darf Klartext oder ein Hash `$pbkdf2-sha512$…` sein, beides funktioniert. Klartext gilt als veraltet – Odoo hasht ihn nach erfolgreicher Prüfung sogar im Speicher neu, schreibt ihn aber nur dann in die Datei zurück, wenn das Passwort über den Datenbankmanager gesetzt wird. Ein Klartext-Wert bleibt also in der Datei (und in jeder Sicherung und Kopie davon), bis man ihn ersetzt:",
    ["**Fehlende Zeile = Passwort `admin`.** Das ist der eingebaute Standard von Odoo. Wer ihn kennt, kann Ihre Datenbanken löschen, wenn der Datenbankmanager erreichbar ist.",
     "**Ein leerer Wert (`admin_passwd =`) oder `False` sperrt alle Operationen des Datenbankmanagers** – Odoo lehnt jedes Passwort ab. Auf Produktivsystemen zusammen mit `list_db = False` eine gute Wahl.",
     "**Die Ausgabe von `sha512sum` gehört nicht in `admin_passwd`.** Odoo erkennt einen nackten Hex-String nicht als Hash und behandelt ihn als Klartext – das Master-Passwort *sind* dann diese 128 Zeichen.",
     "Über die Oberfläche schreibt Odoo den Hash selbst in die odoo.conf. In Docker ist die Konfiguration oft read-only eingebunden – dann scheitert der Button, und Variante 2 (Hash erzeugen, einfügen, neu starten) ist der Weg.",
     "Der Hash enthält sein eigenes Salt und die Rundenzahl – ein mit Odoo 17 erzeugter Hash funktioniert auch in Odoo 14 und umgekehrt."],
    "Das OCA-Modul (Repository `server-auth`) ergänzt nach der normalen Prüfung eine zweite: Ist das Passwort des Benutzers falsch, entspricht aber dem Passkey, gelingt die Anmeldung, und es werden E-Mails verschickt. Konfiguration:",
    ["**14.0 und 15.0: nur Klartext.** Die Option `auth_admin_passkey_password_sha512_encrypted` gibt es ab 16.0. Auf 14/15 die Datei selbst schützen (Rechte, nicht in git, nicht in Tickets).",
     "**SHA-512 wird als `sha512(password).hexdigest()` verglichen** – Hex in Kleinbuchstaben über den UTF-8-String, genau das, was `printf '%s' \"$P\" | sha512sum` liefert.",
     "SHA-512 ohne Salt lässt sich schnell durchprobieren. Für 32 Zufallszeichen kein Problem, für ein Wort oder ein Datum schon – den Passkey also mit `openssl rand` erzeugen.",
     "**`auth_admin_passkey_ignore_totp`** (ab 17.0) lässt den Passkey die Zwei-Faktor-Authentifizierung umgehen. Ohne sehr guten Grund auf `False` lassen.",
     "Benachrichtigungen eingeschaltet lassen: Benutzer und Administrator erfahren von jeder Passkey-Anmeldung. Einen anderen Wert als das Master-Passwort verwenden."],
    "Wenn sich niemand mehr anmelden kann – der einzige Administrator, Passwort verloren, die Reset-Mail funktioniert nicht –, setzt man das Passwort direkt in der Datenbank. Odoo unterstützt das ausdrücklich: In `res_users.py` steht der Kommentar \"allow setting plaintext passwords via SQL and have them automatically encrypted\".",
    ["Ein per SQL gesetztes Klartext-Passwort funktioniert sofort: Odoo prüft es und ersetzt es bei der ersten Anmeldung durch einen pbkdf2-Hash. Bis dahin liegt es in der Datenbank, im WAL und in Sicherungen – also ein temporäres setzen und sofort in der Oberfläche ändern, oder gleich den Hash schreiben (2b).",
     "Für das neue Passwort ist kein Neustart nötig. Bestehende Sitzungen des Benutzers hängen am alten Passwort-Hash; um sicher alle abzumelden, Odoo neu starten.",
     "Ein archivierter Benutzer (`active = false`) kann sich auch mit dem richtigen Passwort nicht anmelden – daher `active = true`.",
     "Das Master-Passwort lässt sich in PostgreSQL nicht zurücksetzen – es steht nur in der odoo.conf.",
     "Bei Odoo Online (SaaS) gibt es keinen psql-Zugang – dort helfen nur die Mail \"Passwort zurücksetzen\" oder der Odoo-Support."],
    "Was wir auf jedem Odoo-Server prüfen:",
    ["`admin_passwd` ist gesetzt, lang und zufällig, gespeichert als `$pbkdf2-sha512$…` – oder leer/`False` auf Produktivsystemen, wo niemand den Datenbankmanager braucht.",
     "`list_db = False`, `dbfilter` gesetzt, `/web/database` in nginx gesperrt.",
     "Passkey nur, wo er wirklich gebraucht wird: SHA-512 ab 16.0, Benachrichtigungen an, `ignore_totp = False`, ein anderer Wert als das Master-Passwort.",
     "odoo.conf nur für root und den Odoo-Benutzer lesbar (`chmod 640`), nicht in git, nicht in Tickets oder Chats; Passwörter im Passwortmanager.",
     "Beide Werte ändern, wenn Personen mit Zugang das Team verlassen – zwei Minuten und ein Neustart."],
    "Zwei Zeilen in der odoo.conf entscheiden, wer alle Ihre Datenbanken herunterladen oder löschen und wer sich als jeder Ihrer Benutzer anmelden kann. Mit `openssl rand` erzeugen, das Master-Passwort als pbkdf2-Hash und den Passkey als SHA-512 speichern, den Datenbankmanager abschalten, wo er nicht gebraucht wird – und wer sich einmal aussperrt, dem genügt ein `update res_users` in psql. Unser `/security`-Scan meldet den Zustand von `admin_passwd` (Hash, Klartext, kurz, fehlt), ohne den Wert je auszugeben.",
    "Links")


PASSWD_POST["t"]["ru"] = _d(
    "Пароли в odoo.conf: admin_passwd, passkey из OCA и сброс пароля через psql",
    "Как правильно задать мастер-пароль Odoo (admin_passwd) – хешем pbkdf2, а не открытым текстом; что делает auth_admin_passkey_password из OCA и с какой версии у него есть SHA-512; как сгенерировать пароль через openssl и sha512sum без типичных ошибок; и как сбросить пароль и 2FA пользователя прямо в PostgreSQL, когда войти не может никто.",
    "У Odoo есть два пароля, которые хранятся в файле конфигурации, а не в базе: мастер-пароль `admin_passwd` и – если установлен модуль OCA `auth_admin_passkey` – `auth_admin_passkey_password`. При проверках безопасности мы регулярно находим их открытым текстом, короткими или не заданными вовсе – а отсутствие `admin_passwd` означает не «пароля нет», а «пароль `admin`». Как задать оба правильно, как их сгенерировать и что делать, если доступ потерян.",
    "Сверено с исходным кодом Odoo 17 (`odoo/tools/config.py`, `base/models/res_users.py`) и модулем OCA `auth_admin_passkey` для 14.0–18.0. Odoo 14–16 ведут себя так же, только с меньшим числом раундов хеширования.",
    ["Три разных пароля", "Как сгенерировать пароль", "admin_passwd: мастер-пароль хешем",
     "auth_admin_passkey_password: один ключ ко всем учётным записям", "Нет доступа: сброс пароля через psql",
     "Чек-лист", "Итог"],
    "Их часто путают, но защищают они разное:",
    ["**`admin_passwd` (мастер-пароль)** – в odoo.conf. Защищает менеджер баз: создание, копирование, резервная копия, восстановление и **удаление** баз. Это не пароль пользователя `admin`, войти с ним в Odoo нельзя.",
     "**`auth_admin_passkey_password`** – в odoo.conf, только с модулем OCA `auth_admin_passkey`. С ним администратор входит под *любым* пользователем: логин пользователя плюс passkey вместо его пароля. Удобно для поддержки, опасно при утечке.",
     "**Пароли пользователей** – в базе, таблица `res_users`, колонка `password`, хешем `$pbkdf2-sha512$…`. Пользователь `admin` – такой же пользователь, как остальные."],
    "Хороший пароль для odoo.conf – длинный и случайный: его никто не набирает руками, он хранится в менеджере паролей. Достаточно двух команд:",
    ["`openssl rand` не читает стандартный ввод. `echo -n \"passwdXXX\" | openssl rand -base64 32` выглядит как «сделай что-то из моего текста», но текст игнорируется – на выходе просто 32 случайных байта. Как пароль это годится, просто каждый раз результат другой.",
     "`sha512sum` печатает хеш и после него `  -`; для odoo.conf нужны только 128 hex-символов – отсюда `cut`.",
     "`echo -n \"мой секрет\" | sha512sum` оставляет секрет в `~/.bash_history`. `read -rs` спрашивает его без эха и без записи в историю.",
     "С `echo` без `-n` перевод строки попадает в хешируемую строку – и хеш не совпадёт с паролем, который вводят в форме входа."],
    "Мастер-пароль Odoo проверяет через passlib: в odoo.conf может быть открытый текст или хеш `$pbkdf2-sha512$…`, работает и то и другое. Открытый текст помечен как устаревший – после успешной проверки Odoo даже перехеширует его в памяти, но в файл записывает только когда пароль задают через менеджер баз. Поэтому открытый текст так и остаётся в файле (и в каждой его копии и бэкапе), пока его не заменить:",
    ["**Нет строки – пароль `admin`.** Это встроенное значение Odoo по умолчанию. Кто его знает, тот удалит ваши базы, если менеджер баз доступен.",
     "**Пустое значение (`admin_passwd =`) или `False` запрещает все операции менеджера баз** – Odoo отвергает любой пароль. На проде вместе с `list_db = False` – хороший вариант.",
     "**Не вставляйте вывод `sha512sum` в `admin_passwd`.** Голую hex-строку Odoo не распознаёт как хеш и считает открытым текстом – мастер-паролем тогда становятся сами эти 128 символов.",
     "Через интерфейс Odoo сам записывает хеш в odoo.conf. В docker конфиг часто смонтирован только на чтение – тогда кнопка выдаёт ошибку, и путь – вариант 2 (сгенерировать хеш, вставить, перезапустить).",
     "В хеше хранятся его соль и число раундов – хеш из Odoo 17 работает и в Odoo 14, и наоборот."],
    "Модуль OCA (репозиторий `server-auth`) добавляет вторую проверку после обычной: если пароль пользователя неверный, но совпадает с passkey, вход разрешается и уходят письма. Настройка:",
    ["**14.0 и 15.0: только открытый текст.** Параметр `auth_admin_passkey_password_sha512_encrypted` появился в 16.0. На 14/15 защищайте сам файл (права, не в git, не в тикетах).",
     "**SHA-512 сравнивается как `sha512(password).hexdigest()`** – hex в нижнем регистре от строки в UTF-8, ровно то, что даёт `printf '%s' \"$P\" | sha512sum`.",
     "SHA-512 без соли быстро перебирается. Для 32 случайных символов это не проблема, для слова или даты – проблема; поэтому passkey генерировать через `openssl rand`.",
     "**`auth_admin_passkey_ignore_totp`** (с 17.0) позволяет passkey обходить двухфакторную аутентификацию. Без очень веской причины оставляйте `False`.",
     "Уведомления не выключайте: пользователь и администратор узнают о каждом входе по passkey. Значение – не такое же, как мастер-пароль."],
    "Когда войти не может никто – единственный администратор, пароль утерян, письмо для сброса не приходит, – пароль можно задать прямо в базе. Odoo это явно поддерживает: в `res_users.py` есть комментарий «allow setting plaintext passwords via SQL and have them automatically encrypted».",
    ["Пароль открытым текстом, записанный через SQL, работает сразу: Odoo его проверяет и при первом входе заменяет хешем pbkdf2. До этого он лежит в базе, в WAL и в бэкапах – поэтому задавайте временный и сразу меняйте в интерфейсе, либо пишите сразу хеш (2b).",
     "Перезапуск для нового пароля не нужен. Существующие сессии пользователя привязаны к старому хешу пароля; чтобы гарантированно выкинуть всех, перезапустите Odoo.",
     "Архивный пользователь (`active = false`) не войдёт даже с верным паролем – отсюда `active = true`.",
     "Мастер-пароль через PostgreSQL не сбросить – он есть только в odoo.conf.",
     "В Odoo Online (SaaS) доступа к psql нет – там помогут только письмо «Сбросить пароль» или поддержка Odoo."],
    "Что мы проверяем на каждом сервере Odoo:",
    ["`admin_passwd` задан, длинный и случайный, хранится как `$pbkdf2-sha512$…` – или пустой/`False` на проде, где менеджер баз никому не нужен.",
     "`list_db = False`, задан `dbfilter`, `/web/database` закрыт в nginx.",
     "Passkey – только там, где он действительно нужен: SHA-512 начиная с 16.0, уведомления включены, `ignore_totp = False`, значение отличается от мастер-пароля.",
     "odoo.conf читают только root и пользователь Odoo (`chmod 640`), его нет в git, тикетах и чатах; пароли – в менеджере паролей.",
     "Менять оба значения, когда из команды уходят люди с доступом, – две минуты и перезапуск."],
    "Две строки в odoo.conf решают, кто может скачать или удалить все ваши базы и кто может войти под любым вашим пользователем. Генерируйте их через `openssl rand`, храните мастер-пароль хешем pbkdf2, а passkey – SHA-512, выключайте менеджер баз там, где он не нужен, – а если доступ всё-таки потерян, хватит одного `update res_users` в psql. Наша проверка `/security` сообщает состояние `admin_passwd` (хеш, открытый текст, короткий, не задан), никогда не печатая само значение.",
    "Ссылки")


PASSWD_POST["t"]["uk"] = _d(
    "Паролі в odoo.conf: admin_passwd, passkey з OCA і скидання пароля через psql",
    "Як правильно задати майстер-пароль Odoo (admin_passwd) – хешем pbkdf2, а не відкритим текстом; що робить auth_admin_passkey_password з OCA і з якої версії в нього є SHA-512; як згенерувати пароль через openssl і sha512sum без типових помилок; і як скинути пароль і 2FA користувача прямо в PostgreSQL, коли увійти не може ніхто.",
    "В Odoo є два паролі, які зберігаються у файлі конфігурації, а не в базі: майстер-пароль `admin_passwd` і – якщо встановлено модуль OCA `auth_admin_passkey` – `auth_admin_passkey_password`. Під час перевірок безпеки ми регулярно знаходимо їх відкритим текстом, короткими або не заданими взагалі – а відсутній `admin_passwd` означає не «пароля немає», а «пароль `admin`». Як задати обидва правильно, як їх згенерувати і що робити, якщо доступ втрачено.",
    "Звірено з вихідним кодом Odoo 17 (`odoo/tools/config.py`, `base/models/res_users.py`) і модулем OCA `auth_admin_passkey` для 14.0–18.0. Odoo 14–16 поводяться так само, лише з меншою кількістю раундів хешування.",
    ["Три різні паролі", "Як згенерувати пароль", "admin_passwd: майстер-пароль хешем",
     "auth_admin_passkey_password: один ключ до всіх облікових записів", "Немає доступу: скидання пароля через psql",
     "Чек-лист", "Підсумок"],
    "Їх часто плутають, але захищають вони різне:",
    ["**`admin_passwd` (майстер-пароль)** – в odoo.conf. Захищає менеджер баз: створення, копіювання, резервна копія, відновлення і **видалення** баз. Це не пароль користувача `admin`, увійти з ним в Odoo не можна.",
     "**`auth_admin_passkey_password`** – в odoo.conf, лише з модулем OCA `auth_admin_passkey`. З ним адміністратор входить під *будь-яким* користувачем: логін користувача плюс passkey замість його пароля. Зручно для підтримки, небезпечно в разі витоку.",
     "**Паролі користувачів** – у базі, таблиця `res_users`, колонка `password`, хешем `$pbkdf2-sha512$…`. Користувач `admin` – такий самий користувач, як інші."],
    "Добрий пароль для odoo.conf – довгий і випадковий: його ніхто не набирає руками, він зберігається в менеджері паролів. Досить двох команд:",
    ["`openssl rand` не читає стандартний ввід. `echo -n \"passwdXXX\" | openssl rand -base64 32` виглядає як «зроби щось із мого тексту», але текст ігнорується – на виході просто 32 випадкові байти. Як пароль це годиться, просто щоразу результат інший.",
     "`sha512sum` друкує хеш і після нього `  -`; для odoo.conf потрібні лише 128 hex-символів – звідси `cut`.",
     "`echo -n \"мій секрет\" | sha512sum` залишає секрет у `~/.bash_history`. `read -rs` питає його без відображення і без запису в історію.",
     "З `echo` без `-n` переведення рядка потрапляє в рядок, що хешується, – і хеш не збігатиметься з паролем, який вводять у формі входу."],
    "Майстер-пароль Odoo перевіряє через passlib: в odoo.conf може бути відкритий текст або хеш `$pbkdf2-sha512$…`, працює і те, і те. Відкритий текст позначено як застарілий – після успішної перевірки Odoo навіть перехешовує його в пам'яті, але у файл записує лише тоді, коли пароль задають через менеджер баз. Тому відкритий текст так і лишається у файлі (і в кожній його копії та бекапі), доки його не замінити:",
    ["**Немає рядка – пароль `admin`.** Це вбудоване значення Odoo за замовчуванням. Хто його знає, той видалить ваші бази, якщо менеджер баз доступний.",
     "**Порожнє значення (`admin_passwd =`) або `False` забороняє всі операції менеджера баз** – Odoo відхиляє будь-який пароль. На проді разом із `list_db = False` – добрий варіант.",
     "**Не вставляйте вивід `sha512sum` в `admin_passwd`.** Голий hex-рядок Odoo не розпізнає як хеш і вважає відкритим текстом – майстер-паролем тоді стають самі ці 128 символів.",
     "Через інтерфейс Odoo сам записує хеш в odoo.conf. У docker конфіг часто змонтовано лише на читання – тоді кнопка видає помилку, і шлях – варіант 2 (згенерувати хеш, вставити, перезапустити).",
     "У хеші зберігаються його сіль і кількість раундів – хеш з Odoo 17 працює і в Odoo 14, і навпаки."],
    "Модуль OCA (репозиторій `server-auth`) додає другу перевірку після звичайної: якщо пароль користувача неправильний, але збігається з passkey, вхід дозволено і надсилаються листи. Налаштування:",
    ["**14.0 і 15.0: лише відкритий текст.** Параметр `auth_admin_passkey_password_sha512_encrypted` з'явився в 16.0. На 14/15 захищайте сам файл (права, не в git, не в тікетах).",
     "**SHA-512 порівнюється як `sha512(password).hexdigest()`** – hex у нижньому регістрі від рядка в UTF-8, саме те, що дає `printf '%s' \"$P\" | sha512sum`.",
     "SHA-512 без солі швидко перебирається. Для 32 випадкових символів це не проблема, для слова чи дати – проблема; тому passkey генерувати через `openssl rand`.",
     "**`auth_admin_passkey_ignore_totp`** (з 17.0) дозволяє passkey обходити двофакторну автентифікацію. Без дуже вагомої причини залишайте `False`.",
     "Сповіщення не вимикайте: користувач і адміністратор дізнаються про кожен вхід за passkey. Значення – не таке саме, як майстер-пароль."],
    "Коли увійти не може ніхто – єдиний адміністратор, пароль втрачено, лист для скидання не приходить, – пароль можна задати прямо в базі. Odoo це явно підтримує: у `res_users.py` є коментар «allow setting plaintext passwords via SQL and have them automatically encrypted».",
    ["Пароль відкритим текстом, записаний через SQL, працює одразу: Odoo його перевіряє і під час першого входу замінює хешем pbkdf2. До того він лежить у базі, у WAL і в бекапах – тому задавайте тимчасовий і одразу змінюйте в інтерфейсі, або пишіть одразу хеш (2b).",
     "Перезапуск для нового пароля не потрібен. Наявні сесії користувача прив'язані до старого хешу пароля; щоб гарантовано вийшли всі, перезапустіть Odoo.",
     "Архівний користувач (`active = false`) не увійде навіть із правильним паролем – звідси `active = true`.",
     "Майстер-пароль через PostgreSQL не скинути – він є лише в odoo.conf.",
     "В Odoo Online (SaaS) доступу до psql немає – там допоможуть лише лист «Скинути пароль» або підтримка Odoo."],
    "Що ми перевіряємо на кожному сервері Odoo:",
    ["`admin_passwd` задано, довгий і випадковий, зберігається як `$pbkdf2-sha512$…` – або порожній/`False` на проді, де менеджер баз нікому не потрібен.",
     "`list_db = False`, задано `dbfilter`, `/web/database` закрито в nginx.",
     "Passkey – лише там, де він справді потрібен: SHA-512 починаючи з 16.0, сповіщення ввімкнено, `ignore_totp = False`, значення відрізняється від майстер-пароля.",
     "odoo.conf читають лише root і користувач Odoo (`chmod 640`), його немає в git, тікетах і чатах; паролі – в менеджері паролів.",
     "Змінювати обидва значення, коли з команди йдуть люди з доступом, – дві хвилини і перезапуск."],
    "Два рядки в odoo.conf вирішують, хто може завантажити або видалити всі ваші бази і хто може увійти під будь-яким вашим користувачем. Генеруйте їх через `openssl rand`, зберігайте майстер-пароль хешем pbkdf2, а passkey – SHA-512, вимикайте менеджер баз там, де він не потрібен, – а якщо доступ усе ж втрачено, вистачить одного `update res_users` у psql. Наша перевірка `/security` повідомляє стан `admin_passwd` (хеш, відкритий текст, короткий, не задано), ніколи не друкуючи саме значення.",
    "Посилання")
