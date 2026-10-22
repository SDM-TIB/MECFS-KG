"""
CQ3 (MBSQ variant) post-processing: classify each patient's Canadian Consensus
Criteria (CCC) fulfillment trend from their first to their last recorded visit.

cq3_mbsq_ccc_criteria.sparql deliberately returns every (patient, visitDate, code)
triple rather than computing the trend in SPARQL (see that file's header comment
for why); this script does the first-vs-last comparison instead. ent:CCCGesamt is
boolean (0 = No, 1 = Yes), so the trend is categorical, not numeric.

Usage:
    python3 compute_mbsq_trend.py cq3_mbsq_ccc_criteria_raw.json \
        cq3_mbsq_ccc_criteria_trend.csv
"""
import csv
import json
import sys
from collections import Counter


def main(rows_path: str, output_csv_path: str) -> None:
    rows = json.load(open(rows_path))["results"]["bindings"]
    by_patient: dict[str, list[tuple[str, int]]] = {}
    for r in rows:
        patient = r["patient"]["value"]
        by_patient.setdefault(patient, []).append(
            (r["visitDate"]["value"], int(r["code"]["value"]))
        )

    trend_counts: Counter[str] = Counter()
    with open(output_csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["patient", "firstVisitDate", "firstMet", "lastVisitDate", "lastMet", "trend"]
        )
        for patient, entries in by_patient.items():
            entries.sort()
            if len({d for d, _ in entries}) < 2:
                continue
            first_date, first_met = entries[0]
            last_date, last_met = entries[-1]
            if first_met == last_met:
                trend = "unchanged"
            elif last_met > first_met:
                trend = "newly met"
            else:
                trend = "no longer met"
            trend_counts[trend] += 1
            writer.writerow(
                [patient.rsplit("/", 1)[-1], first_date, first_met, last_date, last_met, trend]
            )

    print(f"Wrote {output_csv_path}")
    print(f"Patients with >=2 distinct visit dates: {sum(trend_counts.values())}")
    print(dict(trend_counts))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
