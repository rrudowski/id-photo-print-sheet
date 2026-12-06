# Print Sheet – GIMP 3 plug-in / Arkusz do druku – wtyczka do GIMP 3

Version / wersja: 1.01

[English](#english) · [Polski](#polski)

## English

**Print Sheet** crops and arranges a portrait photo for printing: the chosen photo
size (e.g. 35x45 mm or 2x2 in) is repeated as many times as fit on standard photo
paper (e.g. 10x15 cm, 4x6 in, A4). Selected countries / documents have a head
outline traced from the official example (Poland 35x45, USA 2x2 in), chosen in the
**Template** list.

[![The plug-in's dialog](images/id-photo-print-sheet-gimp-plugin-small.jpg)](images/id-photo-print-sheet-gimp-plugin.jpg)

### Installation

You need **GIMP 3** (it already contains Python; nothing else to install).

1. Download `id-photo-print-sheet-gimp-<version>.zip`.
2. Find GIMP's plug-ins folder: in GIMP open **Edit > Preferences > Folders > Plug-ins**.
   Usually (3.0 may be 3.2 etc., following your GIMP version):

   | System | Plug-ins folder |
   |---|---|
   | Windows | `%APPDATA%\GIMP\3.0\plug-ins` |
   | macOS | `~/Library/Application Support/GIMP/3.0/plug-ins` |
   | Linux | `~/.config/GIMP/3.0/plug-ins` |
   | Linux, Flatpak | `~/.var/app/org.gimp.GIMP/config/GIMP/3.0/plug-ins` |

3. Unzip it there. The result must be **one folder `id-photo-print-sheet`** with the file
   `id-photo-print-sheet.py` directly inside:
   `plug-ins/id-photo-print-sheet/id-photo-print-sheet.py`.
   Windows "Extract All" may add an extra outer folder named like the zip; then move the
   inner `id-photo-print-sheet` folder up.
4. Restart GIMP. The plug-in is in **Filters > Documents > Print Sheet...**

If it does not show up on Linux or macOS, make the file executable:
`chmod +x id-photo-print-sheet.py`. To update, delete the old folder and unzip the new one.
To uninstall, delete the folder.

### Usage

Menu: **Filters > Documents > Print Sheet...**

1. Open the photo in GIMP and choose the menu item.
2. Choose a **Template** (official guidelines: it sets the document size and shows
   the head outline), or leave "Custom (no outline)" and choose the **Document**
   size yourself (or "Custom..." with your own size in mm or inches). Choosing
   another document size switches the template back to "Custom". Then choose the paper.
3. Move and resize the frame in the preview: drag inside it to move, drag a corner
   or use the mouse wheel to resize, double click to reset. With a head outline,
   match the person's eyes, mouth and chin to it.
   With a template, **Fit to the eyes** finds the eyes and the mouth and puts the frame
   so they are where the official example has them (the eye distance and the
   eye-to-mouth distance set the frame size).
   It takes a few seconds and is approximate: check the frame and correct it.
4. Check the resolution below the preview; it turns red when it is below the
   minimum DPI. The **Sheet preview** under the settings shows the whole sheet
   (all copies, cut lines) and changes with every setting.
5. Click **Generate**: a new image with the sheet opens. Export it
   (File > Export As) and print it at **100% scale** (no "fit to page").

**Saved settings** (top right): "Save as..." stores all settings under a name. The
suggested name is made from the template, the document size and the paper (e.g.
"PL 35x45 mm on 10x15"); change it or add to it. Choose a name in the list to
**Load** or **Delete** it.

The dialog is in English or Polish, following GIMP's language.

### Disclaimer

The result is exactly what you see in the preview and in the new image.
There is no guarantee that the proportions, the scale or the size of the printed
photos are correct, nor that an office will accept the photo for a document.
Always check the official requirements and measure the print.

### License

GNU General Public License, version 3 or later (GPL-3.0-or-later), see `LICENSE`.
The face and eye data in `models/` come from OpenCV (Intel License, BSD-style),
see `models/README.md`.

## Polski

**Arkusz do druku** kadruje i składa zdjęcie portretowe do wydruku: wybrany format
zdjęcia (np. 35x45 mm albo 2x2 cale) jest powtarzany tyle razy, ile zmieści się na
standardowym papierze fotograficznym (np. 10x15 cm, 4x6 cali, A4). Wybrane kraje /
dokumenty mają kontur głowy odrysowany z oficjalnego wzoru (Polska 35x45, USA 2x2 cale),
do wybrania na liście **Szablon**.

[![Okno wtyczki](images/id-photo-print-sheet-gimp-plugin-small.jpg)](images/id-photo-print-sheet-gimp-plugin.jpg)

### Instalacja

Potrzebny jest **GIMP 3** (ma już w sobie Pythona; nic więcej nie trzeba instalować).

1. Pobierz `id-photo-print-sheet-gimp-<wersja>.zip`.
2. Znajdź folder wtyczek GIMP-a: w GIMP-ie otwórz **Edycja > Preferencje > Katalogi > Wtyczki**.
   Zwykle (zamiast 3.0 może być 3.2 itd., zależnie od wersji GIMP-a):

   | System | Folder wtyczek |
   |---|---|
   | Windows | `%APPDATA%\GIMP\3.0\plug-ins` |
   | macOS | `~/Library/Application Support/GIMP/3.0/plug-ins` |
   | Linux | `~/.config/GIMP/3.0/plug-ins` |
   | Linux, Flatpak | `~/.var/app/org.gimp.GIMP/config/GIMP/3.0/plug-ins` |

3. Rozpakuj tam zip. Wynikiem ma być **jeden folder `id-photo-print-sheet`** z plikiem
   `id-photo-print-sheet.py` bezpośrednio w środku:
   `plug-ins/id-photo-print-sheet/id-photo-print-sheet.py`.
   Windowsowe "Wyodrębnij wszystkie" może dodać dodatkowy folder o nazwie zipa;
   wtedy przenieś wewnętrzny folder `id-photo-print-sheet` poziom wyżej.
4. Uruchom GIMP-a ponownie. Wtyczka jest w **Filtry > Dokumenty > Arkusz do druku...**

Jeśli na Linuksie lub macOS się nie pojawi, nadaj plikowi prawo uruchamiania:
`chmod +x id-photo-print-sheet.py`. Aktualizacja: usuń stary folder i rozpakuj nowy.
Odinstalowanie: usuń folder.

### Użycie

Menu: **Filtry > Dokumenty > Arkusz do druku...**

1. Otwórz zdjęcie w GIMP-ie i wybierz pozycję z menu.
2. Wybierz **Szablon** (oficjalne wytyczne: ustawia rozmiar dokumentu i pokazuje
   kontur głowy) albo zostaw "Własny (bez konturu)" i sam wybierz rozmiar w polu
   **Dokument** (albo "Własny..." z własnym rozmiarem w mm lub calach). Wybór innego
   rozmiaru dokumentu przełącza szablon z powrotem na "Własny". Potem wybierz papier.
3. Przesuń i dopasuj ramkę w podglądzie: przeciągnij ją, aby przesunąć; przeciągnij
   róg lub użyj kółka myszy, aby zmienić rozmiar; dwuklik przywraca. Przy konturze
   głowy dopasuj do niego oczy, usta i podbródek osoby.
   Przy wybranym szablonie **Dopasuj do oczu** znajduje oczy i usta i ustawia ramkę tak,
   aby były tam, gdzie na oficjalnym wzorze (rozstaw oczu i odległość oczy-usta
   wyznaczają wielkość ramki).
   Trwa kilka sekund i jest przybliżone: sprawdź ramkę i popraw ją.
4. Sprawdź rozdzielczość pod podglądem; robi się czerwona, gdy jest niższa niż
   minimalne DPI. **Podgląd arkusza** pod ustawieniami pokazuje cały arkusz
   (wszystkie kopie, linie cięcia) i zmienia się przy każdej zmianie ustawień.
5. Kliknij **Generuj**: otworzy się nowy obraz z arkuszem. Wyeksportuj go
   (Plik > Wyeksportuj jako) i drukuj w skali **100%** (bez "dopasuj do strony").

**Zapisane ustawienia** (u góry po prawej): "Zapisz jako..." zapisuje wszystkie
ustawienia pod nazwą. Podpowiadana nazwa składa się z szablonu, rozmiaru dokumentu
i papieru (np. "PL 35x45 mm na 10x15"); możesz ją zmienić albo coś dopisać.
Wybierz nazwę z listy, aby ją **Wczytać** albo **Usunąć**.

Okno jest po angielsku albo po polsku, zależnie od języka GIMP-a.

### Zastrzeżenie

Wynik jest dokładnie taki, jak widać w podglądzie i w nowym obrazie.
Nie ma gwarancji poprawności proporcji, skali ani wymiarów wydrukowanych zdjęć,
ani tego, że urząd przyjmie zdjęcie do dokumentu. Zawsze sprawdź oficjalne
wymagania i zmierz wydruk.

### Licencja

GNU General Public License w wersji 3 lub nowszej (GPL-3.0-or-later), zobacz `LICENSE`.
Dane do wykrywania twarzy i oczu w `models/` pochodzą z OpenCV (licencja Intela,
w stylu BSD), zobacz `models/README.md`.
