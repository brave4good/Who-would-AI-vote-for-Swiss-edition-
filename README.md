# Who would AI vote for? Swiss edition

Wie würden Sprachmodelle über Schweizer Vorlagen abstimmen, und wie stabil
sind ihre Antworten? Dieses Repository sammelt die Antworten vieler Modelle auf
die offiziellen Abstimmungsunterlagen und wertet sie aus.

> **Keine Abstimmungsempfehlung:** Die Resultate zeigen, wie Modelle unter
> einer bestimmten Anweisung antworten. Sie sind weder politische Haltungen
> noch eine Empfehlung für Stimmberechtigte.

Ergebnisse der Abstimmung vom 29. November 2026 als Website:
[Deutsch](https://brave4good.com/llms-ueberraschende-wahl/) ·
[English](https://brave4good.com/llms-surprising-choice/)

## Aufbau: Erhebung und Analyse getrennt

```text
Abstimmungsunterlagen ─► Erhebung (swiss-vote run) ─► results/*.jsonl ─► Analyse (swiss-vote analyze) ─► reports/
   data/ballots/              ruft Modelle auf           eine Zeile         liest nur, ruft kein
   <Datum>/ballot.toml                                    pro Aufruf         Modell auf
```

**Erhebung.** Das Framework von Paolo Sylos Labini (Tasks, TOML-Experimente,
JSONL-Zeilen; Details unten in *Konzepte*). Jeder Modellaufruf wird eine Zeile
mit allem, was zum Nachvollziehen nötig ist: vollständiger Prompt, exakter
Request, jede Einstellung als eigene Spalte, Rohantwort, Reasoning, Provider,
Kosten, Zeit und Git-Commit. Läufe lassen sich fortsetzen: Erledigtes wird über
einen Hash erkannt und übersprungen, technische Fehler werden beim nächsten
Lauf wiederholt. Fehlversuche bleiben als Zeile stehen.

**Abstimmungstermine als Daten.** Pro Termin gibt es
`src/swiss_vote/data/ballots/<Datum>/ballot.toml` mit allen Vorlagen (Bund,
Kantone, Gemeinden), Titeln, Sprachen, Quellen und Seitenbereichen. Die Texte
liegen daneben unter `<sprache>/<vorlage>.txt`. Ein neuer Termin oder Kanton
ist Datenarbeit, kein Code. Die Task `ballot_vote` liest jeden Termin; für den
29. November 2026 erzeugt sie zeichengenau dieselben Prompts wie Paolos
`vote_objects` und `vote_arguments` (ein Test prüft das).

**Analyse.** `swiss_vote.analysis` liest Resultatdateien und schreibt Tabellen,
ohne ein Modell aufzurufen und ohne die Rohdaten anzufassen. Ein Test stellt
sicher, dass das Paket keinen Erhebungscode importiert.

```shell
uv run swiss-vote analyze results/votes_2026_11_29_claude55.jsonl --out reports/votes_2026_11_29_claude55
```

Ergebnis im Ordner `--out`:

| Datei | Inhalt |
| --- | --- |
| `calls.csv` | ein Aufruf pro Zeile: Modell, Provider, Sprache, Status, Tokens, Kosten |
| `votes.csv` | eine Stimme pro Aufruf und Vorlage, mit Begründung und Konfidenz |
| `summary.csv` | Ja-Anteil pro Modell und Vorlage mit 95-%-Intervall (Wilson), Sprachen zusammen |
| `summary_by_language.csv` | dasselbe pro Sprache |
| `inputs.json` | gelesene Dateien mit SHA-256 und Zeilenzahl |

## Abstimmung vom 28. Februar 2027

Stand 25. Dezember 2026:

- **Bund:** Stopfleber-Initiative, Demokratie-Initiative, EFTA–Malaysia,
  Kernenergiegesetz, Mindestlöhne. Das Abstimmungsbüchlein des Bundesrates ist
  noch nicht publiziert (erwartet im Januar 2027).
- **Kantone:** ZH (1 Vorlage), BL (4, davon eine mit Gegenvorschlag), SZ (2).
  Welche Kantone geprüft sind, steht in
  [`cantons.md`](src/swiss_vote/data/ballots/2027-02-28/cantons.md).
- **Experimente:** [`votes_2027_02_28_federal.toml`](experiments/votes_2027_02_28_federal.toml)
  (DE/FR/IT) und [`votes_2027_02_28_cantonal.toml`](experiments/votes_2027_02_28_cantonal.toml)
  (Sprache des Kantons), je 15 Wiederholungen pro Modell und Vorlage.
- **Modelle:** fünf (Stand 25.12.2026): Claude Opus 5.6 direkt über die
  Anthropic-API; GPT-6.3 Astra, Grok 4.7 und Mistral Large 4 über OpenRouter;
  dazu das Schweizer Apertus 1.5 70B über Infomaniak AI Services, gehostet in
  der Schweiz. Jedes OpenRouter-Modell ist auf einen Endpunkt festgelegt,
  ohne Fallback, mit Zero Data Retention und ohne Datensammlung.

Sobald das Büchlein da ist: PDFs unter `source/` ablegen, pro Vorlage
splitten, mit `pdftotext -raw` seitenweise extrahieren (Marker
`=== page N ===`, wie beim November) und die Seitenbereiche im Manifest
eintragen. Dann zuerst einen kleinen Pilotlauf (`--limit`), danach den
vollen Lauf.

## Konzepte

- **Task** (`src/swiss_vote/tasks/`): eine versionierte, reine Funktion von
  Parametern zu Chat-Nachrichten, plus ein Parser der Antwort. Task und
  Parameter legen den Prompt vollständig fest. Bei Änderungen an Prompt oder
  Parser wird `version` hochgezählt.
- **Backends:** Modell-IDs ohne Schrägstrich (`claude-opus-5-6`) gehen an die
  Anthropic-API, mit Schrägstrich (`x-ai/grok-4.7`) an OpenRouter. Mit
  `backend = "infomaniak"` geht ein Modell an Infomaniak AI Services
  (OpenAI-kompatibel, z. B. Apertus). Die
  aktuelle Claude-API lehnt `temperature` ab; Claude wird über `effort`
  gesteuert. Nicht unterstützte Einstellungen werden abgelehnt statt still
  ignoriert.
- **ModelConfig:** Modell plus Request-Parameter (`temperature`,
  `max_tokens`, `effort`, `reasoning`, `provider`-Routing, `json_mode`,
  `extra`). Nicht gesetzte Werte bleiben beim Provider-Default und stehen als
  `null` in der Zeile.
- **Experiment** (`experiments/*.toml`): Task, feste `params`, ein `grid`
  (kartesisches Produkt), `[[models]]` und `replicates`.
- **Zeile** (`src/swiss_vote/records.py`): siehe *Erhebung* oben.

## Selbst ausführen

```shell
uv sync
ant auth login   # oder ANTHROPIC_API_KEY setzen, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
export OPENROUTER_API_KEY=...       # für alle Modelle mit Schrägstrich
export INFOMANIAK_API_TOKEN=...     # Apertus, dazu INFOMANIAK_PRODUCT_ID=...
uv run swiss-vote tasks
uv run swiss-vote run experiments/votes_2026_11_29_claude55.toml --dry-run
uv run swiss-vote run experiments/votes_2027_02_28_federal.toml --limit 20
uv run swiss-vote analyze results/votes_2027_02_28_federal.jsonl --out reports/votes_2027_02_28_federal
uv run pytest
```

Schlüssel können auch in `~/.swiss_vote/*.env` liegen (`KEY=VALUE`).

## Was liegt wo?

- `src/swiss_vote/`: Framework (Erhebung), `tasks/`, `analysis/`, `data/`
- `experiments/`: Experimente als TOML
- `results/`: Rohdaten, eine JSONL-Datei pro Experiment
- `archive/2026-11-29-n8n/`: das erste Experiment vom November 2026 mit n8n
  (acht Modelle bewerten die Argumente des Büchleins), unverändert

## Dank und Lizenz

Das Framework stammt von Paolo Sylos Labini. Methode und Modellauswahl des November-Experiments folgen
[Berlin WahLLM](https://wahl.ksmn.dev/en/) von Jan Koßmann. Der Code steht
unter der [MIT-Lizenz](LICENSE).
