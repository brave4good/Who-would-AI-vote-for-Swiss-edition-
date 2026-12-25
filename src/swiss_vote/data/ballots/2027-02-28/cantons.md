# Cantonal objects on 28 February 2027: what has been checked

There is no Swiss-wide list of cantonal objects; each canton publishes its own.
Status of the check, 25 December 2026. Objects found are in `ballot.toml`.

## Cantonal objects found (5 cantons, 10 objects)

| Canton | Objects | Source |
|---|---|---|
| ZH | Glattalbahn extension Airport–Kloten Industrie (referendum) | [zh.ch](https://www.zh.ch/de/news-uebersicht/medienmitteilungen/2026/10/eine-kantonale-vorlage-fuer-die-abstimmung-vom-28--februar-2027.html) |
| BL | University/labour market; BLKB with counter-proposal; no municipal councillors in parliament; minimal principle | [baselland.ch](https://www.baselland.ch/politik-und-behorden/regierungsrat/medienmitteilungen/eidgenoessische-und-kantonale-volksabstimmungen-vom-28-februar-2027-friedensrichterersatzwahl-im-kreis-13-sissach) |
| SZ | Lake Zug initiative; spending approval Biberbrugg–Chaltenboden | [sz.ch](https://www.sz.ch/kanton/medien-und-datenschutz/medienmitteilungen/detailseite.html/8756-8757-8803-10391-10392/news/26491) |
| BS | Constitution: voting age 16 | [bs.ch](https://www.bs.ch/regierungsrat/staatskanzlei/politische-rechte/wahlen-und-abstimmungen) |
| ZG | Conditions for a tax rebate (parliamentary referendum) | [zg.ch](https://zg.ch/de/staat-politik/wahlen-und-abstimmungen/abstimmungen) |

## No cantonal object

| Canton | Note | Source |
|---|---|---|
| LU | official page | [lu.ch](https://www.lu.ch/verwaltung/JSD/wahlen_abstimmungen/Abstimmungen_2027/Februar2027) |
| FR | official page | [fr.ch](https://www.fr.ch/institutions-et-droits-politiques/votations-et-elections/tout-sur-les-votations) |
| AR | official page; cantonal elections the same day | [ar.ch](https://ar.ch/verwaltung/kantonskanzlei/rechtsdienst/politische-rechte/wahlen-abstimmungen/) |
| AG | news report on the government's recommendations | [fricktal.info](https://www.fricktal.info/news/ueberregionales/abstimmungsempfehlungen-des-regierungsrats-zu-den-eidgenoessischen-abstimmungen-vom-28-februar-2027.html) |
| GR | news report: no cantonal object ready | [nau.ch](https://www.nau.ch/ort/chur/kanton-graubunden-funf-eidgenossische-vorlagen-am-28-februar-2027-67207352) |
| TI | news report; cantonal elections on 11 April 2027 | [tio.ch](https://www.tio.ch/svizzera/politica/1959573/temi-accordo-cinque-febbraio-libero), [ticinoalvoto.ch](https://ticinoalvoto.ch/) |
| VD | no vote; cantonal parliament election the same day (out of scope) | [vd.ch](https://www.vd.ch/elections-cantonales) |
| GE | only a communal vote (Chêne-Bougeries) found | [ge.ch](https://www.ge.ch/votations/20270228/) |

## Not confirmed

Weak or no source; check again in January when the cantons send out the material.

| Canton | State |
|---|---|
| SH, GL, JU | nothing listed on the pages found (city of Schaffhausen, a Glarus municipality, juravote.ch) |
| TG | official decision for 28 February "ergänzt" (amended), page not readable: possibly a cantonal object |
| SG | official page outdated, circular not readable |
| BE, AI, NE, NW, OW, SO, UR, VS | no source found |

Notes for the design:

- An initiative with a counter-proposal (BL, BLKB) is two objects here. The
  tie-break question (Stichfrage) is not modelled yet.
- Communal objects are supported by the manifest (`level = "communal"`), but
  none are planned.
