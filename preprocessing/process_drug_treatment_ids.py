#!/usr/bin/env python3
"""
assign_drug_ids.py

Reads a CSV with a `medMedikamente` column (one drug name per row) and a
`Container` column (rows sharing the same Container value belong to the
same treatment). It:

1. Extracts the unique drug names and assigns each a stable identifier
   (D01, D02, ...) -> written to a new `medMedikamenteID` column.
2. Groups rows by `Container`, treats the set of drug IDs (from step 1)
   present in each Container as one "treatment", and assigns a stable
   identifier (T01, T02, ...) -> written to a new `TreatmentID` column.
   Two Containers that have the exact same set of drug IDs get the SAME
   TreatmentID.

The output CSV keeps only these columns, in this order:
Container, medMedikamente, medMedikamenteID, TreatmentID

Also writes a separate lookup table (drug name <-> ID) for reference.

Usage:
    python assign_drug_ids.py input.csv output.csv [--lookup lookup.csv]
                              [--drug-col medMedikamente] [--id-col medMedikamenteID]
                              [--container-col Container] [--treatment-col TreatmentID]
                              [--encoding utf-8]

Notes:
- Unique drug names are sorted alphabetically before IDs are assigned,
  so the same drug always gets the same ID across runs (as long as the
  set of unique drugs doesn't change). Comparison ignores leading/
  trailing whitespace but is otherwise case- and exact-string-sensitive
  (e.g. "Midazolam" and "Midazolam (Dormicum)" are treated as different
  drugs).
- Treatment sets are compared as sets of drug IDs (order and duplicate
  rows within a Container don't matter) - a Container mapping to drug
  IDs {D01, D02, D03} gets the same TreatmentID as any other Container
  with exactly {D01, D02, D03}.
- Empty/missing values in the drug column are left blank / excluded
  rather than being assigned an ID.
- ID width auto-expands (e.g. D100, T100) so IDs never collide.
"""

import argparse
import csv
import logging
import sys
from collections import defaultdict
from pathlib import Path

# Configure logging
logs_dir = Path(__file__).parent.parent / "KGCreation" / "logs"
logs_dir.mkdir(exist_ok=True)
log_file = logs_dir / "process_drug_treatment_ids.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_file, mode="w"),
    ],
)
logger = logging.getLogger(__name__)


def build_drug_id_map(drug_names):
    """Given an iterable of raw drug-name strings, return a dict mapping
    each distinct (stripped) drug name to a zero-padded identifier."""
    unique_drugs = sorted({name.strip() for name in drug_names if name and name.strip()})
    width = max(2, len(str(len(unique_drugs))))
    return {drug: f"D{i + 1:0{width}d}" for i, drug in enumerate(unique_drugs)}


def build_treatment_id_map(rows, container_col, drug_col, drug_id_map):
    """Group rows by container_col, collect the set of unique drug IDs
    (from drug_id_map, e.g. D01, D02, ...) per container, and assign a
    stable identifier to each distinct drug-ID-set. Returns a dict
    mapping container value -> treatment ID."""
    container_drug_ids = defaultdict(set)
    for row in rows:
        container = (row.get(container_col) or "").strip()
        drug = (row.get(drug_col) or "").strip()
        drug_id = drug_id_map.get(drug, "")
        if drug_id:
            container_drug_ids[container].add(drug_id)

    unique_sets = sorted(
        {frozenset(drug_ids) for drug_ids in container_drug_ids.values()},
        key=lambda s: tuple(sorted(s)),
    )
    width = max(2, len(str(len(unique_sets))))
    set_to_id = {s: f"T{i + 1:0{width}d}" for i, s in enumerate(unique_sets)}

    return {container: set_to_id[frozenset(drug_ids)] for container, drug_ids in container_drug_ids.items()}


def process(input_path, output_path, lookup_path, drug_col, id_col, container_col, treatment_col, encoding):
    with open(input_path, newline="", encoding=encoding) as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        if drug_col not in fieldnames:
            sys.exit(f"Error: column '{drug_col}' not found. Available columns: {fieldnames}")
        if container_col not in fieldnames:
            sys.exit(f"Error: column '{container_col}' not found. Available columns: {fieldnames}")
        rows = list(reader)

    drug_id_map = build_drug_id_map(row.get(drug_col, "") for row in rows)
    treatment_id_map = build_treatment_id_map(rows, container_col, drug_col, drug_id_map)

    # Output only these columns, in this order
    output_fieldnames = [container_col, "PatientID", "Container Index", drug_col, id_col, treatment_col]

    with open(output_path, "w", newline="", encoding=encoding) as f:
        writer = csv.DictWriter(f, fieldnames=output_fieldnames)
        writer.writeheader()
        for row in rows:
            drug = (row.get(drug_col) or "").strip()
            container = (row.get(container_col) or "").strip()
            writer.writerow({
                container_col: container,
                "PatientID": row.get("PatientID", ""),
                "Container Index": row.get("Container Index", ""),
                drug_col: drug,
                id_col: drug_id_map.get(drug, ""),
                treatment_col: treatment_id_map.get(container, ""),
            })

    if lookup_path:
        with open(lookup_path, "w", newline="", encoding=encoding) as f:
            writer = csv.writer(f)
            writer.writerow([drug_col, id_col])
            for drug, drug_id in drug_id_map.items():
                writer.writerow([drug, drug_id])

    logger.info(f"Processed {len(rows)} rows, {len(drug_id_map)} unique drugs, {len(set(treatment_id_map.values()))} unique treatments.")
    logger.info(f"Output written to: {output_path}")
    if lookup_path:
        logger.info(f"Lookup table written to: {lookup_path}")


def main():
    parser = argparse.ArgumentParser(description="Assign unique IDs to drugs and to drug-set treatments in a CSV.")
    parser.add_argument("input_csv", help="Path to the input CSV file")
    parser.add_argument("output_csv", help="Path to write the annotated CSV file")
    parser.add_argument("--lookup", help="Optional path to write a drug->ID lookup table CSV", default=None)
    parser.add_argument("--drug-col", default="medMedikamente", help="Name of the column containing drug names")
    parser.add_argument("--id-col", default="medMedikamenteID", help="Name of the new drug-ID column to create")
    parser.add_argument("--container-col", default="Container", help="Name of the column that groups rows into one treatment")
    parser.add_argument("--treatment-col", default="TreatmentID", help="Name of the new treatment-ID column to create")
    parser.add_argument("--encoding", default="utf-8", help="File encoding (try 'latin1' or 'cp1252' if you hit decode errors)")
    args = parser.parse_args()

    process(
        args.input_csv, args.output_csv, args.lookup,
        args.drug_col, args.id_col, args.container_col, args.treatment_col,
        args.encoding,
    )


if __name__ == "__main__":
    main()
