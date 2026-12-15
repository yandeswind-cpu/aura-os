# Aura OS

Aura OS — это Debian (arm64, trixie) со своей оболочкой **Aura**: своя панель, своё меню приложений с поиском, своя тема и своя сессия на Wayland (labwc). Система собирается в образ диска одной командой. Есть два образа:

- **`aura-os-rpi5.img`** — для Raspberry Pi 5 (SD-карта, загрузка через загрузочную FAT-часть с фирменными файлами Pi);
- **`aura-os-qemu.img`** + ядро + initrd — для запуска в QEMU на обычном компьютере.

Стандартный рабочий стол Debian не ставится и ничего не переименовывает: Aura — отдельная сессия.

## Готовый образ (без своей Linux-машины)

Образы собирает GitHub Actions на `ubuntu-24.04` (workflow [`.github/workflows/build.yml`](.github/workflows/build.yml)) и выкладывает в релиз **[v0.1](https://github.com/yandeswind-cpu/aura-os/releases/tag/v0.1)**. Прямые ссылки на файлы не требуют входа в GitHub. GitHub не принимает в релиз файлы больше 2 ГБ, поэтому большие образы лежат частями по 1900 МиБ (`*.img.part00`, `*.img.part01`).

### Скачать и склеить образ для Raspberry Pi 5

```bash
base=https://github.com/yandeswind-cpu/aura-os/releases/download/v0.1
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
base=https://github.com/yandeswind-cpu/aura-os/releases/download/v0.1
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

Нужны `qemu-system-arm` (`sudo apt install qemu-system-arm`) и файл `tools/run-qemu.sh` из этого репозитория. Также есть запасной вариант: вкладка **Actions** → запуск «Build Aura OS images» → артефакт `aura-os-v0.1` (хранится 30 дней).

## Файлы релиза v0.1

Сборка от 2026-12-15, workflow зелёный: https://github.com/yandeswind-cpu/aura-os/actions/runs/49506311541

| Файл | Размер | Что это |
|---|---|---|
| `aura-os-rpi5.img.part00`, `aura-os-rpi5.img.part01` | 1900.0 МиБ + 469.0 МиБ | образ для Raspberry Pi 5 (2484076544 байт) |
| `aura-os-qemu.img.part00`, `aura-os-qemu.img.part01` | 1900.0 МиБ + 341.0 МиБ | диск для QEMU (2349858816 байт) |
| `aura-os-qemu-vmlinuz`, `aura-os-qemu-initrd.img` | 36.0 МиБ, 35.5 МиБ | ядро и initrd для QEMU |
| `SHA256SUMS` | — | sha256 целых образов |
| `README.md` | — | этот файл |

Контрольные суммы целых (склеенных) образов:

```
f9c4118468950caccb9a65f4909fa95a3373192d144ead3a56542a532ade2bdb  aura-os-qemu.img
cedcba149d677ba8f43c31e76ea129283d0b017164e5203cb32c17e07f6c480b  aura-os-rpi5.img
```

Запасной вариант: артефакт `aura-os-v0.1` во вкладке Actions (1073 МиБ, хранится до 2027-01-14).

## Что умеет оболочка Aura

**Панель** (`aura-panel`, верхняя полоса 40 px на слое Wayland layer-shell):

- кнопка меню (звёздочка + «Aura») открывает меню приложений;
- список открытых окон (через `aura-toplevel` и протокол wlr-foreign-toplevel-management, который поддерживает labwc): клик — переключиться на окно, средняя кнопка — закрыть;
- справа: сеть (Wi-Fi / Сеть / Нет сети), батарея (если есть), часы (день недели, дата, время), кнопка питания (выключить / перезагрузить).

**Меню** (`aura-menu`, полноэкранное наложение):

- поле поиска и сетка приложений из XDG `.desktop`-файлов (4 колонки, иконки Adwaita, русские названия, если они есть в `.desktop`);
- поиск по названию, описанию, имени файла и категориям; слова через пробел — логическое И;
- клавиатура: печать — в поиск, ↑↓←→ и Tab — переход к сетке, Enter — запуск выбранного, Esc — закрыть;
- кнопки «Выключить» и «Перезагрузить»;
- повторный вызов (`aura-menu` или `Super`) закрывает открытое меню (Unix-сокет `\0aura-menu`).

**Сессия и оформление**:

- `aura-session` запускает labwc; автозапуск — `getty@tty1` с автологином и `~/.profile`, autostart labwc поднимает `swaybg` (обои) и `aura-panel`;
- тема labwc `Aura` (`shell/theme/Aura/labwc`): тёмные сине-фиолетовые поверхности, фиолетовый акцент, подсветка кнопок, стрелки и кнопки окна — свои SVG;
- обои «полярное сияние» рисует скрипт `shell/wallpaper/make_wallpaper.py` (Pillow) при сборке образа — в репозитории нет больших картинок;
- горячие клавиши (labwc `rc.xml`): `Super` / `Super+Space` — меню, `Super+Enter` — терминал, `Super+Q` — закрыть окно, `Super+←/→` — прикрепить к краю, `Super+↑` — развернуть, `Alt+Tab` — следующее окно, `Print` — скриншот в `~/Pictures/aura`;
- правый клик по рабочему столу — меню labwc с «Приложения Aura», терминалом, файлами, перезагрузкой и выключением.

Приложения в образе: `foot` (терминал), `mousepad` (редактор), `pcmanfm` (файлы), `swaybg`, `grim` + `wl-clipboard` (скриншоты), `xwayland` (X11-приложения).

![Панель Aura](docs/screenshots/panel.jpg)

![Меню Aura](docs/screenshots/menu.jpg)

![Поиск в меню](docs/screenshots/menu-search.jpg)

Скриншоты сделаны из реальной оболочки, запущенной в Xvfb (без layer-shell — окна на весь экран).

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
| 02 | `stages/02-gui.sh` | `linux-image-arm64`, `raspi-firmware`, `firmware-brcm80211`, labwc, swaybg, foot, mousepad, pcmanfm, xwayland, GTK4 + PyGObject + gtk4-layer-shell; копирует оболочку Aura, тему, конфиг labwc; собирает `aura-toplevel` из C; генерирует обои; удаляет build-зависимости |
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
shell/aura/              оболочка на Python + GTK4: panel.py, menu.py, apps.py, common.py, style.css
shell/aura-toplevel/     C-мост «список окон labwc → панель» (wayland-scanner + gcc)
shell/labwc/             конфиг сессии: rc.xml, autostart, shutdown, environment, menu.xml
shell/session/           aura-session (запуск labwc)
shell/theme/Aura/labwc/  тема Aura: themerc + SVG кнопок окна
shell/wallpaper/         make_wallpaper.py — генератор обоев (Pillow)
docs/screenshots/        скриншоты оболочки (JPEG)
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
| Полная сборка образов (`sudo bash ./build.sh all`) с нуля | GitHub Actions, ubuntu-24.04 + qemu-user-static: debootstrap, стадии 00–02 (rootfs 1.2 ГиБ), оба образа, релиз v0.1 и артефакт | да |
| Запуск готового образа в QEMU и на Raspberry Pi 5 | не запускалось (в CI нет KVM и платы) | нет |

## Лицензия

Лицензия пока не добавлена — выберите GPL-3.0 или MIT и добавьте файл `LICENSE`.
