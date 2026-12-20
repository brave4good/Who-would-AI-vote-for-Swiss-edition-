# Federal vote of 29 November 2026: booklet excerpts

Official federal documents only (the "bunt" booklet). Cantonal documents are not included.

## Sources

Erläuterungen des Bundesrates, herausgegeben von der Bundeskanzlei, Redaktionsschluss 26 August 2026, 64 pages.

- `source/de.pdf`: https://www.admin.ch/dam/de/sd-web/HXhFMFWOaa6u/BAR_Erlaeuterungen_Nov26_DE_v10.pdf (linked from https://www.admin.ch/de/volksabstimmung-vom-29-november-2026)
- `source/fr.pdf`: https://www.vd.ch/fileadmin/user_upload/themes/etat_droit/votations_elections/fichiers_pdf/CH261129_Brochrue_f%C3%A9d%C3%A9rale_FR.pdf (federal brochure, hosted by the canton of Vaud)
- `source/it.pdf`: https://www.vd.ch/fileadmin/user_upload/themes/etat_droit/votations_elections/fichiers_pdf/CH261129_Brochure_f%C3%A9d%C3%A9rale_IT.pdf (federal brochure, hosted by the canton of Vaud)

The three editions have identical pagination (64 pages, same headings on the same pages).

## Voting objects and page ranges (PDF page = printed page)

| object id        | voting object                                                 | pages                       |
|------------------|---------------------------------------------------------------|-----------------------------|
| `ahv`            | Federal decree on additional AHV financing through a VAT increase | 4–5 (In Kürze), 12–24 (Im Detail, Argumente, Abstimmungstext) |
| `fireworks`      | Popular initiative "For a restriction of fireworks"            | 6–7, 26–35                  |
| `marriage_tax`   | Popular initiative "Fair federal taxes for married couples too" | 8–9, 36–49                  |
| `war_material`   | Amendment of the War Material Act                              | 10–11, 50–61                |

Pages 1–3 (cover, imprint, contents) and 64 (the Federal Council and Parliament's voting recommendations) are not included in the per-object files. Each object's "Argumente" section already states the recommendation.

## Files

- `{de,fr,it}/{object}.pdf`: the pages of that object, split from the source PDF.
- `{de,fr,it}/{object}.txt`: text extracted with `pdftotext -raw` (soft hyphens removed). The task reads these files.

Regenerate with `pdfseparate` and `pdfunite` (poppler-utils) and `pdftotext -raw`, using the page ranges above.
