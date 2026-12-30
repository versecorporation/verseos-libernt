# Встановлення CompuVerse

> [English](../../INSTALL.md) | [中文](../zh-CN/INSTALL.md) | [Français](../fr-FR/INSTALL.md) | [Español](../es-ES/INSTALL.md) | [日本語](../ja-JP/INSTALL.md) | [العربية](../ar-MA/INSTALL.md) | **Українська**

## Збирання образів

Налаштуйте середовище збирання та зконфігуруйте збірку, як описано в розділі [Збирання CompuVerse власноруч](README.md#збирання-libernt-власноруч). Потім зберіть необхідний образ із вихідної папки, наприклад `output-Clang-amd64-debug`:

| Команда | Створює | Призначення |
|---|---|---|
| `ninja liberntiso` | `CompuVerse.iso` | Запуск CompuVerse з образу CD або запуск встановлення CompuVerse Setup з нього для встановлення CompuVerse на диск. |
| `ninja liberntimg` | `CompuVerse.img` | Завантаження диска з уже встановленою CompuVerse. Завантажується через UEFI або BIOS. |
| `ninja liberntvhd` | `CompuVerse.vhd`, `CompuVerse.vhdx` | Використання того ж попередньо встановленого диска у віртуальних машинах: VHD у VirtualBox та Hyper-V Generation 1, VHDX у Hyper-V Generation 2 (який не підтримує диски VHD). |

Кожна ціль спочатку збирає все необхідне, і файли записуються у вихідну папку.

## Встановлення з інсталяційного CD

Завантажте `CompuVerse.iso` у віртуальній машині або на комп'ютері та дотримуйтесь інструкцій CompuVerse Setup. Програма встановлення відображає диски так само, як і програма встановлення Windows, і дозволяє створювати, видаляти, форматувати, зменшувати та розширювати розділи. Вона встановлює CompuVerse на NTFS і створює необхідний системний розділ EFI.

## Використання попередньо встановленого диска

`CompuVerse.img` не потребує встановлення. Запустіть його у віртуальній машині, наприклад QEMU, або запишіть на USB-накопичувач чи карту SD і завантажте з нього комп'ютер. Використовуйте `CompuVerse.vhd` для віртуальних машин, які підтримують диски VHD, та `CompuVerse.vhdx` для віртуальних машин Hyper-V Generation 2 з вимкненим Secure Boot.

Попередньо встановлений диск також містить інсталятор CompuVerse Setup. Запустіть `C:\<architecture>\libernt.exe`, наприклад `C:\arm64\libernt.exe`, щоб встановити CompuVerse на інший диск із запущеної системи.

## Допомога

Якщо щось піде не так, повідомте про це в [Issues](https://github.com/CompuVerse/CompuVerse/issues), зазначивши архітектуру, тип збірки, коміт, з якого збирали, та кроки для відтворення проблеми. Посібники та нотатки можна знайти у [Wiki](https://libernt.com/wiki/), а також ви можете запитати команду в [Discord](https://discord.gg/ETvp4kxHDZ) або [Matrix](https://matrix.to/#/#libernt:matrix.org).
