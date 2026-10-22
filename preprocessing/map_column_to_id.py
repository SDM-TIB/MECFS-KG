"""
Generic function that replaces values in a questionnaire column with IDs
from a reference/vocabulary file (e.g. CUI for symptoms, drugbank_id for drugs).
"""

import logging
from pathlib import Path

import pandas as pd

# Configure logging
logs_dir = Path(__file__).parent.parent / "KGCreation" / "logs"
logs_dir.mkdir(exist_ok=True)
log_file = logs_dir / "map_column_to_id.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_file, mode="w"),
    ],
)
logger = logging.getLogger(__name__)

# BASE = "../data/export-2025-03-28-MECFSR_MLCR-CHARITECFC_MRI_CodesResolved/"
BASE_VOCAB = "../KGCreation/Metadata/"
BASE_EXPORT = "../KGCreation/Patient-Questionnaire/"


def map_column_to_id(input_file, vocab_file, col, index_col, value_col):
    """
    Replace values in col with the matching value_col from vocab_file.

    Args:
        input_file  : path to the questionnaire CSV to modify
        vocab_file  : path to the reference/vocabulary CSV
        col         : column in the questionnaire whose values will be replaced
        index_col   : column in the vocabulary used as the lookup key
        value_col   : column in the vocabulary whose value replaces the questionnaire value
    """
    df = pd.read_csv(input_file)
    vocab = pd.read_csv(vocab_file)

    # dupes = vocab[vocab.duplicated(subset=index_col, keep=False)]
    # logger.info(dupes.sort_values(index_col))

    lookup = vocab[[index_col, value_col]].drop_duplicates()

    unmatched = df[col].dropna().loc[~df[col].dropna().isin(lookup[index_col])].unique()
    if len(unmatched):
        logger.warning(f"  Warning: {len(unmatched)} unmatched values in '{col}':")
        for v in unmatched:
            logger.warning(f" '{v}'")

    df = df.merge(lookup.rename(columns={index_col: col}), on=col, how="left")
    df[col] = df[value_col]
    df = df.drop(columns=[value_col])
    df.to_csv(input_file, index=False)


# ---------------------------------------------------------------------------
# Run for each questionnaire file
# ---------------------------------------------------------------------------

# 1. Onset symptoms => CUI
map_column_to_id(
    input_file=BASE_EXPORT + "onsetInfektSympSonstigListe.csv",
    vocab_file=BASE_VOCAB + "Symptoms_umls.csv",
    col="onsetKrankheitsbeginnInfektSympt",
    index_col="label_de",
    value_col="cui",
)

# 2. Medications => drugbank_id
map_column_to_id(
    input_file=BASE_EXPORT + "medMedikamentenList.csv",
    vocab_file=BASE_VOCAB + "MedMedikamentListeMetadata.csv",
    col="medMedikamente",
    index_col="label_de",
    value_col="drugbank_id",
)

# 3. third file here
# map_column_to_id(
#     input_file  = BASE_EXPORT / "yourFile.csv",
#     vocab_file  = BASE_VOCAB  / "yourVocab.csv",
#     output_file = BASE_OUT    / "yourFile.csv",
#     col         = "yourColumn",
#     index_col   = "lookup_key_col",
#     value_col   = "id_col",
# )
