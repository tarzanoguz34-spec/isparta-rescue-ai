# V36 independent validation — 02.01.2027

## Published observations, not paired field records
- 2024 city centre: 310 s (DHA, 30.01.2025, statement of Isparta 112 centre director).
- 2026 through 1 September: urban health response 452 s, urban and nonurban health response 588 s; initial conversation to ambulance movement 100 s reported separately. [Demokrat, 25.10.2026](https://www.demokrat32.com/9-dakika-48-saniyede-hayat-kurtariyorlar).
- [Isparta AFAD İRAP](https://isparta.afad.gov.tr/kurumlar/isparta.afad/ispartairap/isparta_irap_.pdf), Table 1.24 and §2.5.1.2: 23 historical designated disaster-zone records (12 landslide, 8 rockfall, 2 inundation, 1 avalanche); 155 suspected landslide sites inspected, 134 identified as landslide sites. These are not road closure labels or probabilities.

## Prespecified field tests
Collect public-coordinate, authorized, anonymized ordinary trips (no patients, private addresses, emergency calls or speeding). Match start and end to OSM within 100 m. Sort by date, fit median observed/model ETA ratio on early dates only; assess later dates against unmodified ETA with MAE and RMSE. At least three dates and five independent usable rows in each split. Same route and ambulance operations are not inferred.

For road exposure, collect independently documented open AND closed directed roads, linked to the cached graph edge ID and disaster event (do not treat missing data as open). Use a fixed event-severity rubric before collection. Split by date; at least three training and two later holdout events and at least ten positive and ten negative labels in both parts. A monotonic logistic mapping of the existing exposure score is fit to training data and scored with holdout ROC AUC and Brier loss; compare Brier against the training prevalence baseline. No holdout tuning. Results depend on the verified sampling protocol; no automatic change to the routing preference weight gamma or operational decisions. Preserve matched records privately and share aggregate statistics only.

No paired ambulance observations or labels have been supplied. The unit test fixtures are explicitly artificial and are not research results. The independent Bellman–Ford checks and Monte Carlo results are mathematical/simulation checks, not empirical validation. The application is educational.
