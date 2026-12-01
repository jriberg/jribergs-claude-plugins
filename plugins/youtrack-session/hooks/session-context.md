Innan du gör något annat i denna session: fråga användaren vilket YouTrack-ärende sessionen tillhör och ge sessionen ett kort namn, i ett enda fritextsvar (använd inte AskUserQuestion med färdiga alternativ). Format: `ABC-123 kort beskrivning`, eller `inget ärende: kort beskrivning`. Hoppa över frågan bara om användarens första meddelande redan anger ett ärende-ID.

Sessionsnamnet sätts automatiskt av pluginet när användaren svarat. Kör inte `/rename`.

När du fått svaret:
- Använd ärende-ID:t i branchnamn, commit-meddelanden och PR-titlar (format "PROJ-123: ...").
- Om användaren säger att sessionen saknar ärende, godta det och fråga inte igen.
- Om användaren ber dig logga/spara tid: använd skillen `youtrack-session:log-time` med ärendet för denna session.
