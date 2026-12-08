# Статья 50 (08.12.2026): альтернативная загрузка Windows – как открыть консоль (Shift+F10 в установщике/OOBE,
# WinRE), найти ESP и букву флешки, добавить в BCD пункт «WinPE из .wim в RAM-диске» через bcdedit /store
# (copy {default}, ramdisk device/osdevice, {ramdiskoptions} + boot.sdi, winpe/detecthal), displayorder/timeout,
# разовая загрузка, откат, отличия BIOS/MBR, подводные камни (Secure Boot, Win7 и UEFI без CSM, PowerShell и {}).
# Сверено с Microsoft «Walkthrough: Boot Windows PE from a UEFI-based Hard Disk» и справкой bcdedit. Языки: en, de, ru, uk.

WINPE_POST = {
    "slug": "windows-alternative-boot-winpe-ramdisk-bcdedit-shift-f10",
    "date": "2026-12-08",
    "tags": ["Windows", "UEFI", "WinPE", "bcdedit", "Recovery"],
    "code": {
        "console": ("how to get a command prompt before Windows starts", r"""Windows Setup from a USB stick or DVD   ->  Shift+F10 on the first screen (language selection)
first-start setup (OOBE)                ->  Shift+F10   (on some laptops Shift+Fn+F10)
Windows Recovery (WinRE)                ->  Troubleshoot -> Advanced options -> Command Prompt
  get into WinRE: Shift + click "Restart" | shutdown /r /o /t 0 | 2-3 failed boots in a row
straight into the UEFI firmware setup   ->  shutdown /r /fw /t 0

X:\Sources>          <- you are in WinPE: X: is the RAM disk, the real disks have other letters"""),
        "find": ("cmd · drive letters, the EFI partition, backup of the BCD", r"""rem which letter is the USB stick / the Windows disk? (FAT32 ~100-300 MB = EFI)
diskpart
DISKPART> list vol
DISKPART> exit

mountvol S: /s              & rem UEFI: mount the EFI system partition as S: (it has no letter by default)
dir S:\EFI\Microsoft\Boot\BCD
dir E:\sources\win7pe.wim
dir E:\boot\boot.sdi        & rem the ramdisk needs boot.sdi (from the same Windows/PE media)

rem backup first - one command to undo everything later
bcdedit /store S:\EFI\Microsoft\Boot\BCD /export E:\bcd-backup"""),
        "bcd": ("cmd · a boot menu entry that loads WinPE from a .wim into RAM", r"""set B=bcdedit /store E:\efi\microsoft\boot\bcd

rem 1. copy the current Windows entry - bcdedit prints the new GUID
%B% /copy {default} /d "Win7PE"
rem   The entry was successfully copied to {0339eed6-dbdb-11f1-8a79-9cebf920543f}.
set G={0339eed6-dbdb-11f1-8a79-9cebf920543f}

rem 2. ramdisk options: where boot.sdi is (create once; "already exists" is fine)
%B% /create {ramdiskoptions} /d "Ramdisk options"
%B% /set {ramdiskoptions} ramdisksdidevice partition=E:
%B% /set {ramdiskoptions} ramdisksdipath \boot\boot.sdi

rem 3. the new entry boots from the .wim instead of the Windows partition
%B% /set %G% device   ramdisk=[E:]\sources\win7pe.wim,{ramdiskoptions}
%B% /set %G% osdevice ramdisk=[E:]\sources\win7pe.wim,{ramdiskoptions}
%B% /set %G% path \windows\system32\winload.efi
%B% /set %G% systemroot \windows
%B% /set %G% winpe yes
%B% /set %G% detecthal yes
%B% /deletevalue %G% recoverysequence

rem 4. the menu: Windows first, then WinPE, 15 seconds to choose
%B% /set {bootmgr} displayorder {default} %G%
%B% /set {bootmgr} timeout 15"""),
        "check": ("cmd · check, boot once, roll back", r"""bcdedit /store E:\efi\microsoft\boot\bcd /enum all     & rem look at the entry and {ramdiskoptions}

rem is winload.efi really inside the image? (read-only)
md C:\mnt
dism /Mount-Image /ImageFile:E:\sources\win7pe.wim /Index:1 /MountDir:C:\mnt /ReadOnly
dir C:\mnt\Windows\System32\winload.*
dism /Unmount-Image /MountDir:C:\mnt /Discard

rem boot WinPE only once, the next restart goes to Windows again
rem (from a running Windows as admin; the entry must be in the system store on the EFI partition)
bcdedit /bootsequence {0339eed6-dbdb-11f1-8a79-9cebf920543f}

rem classic text menu instead of the graphical one (F8 works again)
bcdedit /store E:\efi\microsoft\boot\bcd /set {default} bootmenupolicy legacy

rem roll back everything
bcdedit /store E:\efi\microsoft\boot\bcd /import E:\bcd-backup
rem or delete just the entry
bcdedit /store E:\efi\microsoft\boot\bcd /delete {0339eed6-dbdb-11f1-8a79-9cebf920543f}"""),
    },
    "links": [
        ("Microsoft: Walkthrough – Boot Windows PE from a UEFI-based hard disk (bcdedit, ramdiskoptions)", "https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-7/hh265131(v=ws.10)"),
        ("Microsoft: BCDEdit command-line options", "https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/bcdedit-command-line-options"),
        ("Microsoft: BCD boot options reference (bcdedit /set)", "https://learn.microsoft.com/en-us/windows-hardware/drivers/devtest/bcdedit--set"),
        ("Microsoft: Windows Recovery Environment (WinRE)", "https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-recovery-environment--windows-re--technical-reference"),
        ("Microsoft: WinPE – boot to WinPE", "https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/boot-to-winpe"),
        ("Microsoft: Windows Boot Manager, Secure Boot certificate updates", "https://support.microsoft.com/en-us/topic/windows-secure-boot-certificate-expiration-and-ca-updates-7ff40d33-95dc-4c3c-8725-a9b95457578e"),
        ("Blog: Odoo server security – logs, secrets, ports, encryption", "@blog:odoo-server-security-logs-secrets-ports-encryption"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, console_p, console_ul, find_p, find_ul, bcd_p, bcd_ul,
       check_p, check_ul, bios_p, bios_ul, pit_p, pit_ul, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", console_p), ("code", "console"), ("ul", console_ul),
        ("h", h[1]), ("p", find_p), ("code", "find"), ("ul", find_ul),
        ("h", h[2]), ("p", bcd_p), ("code", "bcd"), ("ul", bcd_ul),
        ("h", h[3]), ("p", check_p), ("code", "check"), ("ul", check_ul),
        ("h", h[4]), ("p", bios_p), ("ul", bios_ul),
        ("h", h[5]), ("p", pit_p), ("ul", pit_ul),
        ("h", h[6]), ("p", closing),
        ("links", links)]}


WINPE_POST["t"]["en"] = _d(
    "Alternative Windows boot: WinPE from a .wim via bcdedit and the Shift+F10 console",
    "How to add a second entry to the Windows boot menu that starts a rescue system (WinPE) from a .wim file in RAM – without reinstalling and without a boot USB stick every time. Where to get a command prompt before Windows starts (Shift+F10, WinRE), how to find the EFI partition, the full bcdedit sequence including ramdiskoptions and boot.sdi, how to check it, boot it once and roll it back.",
    "Sometimes Windows does not start, or it must not run while you work on its disk: restoring an image, copying data off a failing drive, removing a stubborn driver, resetting a password, scanning offline. For that you need a second, independent system – WinPE, the small Windows used by setup and recovery. You can boot it from a USB stick every time, or put the .wim file on a disk and add it to the normal boot menu. This article shows the second way, entirely from the command line.",
    r"Commands checked against Microsoft's walkthrough «Boot Windows PE from a UEFI-based hard disk» and the bcdedit reference. The example uses a Windows 7 based WinPE (win7pe.wim) on drive E: of a UEFI machine; with a Windows 10/11 WinPE (boot.wim from the ADK or setup media) the steps are the same. Changing the BCD is safe as long as you keep a backup – the first step below.",
    ["Getting a command prompt before Windows starts", "Find the disks and back up the BCD",
     "Add the WinPE entry with bcdedit", "Check, boot once, roll back", "BIOS/MBR instead of UEFI",
     "Pitfalls", "Summary"],
    "Every Windows installer and recovery environment is WinPE with a command prompt hidden behind a key or a menu:",
    [r"**Shift+F10** opens cmd.exe in Windows Setup and during the first-start setup (OOBE). It runs as SYSTEM – full access to all disks, no password.",
     r"The prompt shows **X:\Sources** – X: is the RAM disk WinPE runs from. Your Windows partition is usually not C: here, and the letters can change after every restart.",
     "WinRE (the recovery environment on the Windows disk itself) gives the same console via Troubleshoot → Advanced options → Command Prompt; it may ask for a local administrator password and the BitLocker recovery key."],
    "Before changing anything: find out which letter has which partition, where the BCD store lives and make a copy of it.",
    [r"On **UEFI** the BCD store is **\EFI\Microsoft\Boot\BCD** on the EFI system partition (FAT32, usually 100–300 MB, without a drive letter). `mountvol S: /s` mounts it. On a bootable USB stick (FAT32) the EFI folder is simply in the root – that is the E:\efi\microsoft\boot\bcd from the example.",
     r"The ramdisk needs **boot.sdi** – a small image file. It is on every Windows/WinPE medium in \boot\boot.sdi (or \EFI\Microsoft\Boot\boot.sdi); copy it next to the .wim if it is missing.",
     "`/export` makes a full copy of the store, `/import` restores it. With this backup nothing in the following steps is irreversible.",
     "`/store` matters: without it bcdedit in WinPE changes the store WinPE booted from – the USB stick – and not the one on the disk."],
    "The idea: copy the existing Windows entry, then point the copy to the .wim instead of the Windows partition. The full sequence – the first lines are exactly what you would type by hand, the rest is what is often forgotten:",
    [r"`/copy {default}` prints the new GUID – it is different on every machine. Copy it from the output (in cmd: right-click → Mark) or set it as a variable as above.",
     r"**Without {ramdiskoptions} the entry does not boot** (error 0xc000000f or «boot.sdi missing»). It tells the boot manager where boot.sdi is. It exists only once per store; if `/create` says the entry already exists, just set the two values.",
     r"`ramdisk=[E:]\sources\…` – bcdedit stores the partition, not the letter E:. At boot time it does not matter which letter the partition would have.",
     r"`winpe yes` and `detecthal yes` are required for WinPE; the copy of {default} also inherits `recoverysequence` and other values of the installed Windows – removing the recovery link avoids jumping to WinRE on errors.",
     r"`displayorder` replaces the whole list. If there are other entries (a second Windows, Linux via the firmware), add yours with `/displayorder {GUID} /addlast` instead.",
     "`timeout 15` – the menu waits 15 seconds, then starts the default entry. With `timeout 0` you will never see the menu."],
    "Before restarting, look at the result and make sure the image really contains the loader that the entry points to:",
    [r"`/enum all` shows everything, including {ramdiskoptions}. Check device, osdevice, path, winpe.",
     r"Windows 7 PE for UEFI has \windows\system32\winload.efi; some images only contain winload.exe (BIOS). If the file the entry points to does not exist in the .wim, the boot ends with 0xc000000f / 0xc0000225.",
     r"`/bootsequence` starts WinPE only once: practical for remote work – the machine goes back to Windows after the next restart, even if nobody is in front of it.",
     "Since Windows 8 the boot menu is graphical: choosing another entry means one more restart. `bootmenupolicy legacy` brings back the old text menu and F8."],
    "On older machines or in CSM/Legacy mode (MBR disk) the same commands work with three differences:",
    [r"The store is **\Boot\BCD** on the active partition (often «System Reserved», or the Windows partition itself), not in \EFI.",
     r"The loader is **winload.exe** instead of winload.efi: `path \windows\system32\boot\winload.exe` for older WinPE images, `\windows\system32\winload.exe` for newer ones – check with dism which exists.",
     "Which mode the machine started in: `bcdedit /enum {current}` in a running Windows shows winload.efi or winload.exe; in WinPE `wpeutil UpdateBootInfo` and then the registry value PEFirmwareType (1 = BIOS, 2 = UEFI)."],
    "What usually goes wrong:",
    [r"**PowerShell and braces.** In PowerShell `{default}` is a script block – put it in quotes: `bcdedit /copy '{default}' /d Win7PE`. In cmd no quotes are needed.",
     "**Secure Boot.** Windows 7 based WinPE does not support Secure Boot; switch it off in the firmware. Microsoft is also replacing the 2011 Secure Boot certificates (expiring 2026) and revoking old boot managers – on updated machines older boot media may be refused until Secure Boot is disabled.",
     "**Windows 7 on pure UEFI without CSM** often hangs at «Starting Windows» (no legacy video support). Enable CSM, or use a Windows 10/11 WinPE – it can do everything the old one did, and more.",
     "**BitLocker.** Changing the BCD on a machine with BitLocker triggers the recovery key prompt at the next Windows start. Have the key ready, or suspend protection first: `manage-bde -protectors -disable C:`.",
     "**Architecture.** A 64-bit UEFI firmware starts only 64-bit loaders; a 32-bit WinPE does not boot on it.",
     "**Shift+F10 is also a security hole.** Anyone with physical access and a USB stick gets SYSTEM rights to an unencrypted disk. That is exactly why disk encryption (BitLocker/LUKS) and a firmware password matter – the same reasoning as for Odoo servers."],
    "An alternative boot entry with WinPE is one .wim, one boot.sdi and about a dozen bcdedit commands. Done once, it saves a trip with a USB stick to every incident: choose the entry in the menu or set `/bootsequence` remotely, repair, restart into Windows. The crucial parts are a backup of the BCD before the first change, the ramdiskoptions with boot.sdi, and `winpe yes` – without them the new menu entry only produces an error code.",
    "Links")


WINPE_POST["t"]["de"] = _d(
    "Windows alternativ starten: WinPE aus einer .wim mit bcdedit und der Shift+F10-Konsole",
    "Wie man dem Windows-Startmenü einen zweiten Eintrag hinzufügt, der ein Rettungssystem (WinPE) aus einer .wim-Datei im RAM startet – ohne Neuinstallation und ohne jedes Mal einen Boot-USB-Stick. Wo man vor dem Windows-Start eine Eingabeaufforderung bekommt (Shift+F10, WinRE), wie man die EFI-Partition findet, die komplette bcdedit-Folge inklusive ramdiskoptions und boot.sdi, Prüfung, einmaliger Start und Rückgängigmachen.",
    "Manchmal startet Windows nicht, oder es darf nicht laufen, während man an seiner Platte arbeitet: ein Image zurückspielen, Daten von einer sterbenden Platte kopieren, einen hartnäckigen Treiber entfernen, ein Passwort zurücksetzen, offline scannen. Dafür braucht man ein zweites, unabhängiges System – WinPE, das kleine Windows aus Setup und Wiederherstellung. Man kann es jedes Mal vom USB-Stick starten oder die .wim-Datei auf eine Platte legen und ins normale Startmenü aufnehmen. Dieser Artikel zeigt den zweiten Weg, komplett über die Kommandozeile.",
    r"Befehle geprüft an Microsofts Walkthrough «Boot Windows PE from a UEFI-based hard disk» und der bcdedit-Referenz. Das Beispiel nutzt ein WinPE auf Basis von Windows 7 (win7pe.wim) auf Laufwerk E: eines UEFI-Rechners; mit einem WinPE von Windows 10/11 (boot.wim aus dem ADK oder vom Setup-Medium) sind die Schritte gleich. Änderungen am BCD sind ungefährlich, solange man eine Sicherung hat – der erste Schritt unten.",
    ["Eine Eingabeaufforderung vor dem Windows-Start", "Laufwerke finden und den BCD sichern",
     "Den WinPE-Eintrag mit bcdedit anlegen", "Prüfen, einmal starten, zurückrollen", "BIOS/MBR statt UEFI",
     "Stolpersteine", "Fazit"],
    "Jeder Windows-Installer und jede Wiederherstellungsumgebung ist ein WinPE mit einer Eingabeaufforderung hinter einer Taste oder einem Menü:",
    [r"**Shift+F10** öffnet cmd.exe im Windows-Setup und bei der Ersteinrichtung (OOBE). Sie läuft als SYSTEM – voller Zugriff auf alle Platten, ohne Passwort.",
     r"Die Eingabeaufforderung zeigt **X:\Sources** – X: ist die RAM-Disk, aus der WinPE läuft. Die Windows-Partition ist hier meist nicht C:, und die Buchstaben können sich nach jedem Neustart ändern.",
     "WinRE (die Wiederherstellungsumgebung auf der Windows-Platte selbst) bietet dieselbe Konsole über Problembehandlung → Erweiterte Optionen → Eingabeaufforderung; dabei kann sie ein lokales Administratorpasswort und den BitLocker-Wiederherstellungsschlüssel verlangen."],
    "Bevor man etwas ändert: herausfinden, welche Partition welchen Buchstaben hat, wo der BCD-Speicher liegt, und ihn sichern.",
    [r"Bei **UEFI** liegt der BCD-Speicher in **\EFI\Microsoft\Boot\BCD** auf der EFI-Systempartition (FAT32, meist 100–300 MB, ohne Laufwerksbuchstaben). `mountvol S: /s` bindet sie ein. Auf einem bootfähigen USB-Stick (FAT32) liegt der EFI-Ordner einfach im Stammverzeichnis – das ist das E:\efi\microsoft\boot\bcd aus dem Beispiel.",
     r"Die RAM-Disk braucht **boot.sdi** – eine kleine Image-Datei. Sie liegt auf jedem Windows/WinPE-Medium unter \boot\boot.sdi (oder \EFI\Microsoft\Boot\boot.sdi); fehlt sie, neben die .wim kopieren.",
     "`/export` erstellt eine vollständige Kopie des Speichers, `/import` stellt sie wieder her. Mit dieser Sicherung ist nichts in den folgenden Schritten unumkehrbar.",
     "`/store` ist wichtig: Ohne ihn ändert bcdedit in WinPE den Speicher, von dem WinPE gestartet ist – den USB-Stick – und nicht den auf der Platte."],
    "Die Idee: den vorhandenen Windows-Eintrag kopieren und die Kopie auf die .wim statt auf die Windows-Partition zeigen lassen. Die vollständige Folge – die ersten Zeilen tippt man üblicherweise von Hand, der Rest wird oft vergessen:",
    [r"`/copy {default}` gibt die neue GUID aus – sie ist auf jedem Rechner anders. Aus der Ausgabe kopieren (in cmd: Rechtsklick → Markieren) oder wie oben als Variable setzen.",
     r"**Ohne {ramdiskoptions} startet der Eintrag nicht** (Fehler 0xc000000f oder «boot.sdi fehlt»). Er sagt dem Boot-Manager, wo boot.sdi liegt. Es gibt ihn nur einmal pro Speicher; meldet `/create`, dass er schon existiert, setzt man einfach die zwei Werte.",
     r"`ramdisk=[E:]\sources\…` – bcdedit speichert die Partition, nicht den Buchstaben E:. Welchen Buchstaben die Partition beim Start hätte, spielt keine Rolle.",
     r"`winpe yes` und `detecthal yes` sind für WinPE nötig; die Kopie von {default} erbt außerdem `recoverysequence` und andere Werte des installierten Windows – ohne die Verknüpfung zur Wiederherstellung springt der Eintrag bei Fehlern nicht nach WinRE.",
     r"`displayorder` ersetzt die ganze Liste. Gibt es weitere Einträge (zweites Windows, Linux über die Firmware), den eigenen lieber mit `/displayorder {GUID} /addlast` anhängen.",
     "`timeout 15` – das Menü wartet 15 Sekunden und startet dann den Standardeintrag. Mit `timeout 0` sieht man das Menü nie."],
    "Vor dem Neustart das Ergebnis ansehen und sicherstellen, dass das Image den Loader wirklich enthält, auf den der Eintrag zeigt:",
    [r"`/enum all` zeigt alles, auch {ramdiskoptions}. device, osdevice, path, winpe prüfen.",
     r"Windows-7-PE für UEFI hat \windows\system32\winload.efi; manche Images enthalten nur winload.exe (BIOS). Existiert die Datei aus dem Eintrag nicht in der .wim, endet der Start mit 0xc000000f / 0xc0000225.",
     r"`/bootsequence` startet WinPE nur einmal: praktisch bei Fernarbeit – nach dem nächsten Neustart geht der Rechner wieder in Windows, auch wenn niemand davor sitzt.",
     "Seit Windows 8 ist das Startmenü grafisch: Wählt man einen anderen Eintrag, folgt ein weiterer Neustart. `bootmenupolicy legacy` holt das alte Textmenü und F8 zurück."],
    "Auf älteren Rechnern oder im CSM/Legacy-Modus (MBR-Platte) funktionieren dieselben Befehle mit drei Unterschieden:",
    [r"Der Speicher ist **\Boot\BCD** auf der aktiven Partition (oft «System-reserviert» oder die Windows-Partition selbst), nicht in \EFI.",
     r"Der Loader ist **winload.exe** statt winload.efi: `path \windows\system32\boot\winload.exe` bei älteren WinPE-Images, `\windows\system32\winload.exe` bei neueren – mit dism prüfen, welcher existiert.",
     "In welchem Modus der Rechner gestartet ist: `bcdedit /enum {current}` in einem laufenden Windows zeigt winload.efi oder winload.exe; in WinPE `wpeutil UpdateBootInfo` und danach den Registrierungswert PEFirmwareType (1 = BIOS, 2 = UEFI)."],
    "Was üblicherweise schiefgeht:",
    [r"**PowerShell und geschweifte Klammern.** In PowerShell ist `{default}` ein Skriptblock – in Anführungszeichen setzen: `bcdedit /copy '{default}' /d Win7PE`. In cmd braucht man keine.",
     "**Secure Boot.** WinPE auf Basis von Windows 7 unterstützt Secure Boot nicht; in der Firmware abschalten. Außerdem ersetzt Microsoft die Secure-Boot-Zertifikate von 2011 (Ablauf 2026) und sperrt alte Boot-Manager – auf aktualisierten Rechnern können ältere Boot-Medien abgelehnt werden, bis Secure Boot aus ist.",
     "**Windows 7 auf reinem UEFI ohne CSM** hängt oft bei «Windows wird gestartet» (keine Legacy-Grafik). CSM einschalten oder ein WinPE von Windows 10/11 nehmen – es kann alles, was das alte konnte, und mehr.",
     "**BitLocker.** Eine Änderung am BCD auf einem Rechner mit BitLocker löst beim nächsten Windows-Start die Abfrage des Wiederherstellungsschlüssels aus. Schlüssel bereithalten oder den Schutz vorher aussetzen: `manage-bde -protectors -disable C:`.",
     "**Architektur.** Eine 64-Bit-UEFI-Firmware startet nur 64-Bit-Loader; ein 32-Bit-WinPE startet darauf nicht.",
     "**Shift+F10 ist auch eine Sicherheitslücke.** Wer physischen Zugang und einen USB-Stick hat, bekommt SYSTEM-Rechte auf eine unverschlüsselte Platte. Genau deshalb zählen Festplattenverschlüsselung (BitLocker/LUKS) und ein Firmware-Passwort – dieselbe Überlegung wie bei Odoo-Servern."],
    "Ein alternativer Starteintrag mit WinPE ist eine .wim, eine boot.sdi und etwa ein Dutzend bcdedit-Befehle. Einmal eingerichtet, spart er bei jedem Vorfall den Weg mit dem USB-Stick: Eintrag im Menü wählen oder `/bootsequence` aus der Ferne setzen, reparieren, in Windows neu starten. Entscheidend sind eine Sicherung des BCD vor der ersten Änderung, die ramdiskoptions mit boot.sdi und `winpe yes` – ohne sie liefert der neue Menüeintrag nur einen Fehlercode.",
    "Links")


WINPE_POST["t"]["ru"] = _d(
    "Альтернативная загрузка Windows: WinPE из .wim через bcdedit и консоль Shift+F10",
    "Как добавить в меню загрузки Windows второй пункт, который запускает систему восстановления (WinPE) из файла .wim в оперативной памяти – без переустановки и без загрузочной флешки каждый раз. Где взять командную строку до запуска Windows (Shift+F10, WinRE), как найти EFI-раздел, полная последовательность bcdedit вместе с ramdiskoptions и boot.sdi, как проверить, загрузиться один раз и откатить.",
    "Иногда Windows не запускается – или её нельзя запускать, пока работаешь с её диском: восстановить образ, скопировать данные с умирающего диска, удалить мешающий драйвер, сбросить пароль, проверить систему офлайн. Для этого нужна вторая, независимая система – WinPE, маленькая Windows, на которой работают установщик и среда восстановления. Её можно каждый раз грузить с флешки, а можно положить .wim на диск и добавить в обычное меню загрузки. В статье – второй способ, целиком из командной строки.",
    r"Команды сверены с руководством Microsoft «Boot Windows PE from a UEFI-based hard disk» и справкой по bcdedit. В примере – WinPE на базе Windows 7 (win7pe.wim) на диске E: UEFI-компьютера; с WinPE от Windows 10/11 (boot.wim из ADK или с установочного носителя) шаги те же. Менять BCD безопасно, пока есть резервная копия – это первый шаг ниже.",
    ["Командная строка до запуска Windows", "Найти диски и сохранить копию BCD",
     "Добавить пункт WinPE через bcdedit", "Проверить, загрузиться один раз, откатить", "BIOS/MBR вместо UEFI",
     "Подводные камни", "Итог"],
    "Любой установщик Windows и любая среда восстановления – это WinPE, у которого за клавишей или пунктом меню спрятана командная строка:",
    [r"**Shift+F10** открывает cmd.exe в установщике Windows и при первоначальной настройке (OOBE). Она работает от SYSTEM – полный доступ ко всем дискам, без пароля.",
     r"В приглашении – **X:\Sources**: X: – это RAM-диск, с которого работает WinPE. Раздел Windows здесь обычно не C:, и буквы могут меняться после каждой перезагрузки.",
     "WinRE (среда восстановления на самом диске Windows) даёт ту же консоль через «Поиск и устранение неисправностей → Дополнительные параметры → Командная строка»; она может спросить пароль локального администратора и ключ восстановления BitLocker."],
    "Прежде чем что-то менять: выяснить, у какого раздела какая буква, где лежит хранилище BCD, и сделать его копию.",
    [r"На **UEFI** хранилище BCD – **\EFI\Microsoft\Boot\BCD** на системном EFI-разделе (FAT32, обычно 100–300 МБ, без буквы). `mountvol S: /s` подключает его. На загрузочной флешке (FAT32) папка EFI лежит просто в корне – это и есть E:\efi\microsoft\boot\bcd из примера.",
     r"RAM-диску нужен **boot.sdi** – небольшой файл-образ. Он есть на любом носителе Windows/WinPE в \boot\boot.sdi (или \EFI\Microsoft\Boot\boot.sdi); если его нет рядом с .wim – скопировать.",
     "`/export` делает полную копию хранилища, `/import` её возвращает. С этой копией ничего в следующих шагах не является необратимым.",
     "`/store` важен: без него bcdedit в WinPE меняет хранилище, с которого загрузился сам WinPE, – флешку, а не диск."],
    "Идея: скопировать существующий пункт Windows и направить копию на .wim вместо раздела Windows. Полная последовательность – первые строки обычно набирают вручную, остальное чаще всего забывают:",
    [r"`/copy {default}` печатает новый GUID – на каждом компьютере он свой. Скопировать его из вывода (в cmd: правый клик → «Пометить») или задать переменной, как выше.",
     r"**Без {ramdiskoptions} пункт не загрузится** (ошибка 0xc000000f или «нет boot.sdi»). Этот объект говорит загрузчику, где лежит boot.sdi. В хранилище он один; если `/create` отвечает, что объект уже есть, – просто задать два значения.",
     r"`ramdisk=[E:]\sources\…` – bcdedit сохраняет раздел, а не букву E:. Какая буква была бы у раздела при загрузке, неважно.",
     r"`winpe yes` и `detecthal yes` обязательны для WinPE; копия {default} к тому же наследует `recoverysequence` и другие значения установленной Windows – без ссылки на восстановление пункт при ошибке не будет прыгать в WinRE.",
     r"`displayorder` заменяет весь список. Если есть другие пункты (вторая Windows, Linux через прошивку), свой лучше добавить через `/displayorder {GUID} /addlast`.",
     "`timeout 15` – меню ждёт 15 секунд, потом запускает пункт по умолчанию. С `timeout 0` меню не увидеть никогда."],
    "Перед перезагрузкой – посмотреть на результат и убедиться, что в образе действительно есть загрузчик, на который указывает пункт:",
    [r"`/enum all` показывает всё, включая {ramdiskoptions}. Проверить device, osdevice, path, winpe.",
     r"В WinPE на базе Windows 7 для UEFI есть \windows\system32\winload.efi; в некоторых образах только winload.exe (BIOS). Если файла из пункта в .wim нет, загрузка закончится ошибкой 0xc000000f / 0xc0000225.",
     r"`/bootsequence` запускает WinPE один раз: удобно при удалённой работе – после следующей перезагрузки компьютер снова уйдёт в Windows, даже если перед ним никого нет.",
     "С Windows 8 меню загрузки графическое: выбор другого пункта – это ещё одна перезагрузка. `bootmenupolicy legacy` возвращает старое текстовое меню и F8."],
    "На старых компьютерах или в режиме CSM/Legacy (диск MBR) те же команды работают с тремя отличиями:",
    [r"Хранилище – **\Boot\BCD** на активном разделе (часто «Зарезервировано системой» или сам раздел Windows), а не в \EFI.",
     r"Загрузчик – **winload.exe** вместо winload.efi: `path \windows\system32\boot\winload.exe` для старых образов WinPE, `\windows\system32\winload.exe` для новых – какой есть, проверить через dism.",
     "В каком режиме загружен компьютер: `bcdedit /enum {current}` в работающей Windows покажет winload.efi или winload.exe; в WinPE – `wpeutil UpdateBootInfo` и затем значение реестра PEFirmwareType (1 = BIOS, 2 = UEFI)."],
    "Что обычно идёт не так:",
    [r"**PowerShell и фигурные скобки.** В PowerShell `{default}` – это блок скрипта, нужны кавычки: `bcdedit /copy '{default}' /d Win7PE`. В cmd кавычки не нужны.",
     "**Secure Boot.** WinPE на базе Windows 7 не поддерживает Secure Boot – выключить его в прошивке. Кроме того, Microsoft заменяет сертификаты Secure Boot 2011 года (истекают в 2026) и отзывает старые загрузчики – на обновлённых компьютерах старые загрузочные носители могут отвергаться, пока Secure Boot включён.",
     "**Windows 7 на чистом UEFI без CSM** часто зависает на «Запуск Windows» (нет поддержки legacy-видео). Включить CSM или взять WinPE от Windows 10/11 – он умеет всё, что старый, и больше.",
     "**BitLocker.** После изменения BCD на компьютере с BitLocker при следующем запуске Windows спросит ключ восстановления. Держать ключ под рукой или заранее приостановить защиту: `manage-bde -protectors -disable C:`.",
     "**Разрядность.** 64-битная UEFI-прошивка запускает только 64-битные загрузчики; 32-битный WinPE на ней не стартует.",
     "**Shift+F10 – это и дыра в безопасности.** Любой с физическим доступом и флешкой получает права SYSTEM к незашифрованному диску. Именно поэтому важны шифрование диска (BitLocker/LUKS) и пароль на прошивку – та же логика, что и для серверов Odoo."],
    "Альтернативный пункт загрузки с WinPE – это один .wim, один boot.sdi и около десятка команд bcdedit. Настроенный один раз, он избавляет от поездки с флешкой к каждому инциденту: выбрать пункт в меню или удалённо задать `/bootsequence`, починить, перезагрузиться в Windows. Главное – копия BCD до первого изменения, ramdiskoptions с boot.sdi и `winpe yes`: без них новый пункт меню выдаёт только код ошибки.",
    "Ссылки")


WINPE_POST["t"]["uk"] = _d(
    "Альтернативне завантаження Windows: WinPE з .wim через bcdedit і консоль Shift+F10",
    "Як додати в меню завантаження Windows другий пункт, який запускає систему відновлення (WinPE) з файлу .wim в оперативній пам'яті – без перевстановлення і без завантажувальної флешки щоразу. Де взяти командний рядок до запуску Windows (Shift+F10, WinRE), як знайти EFI-розділ, повна послідовність bcdedit разом із ramdiskoptions і boot.sdi, як перевірити, завантажитися один раз і відкотити.",
    "Іноді Windows не запускається – або її не можна запускати, поки працюєш з її диском: відновити образ, скопіювати дані з диска, що вмирає, видалити драйвер, що заважає, скинути пароль, перевірити систему офлайн. Для цього потрібна друга, незалежна система – WinPE, маленька Windows, на якій працюють інсталятор і середовище відновлення. Її можна щоразу вантажити з флешки, а можна покласти .wim на диск і додати до звичайного меню завантаження. У статті – другий спосіб, повністю з командного рядка.",
    r"Команди звірено з посібником Microsoft «Boot Windows PE from a UEFI-based hard disk» і довідкою bcdedit. У прикладі – WinPE на базі Windows 7 (win7pe.wim) на диску E: UEFI-комп'ютера; з WinPE від Windows 10/11 (boot.wim з ADK або з інсталяційного носія) кроки ті самі. Змінювати BCD безпечно, поки є резервна копія – це перший крок нижче.",
    ["Командний рядок до запуску Windows", "Знайти диски і зберегти копію BCD",
     "Додати пункт WinPE через bcdedit", "Перевірити, завантажитися один раз, відкотити", "BIOS/MBR замість UEFI",
     "Підводні камені", "Підсумок"],
    "Будь-який інсталятор Windows і будь-яке середовище відновлення – це WinPE, у якого за клавішею або пунктом меню схований командний рядок:",
    [r"**Shift+F10** відкриває cmd.exe в інсталяторі Windows і під час початкового налаштування (OOBE). Вона працює від SYSTEM – повний доступ до всіх дисків, без пароля.",
     r"У запрошенні – **X:\Sources**: X: – це RAM-диск, з якого працює WinPE. Розділ Windows тут зазвичай не C:, і літери можуть змінюватися після кожного перезавантаження.",
     "WinRE (середовище відновлення на самому диску Windows) дає ту саму консоль через «Усунення неполадок → Додаткові параметри → Командний рядок»; воно може спитати пароль локального адміністратора і ключ відновлення BitLocker."],
    "Перш ніж щось змінювати: з'ясувати, у якого розділу яка літера, де лежить сховище BCD, і зробити його копію.",
    [r"На **UEFI** сховище BCD – **\EFI\Microsoft\Boot\BCD** на системному EFI-розділі (FAT32, зазвичай 100–300 МБ, без літери). `mountvol S: /s` підключає його. На завантажувальній флешці (FAT32) тека EFI лежить просто в корені – це і є E:\efi\microsoft\boot\bcd з прикладу.",
     r"RAM-диску потрібен **boot.sdi** – невеликий файл-образ. Він є на будь-якому носії Windows/WinPE у \boot\boot.sdi (або \EFI\Microsoft\Boot\boot.sdi); якщо його немає поруч із .wim – скопіювати.",
     "`/export` робить повну копію сховища, `/import` її повертає. З цією копією нічого в наступних кроках не є незворотним.",
     "`/store` важливий: без нього bcdedit у WinPE змінює сховище, з якого завантажився сам WinPE, – флешку, а не диск."],
    "Ідея: скопіювати наявний пункт Windows і спрямувати копію на .wim замість розділу Windows. Повна послідовність – перші рядки зазвичай набирають вручну, решту найчастіше забувають:",
    [r"`/copy {default}` друкує новий GUID – на кожному комп'ютері він свій. Скопіювати його з виводу (у cmd: правий клік → «Позначити») або задати змінною, як вище.",
     r"**Без {ramdiskoptions} пункт не завантажиться** (помилка 0xc000000f або «немає boot.sdi»). Цей об'єкт каже завантажувачу, де лежить boot.sdi. У сховищі він один; якщо `/create` відповідає, що об'єкт уже є, – просто задати два значення.",
     r"`ramdisk=[E:]\sources\…` – bcdedit зберігає розділ, а не літеру E:. Яка літера була б у розділу під час завантаження, неважливо.",
     r"`winpe yes` і `detecthal yes` обов'язкові для WinPE; копія {default} до того ж успадковує `recoverysequence` та інші значення встановленої Windows – без посилання на відновлення пункт у разі помилки не стрибатиме в WinRE.",
     r"`displayorder` замінює весь список. Якщо є інші пункти (друга Windows, Linux через прошивку), свій краще додати через `/displayorder {GUID} /addlast`.",
     "`timeout 15` – меню чекає 15 секунд, потім запускає пункт за замовчуванням. З `timeout 0` меню не побачити ніколи."],
    "Перед перезавантаженням – подивитися на результат і переконатися, що в образі справді є завантажувач, на який вказує пункт:",
    [r"`/enum all` показує все, зокрема {ramdiskoptions}. Перевірити device, osdevice, path, winpe.",
     r"У WinPE на базі Windows 7 для UEFI є \windows\system32\winload.efi; у деяких образах лише winload.exe (BIOS). Якщо файлу з пункту в .wim немає, завантаження закінчиться помилкою 0xc000000f / 0xc0000225.",
     r"`/bootsequence` запускає WinPE один раз: зручно під час віддаленої роботи – після наступного перезавантаження комп'ютер знову піде у Windows, навіть якщо перед ним нікого немає.",
     "З Windows 8 меню завантаження графічне: вибір іншого пункту – це ще одне перезавантаження. `bootmenupolicy legacy` повертає старе текстове меню і F8."],
    "На старих комп'ютерах або в режимі CSM/Legacy (диск MBR) ті самі команди працюють із трьома відмінностями:",
    [r"Сховище – **\Boot\BCD** на активному розділі (часто «Зарезервовано системою» або сам розділ Windows), а не в \EFI.",
     r"Завантажувач – **winload.exe** замість winload.efi: `path \windows\system32\boot\winload.exe` для старих образів WinPE, `\windows\system32\winload.exe` для нових – який є, перевірити через dism.",
     "У якому режимі завантажено комп'ютер: `bcdedit /enum {current}` у працюючій Windows покаже winload.efi або winload.exe; у WinPE – `wpeutil UpdateBootInfo` і потім значення реєстру PEFirmwareType (1 = BIOS, 2 = UEFI)."],
    "Що зазвичай іде не так:",
    [r"**PowerShell і фігурні дужки.** У PowerShell `{default}` – це блок скрипта, потрібні лапки: `bcdedit /copy '{default}' /d Win7PE`. У cmd лапки не потрібні.",
     "**Secure Boot.** WinPE на базі Windows 7 не підтримує Secure Boot – вимкнути його в прошивці. Крім того, Microsoft замінює сертифікати Secure Boot 2011 року (спливають у 2026) і відкликає старі завантажувачі – на оновлених комп'ютерах старі завантажувальні носії можуть відхилятися, поки Secure Boot увімкнено.",
     "**Windows 7 на чистому UEFI без CSM** часто зависає на «Запуск Windows» (немає підтримки legacy-відео). Увімкнути CSM або взяти WinPE від Windows 10/11 – він уміє все, що старий, і більше.",
     "**BitLocker.** Після зміни BCD на комп'ютері з BitLocker під час наступного запуску Windows спитає ключ відновлення. Тримати ключ під рукою або заздалегідь призупинити захист: `manage-bde -protectors -disable C:`.",
     "**Розрядність.** 64-бітна UEFI-прошивка запускає лише 64-бітні завантажувачі; 32-бітний WinPE на ній не стартує.",
     "**Shift+F10 – це й діра в безпеці.** Будь-хто з фізичним доступом і флешкою отримує права SYSTEM до незашифрованого диска. Саме тому важливі шифрування диска (BitLocker/LUKS) і пароль на прошивку – та сама логіка, що й для серверів Odoo."],
    "Альтернативний пункт завантаження з WinPE – це один .wim, один boot.sdi і близько десятка команд bcdedit. Налаштований один раз, він позбавляє поїздки з флешкою до кожного інциденту: вибрати пункт у меню або віддалено задати `/bootsequence`, полагодити, перезавантажитися у Windows. Головне – копія BCD до першої зміни, ramdiskoptions з boot.sdi і `winpe yes`: без них новий пункт меню видає лише код помилки.",
    "Посилання")
