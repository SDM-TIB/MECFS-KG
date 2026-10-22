"""
CQ3 (SF-36 variant) post-processing: classify each patient's SF-36 Physical
Functioning trend from their first to their last recorded visit.

cq3_sf36_physical_functioning.sparql deliberately returns every
(patient, visitDate, code) triple rather than computing the trend in SPARQL (see
that file's header comment for why); this script does the first-vs-last
comparison instead, using the Answer dictionary (sf36_answer_dict.json) to map
each coded answer to its real 0-100 score (higher = better functioning).

Usage:
    python3 compute_sf36_trend.py cq3_sf36_physical_functioning_raw.json \
        sf36_answer_dict.json cq3_sf36_physical_functioning_trend.csv
"""
import csv
import json
import sys
from collections import Counter


def main(rows_path: str, dict_path: str, output_csv_path: str) -> None:
    code_to_score = {
        b["code"]["value"]: float(b["label"]["value"])
        for b in json.load(open(dict_path))["results"]["bindings"]
    }

    rows = json.load(open(rows_path))["results"]["bindings"]
    by_patient: dict[str, list[tuple[str, float]]] = {}
    for r in rows:
        patient = r["patient"]["value"]
        by_patient.setdefault(patient, []).append(
            (r["visitDate"]["value"], code_to_score[r["code"]["value"]])
        )

    trend_counts: Counter[str] = Counter()
    with open(output_csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["patient", "firstVisitDate", "firstScore", "lastVisitDate", "lastScore", "trend"]
        )
        for patient, entries in by_patient.items():
            entries.sort()
            if len({d for d, _ in entries}) < 2:
                continue
            first_date, first_score = entries[0]
            last_date, last_score = entries[-1]
            if first_score == last_score:
                trend = "persisted"
            elif last_score > first_score:
                trend = "improved"
            else:
                trend = "worsened"
            trend_counts[trend] += 1
            writer.writerow(
                [patient.rsplit("/", 1)[-1], first_date, first_score, last_date, last_score, trend]
            )

    print(f"Wrote {output_csv_path}")
    print(f"Patients with >=2 distinct visit dates: {sum(trend_counts.values())}")
    print(dict(trend_counts))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1], sys.argv[2], sys.argv[3])
