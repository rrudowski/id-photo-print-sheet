"""Translations of the plug-in's texts: English (the texts in the code) and Polish.

Usage:  from i18n import _      and then  _("Paper")  ->  "Papier" in Polish.

The language comes from the environment variables GIMP passes to the plug-in
(LANGUAGE, LC_ALL, LC_MESSAGES, LANG), e.g. "pl_PL.UTF-8" -> Polish.
Any other language -> English.

Texts with changing values use {names}, filled in later with .format(), e.g.
    _("Photo {number}").format(number=3)
To add a text: write it in English in the code inside _(...) and add a line
to POLISH below. A text missing here simply stays in English.
"""

import os


def detect_language():
    """'pl' or 'en', from the first language variable that is set."""
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(variable, "")
        if value:
            # LANGUAGE may hold a list like "pl:en"; the first one counts.
            return "pl" if value.split(":")[0].lower().startswith("pl") else "en"
    return "en"


LANGUAGE = detect_language()


def _(text):
    """The text in the user's language."""
    if LANGUAGE == "pl":
        return POLISH.get(text, text)
    return text


# Keyboard shortcut letters ("_") are kept where it makes sense in Polish.
POLISH = {
    # --- menu and description ---
    "Documents": "Dokumenty",
    "_Print Sheet...": "_Arkusz do druku...",
    "Print sheet with copies of a portrait photo":
        "Arkusz do druku z kopiami zdjęcia portretowego",
    "Generate": "Generuj",

    # --- dialog fields ---
    "_Template": "_Szablon",
    "Official guidelines: sets the document size and shows the head outline":
        "Oficjalne wytyczne: ustawia rozmiar dokumentu i pokazuje kontur głowy",
    "Custom (no outline)": "Własny (bez konturu)",
    "_Document": "_Dokument",
    "Photo format": "Format zdjęcia",
    "Custom...": "Własny...",
    "Document": "Dokument",
    "Paper": "Papier",
    "_Paper": "_Papier",
    "Paper size": "Rozmiar papieru",
    "{label} width": "{label} - szerokość",
    "{label} height": "{label} - wysokość",
    "{label} unit": "{label} - jednostka",
    "Custom width": "Własna szerokość",
    "Custom height": "Własna wysokość",
    "Unit of the custom size": "Jednostka własnego rozmiaru",
    "D_PI": "D_PI",
    "Print resolution": "Rozdzielczość wydruku",
    "_Gap (mm)": "_Odstęp (mm)",
    "Gap between photos in mm": "Odstęp między zdjęciami w mm",
    "_Margin (mm)": "_Margines (mm)",
    "Margin from the paper edges in mm": "Margines od krawędzi papieru w mm",
    "_Orientation": "_Orientacja",
    "Paper orientation (auto: more copies wins)":
        "Orientacja papieru (auto: wygrywa ta z większą liczbą kopii)",
    "_Align": "_Położenie",
    "Where to place the photos (auto: corner without gap and cut lines, otherwise center)":
        "Gdzie ułożyć zdjęcia (auto: w rogu bez odstępu i linii cięcia, inaczej na środku)",
    "_Cut lines": "_Linie cięcia",
    "Draw thin cut lines": "Rysuj cienkie linie cięcia",
    "Mi_nimum photo DPI": "Mi_nimalne DPI zdjęcia",
    "Reject photos with a lower resolution at the document size (0 = no check)":
        "Odrzuć zdjęcia o niższej rozdzielczości w rozmiarze dokumentu (0 = bez sprawdzania)",

    # --- list entries ---
    "auto": "auto",
    "portrait": "pionowo",
    "landscape": "poziomo",
    "corner": "w rogu",
    "center": "na środku",
    "center-x": "na środku w poziomie",
    "center-y": "na środku w pionie",
    "PL ID card / passport (35x45 mm)": "PL dowód / paszport (35x45 mm)",
    "US passport (2x2 in)": "Paszport USA (2x2 cale)",

    # --- preview ---
    "Drag the frame to move it, drag a corner or use the\n"
    "mouse wheel to resize it, double click to reset.":
        "Przeciągnij ramkę, aby ją przesunąć; przeciągnij róg\n"
        "lub użyj kółka myszy, aby zmienić rozmiar; dwuklik przywraca.",
    "Selection: {width}x{height} px = <b>{dpi} DPI</b> at {size}":
        "Zaznaczenie: {width}x{height} px = <b>{dpi} DPI</b> przy {size}",
    "Below the minimum of {min_dpi} DPI:\nmake the frame bigger or lower the limit.":
        "Poniżej minimum {min_dpi} DPI:\npowiększ ramkę albo obniż limit.",
    "OK (minimum {min_dpi} DPI)": "OK (minimum {min_dpi} DPI)",
    "About this plug-in": "O wtyczce",
    "Version": "Wersja",
    "Support the project (PayPal)": "Wesprzyj projekt (PayPal)",
    "The result is only what you see: no guarantee of print size\n"
    "or acceptance by the office. See \"About this plug-in\".":
        "Wynik jest taki, jak widać: bez gwarancji wymiarów wydruku\n"
        "ani przyjęcia zdjęcia przez urząd. Zobacz \"O wtyczce\".",

    "Sheet preview": "Podgląd arkusza",
    "{count} copies, {width:g}x{height:g} mm": "kopii: {count}, {width:g}x{height:g} mm",

    # --- fit to the eyes ---
    "Fit to the eyes": "Dopasuj do oczu",
    "Step {number} of {total}: {step}...": "Krok {number} z {total}: {step}...",
    "Preparing the photo": "Przygotowuję zdjęcie",
    "Looking for the face": "Szukam twarzy",
    "Looking for the eyes": "Szukam oczu",
    "Finding the pupils": "Szukam źrenic",
    "One eye not found: mirroring the other one":
        "Nie znaleziono jednego oka: odbijam drugie",
    "Eyes not found: guessing them from the face":
        "Nie znaleziono oczu: zgaduję je z twarzy",
    "Fitting the frame": "Ustawiam ramkę",
    "Find the eyes and put the frame so they are where the template has them":
        "Znajdź oczy i ustaw ramkę tak, aby były tam, gdzie we wzorze",
    "Choose a template first: it says where the eyes go.":
        "Najpierw wybierz szablon: to on mówi, gdzie mają być oczy.",
    "No face found: set the frame by hand.":
        "Nie znaleziono twarzy: ustaw ramkę ręcznie.",
    "Eyes and mouth found: the frame is fitted to them.":
        "Znaleziono oczy i usta: ramka jest do nich dopasowana.",
    "Eyes found; the mouth did not match them, so only the eyes were used.":
        "Znaleziono oczy; usta do nich nie pasowały, więc użyto tylko oczu.",
    "Eyes found, the mouth not: the frame is fitted to the eyes only.":
        "Znaleziono oczy, ust nie: ramka jest dopasowana tylko do oczu.",
    "Looking for the mouth": "Szukam ust",
    "Fit result:": "Wynik dopasowania:",
    "{score}/5": "{score}/5",
    ".": ",",  # the decimal point (4.5 -> 4,5)
    "One eye found, the other one guessed: check the frame.":
        "Znaleziono jedno oko, drugie odgadnięte: sprawdź ramkę.",
    "Eyes not found, guessed from the face: check the frame.":
        "Nie znaleziono oczu, odgadnięte z twarzy: sprawdź ramkę.",
    "The face is too close to the photo's edge: the frame was moved.":
        "Twarz jest za blisko krawędzi zdjęcia: ramka została przesunięta.",
    "The face is too big for this photo and document: the frame had to be made smaller, "
    "so the eyes are not in their place.":
        "Twarz jest za duża na to zdjęcie i ten dokument: ramkę trzeba było zmniejszyć, "
        "więc oczy nie są na swoim miejscu.",

    # --- saved settings ---
    "Saved settings": "Zapisane ustawienia",
    "Choose saved settings, then Load or Delete":
        "Wybierz zapisane ustawienia, potem Wczytaj albo Usuń",
    "Load": "Wczytaj",
    "Delete": "Usuń",
    "Save as...": "Zapisz jako...",
    "Save settings": "Zapisz ustawienia",
    "Name:": "Nazwa:",
    "on": "na",
    "Saved settings with this name will be replaced.":
        "Zapisane ustawienia o tej nazwie zostaną zastąpione.",
    "Delete the saved settings \"{name}\"?": "Usunąć zapisane ustawienia \"{name}\"?",
    "_Cancel": "_Anuluj",
    "_Save": "_Zapisz",

    # --- the sheet ---
    "Photo {number}": "Zdjęcie {number}",

    # --- errors ---
    "Resolution too low: {dpi} DPI at {size}, minimum is {min_dpi} DPI. "
    "Use a better scan, or lower the 'Minimum photo DPI' limit (0 = no check).":
        "Za niska rozdzielczość: {dpi} DPI przy {size}, minimum to {min_dpi} DPI. "
        "Użyj lepszego skanu albo obniż limit 'Minimalne DPI zdjęcia' (0 = bez sprawdzania).",
    "No photo fits on the paper. Check the sizes and margin, or choose a larger paper.":
        "Żadne zdjęcie nie mieści się na papierze. Sprawdź wymiary i margines "
        "albo wybierz większy papier.",
}

# --- the "About" text (long, so kept as whole texts per language) ---

ABOUT = {
    "en": """<b>Print Sheet (ID photos)</b>

A tool for cropping and arranging a portrait photo for printing:
the chosen photo size (e.g. 35x45 mm or 2x2 in) is repeated as many times
as fit on standard photo paper (e.g. 10x15 cm, 4x6 in, A4).

• Move and resize the frame in the preview to choose the crop. The frame
  always has the proportions of the chosen document.
• The "Template" list has selected countries / documents with a head
  outline traced from the official example (Poland 35x45, USA 2x2 in).
  A template sets the document size; match the eyes, mouth and chin of
  the person to the outline. Choosing another document size by hand
  switches the template to "Custom" (no outline).
• "Fit to the eyes" (with a template) finds the eyes and the mouth and
  puts the frame so they are where the official example has them; the
  eye distance and the eye-to-mouth distance set the frame size.
  It is approximate: check the frame.
• Below the preview you see the resolution of the crop; it turns red
  when it is below the minimum you set.
• "Generate" opens a new image with the sheet. Print it at 100% scale
  (no "fit to page").

<b>Disclaimer</b>
The result is exactly what you see in the preview and in the new image.
There is no guarantee that the proportions, the scale or the size of the
printed photos are correct, nor that an office will accept the photo for a
document. Always check the official requirements and measure the print.""",

    "pl": """<b>Arkusz do druku (zdjęcia do dokumentów)</b>

Narzędzie do kadrowania i składania zdjęcia portretowego do wydruku:
wybrany format zdjęcia (np. 35x45 mm albo 2x2 cale) jest powtarzany tyle razy,
ile zmieści się na standardowym papierze fotograficznym (np. 10x15 cm, 4x6 cali, A4).

• Przesuwaj i zmieniaj rozmiar ramki w podglądzie, aby wybrać kadr. Ramka
  zawsze ma proporcje wybranego dokumentu.
• Lista "Szablon" zawiera wybrane kraje / dokumenty z konturem głowy
  odrysowanym z oficjalnego wzoru (Polska 35x45, USA 2x2 cale).
  Szablon ustawia rozmiar dokumentu; dopasuj oczy, usta i podbródek
  osoby do konturu. Ręczny wybór innego rozmiaru dokumentu przełącza
  szablon na "Własny" (bez konturu).
• "Dopasuj do oczu" (przy szablonie) znajduje oczy i usta i ustawia ramkę
  tak, aby były tam, gdzie na oficjalnym wzorze; rozstaw oczu i odległość
  oczy-usta wyznaczają wielkość ramki. Wynik jest przybliżony: sprawdź ramkę.
• Pod podglądem widać rozdzielczość kadru; robi się czerwona, gdy jest
  niższa niż ustawione minimum.
• "Generuj" otwiera nowy obraz z arkuszem. Drukuj w skali 100%
  (bez "dopasuj do strony").

<b>Zastrzeżenie</b>
Wynik jest dokładnie taki, jak widać w podglądzie i w nowym obrazie.
Nie ma gwarancji poprawności proporcji, skali ani wymiarów wydrukowanych
zdjęć, ani tego, że urząd przyjmie zdjęcie do dokumentu. Zawsze sprawdź
oficjalne wymagania i zmierz wydruk.""",
}


def about_text():
    """The "About" text in the user's language (Pango markup)."""
    return ABOUT[LANGUAGE]
