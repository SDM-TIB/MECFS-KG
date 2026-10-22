#!/usr/bin/env python3
"""
Build a mapping file: medMedikamente, TreatmentID, drugbank_id

Source 1: medMedikamentenListFinal.csv
    - columns used: TreatmentID, medMedikamente

Source 2: MedMedikamentListeMetadata.csv
    - columns used: label_de, drugbank_id

Logic:
    For every distinct (TreatmentID, medMedikamente) pair in source 1,
    look up medMedikamente against label_de in source 2 and attach the
    corresponding drugbank_id.

Output:
    process_data/source/medMedikamente_drugbank_mapping.csv
    with columns: medMedikamente,TreatmentID,drugbank_id
"""

import logging
from pathlib import Path

import pandas as pd
from process_drug_treatment_ids import process as process_drug_treatment_ids
from pyDatalog import pyDatalog
from pyDatalog.pyDatalog import assert_fact

# Configure logging
logs_dir = Path(__file__).parent.parent / "KGCreation" / "logs"
logs_dir.mkdir(exist_ok=True)
log_file = logs_dir / "build_ddi_graph.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_file, mode="w"),
    ],
)
logger = logging.getLogger(__name__)

# ---- paths -----------------------------------------------------------
SRC_DIR = "../KGCreation"
META_DIR = "../KGCreation/Metadata"

MED_LIST_FILE = f"{SRC_DIR}/IndicationTreatment.csv"
METADATA_FILE = f"{META_DIR}/MedMedikamentListeMetadata.csv"
PK_DDI_FILE = f"{META_DIR}/PK_DDI.csv"
PD_DDI_FILE = f"{META_DIR}/PD_DDI.csv"

# OUTPUT_FILE = f"{SRC_DIR}/medMedikamente_drugbank_mapping.csv"
UNION_OUTPUT_FILE = f"{META_DIR}/ddi_union.csv"

MED_COL = "medMedikamente"
TREATMENT_COL = "TreatmentID"
LABEL_COL = "label_de"
DRUGBANK_COL = "drugbank_id"

PK_ID_COLS = ("EffectorDrugID", "AffectedDrugID")
PK_COLS = [
    "EffectorDrugID",
    "AffectedDrugID",
    "EffectorDrugLabel",
    "AffectedDrugLabel",
    "Adverse events",
    "Impact",
    "CUI_AdverseEvent",
]

PD_ID_COLS = ("Drug1ID", "Drug2ID")
PD_COLS = [
    "Drug1ID",
    "Drug2ID",
    "Drug1Label",
    "Drug2Label",
    "Adverse events",
    "Impact",
    "CUI_AdverseEvent",
]

# rename PD_DDI columns to match PK_DDI naming so union has one consistent schema
PD_TO_PK_RENAME = {
    "Drug1ID": "EffectorDrugID",
    "Drug2ID": "AffectedDrugID",
    "Drug1Label": "EffectorDrugLabel",
    "Drug2Label": "AffectedDrugLabel",
}


def read_csv_robust(path: str) -> pd.DataFrame:
    """Read a CSV auto-detecting the delimiter (',' or ';'), UTF-8/Latin-1 safe."""
    try:
        return pd.read_csv(path, sep=None, engine="python", encoding="utf-8")
    except UnicodeDecodeError:
        return pd.read_csv(path, sep=None, engine="python", encoding="latin-1")


def normalize(series: pd.Series) -> pd.Series:
    """Trim whitespace and lowercase for robust matching, keep original separately."""
    return series.astype(str).str.strip()


def medication_to_drugbank():
    # --- load ----------------------------------------------------------
    med_df = read_csv_robust(MED_LIST_FILE)
    meta_df = read_csv_robust(METADATA_FILE)

    # --- distinct (TreatmentID, medMedikamente) pairs -------------------
    pairs = med_df[[TREATMENT_COL, MED_COL]].drop_duplicates().copy()

    # --- normalize keys for matching ------------------------------------
    pairs["_match_key"] = normalize(pairs[MED_COL]).str.lower()
    meta_df["_match_key"] = normalize(meta_df[LABEL_COL]).str.lower()

    meta_lookup = meta_df[["_match_key", DRUGBANK_COL]]

    # --- merge -----------------------------------------------------------
    result = pairs.merge(meta_lookup, on="_match_key", how="left")
    result = result[[MED_COL, TREATMENT_COL, DRUGBANK_COL]]

    # --- report unmatched --------------------------------------------------
    unmatched = result[result[DRUGBANK_COL].isna()]
    if not unmatched.empty:
        unmatched_meds = sorted(unmatched[MED_COL].astype(str).unique())
        logger.warning(
            f"WARNING: {len(unmatched_meds)} distinct '{MED_COL}' value(s) had no match in "
            f"'{LABEL_COL}' and will have empty {DRUGBANK_COL}:"
        )
        for m in unmatched_meds:
            logger.warning(f"  - {m}")

    # --- save --------------------------------------------------------------
    # result.to_csv(OUTPUT_FILE, index=False)
    logger.info(f"\nDone. {len(result)}")
    logger.info(f"Matched: {len(result) - len(unmatched)} / {len(result)}")
    return result


def combine_col(corpus, cols):
    # corpus = corpus.apply(lambda x: x.astype(str).str.lower())
    name = "_".join(cols)
    corpus[name] = corpus[cols].apply(lambda x: "_".join(x.values.astype(str)), axis=1)
    return corpus


def store_pharmacokinetic_ddi(effect):
    if effect in ["Excretion_rate", "Excretory_function", "Excretion"]:
        effect = "excretion"
    elif effect in ["Process_of_absorption", "Absorption"]:
        effect = "absorption"
    elif effect in [
        "Serum_concentration",
        "Serum_concentration_of",
        "Serum_level",
        "Serum_globulin_level",
        "Metabolite",
        "Active_metabolites",
    ]:
        effect = "serum_concentration"
    elif effect in ["Metabolism"]:
        effect = "metabolism"
    # else:
    #    return 'pharmacodynamic'
    return effect


def rename_impact(impact):
    if impact in ["Increase", "Higher", "Worsening"]:
        return "increase"
    return "decrease"


def build_ddi_union(result: pd.DataFrame) -> pd.DataFrame:
    """
    For each TreatmentID, take its set of drugbank_id values (from `result`) and pull
    matching drug-drug interaction rows from PK_DDI.csv (EffectorDrugID/AffectedDrugID)
    and PD_DDI.csv (Drug1ID/Drug2ID), tag them with that TreatmentID, and build a
    per-TreatmentID `union` dataframe. All per-TreatmentID unions are collected and
    also concatenated into one overall dataframe for saving
    """
    pk_df = read_csv_robust(PK_DDI_FILE)
    pd_df = read_csv_robust(PD_DDI_FILE)

    treatment_drugs = result.groupby(TREATMENT_COL)[DRUGBANK_COL].apply(lambda s: set(s.dropna()))

    all_unions = []

    for treatment_id, drug_ids in treatment_drugs.items():
        pk_match = pk_df[
            pk_df[PK_ID_COLS[0]].isin(drug_ids) & pk_df[PK_ID_COLS[1]].isin(drug_ids)
        ][PK_COLS].copy()
        pk_match[TREATMENT_COL] = treatment_id

        pd_match = pd_df[
            pd_df[PD_ID_COLS[0]].isin(drug_ids) & pd_df[PD_ID_COLS[1]].isin(drug_ids)
        ][PD_COLS].copy()
        pd_match = pd_match.rename(columns=PD_TO_PK_RENAME)
        pd_match[TREATMENT_COL] = treatment_id

        union = pd.concat([pk_match, pd_match], ignore_index=True, sort=False)
        union = union.rename(columns={"Adverse events": "Effect"})
        union["Effect"] = union["Effect"].apply(store_pharmacokinetic_ddi)
        union["Impact"] = union["Impact"].apply(rename_impact)
        union = combine_col(union, ["Effect", "Impact"])

        logger.info(
            f"TreatmentID={treatment_id}: {len(drug_ids)} drug(s), "
            f"{len(pk_match)} PK match(es), {len(pd_match)} PD match(es)"
        )

        set_dsd_label = set(union[PK_COLS[2]].unique()) | set(union[PK_COLS[3]].unique())
        if len(set_dsd_label) == 0:
            continue
        # logger.info(set_dsd_label)
        # logger.info(union)

        graph_ddi = get_graph_enriched(union, set_dsd_label)
        # logger.info(graph_ddi)
        # break

        all_unions.append(graph_ddi)

    union_all = pd.concat(all_unions, ignore_index=True, sort=False)

    union_all.to_csv(UNION_OUTPUT_FILE, index=False)
    logger.info(f"\nDDI union: {len(union_all)} rows written to:\n  {UNION_OUTPUT_FILE}")

    return union_all


def get_indirect_ddi(indirect_ddi, dsd, label_to_id):
    deduced_ddi = inferred_rdf_star_triple(C, dsd, T)
    for i in range(len(deduced_ddi)):
        effector_label = deduced_ddi[i][0]
        effect_impact = deduced_ddi[i][1]
        effect, impact = effect_impact.rsplit("_", 1)
        x = {
            "EffectorDrugID": [label_to_id.get(effector_label)],
            "AffectedDrugID": [label_to_id.get(dsd)],
            "EffectorDrugLabel": [effector_label],
            "AffectedDrugLabel": [dsd],
            "Effect": [effect],
            "Impact": [impact],
            "Effect_Impact": [effect_impact],
            "CUI_AdverseEvent": [label_to_id.get(effect)],
        }
        indirect_ddi = pd.concat([indirect_ddi, pd.DataFrame(data=x)])
    return indirect_ddi


# # Whole Graph enriched
def get_graph_enriched(union, set_dsd_label):
    set_DDIs = union.copy()
    build_datalog_model(set_DDIs[["EffectorDrugLabel", "AffectedDrugLabel", "Effect_Impact"]])

    label_to_id = {
        **dict(zip(union["EffectorDrugLabel"], union["EffectorDrugID"])),
        **dict(zip(union["AffectedDrugLabel"], union["AffectedDrugID"])),
        **dict(zip(union["Effect"], union["CUI_AdverseEvent"])),
    }
    treatment_id = union[TREATMENT_COL].iloc[0]

    indirect_ddi = pd.DataFrame(columns=union.columns)
    for dsd in set_dsd_label:
        indirect_ddi = get_indirect_ddi(indirect_ddi, dsd, label_to_id)

    indirect_ddi[TREATMENT_COL] = treatment_id

    set_DDIs["Deduced"] = "no"
    key_cols = ["EffectorDrugLabel", "AffectedDrugLabel", "Effect_Impact"]
    set_keys = set(map(tuple, set_DDIs[key_cols].values))
    indirect_ddi["Deduced"] = indirect_ddi[key_cols].apply(
        lambda r: "no" if tuple(r) in set_keys else "yes", axis=1
    )

    graph_ddi = pd.concat([set_DDIs, indirect_ddi])
    graph_ddi.drop_duplicates(keep="first", inplace=True)
    return graph_ddi


pyDatalog.create_terms(
    "rdf_star_triple, inferred_rdf_star_triple, wedge, A, B, C, T, T2, wedge_pharmacokinetic"
)


def build_datalog_model(union):
    pyDatalog.clear()
    for d in union.values:
        # Extensional Database
        assert_fact("rdf_star_triple", d[0], d[1], d[2])
    # Intentional Database
    inferred_rdf_star_triple(A, B, T) <= rdf_star_triple(A, B, T)  # & (T._in(ddiTypeToxicity))
    inferred_rdf_star_triple(A, C, T2) <= inferred_rdf_star_triple(A, B, T) & rdf_star_triple(
        B, C, T2
    ) & (T._in(ddiTypeToxicity)) & (T2._in(ddiTypeToxicity)) & (A != C)

    inferred_rdf_star_triple(A, B, T) <= rdf_star_triple(
        A, B, T
    )  # & (T._in(ddiTypeEffectiveness))
    inferred_rdf_star_triple(A, C, T2) <= inferred_rdf_star_triple(A, B, T) & rdf_star_triple(
        B, C, T2
    ) & (T._in(ddiTypeEffectiveness)) & (T2._in(ddiTypeEffectiveness)) & (A != C)

    wedge(A, B, C, T, T2) <= inferred_rdf_star_triple(A, B, T) & inferred_rdf_star_triple(
        B, C, T2
    ) & (A != C)

    wedge_pharmacokinetic(A, B, C, T, T2) <= inferred_rdf_star_triple(
        A, B, T
    ) & inferred_rdf_star_triple(B, C, T2) & (T._in(pharmacokinetic_ddi)) & (
        T2._in(pharmacokinetic_ddi)
    ) & (A != C)


ddiTypeToxicity = [
    "serum_concentration_increase",
    "metabolism_decrease",
    "absorption_increase",
    "excretion_decrease",
]
ddiTypeEffectiveness = [
    "serum_concentration_decrease",
    "metabolism_increase",
    "absorption_decrease",
    "excretion_increase",
]
pharmacokinetic_ddi = ddiTypeToxicity + ddiTypeEffectiveness


RAW_MED_LIST_FILE = "../data/export-2025-03-28-MECFSR_MLCR-CHARITECFC_MRI_CodesResolved/medMedikamentenList.csv"


def main():
    process_drug_treatment_ids(
        RAW_MED_LIST_FILE,
        MED_LIST_FILE,
        None,
        "medMedikamente",
        "medMedikamenteID",
        "Container",
        "TreatmentID",
        "utf-8",
    )
    result = medication_to_drugbank()
    build_ddi_union(result)


if __name__ == "__main__":
    main()
