[English](README.md) · **Polski**

# Ekran Ryujin III i naprawa ciemnych diod

## Ekran
Cztery strony z odczytami na żywo na wyświetlaczu ROG Ryujin III Extreme: procesor, karta graficzna, pamięć, dyski i sieć. Napisy na ekranie są po polsku.

Ekran odświeża się 8 razy na sekundę (wcześniej raz na sekundę), a wskaźniki płynnie dochodzą do nowych wartości. To praktyczna granica: przesłanie jednej klatki trwa ok. 115 ms.

Kafelek „Tryb” na stronie procesora pokazuje `gry` (działa GameMode), `wydajność`, `zrównoważony` lub `oszczędny`, zamiast surowej nazwy regulatora: przy `amd-pstate-epp` napis `powersave` nie oznacza przyhamowanego procesora.

Strony zmieniają się co 7 s. Program korzysta z hidraw, więc nie odpina sterownika `rog_ryujin` i CoolerControl nadal widzi czujniki chłodzenia.

| | |
|---|---|
| ![CPU](docs/page1.png) | ![GPU](docs/page2.png) |
| ![Memory](docs/page3.png) | ![Disks](docs/page4.png) |

*Sieć, partycje i procesy na obrazkach to dane przykładowe.*

Korzysta z [ryujin-screen](https://github.com/whereareiam/ryujin-screen) autorstwa whereareiam (MIT), które komunikuje się z chłodzeniem.
```sh
git clone https://github.com/whereareiam/ryujin-screen
python3 -m venv ~/.local/share/ryujin-screen
~/.local/share/ryujin-screen/bin/pip install ./ryujin-screen
./install.sh screen
```

## Ciemne diody
**Objaw:** w Linuksie diody płyty głównej i chłodzenia nie świecą, choć komendy kolorów zgłaszają sukces (w Windows świecą). RAM, karta graficzna i NZXT działają.

**Naprawa:**
```sh
./install.sh led
systemctl --user start rgb-colors
```
Usługa przełącza kontroler Aura (`0b05:19af`) w tryb Gen1, ustawia pozostałe urządzenia przez OpenRGB, a na końcu włącza wyjścia kontrolera i ustawia stały kolor na złączach płyty (`aura_static.py`, pakiety jak w [liquidctl](https://github.com/liquidctl/liquidctl)). Nie potrzeba hasła ani reguły udev poza dostępem, który ma już OpenRGB. Kolor jest w `~/.config/rgb/color` (RRGGBB).

Na komputerze poniżej diody zaświeciły się po włączeniu wyjść i ustawieniu stałego koloru. Działanie po restarcie nie jest jeszcze potwierdzone. Wcześniejsza wersja tego repozytorium resetowała kontroler przez USB; to nie rozwiązało problemu i zostało usunięte. Jeśli ją instalowałeś, usuń `/etc/udev/rules.d/72-aura-reset.rules`.

## Najlepiej działa na
Skrypty LED są napisane pod ten konkretny zestaw: płytę ASUS ROG STRIX z trzema złączami ARGB. Na innych płytach najpierw sprawdź nazwy urządzeń i strefy w `colors.py`.

Linuksie z systemd, z ROG Ryujin III Extreme i płytą ASUS z kontrolerem USB Aura.

## Na czym testuję
- Fedora 45, Hyprland 0.57.2, quickshell-git 0.3.2, [end4-pC](https://github.com/pctrade/end4-pC)
- AMD Ryzen 7 9800X3D, Radeon RX 7900 XT/XTX, ASUS ROG STRIX X870-A GAMING WIFI
- ROG Ryujin III Extreme, OpenRGB 1.0rc2

## Licencja
MIT.
