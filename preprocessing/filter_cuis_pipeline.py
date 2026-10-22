#!/usr/bin/env python3
"""
CUI filtering pipeline.

Steps:
 A. Extract set of CUIs from 'cui' column of DiaBTICDselectionMetadata.csv
 B. Extract set of CUIs from 'cui' column of Symptoms_umls.csv
 C. Filter Unsymmetric_DDI_corpus.csv so that BOTH EffectorDrugID and
    AffectedDrugID are present in the drugbank_id column of
    MedMedikamentListeMetadata.csv -> save as PK_DDI.csv
 D. Extract set of CUIs from CUI_1 and CUI_2 columns of PK_DDI.csv
 E. Union CUIs from A, B, D and filter mrconso.csv, mrdef.csv, mrsty.csv
    by their CUI column -> save filtered versions.

"""

import logging
import os
from pathlib import Path

import pandas as pd

# Configure logging
logs_dir = Path(__file__).parent.parent / "KGCreation" / "logs"
logs_dir.mkdir(exist_ok=True)
log_file = logs_dir / "filter_cuis_pipeline.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_file, mode="w"),
    ],
)
logger = logging.getLogger(__name__)

METADATA_DIR = "../KGCreation/Metadata/"
SOURCE_DIR = "source/"
OUTPUT_DIR = METADATA_DIR  # all outputs go here

DIA_FILE = METADATA_DIR + "DiaBTICDselectionMetadata.csv"
SYMPTOMS_FILE = METADATA_DIR + "Symptoms_umls.csv"
MED_FILE = METADATA_DIR + "MedMedikamentListeMetadata.csv"

PK_DDI_FILE = SOURCE_DIR + "Unsymmetric_DDI_corpus.csv"
PD_DDI_FILE = SOURCE_DIR + "Symmetric_DDI_corpus.csv"
MRCONSO_FILE = SOURCE_DIR + "mrconso.csv"
MRDEF_FILE = SOURCE_DIR + "mrdef.csv"
MRSTY_FILE = SOURCE_DIR + "mrsty.csv"
UMLS_COMBINED_FILE = SOURCE_DIR + "UMLS_combined.csv"

PK_DDI_OUT = OUTPUT_DIR + "PK_DDI.csv"
PD_DDI_OUT = OUTPUT_DIR + "PD_DDI.csv"
MRCONSO_OUT = OUTPUT_DIR + "mrconso.csv"
MRDEF_OUT = OUTPUT_DIR + "mrdef.csv"
MRSTY_OUT = OUTPUT_DIR + "mrsty.csv"
UMLS_COMBINED_OUT = OUTPUT_DIR + "UMLS_combined.csv"


def get_cui_set(csv_path, column="cui"):
    """Read a CSV and return a set of non-null, stripped CUI values from the given column."""
    df = pd.read_csv(csv_path, dtype=str)
    values = df[column].dropna().astype(str).str.strip()
    values = values[values != ""]
    return set(values)


def main():
    # --- A. CUIs from DiaBTICDselectionMetadata.csv ---
    cuis_a = get_cui_set(DIA_FILE, "cui")
    logger.info(f"A. {len(cuis_a)} unique CUIs from {os.path.basename(DIA_FILE)}")

    # --- B. CUIs from Symptoms_umls.csv ---
    cuis_b = get_cui_set(SYMPTOMS_FILE, "cui")
    logger.info(f"B. {len(cuis_b)} unique CUIs from {os.path.basename(SYMPTOMS_FILE)}")

    # --- C. Filter Unsymmetric_DDI_corpus.csv by drugbank_id (both cols must match) ---
    med_df = pd.read_csv(MED_FILE, dtype=str)
    drugbank_ids = set(med_df["drugbank_id"].dropna().astype(str).str.strip())
    drugbank_ids.discard("")
    logger.info(
        f"   {len(drugbank_ids)} unique drugbank_id values from {os.path.basename(MED_FILE)}"
    )

    ddi_df = pd.read_csv(PK_DDI_FILE, dtype=str)
    mask = ddi_df["EffectorDrugID"].astype(str).str.strip().isin(drugbank_ids) & ddi_df[
        "AffectedDrugID"
    ].astype(str).str.strip().isin(drugbank_ids)
    pk_ddi_df = ddi_df[mask].copy()
    pk_ddi_df.to_csv(PK_DDI_OUT, index=False)
    logger.info(
        f"C. Filtered Unsymmetric_DDI_corpus: {len(pk_ddi_df)} / {len(ddi_df)} rows kept "
        f"(both EffectorDrugID and AffectedDrugID found in drugbank_id) -> saved to {PK_DDI_OUT}"
    )

    # --- C2. Filter Symmetric_DDI_corpus.csv by drugbank_id (both cols must match) ---
    ddi_df = pd.read_csv(PD_DDI_FILE, dtype=str)
    mask = ddi_df["Drug1ID"].astype(str).str.strip().isin(drugbank_ids) & ddi_df["Drug2ID"].astype(
        str
    ).str.strip().isin(drugbank_ids)
    pd_ddi_df = ddi_df[mask].copy()
    pd_ddi_df.to_csv(PD_DDI_OUT, index=False)
    logger.info(
        f"C. Filtered Symmetric_DDI_corpus: {len(pd_ddi_df)} / {len(ddi_df)} rows kept "
        f"(both EffectorDrugID and AffectedDrugID found in drugbank_id) -> saved to {PD_DDI_OUT}"
    )

    # --- D. CUIs from CUI_1 and CUI_2 columns of PK_DDI.csv ---
    cuis_d1 = set(pk_ddi_df["CUI_1"].dropna().astype(str).str.strip())
    cuis_d2 = set(pk_ddi_df["CUI_2"].dropna().astype(str).str.strip())
    cuis_d = cuis_d1 | cuis_d2
    cuis_d.discard("")

    # --- D2. CUIs from CUI_1 and CUI_2 columns of PD_DDI.csv ---
    cuis_d1 = set(pd_ddi_df["CUI_1"].dropna().astype(str).str.strip())
    cuis_d2 = set(pd_ddi_df["CUI_2"].dropna().astype(str).str.strip())
    cuis_d = cuis_d | cuis_d1 | cuis_d2
    cuis_d.discard("")
    logger.info(
        f"D. {len(cuis_d)} unique CUIs from CUI_1/CUI_2 columns of PK_DDI.csv and PD_DDI.csv"
    )

    # --- E. Union of all CUIs, then filter mrconso/mrdef/mrsty ---
    all_cuis = cuis_a | cuis_b | cuis_d
    logger.info(f"E. Union of A + B + D = {len(all_cuis)} unique CUIs total")

    for path, out_path in [
        (MRCONSO_FILE, MRCONSO_OUT),
        (MRDEF_FILE, MRDEF_OUT),
        (MRSTY_FILE, MRSTY_OUT),
        (UMLS_COMBINED_FILE, UMLS_COMBINED_OUT),
    ]:
        df = pd.read_csv(path, dtype=str)
        filtered = df[df["CUI"].str.strip().isin(all_cuis)]
        filtered.to_csv(out_path, index=False)
        logger.info(f"   {out_path}: {len(filtered)}/{len(df)} rows kept -> {out_path}")

    logger.info("\nDone. Outputs written to:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
