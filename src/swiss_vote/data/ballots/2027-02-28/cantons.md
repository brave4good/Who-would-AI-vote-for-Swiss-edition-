# Cantonal objects on 28 February 2027: what has been checked

There is no Swiss-wide list of cantonal objects; each canton publishes its own.
Status of the check, 25 December 2026. Objects found are in `ballot.toml`.

| Canton | Cantonal objects | Booklet | Source |
|---|---|---|---|
| ZH | 1: Glattalbahn extension (referendum) | pending | [zh.ch](https://www.zh.ch/de/news-uebersicht/medienmitteilungen/2026/10/eine-kantonale-vorlage-fuer-die-abstimmung-vom-28--februar-2027.html) |
| BL | 4: university/labour market, BLKB (with counter-proposal), no municipal councillors in parliament, minimal principle | pending | [baselland.ch](https://www.baselland.ch/politik-und-behorden/regierungsrat/medienmitteilungen/eidgenoessische-und-kantonale-volksabstimmungen-vom-28-februar-2027-friedensrichterersatzwahl-im-kreis-13-sissach) |
| SZ | 2: Lake Zug initiative, spending approval Biberbrugg–Chaltenboden | pending | [sz.ch](https://www.sz.ch/kanton/medien-und-datenschutz/medienmitteilungen/detailseite.html/8756-8757-8803-10391-10392/news/26491) |
| LU | none | – | [lu.ch](https://www.lu.ch/verwaltung/JSD/wahlen_abstimmungen/Abstimmungen_2027/Februar2027) |
| FR | none | – | [fr.ch](https://www.fr.ch/institutions-et-droits-politiques/votations-et-elections/tout-sur-les-votations) |
| VD | no vote; cantonal parliament election the same day (out of scope) | – | [vd.ch](https://www.vd.ch/elections-cantonales) |
| GE | only a communal vote found (Chêne-Bougeries); page not readable | – | [ge.ch](https://www.ge.ch/votations/20270228/) |
| AG, AI, AR, BE, BS, GL, GR, JU, NE, NW, OW, SG, SH, SO, TG, TI, UR, VS, ZG | not checked yet | | |

Notes for the design:

- An initiative with a counter-proposal (BL, BLKB) is two objects here. The
  tie-break question (Stichfrage) is not modelled yet.
- Communal objects are supported by the manifest (`level = "communal"`), but
  none are planned.
