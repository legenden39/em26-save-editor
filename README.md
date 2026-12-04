# Esports Manager 2026 — Save-editor

Lokal save-editor til spillet **Esports Manager 2026** (Windows), bygget med ren Python (kun standardbiblioteket) og en enkel lokal webside uden eksterne afhængigheder.

## Sådan åbner du editoren

- **Nemmest:** Dobbeltklik på ikonet **EM26 Save-editor** på skrivebordet.
- **Alternativt:** Dobbeltklik på `Start editor.bat` i denne mappe, eller kør `python editor.py` i en terminal.

Editoren kører lokalt på `http://127.0.0.1:8765/` og åbner selv i browseren.

## Filer i projektet

| Fil / mappe | Formål |
|---|---|
| `editor.py` | Lokal webserver og al læse-/skrivelogik til save-filen |
| `editor.html` | Hele brugerfladen (HTML/CSS/JS, 4 farvetemaer) |
| `savefile.py` | MessagePack byte-splice læser/skriver med verifikation |
| `Start editor.bat` | Hurtig opstart via dobbeltklik |
| `backup/` | Automatiske sikkerhedskopier taget før hver gemning (**slet aldrig**) |
| `docs/HANDOFF.md` | Fuld teknisk dokumentation, filformat, funktioner og idéliste |
| `tools/` | Hjælpescripts til at inspicere save-filer og spillets DLL + testscripts i `tools/examples/` |
| `AGENTS.md` / `GEMINI.md` / `CLAUDE.md` | Arbejds- og sikkerhedsregler til AI-assistenter |

## Sikkerhed

- Editoren nægter at gemme, mens `EsportsManager.exe` kører.
- Før hver skrivning tages en fuld backup i `backup/` (kan gendannes direkte under **Backups** i editoren).
- Kun de ændrede værdier skrives tilbage i filen, og hele posten verificeres, før filen erstattes.
