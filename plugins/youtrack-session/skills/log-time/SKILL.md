---
name: log-time
description: Spara tidåtgång för sessionens YouTrack-ärende i en CSV-fil som youtrack-time kan importera. Använd när användaren ber om att logga, spara eller registrera tid ("logga 1h30", "spara 45 min").
argument-hint: "[ÄRENDE] TID [kommentar]"
---

Spara en tidsrad för YouTrack-ärendet.

1. **Ärende:** använd ärende-ID:t som sessionen tillhör (eller det användaren anger). Om det är okänt, fråga.
2. **Tid:** ta tiden från användaren (`2h30m`, `45m`, `1.5h`, `90` = minuter). Gissa aldrig tiden, fråga om den saknas.
3. **Kommentar:** om användaren inte angett någon, föreslå en kort (en mening) baserad på vad som gjorts i sessionen och använd den om användaren inte invänder. Skriv ingenting om att AI varit inblandad.
4. **Datum:** idag om inget annat anges.
5. Kör:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/log-time.py" ISSUE DURATION --date YYYY-MM-DD --comment "KOMMENTAR"
```

6. Visa skriptets utskrift. Om användaren vill skicka till YouTrack, hänvisa till `youtrack-time import <fil> --dry-run` följt av `youtrack-time import <fil>` (körs utanför sandboxen om nätverk/token saknas där). Dubbletter hoppas över av importen.

Filen ligger i `~/.local/share/youtrack-session/YYYY-MM.csv` (en per månad, `date;issue;minutes;hours;comment`).
