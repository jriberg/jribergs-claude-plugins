---
name: log-time
description: Spara tidåtgång för sessionens YouTrack-ärende i dagens tidsrapport (CSV som youtrack-time kan importera). Använd när användaren ber om att logga, spara eller registrera tid ("logga 1h30", "spara 45 min", "logga tid").
argument-hint: "[ÄRENDE] [TID] [kommentar]"
---

Spara en tidsrad för YouTrack-ärendet.

1. **Ärende:** använd ärende-ID:t som sessionen tillhör (eller det användaren anger). Om det är okänt, fråga.
2. **Tid:** ta tiden från användaren (`2h30m`, `45m`, `1.5h`, `90` = minuter). Anger användaren ingen tid, hämta ett förslag:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/log-time.py" --suggest --session-id "${CLAUDE_SESSION_ID}"
   ```

   Utskriften är `FÖRSLAG <min> aktiv=<min> loggat=<min>`: aktiv tid i sessionen i dag (pauser över 45 min räknas inte) minus det som redan loggats från den här sessionen. Visa förslaget (och hur det kom till) och **spara först när användaren bekräftat eller ändrat siffran**. Om skriptet felar (inget transkript) eller förslaget är 0: fråga efter tiden. Gissa aldrig tiden.
3. **Kommentar:** om användaren inte angett någon, föreslå en kort (en mening) baserad på vad som gjorts i sessionen och använd den om användaren inte invänder. Skriv ingenting om att AI varit inblandad.
4. **Datum:** idag om inget annat anges.
5. Kör:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/log-time.py" ISSUE DURATION --date YYYY-MM-DD --comment "KOMMENTAR" --session-id "${CLAUDE_SESSION_ID}"
```

6. Visa skriptets utskrift. Samma ärende och dag slås ihop till en rad (utskriften visar dagens totala tid för ärendet). Om användaren vill skicka till YouTrack, hänvisa till `youtrack-time import <fil> --dry-run` följt av `youtrack-time import <fil>` (körs utanför sandboxen om nätverk/token saknas där). Importera helst efter dagens sista loggning, annars kan en sammanslagen post bli dubbel.

Filen ligger i `~/youtrack-timereports/YYYY-MM-DD.csv` (en per dag, `date;issue;minutes;hours;comment`).
