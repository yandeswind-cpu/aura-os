# Aura OS

Aura OS — это Debian (arm64, trixie) со своей оболочкой **Aura**: своя панель, своё меню приложений с поиском, свой файловый менеджер «Файлы», своё приложение «Настройки» (звук, яркость, Wi‑Fi, язык, положение панели), своя тема и своя сессия на Wayland (labwc). Система собирается в образ диска одной командой. Есть два образа:

- **`aura-os-rpi5.img`** — для Raspberry Pi 5 (SD-карта, загрузка через загрузочную FAT-часть с фирменными файлами Pi);
- **`aura-os-qemu.img`** + ядро + initrd — для запуска в QEMU на обычном компьютере.

Стандартный рабочий стол Debian не ставится и ничего не переименовывает: Aura — отдельная сессия.

## Готовый образ (без своей Linux-машины)

Образы собирает GitHub Actions на `ubuntu-24.04` (workflow [`.github/workflows/build.yml`](.github/workflows/build.yml)) и выкладывает в релиз **[v0.4](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.4)**. Прямые ссылки на файлы не требуют входа в GitHub. GitHub не принимает в релиз файлы больше 2 ГБ, поэтому большие образы лежат частями по 1900 МиБ (`*.img.part00`, `*.img.part01`).

### Скачать и склеить образ для Raspberry Pi 5

```bash
base=https://github.com/yandeswind-cpu/aura-os/releases/download/v0.4
curl -LO "$base/SHA256SUMS"
curl -LO "$base/aura-os-rpi5.img.part00"
curl -LO "$base/aura-os-rpi5.img.part01"
cat aura-os-rpi5.img.part* > aura-os-rpi5.img
# проверить контрольную сумму:
grep aura-os-rpi5.img SHA256SUMS | sha256sum -c -
```

Запись на SD-карту (вставить карту, `/dev/sdX` — её устройство, проверить через `lsblk`):

```bash
sudo dd if=aura-os-rpi5.img of=/dev/sdX bs=4M status=progress conv=fsync
```

Первый запуск: пользователь **aura**, пароль **aura** (меняется в `config/aura-os.conf`). После входа автоматически стартует сессия Aura.

### Запустить в QEMU

```bash
base=https://github.com/yandeswind-cpu/aura-os/releases/download/v0.4
curl -LO "$base/SHA256SUMS"
curl -LO "$base/aura-os-qemu.img.part00"
curl -LO "$base/aura-os-qemu.img.part01"
cat aura-os-qemu.img.part* > aura-os-qemu.img
curl -LO "$base/aura-os-qemu-vmlinuz"
curl -LO "$base/aura-os-qemu-initrd.img"
grep aura-os-qemu.img SHA256SUMS | sha256sum -c -

AURA_IMAGE=aura-os-qemu.img \
AURA_QEMU_KERNEL=aura-os-qemu-vmlinuz \
AURA_QEMU_INITRD=aura-os-qemu-initrd.img \
tools/run-qemu.sh
```

Нужны `qemu-system-arm` (`sudo apt install qemu-system-arm`) и файл `tools/run-qemu.sh` из этого репозитория. Также есть запасной вариант: вкладка **Actions** → запуск «Build Aura OS images» → артефакт `aura-os-v0.4` (хранится 30 дней).

### Запуск на Android (Limbo ARM / Limbo x86)

Те же три файла (`aura-os-qemu.img`, `aura-os-qemu-vmlinuz`, `aura-os-qemu-initrd.img`) запускаются в приложении Limbo ARM (эмулятор QEMU для Android):

1. Скопируйте файлы на телефон в одну папку. Скачанные части склеивать лучше на ПК (`cat ... > aura-os-qemu.img`), на телефоне — любым архиватором или `cat` в Termux; отдельно ядро и initrd уже целые.
2. В Limbo ARM → **New VM**:
   - Machine: **virt**; CPU: **cortex-a72**; ядра: 2; RAM: **2048 МБ**;
   - Graphics / GPU: **virtio** (программный рендеринг включён — на `dummy-virt` оболочка сама ставит `WLR_RENDERER=pixman`);
   - Kernel: `aura-os-qemu-vmlinuz`; Initrd: `aura-os-qemu-initrd.img`;
   - Command line (Append): `root=LABEL=aura-root rw rootwait console=ttyAMA0 loglevel=3`;
   - Disk: `aura-os-qemu.img` (raw, virtio-blk); сеть можно отключить; звук не нужен.
3. Запустите VM и подождите 3–10 минут (на телефоне без KVM медленно). Появится рабочий стол Aura: панель сверху, обои; меню открывается кнопкой «Aura» или `Super`.

## Проверка в QEMU (сделано)

Рабочий стол Aura 0.4: панель сверху, закреплённые приложения и трей (по умолчанию):

![Рабочий стол Aura в QEMU: панель задач и трей](docs/screenshots/qemu-boot.png)

Файловый менеджер «Файлы» (`aura-files`) в стиле Aura:

![Файлы: домашняя папка](docs/screenshots/qemu-files.png)

Текст открывается в Mousepad:

![Файлы: текст открыт в Mousepad](docs/screenshots/qemu-files-mousepad.png)

Картинка открывается во встроенном просмотрщике:

![Файлы: просмотр изображения](docs/screenshots/qemu-files-image.png)

Меню приложений (открыто кнопкой «Aura» на панели слева; PCManFM заменён на «Файлы»):

![Меню Aura в QEMU](docs/screenshots/qemu-menu.png)

«Настройки» → «Панель»:

![Настройки: Панель](docs/screenshots/settings-panel.png)

Панель внизу, слева и справа (перестраивается сразу, с закреплёнными, треем и кнопками окон):

![Панель внизу](docs/screenshots/qemu-panel-bottom.png)

![Панель слева](docs/screenshots/qemu-panel-left.png)

![Панель справа](docs/screenshots/qemu-panel-right.png)

Остальные страницы «Настроек» в v0.4:

![Настройки: Звук](docs/screenshots/settings-sound.png)

![Настройки: Яркость](docs/screenshots/settings-brightness.png)

![Настройки: Wi‑Fi](docs/screenshots/settings-wifi.png)

![Настройки: Язык](docs/screenshots/settings-language.png)

Образ v0.4 скачан из релиза (части склеены, sha256 сошёлся), запущен в облачной среде без KVM: `qemu-system-aarch64` (TCG) 8.2, `-machine virt -cpu cortex-a72 -smp 2 -m 2048`, ядро `aura-os-qemu-vmlinuz`, initrd `aura-os-qemu-initrd.img`, диск `aura-os-qemu.img` как virtio-blk, `virtio-gpu-pci`, `-net none`, USB-планшет и USB-клавиатура. Загрузка до рабочего стола — около 4–5 минут (TCG без KVM). Проверено:

- **Файлы (`aura-files`).** Открываются с панели задач, из меню и по `Super` → поиск. Показана домашняя папка (`qemu-files.png`), вход в папку `Docs` и возврат кнопкой «Назад», открытие `readme.txt` в Mousepad (`qemu-files-mousepad.png`), открытие `aura-demo.png` во встроенном просмотрщике (`qemu-files-image.png`), создание папки `QaFolder` через диалог «Новая папка», копирование `Notes.txt` в `QaFolder` кнопками «Копировать» → «Вставить» (статус «Скопировано: Notes.txt», в папке 1 элемент), удаление копии через диалог подтверждения («Папка пуста», «Удалено: Notes.txt»), перемещение `Notes.txt` в `QaFolder` кнопками «Переместить» → «Вставить» (статус «Перемещено: Notes.txt»). PCManFM в образе и меню больше нет.
- **Выбор положения панели.** «Настройки» → «Панель»: пункты «Вверху», «Внизу», «Слева», «Справа». Клик по «Внизу» сразу перестроил панель в нижнюю горизонтальную (`qemu-panel-bottom.png`), по «Слева» — в вертикальную слева (`qemu-panel-left.png`), по «Справа» — в вертикальную справа (`qemu-panel-right.png`); каждый раз в «Настройках» показывается «Панель перемещена: …» и галочка на выбранном пункте. В левом положении кнопка-звёздочка открыла меню приложений (`qemu-menu.png`), в правом клик по закреплённому значку «Файлы» открыл новое окно «Файлы»; панель внизу и справа сохранила закреплённые приложения, кнопки открытых окон и трей (звук, яркость, сеть, часы, настройки, питание).
- **Сохранение выбора.** После выбора «Справа» образ был перезагружен заново (новый запуск QEMU): панель сразу появилась справа, с закреплёнными приложениями и треем (`qemu-panel-right.png`). Выбор хранится в `~/.config/aura/settings.json` (`"panel_position": "right"`) и не сбрасывает язык.
- **Остальные страницы «Настроек»** (`settings-sound.png`, `settings-brightness.png`, `settings-wifi.png`, `settings-language.png`): сообщения «Звуковая карта не найдена», «Яркость недоступна…», «Wi‑Fi‑адаптер не найден», список языков (русский, английский, немецкий, французский) с текущей локалью `ru_RU.UTF-8`.
- **Меню.** Открывается кнопкой «Aura», в сетке Foot, Mousepad, NetSurf, «Настройки» и «Файлы»; поиск по слову `files` находит «Файлы».

В QEMU нет звуковой карты, подсветки и Wi‑Fi‑адаптера, поэтому реальные устройства там не проверить — только эти сообщения.

## Файлы релиза v0.4

Сборка от 2026-12-18 (Aura Files, положение панели, v0.4), workflow зелёный: https://github.com/yandeswind-cpu/aura-os/actions/runs/50228298661

| Файл | Размер | Что это |
|---|---|---|
| `aura-os-rpi5.img.part00`, `aura-os-rpi5.img.part01` | 1900.0 МиБ + 469.0 МиБ | образ для Raspberry Pi 5 (2484076544 байт) |
| `aura-os-qemu.img.part00`, `aura-os-qemu.img.part01` | 1900.0 МиБ + 341.0 МиБ | диск для QEMU (2349858816 байт) |
| `aura-os-qemu-vmlinuz`, `aura-os-qemu-initrd.img` | 36.0 МиБ, 35.5 МиБ | ядро и initrd для QEMU |
| `SHA256SUMS` | — | sha256 целых образов |
| `README.md` | — | этот файл |

Контрольные суммы целых (склеенных) образов:

```
2a3ac15cd996f6558f8771aa6e6913dfe8ad756b7ce9b49e66be90704c653482  aura-os-qemu.img
571c453ec7c2f788f68ee801d9d6a5643710e70179c9eb9af11c31b0fca9245e  aura-os-rpi5.img
```

Прошлые релизы не перезаписывались: [v0.1](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.1), [v0.2](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.2), [v0.3](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.3).

Запасной вариант: артефакт `aura-os-v0.4` во вкладке Actions (хранится 30 дней).

## Что нового в 0.4

- **Свой файловый менеджер «Файлы»** (`aura-files`, `shell/aura/files.py` и `files_core.py`) вместо PCManFM: окно в стиле Aura со списком папок и файлов, кнопки «Назад», «Вверх», «Домой», поле пути, вход в папку и возврат, открытие текста в Mousepad, картинок во встроенном просмотрщике, создание папки, копирование, перемещение и удаление с подтверждением. Закреплён на панели и есть в меню (`.desktop` — `aura-files.desktop`). Горячие клавиши: `Ctrl+C` / `Ctrl+X` / `Ctrl+V`, `Ctrl+Shift+N`, `Delete`, `Alt+←`, `Backspace`. Вся файловая логика вынесена в `files_core.py` (без GTK) и покрыта юнит-тестами.
- **Положение панели задач.** В «Настройках» появилась страница «Панель»: «Вверху», «Внизу», «Слева», «Справа». Панель перестраивается сразу (горизонтальная ↔ вертикальная, меняются якоря layer-shell через `layer_reanchor`, часы показывают короткое время на вертикальной панели), закреплённые приложения, кнопки окон, трей и кнопка меню работают в любом положении. Выбор хранится в `~/.config/aura/settings.json` в поле `panel_position` рядом с языком.
- Версия системы — 0.4.0 (`config/aura-os.conf`, `build.sh`, `shell/aura/__init__.py`).

## Что умеет оболочка Aura

**Панель** (`aura-panel`, слой Wayland layer-shell; положение — сверху, снизу, слева или справа):

- кнопка меню (звёздочка + «Aura» на горизонтальной панели, только звёздочка на вертикальной) открывает меню приложений;
- панель задач: закреплённые приложения (по умолчанию NetSurf, «Файлы», терминал foot, редактор Mousepad, «Настройки») — запускаются одним кликом, затем кнопки открытых окон (через `aura-toplevel`: клик — переключиться, средняя кнопка — закрыть);
- список закреплённых задаётся в файле: `/usr/share/aura/pinned.conf` (общий) или `~/.config/aura/pinned.conf` (свой, заменяет общий) — по одному имени `.desktop`-файла в строке, `#` — комментарий; панель перечитывает файл на лету;
- трей: иконки звука (зависит от громкости и mute), яркости, сети (Wi‑Fi / проводная / нет сети), батарея (если есть), часы (день недели, дата, время; на вертикальной панели — `ЧЧ:ММ`), шестерёнка «Настроек» и кнопка питания (выключить / перезагрузить);
- клик по иконке звука, яркости или сети открывает нужную страницу «Настроек» (`aura-settings --page sound|brightness|wifi|language|panel`), часы и шестерёнка — «Настройки»;
- подписи панели (сеть, часы, подсказки, меню питания) — на языке из настроек, меняются на лету; положение панели тоже перечитывается на лету из `~/.config/aura/settings.json`.

**Файлы** (`aura-files`, окно GTK4 в стиле Aura):

- список папок и файлов с иконками, типами и размерами (папки сортируются первыми); поле пути для перехода; кнопки «Назад», «Вверх», «Домой», «Новая папка», «Копировать», «Переместить», «Вставить», «Удалить»;
- клик по папке — вход, «Назад» — возврат по истории, «Вверх» — на уровень выше, «Домой» — в `~`; двойной клик или Enter — открыть;
- текст открывается в Mousepad, изображения — во встроенном просмотрщике (закрывается по Esc), остальные файлы — через `xdg-open`, если он есть;
- создание папки с проверкой имени (`Ctrl+Shift+N`), копирование и перемещение с буфером (`Ctrl+C`, `Ctrl+X`, `Ctrl+V`), удаление с диалогом подтверждения (`Delete`); при конфликте имён или ошибке файловой системы показывается понятное сообщение на языке оболочки;
- подписи на русском, английском, немецком и французском (`i18n.py`).

**Меню** (`aura-menu`, полноэкранное наложение):

- поле поиска и сетка приложений из XDG `.desktop`-файлов (иконки Adwaita, названия и подсказки на языке оболочки);
- пункт «Настройки» открывает окно настроек;
- поиск по названию, описанию, имени файла и категориям; слова через пробел — логическое И;
- клавиатура: печать — в поиск, ↑↓←→ и Tab — переход к сетке, Enter — запуск выбранного, Esc — закрыть;
- кнопки «Выключить» и «Перезагрузить»;
- повторный вызов (`aura-menu` или `Super`) закрывает открытое меню (Unix-сокет `\0aura-menu`).

**Настройки** (`aura-settings`, окно в стиле Aura, пункт «Настройки» в меню приложений, кнопка на часах и кнопка с шестерёнкой в панели, клавиши `Super+I`):

- **Звук** — ползунок громкости и выключатель звука через `wpctl` (PipeWire), `pactl` (PulseAudio) или `amixer` (ALSA) — что есть в системе; если звуковой карты нет, показывается сообщение;
- **Яркость** — ползунок подсветки из `/sys/class/backlight` (запись через `sudo -n /usr/bin/aura-set-brightness`); если подсветки нет (QEMU, внешний монитор), показывается сообщение, что яркость недоступна;
- **Wi‑Fi** — список сетей и подключение через NetworkManager (`nmcli`), поле пароля для защищённых сетей, кнопка «Обновить»; если Wi‑Fi‑адаптера нет, показывается сообщение;
- **Язык** — русский, английский, немецкий, французский: меняет подписи панели, меню, «Файлов» и настроек сразу (файл `~/.config/aura/settings.json`) и локаль системы (`/etc/default/locale`, `/etc/locale.conf` через `sudo -n /usr/bin/aura-set-locale`); новая локаль для программ применяется после повторного входа;
- **Панель** — выбор края экрана для панели задач: «Вверху», «Внизу», «Слева», «Справа». Выбор применяется сразу и сохраняется в `~/.config/aura/settings.json` (`panel_position`), после перезапуска панели или сеанса панель встаёт на выбранный край.

**Сессия и оформление**:

- `aura-session` запускает labwc; автозапуск — `getty@tty1` с автологином и `~/.profile`, autostart labwc поднимает `swaybg` (обои) и `aura-panel`;
- тема labwc `Aura` (`shell/theme/Aura/labwc`): тёмные сине-фиолетовые поверхности, фиолетовый акцент, подсветка кнопок, стрелки и кнопки окна — свои SVG;
- обои «полярное сияние» рисует скрипт `shell/wallpaper/make_wallpaper.py` (Pillow) при сборке образа — в репозитории нет больших картинок;
- горячие клавиши (labwc `rc.xml`): `Super` / `Super+Space` — меню, `Super+I` — настройки, `Super+Enter` — терминал, `Super+Q` — закрыть окно, `Super+←/→` — прикрепить к краю, `Super+↑` — развернуть, `Alt+Tab` — следующее окно, `Print` — скриншот в `~/Pictures/aura`;
- правый клик по рабочему столу — меню labwc с «Приложения Aura», терминалом, файлами, перезагрузкой и выключением.

Приложения в образе: `aura-files` (файлы), `aura-settings` (настройки), `netsurf-gtk` (лёгкий браузер NetSurf), `foot` (терминал), `mousepad` (редактор), `swaybg`, `grim` + `wl-clipboard` (скриншоты), `xwayland` (X11-приложения). PCManFM в образ больше не ставится.

## Сборка самому

Нужна Linux-машина (x86_64 или arm64) с root (sudo).

```bash
sudo apt install debootstrap qemu-user-static dosfstools mtools fdisk util-linux e2fsprogs
sudo ./build.sh all              # оба образа: build/out/aura-os-qemu.img и build/out/aura-os-rpi5.img
sudo ./build.sh rpi5             # только Raspberry Pi 5
sudo ./build.sh qemu             # только QEMU (быстрее)
sudo ./build.sh qemu --reuse-rootfs   # переиспользовать build/rootfs
```

Всё в одном месте — в [`config/aura-os.conf`](config/aura-os.conf): имя пользователя и пароль, имя системы, версия, hostname, часовой пояс, Debian suite/зеркала, размеры образа, память/CPU для QEMU. Можно перекрыть на один запуск: `AURA_USER=dev AURA_PASSWORD=secret sudo -E ./build.sh all`.

Как идёт сборка:

| Этап | Скрипт | Что делает |
|---|---|---|
| 00 | `stages/00-base.sh` | `debootstrap --arch=arm64 --foreign trixie` + второй этап под `qemu-user-static` |
| 01 | `stages/01-system.sh` | apt-репозитории, базовые пакеты (systemd, dbus, NetworkManager, sudo, curl…), имя машины, часовой пояс, пользователь и группы, sudoers, автологин на tty1, `~/.profile` |
| 02 | `stages/02-gui.sh` | `linux-image-arm64`, `raspi-firmware`, `firmware-brcm80211`, `alsa-utils`, labwc, swaybg, foot, mousepad, netsurf-gtk, xwayland, GTK4 + PyGObject + gtk4-layer-shell, `adwaita-icon-theme` + `librsvg2-common` (SVG-иконки); копирует оболочку Aura (включая `aura-files`), тему, конфиг labwc, помощники настроек; собирает `aura-toplevel` из C; генерирует обои; удаляет build-зависимости |
| 03 | `stages/03-image.sh` | qemu: ext4-образ (`mkfs.ext4 -d`) + таблица разделов через `sfdisk` и `dd`; rpi5: FAT32-раздел `AURA-BOOT` 128 МиБ (`mkfs.vfat` + `mcopy`: `start4.elf`, `fixup4.dat`, `bootcode.bin`, `kernel8.img`, `initrd.img`, `bcm2712-rpi-5-b.dtb`, `config.txt`, `cmdline.txt`) + ext4 `aura-root` |

Loop-монтирование не нужно. Требуется `e2fsprogs` ≥ 1.47 (`mkfs.ext4 -d`).

### Проверка оболочки без сборки образа

Оболочку можно запустить прямо из `shell/` на обычном Linux с Wayland (или X11 / Xvfb):

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 \
    libgtk4-layer-shell0 gir1.2-gtk4layershell-1.0 adwaita-icon-theme \
    fonts-inter fonts-dejavu-core
tools/test-shell.sh panel       # панель (на Wayland — layer-shell, на X11 — окно)
tools/test-shell.sh menu        # меню
tools/test-shell.sh settings    # настройки
tools/test-shell.sh files       # файловый менеджер «Файлы»
tools/test-shell.sh xvfb        # панель и файлы под Xvfb, скриншоты в out/
```

## Структура репозитория

```
build.sh                 единая точка сборки (qemu / rpi5 / all)
config/aura-os.conf      все настройки: пользователь, пароль, система, размеры
lib/common.sh            общие функции: проверки, chroot, логи
stages/00-base.sh        debootstrap
stages/01-system.sh      базовая настройка системы
stages/02-gui.sh         графический стек и оболочка Aura
stages/03-image.sh       образы диска (QEMU и Raspberry Pi 5)
files/boot/rpi5/         config.txt и cmdline.txt для Pi 5
tools/run-qemu.sh        запуск образа QEMU
tools/test-shell.sh      запуск оболочки без образа
shell/aura/              оболочка на Python + GTK4: panel.py, pinned.py, menu.py,
                         files.py, files_core.py, settings.py, settings_core.py,
                         i18n.py, apps.py, common.py, style.css
shell/pinned.conf        закреплённые приложения панели задач по умолчанию
shell/desktop/           aura-settings.desktop, aura-files.desktop — пункты меню приложений
shell/helpers/           aura-set-brightness и aura-set-locale — root-помощники для настроек
shell/aura-toplevel/     C-мост «список окон labwc → панель» (wayland-scanner + gcc)
shell/labwc/             конфиг сессии: rc.xml, autostart, shutdown, environment, menu.xml
shell/session/           aura-session (запуск labwc)
shell/theme/Aura/labwc/  тема Aura: themerc + SVG кнопок окна
shell/wallpaper/         make_wallpaper.py — генератор обоев (Pillow)
docs/screenshots/        скриншоты оболочки и рабочего стола из QEMU (PNG/JPEG)
.github/workflows/       сборка образов в GitHub Actions
```

## Что проверено

| Что | Как проверено | Статус |
|---|---|---|
| Синтаксис всех shell-скриптов, Python-модулей, XML labwc | `bash -n`, `py_compile`, разбор XML | да |
| Логика `files_core.py` и `i18n.py` (без GTK) | юнит-тесты: сортировка, типы файлов, создание/копирование/перемещение/удаление, конфликты имён, symlink, все ключи i18n на 4 языках, `panel_position` сохраняется вместе с языком | да |
| «Файлы» и «Настройки» под Xvfb (GTK 4.14) | окно в стиле Aura, диалог новой папки, создание `TestDir`, копирование и перемещение кнопками UI (подтверждено на файловой системе), просмотр картинки, открытие текста в Mousepad, диалог удаления; страница «Панель» и запись `panel_position` в `settings.json` | да |
| Панель под X11 (без layer-shell) | вертикальная слева, перестройка на лету в bottom/right без ошибок | да |
| Оболочка под Xvfb: панель, меню, поиск, запуск приложений, Esc | запуск из `shell/` под X11 | да |
| `aura-toplevel` | `gcc -Wall -Wextra` с protocol.c от `wayland-scanner` | да (собирается) |
| `stages/03-image.sh` | прогон на макетном корне: sfdisk, FAT32 (mtools), ext4 (`mkfs.ext4 -d`), dd | да |
| Генератор обоев | `python3 make_wallpaper.py out.png` | да |
| Пакеты и файлы (trixie: labwc, gtk4-layer-shell, raspi-firmware, bcm2712-rpi-5-b.dtb) | проверено по репозиториям пакетов | да |
| Полная сборка образов (`sudo bash ./build.sh all`) с нуля | GitHub Actions, ubuntu-24.04 + qemu-user-static: debootstrap, стадии 00–02, оба образа, релиз v0.4 и артефакт `aura-os-v0.4` | да |
| Запуск готового образа v0.4 в QEMU (TCG, без KVM) | образ v0.4 из релиза: части склеены, sha256 сошёлся; `-machine virt -cpu cortex-a72 -m 2048`, virtio-gpu, без сети; загрузка ~4–5 мин до сессии Aura; панель с закреплёнными и треем, меню, окна в теме Aura (`qemu-boot.png`, `qemu-menu.png`) | да |
| Файловый менеджер «Файлы» в QEMU | запуск с панели и из меню; вход в `Docs`, «Назад», открытие `readme.txt` в Mousepad, картинки во встроенном просмотрщике; создание `QaFolder`, копирование `Notes.txt` в `QaFolder`, удаление с подтверждением, перемещение `Notes.txt`; скриншоты `qemu-files*.png` | да |
| Положение панели в QEMU | «Настройки» → «Панель»: «Внизу», «Слева», «Справа» — панель перестраивается сразу; в левом положении меню открывается кнопкой-звёздочкой, в правом закреплённый значок «Файлы» открывает окно; трей, кнопки окон и подписи на месте; скриншоты `settings-panel.png`, `qemu-panel-bottom/left/right.png` | да |
| Сохранение положения панели | после выбора «Справа» образ перезагружен заново: панель сразу справа с закреплёнными и треем; `~/.config/aura/settings.json` содержит `"panel_position": "right"` | да |
| Настройки в QEMU | все 5 страниц: сообщения об отсутствии звуковой карты, подсветки и Wi‑Fi‑адаптера; список языков и текущая локаль; скриншоты `settings-*.png` | да |
| Звук, яркость, Wi‑Fi на реальном железе Raspberry Pi 5 | не проверялось (нет платы): нужны реальная звуковая карта/подсветка/Wi‑Fi‑адаптер и NetworkManager | нет |
| Запуск готового образа на Raspberry Pi 5 | не запускалось (нет платы) | нет |

## Лицензия

Лицензия пока не добавлена — выберите GPL-3.0 или MIT и добавьте файл `LICENSE`.
