# Aura OS

Aura OS — это Debian (arm64, trixie) со своей оболочкой **Aura**: своя панель, своё меню приложений с поиском, своё приложение «Настройки» (звук, яркость, Wi-Fi, язык), своя тема и своя сессия на Wayland (labwc). Система собирается в образ диска одной командой. Есть два образа:

- **`aura-os-rpi5.img`** — для Raspberry Pi 5 (SD-карта, загрузка через загрузочную FAT-часть с фирменными файлами Pi);
- **`aura-os-qemu.img`** + ядро + initrd — для запуска в QEMU на обычном компьютере.

Стандартный рабочий стол Debian не ставится и ничего не переименовывает: Aura — отдельная сессия.

## Готовый образ (без своей Linux-машины)

Образы собирает GitHub Actions на `ubuntu-24.04` (workflow [`.github/workflows/build.yml`](.github/workflows/build.yml)) и выкладывает в релиз **[v0.3](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.3)**. Прямые ссылки на файлы не требуют входа в GitHub. GitHub не принимает в релиз файлы больше 2 ГБ, поэтому большие образы лежат частями по 1900 МиБ (`*.img.part00`, `*.img.part01`).

### Скачать и склеить образ для Raspberry Pi 5

```bash
base=https://github.com/yandeswind-cpu/aura-os/releases/download/v0.3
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
base=https://github.com/yandeswind-cpu/aura-os/releases/download/v0.3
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

Нужны `qemu-system-arm` (`sudo apt install qemu-system-arm`) и файл `tools/run-qemu.sh` из этого репозитория. Также есть запасной вариант: вкладка **Actions** → запуск «Build Aura OS images» → артефакт `aura-os-v0.3` (хранится 30 дней).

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

![Рабочий стол Aura в QEMU: панель задач и трей](docs/screenshots/qemu-boot.png)

![NetSurf, запущенный с панели задач](docs/screenshots/qemu-browser.png)

![Меню Aura в QEMU](docs/screenshots/qemu-menu.png)

![Настройки: Звук](docs/screenshots/settings-sound.png)

![Настройки: Яркость](docs/screenshots/settings-brightness.png)

![Настройки: Wi-Fi](docs/screenshots/settings-wifi.png)

![Настройки: Язык](docs/screenshots/settings-language.png)

![Настройки: Язык переключён на английский](docs/screenshots/settings-language-en.png)

Образ v0.3 скачан из релиза (части склеены, sha256 сошёлся), запущен в облачной среде без KVM: `qemu-system-aarch64` (TCG) 8.2, `-machine virt -cpu cortex-a72 -smp 2 -m 2048`, ядро `aura-os-qemu-vmlinuz`, initrd `aura-os-qemu-initrd.img`, диск `aura-os-qemu.img` как virtio-blk, `virtio-gpu-pci`, `-net none`. Загрузка до рабочего стола — около 4 минут (TCG без KVM). Проверено:

- **Панель задач.** Слева кнопка «Aura», затем пять закреплённых приложений со своими значками (NetSurf, PCManFM, foot, Mousepad, «Настройки»). Клик по значку запускает приложение: NetSurf открыл стартовую страницу (`qemu-browser.png`), foot — терминал, Mousepad — окно редактора, «Настройки» — окно настроек. Кнопки открытых окон появляются в панели, клик переключает на окно.
- **Свой список закреплённых.** Записал `~/.config/aura/pinned.conf` с двумя приложениями — панель перечитала файл без перезапуска и показала новый список; после удаления файла вернулись закреплённые по умолчанию.
- **Трей.** Иконки звука (приглушён: звуковой карты в QEMU нет), яркости, сети (нет сети), часы, шестерёнка, питание. Клик по иконке звука открыл «Настройки» на странице «Звук» (`settings-sound.png`), по иконке сети — на странице «Wi‑Fi» (`settings-wifi.png`), по иконке яркости — на странице «Яркость» (`settings-brightness.png`), по шестерёнке — «Настройки».
- **Настройки.** Все четыре страницы: Звук (сообщение «Звуковая карта не найдена»), Яркость (сообщение, что подсветка недоступна), Wi‑Fi (сообщение «Wi‑Fi‑адаптер не найден», кнопка «Обновить»), Язык. Переключение на English сразу меняет подписи панели, меню и настроек (`settings-language-en.png`), пишет `~/.config/aura/settings.json` и `/etc/default/locale`; возврат на русский работает так же.
- **Меню.** Открывается кнопкой «Aura», в сетке есть NetSurf Web Browser, Mousepad, PCManFM, «Настройки» (`qemu-menu.png`).
- **Исправленная по ходу проверки ошибка.** Mousepad, запущенный с панели или из меню, сразу закрывался с «GTK 2/3 symbols detected. Using GTK 2/3 and GTK 4 in the same process is not supported»: он наследовал `LD_PRELOAD=libgtk4-layer-shell.so.0`, который сессия задаёт для панели и меню. Теперь `apps.launch` запускает приложения без этого preload, и Mousepad открывается с панели.

В QEMU нет звуковой карты, подсветки и Wi‑Fi‑адаптера, поэтому реальные устройства там не проверить — только эти сообщения.

## Файлы релиза v0.3

Сборка от 2026-12-17 (панель задач с закреплёнными приложениями, трей, браузер NetSurf), workflow зелёный: https://github.com/yandeswind-cpu/aura-os/actions/runs/49979654789

| Файл | Размер | Что это |
|---|---|---|
| `aura-os-rpi5.img.part00`, `aura-os-rpi5.img.part01` | 1900.0 МиБ + 533.0 МиБ | образ для Raspberry Pi 5 (2551185408 байт) |
| `aura-os-qemu.img.part00`, `aura-os-qemu.img.part01` | 1900.0 МиБ + 405.0 МиБ | диск для QEMU (2416967680 байт) |
| `aura-os-qemu-vmlinuz`, `aura-os-qemu-initrd.img` | 36.0 МиБ, 35.5 МиБ | ядро и initrd для QEMU |
| `SHA256SUMS` | — | sha256 целых образов |
| `README.md` | — | этот файл |

Контрольные суммы целых (склеенных) образов:

```
e215116c938176e9c4fd80963dc214b6c3630143c44596914b4560f879b5c9f9  aura-os-qemu.img
32ade4c313cd0db4951c785dc472c8eabdea15776cd1ff05470d23fdff1ea20a  aura-os-rpi5.img
```

Прошлые релизы не перезаписывались: [v0.1](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.1), [v0.2](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.2).

Запасной вариант: артефакт `aura-os-v0.3` во вкладке Actions (хранится 30 дней).

## Что умеет оболочка Aura

**Панель** (`aura-panel`, верхняя полоса 40 px на слое Wayland layer-shell):

- слева кнопка меню (звёздочка + «Aura») открывает меню приложений;
- панель задач: закреплённые приложения (по умолчанию NetSurf, файловый менеджер PCManFM, терминал foot, редактор mousepad, «Настройки») — запускаются одним кликом, затем кнопки открытых окон (через `aura-toplevel`: клик — переключиться, средняя кнопка — закрыть);
- список закреплённых задаётся в файле: `/usr/share/aura/pinned.conf` (общий) или `~/.config/aura/pinned.conf` (свой, заменяет общий) — по одному имени `.desktop`-файла в строке, `#` — комментарий; панель перечитывает файл на лету;
- трей справа: иконки звука (зависит от громкости и mute), яркости, сети (Wi‑Fi / проводная / нет сети), батарея (если есть), часы (день недели, дата, время), шестерёнка «Настроек» и кнопка питания (выключить / перезагрузить);
- клик по иконке звука, яркости или сети открывает нужную страницу «Настроек» (`aura-settings --page sound|brightness|wifi|language`), часы и шестерёнка — «Настройки»;
- подписи панели (сеть, часы, подсказки, меню питания) — на языке из настроек, меняются на лету.

**Меню** (`aura-menu`, полноэкранное наложение):

- поле поиска и сетка приложений из XDG `.desktop`-файлов (4 колонки, иконки Adwaita, названия и подсказки на языке оболочки);
- пункт «Настройки» открывает окно настроек;
- поиск по названию, описанию, имени файла и категориям; слова через пробел — логическое И;
- клавиатура: печать — в поиск, ↑↓←→ и Tab — переход к сетке, Enter — запуск выбранного, Esc — закрыть;
- кнопки «Выключить» и «Перезагрузить»;
- повторный вызов (`aura-menu` или `Super`) закрывает открытое меню (Unix-сокет `\0aura-menu`).

**Настройки** (`aura-settings`, окно в стиле Aura, пункт «Настройки» в меню приложений, кнопка на часах и кнопка с шестерёнкой в панели, клавиши `Super+I`):

- **Звук** — ползунок громкости и выключатель звука через `wpctl` (PipeWire), `pactl` (PulseAudio) или `amixer` (ALSA) — что есть в системе; если звуковой карты нет, показывается сообщение;
- **Яркость** — ползунок подсветки из `/sys/class/backlight` (запись через `sudo -n /usr/bin/aura-set-brightness`); если подсветки нет (QEMU, внешний монитор), показывается сообщение, что яркость недоступна;
- **Wi-Fi** — список сетей и подключение через NetworkManager (`nmcli`), поле пароля для защищённых сетей, кнопка «Обновить»; если Wi-Fi-адаптера нет, показывается сообщение;
- **Язык** — русский, английский, немецкий, французский: меняет подписи панели, меню и настроек сразу (файл `~/.config/aura/settings.json`) и локаль системы (`/etc/default/locale`, `/etc/locale.conf` через `sudo -n /usr/bin/aura-set-locale`); новая локаль для программ применяется после повторного входа.

**Сессия и оформление**:

- `aura-session` запускает labwc; автозапуск — `getty@tty1` с автологином и `~/.profile`, autostart labwc поднимает `swaybg` (обои) и `aura-panel`;
- тема labwc `Aura` (`shell/theme/Aura/labwc`): тёмные сине-фиолетовые поверхности, фиолетовый акцент, подсветка кнопок, стрелки и кнопки окна — свои SVG;
- обои «полярное сияние» рисует скрипт `shell/wallpaper/make_wallpaper.py` (Pillow) при сборке образа — в репозитории нет больших картинок;
- горячие клавиши (labwc `rc.xml`): `Super` / `Super+Space` — меню, `Super+I` — настройки, `Super+Enter` — терминал, `Super+Q` — закрыть окно, `Super+←/→` — прикрепить к краю, `Super+↑` — развернуть, `Alt+Tab` — следующее окно, `Print` — скриншот в `~/Pictures/aura`;
- правый клик по рабочему столу — меню labwc с «Приложения Aura», терминалом, файлами, перезагрузкой и выключением.

Приложения в образе: `aura-settings` (настройки), `netsurf-gtk` (лёгкий браузер NetSurf), `foot` (терминал), `mousepad` (редактор), `pcmanfm` (файлы), `swaybg`, `grim` + `wl-clipboard` (скриншоты), `xwayland` (X11-приложения).

![Панель Aura](docs/screenshots/panel.jpg)

![Меню Aura](docs/screenshots/menu.jpg)

![Поиск в меню](docs/screenshots/menu-search.jpg)

Скриншоты из QEMU (`qemu-boot.png`, `qemu-browser.png`, `qemu-menu.png`, `settings-*.png`) сняты с настоящей загрузки образа v0.3 под labwc (Wayland layer-shell, 1280×800, TCG). Три старых скриншота (`panel.jpg`, `menu.jpg`, `menu-search.jpg`) сделаны из оболочки, запущенной вручную в Xvfb (без layer-shell — окна на весь экран).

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
| 02 | `stages/02-gui.sh` | `linux-image-arm64`, `raspi-firmware`, `firmware-brcm80211`, `alsa-utils`, labwc, swaybg, foot, mousepad, pcmanfm, netsurf-gtk, xwayland, GTK4 + PyGObject + gtk4-layer-shell, `adwaita-icon-theme` + `librsvg2-common` (SVG-иконки); копирует оболочку Aura, тему, конфиг labwc, помощники настроек; собирает `aura-toplevel` из C; генерирует обои; удаляет build-зависимости |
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
tools/test-shell.sh xvfb        # оба окна под Xvfb, скриншоты в out/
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
shell/aura/              оболочка на Python + GTK4: panel.py, pinned.py, menu.py, settings.py, settings_core.py, i18n.py, apps.py, common.py, style.css
shell/pinned.conf        закреплённые приложения панели задач по умолчанию
shell/desktop/           aura-settings.desktop — пункт «Настройки» в меню приложений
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
| Оболочка под Xvfb (GTK 4.14): панель, меню, поиск `mou` + Enter → запуск `mousepad`, повторный вызов закрывает меню, Esc | запуск из `shell/` под X11 | да |
| `aura-toplevel` | `gcc -Wall -Wextra` с protocol.c от `wayland-scanner` | да (собирается) |
| `stages/03-image.sh` | прогон на макетном корне: sfdisk, FAT32 (mtools), ext4 (`mkfs.ext4 -d`), dd | да |
| Генератор обоев | `python3 make_wallpaper.py out.png` | да |
| Пакеты и файлы (trixie: labwc, gtk4-layer-shell, raspi-firmware, bcm2712-rpi-5-b.dtb) | проверено по репозиториям пакетов | да |
| Полная сборка образов (`sudo bash ./build.sh all`) с нуля | GitHub Actions, ubuntu-24.04 + qemu-user-static: debootstrap, стадии 00–02 (rootfs ~1.3 ГиБ), оба образа, релиз v0.3 и артефакт `aura-os-v0.3` | да |
| Запуск готового образа v0.3 в QEMU (TCG, без KVM) | образ v0.3 из релиза: части склеены, sha256 сошёлся; `-machine virt -cpu cortex-a72 -m 2048`, virtio-gpu, без сети; загрузка ~4 мин до сессии Aura; панель с панелью задач и треем, меню, окно в теме Aura, кнопки окон в панели (`aura-toplevel`); скриншоты `qemu-boot.png`, `qemu-menu.png` | да |
| Панель задач и трей (v0.3) в QEMU | 5 закреплённых значков (NetSurf, PCManFM, foot, Mousepad, «Настройки»); клик по значку запускает приложение (NetSurf — `qemu-browser.png`, foot, Mousepad, «Настройки»); трей: звук, яркость, сеть, часы, шестерёнка, питание; клики по звуку/сети/яркости открывают «Настройки» на страницах Звук/Wi‑Fi/Яркость | да |
| Свой список закреплённых `~/.config/aura/pinned.conf` | запись файла в QEMU: панель перечитала список без перезапуска; удаление файла вернуло закреплённые по умолчанию | да |
| Запуск GTK 2/3-приложений с панели/из меню | в QEMU Mousepad падал из-за унаследованного `LD_PRELOAD=libgtk4-layer-shell.so.0`; после исправления `apps.launch` (запуск без layer-shell preload) Mousepad открывается с панели | да |
| Настройки в QEMU | окно открыто кнопкой-шестерёнкой, кликом по часам и пунктом меню; все 4 страницы; сообщения об отсутствии звуковой карты, подсветки и Wi‑Fi‑адаптера; переключение ru→en→ru: подписи панели/меню/окна меняются сразу, `settings.json` и `/etc/default/locale` (`en_US.UTF-8`) записаны; скриншоты `settings-*.png` | да |
| Логические тесты `settings_core` и `i18n` (без GTK) | фейковые `wpctl`/`amixer`, backlight, `nmcli`, локаль; `tools/test-shell.sh settings` | да |
| Звук, яркость, Wi‑Fi на реальном железе Raspberry Pi 5 | не проверялось (нет платы): нужны реальная звуковая карта/подсветка/Wi‑Fi‑адаптер и NetworkManager | нет |
| Запуск готового образа на Raspberry Pi 5 | не запускалось (нет платы) | нет |

## Лицензия

Лицензия пока не добавлена — выберите GPL-3.0 или MIT и добавьте файл `LICENSE`.
