"""
2_Processing.py
===============
Converted from 2_Processing.ipynb.

Run from the process_data/ directory:
    python 2_Processing.py
"""

import argparse
import logging
import os
import sys
import time
import unicodedata
from pathlib import Path

import pandas as pd

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(Path(__file__).parent.parent / "KGCreation" / "logs" / "2_processing_Q_PD.log", mode="w"),
    ],
)
logger = logging.getLogger(__name__)

# Paths and shared data

path = "../data/export-2025-03-28-MECFSR_MLCR-CHARITECFC_MRI_CodesResolved/"
summary_df = pd.read_csv("../KGCreation/questionnaire.csv")
form_option = pd.read_csv("../KGCreation/FormOption.csv")


def categorize_age(age):
    """
    Categorize age into predefined age groups.

    Parameters:
    age: int or float - The age value

    Returns:
    str - The age category
    """
    try:
        age = float(age)
        if 1 <= age <= 11:
            return "Child"
        elif 12 <= age <= 17:
            return "Adolescent"
        elif 18 <= age <= 29:
            return "YoungAdult"
        elif 30 <= age <= 44:
            return "Adult"
        elif 45 <= age <= 64:
            return "Middle-agedAdult"
        elif 65 <= age <= 74:
            return "OlderAdult"
        elif age >= 75:
            return "Elderly"
        else:
            return "Unknown"  # For 0 years
    except (ValueError, TypeError):
        return "Unknown"  # For missing or invalid values


def process_csv(input_file, output_file, age_column="AlterBeiExport"):
    """
    Process the CSV file and add age category column.

    Parameters:
    input_file: str - Path to input CSV file
    output_file: str - Path to output CSV file
    age_column: str - Name of the age column to categorize
    """
    start_time = time.time()

    # Read the CSV file
    logger.info(f"Reading CSV file: {input_file}")
    read_start = time.time()
    df = pd.read_csv(input_file, delimiter=",")
    read_time = time.time() - read_start
    logger.info(f"Reading time: {read_time:.4f}s")

    # Check if age column exists
    if age_column not in df.columns:
        logger.error(f"Error: '{age_column}' column not found in the CSV file!")
        logger.error(f"Available columns: {df.columns.tolist()}")
        sys.exit(1)

    # Add the age category column
    logger.info("Adding age category column...")
    categorize_start = time.time()
    df["AgeCategory"] = df[age_column].apply(categorize_age)
    categorize_time = time.time() - categorize_start
    logger.info(f"Categorization time: {categorize_time:.4f}s")
    # Display statistics
    logger.info("\nAge Category Distribution:")
    logger.info(df["AgeCategory"].value_counts().sort_index())

    # sorts visits per patient by date, and adds a VisitOrder column with sequential values (0, 1, ...)
    if "Datum" in df.columns:
        df = df.drop(columns=["Container"])
        df1 = pd.read_csv(
            path + "Terminblatt.csv", usecols=["PatientID", "Container", "Container Index"]
        )
        df = df.merge(
            df1, left_on=["PatientID", "Dokument"], right_on=["PatientID", "Container"], how="left"
        )

        # df["_Datum_sort"] = pd.to_datetime(df["Datum"], dayfirst=True)
        # df = df.sort_values(["PatientID", "_Datum_sort"]).reset_index(drop=True)
        # df = df.drop(columns=["_Datum_sort"])
        #
        # df['VisitOrder'] = df.groupby('PatientID').cumcount()

    # Save the updated CSV
    logger.info(f"\nSaving updated CSV to: {output_file}")
    df.to_csv(output_file, index=False)

    total_time = time.time() - start_time
    logger.info(f"Total process_csv time: {total_time:.4f}s")
    return df


def process_questionnaire_files(summary_df, form_option, path, files_to_skipp):
    """
    Main function to process all questionnaire files based on summary_with_id.csv
    """
    start_time = time.time()
    # files_to_skipp = []
    result_rows_visit = []
    result_rows = []
    file_processing_times = []
    # Build once before process_questionnaire_files runs
    lookup = {
        (row["idQuestionnaire"], row["field"], str(row["Meaning (de)"])): row["code"]
        for _, row in form_option.iterrows()
    }
    # Process each file
    for index, row in summary_df.iterrows():
        file_start = time.time()
        id_questionnaire = row["idQuestionnaire"]
        filename = row["Filename"]

        if filename in files_to_skipp:
            if not os.path.exists(path + filename):
                logger.warning(
                    f"{filename} will be processed separately. Simplified version of the KG ..."
                )
                files_to_skipp.append(filename)
                continue
            df = pd.read_csv(path + filename)
            df.to_csv("../KGCreation/Patient-Questionnaire/" + filename, index=False)
            continue

        logger.info(f"\nProcessing: {filename} (ID: {id_questionnaire})")

        if not os.path.exists(path + filename):
            logger.warning(f"{filename} not found, skipping...")
            files_to_skipp.append(filename)
            continue

        try:
            df = pd.read_csv(path + filename, keep_default_na=False)
            logger.info(f"Loaded {filename}: {len(df)} rows, {len(df.columns)} columns")

            if "Status" not in df.columns:
                logger.warning(f"'Status' column not found in {filename}, skipping...")
                files_to_skipp.append(filename)
                continue

            if "Container" not in df.columns:
                logger.warning(f"'Container' column not found in {filename}, skipping...")
                files_to_skipp.append(filename)
                continue

            status_index = df.columns.get_loc("Status")
            columns_after_status = df.columns[status_index + 1 :].tolist()

            if not columns_after_status:
                logger.warning(f"No columns found after 'Status' in {filename}, skipping...")
                files_to_skipp.append(filename)
                continue

            logger.info(f"Found {len(columns_after_status)} columns to process after 'Status'")

            flag = True
            field = None
            row_processing_start = time.time()

            # Process each row in the dataframe
            for _, data_row in df.iterrows():
                dokument = data_row.get("Dokument", "")
                container = data_row.get("Container", "")
                patient_id = data_row.get("PatientID", "")

                for field in columns_after_status:
                    value = data_row[field]

                    if pd.isna(value) or value == "":
                        continue
                    if isinstance(value, str):
                        value = (
                            unicodedata.normalize("NFKD", value)
                            .encode("ascii", "ignore")
                            .decode("ascii")
                        )

                    # filtered = form_option[
                    #     (form_option["idQuestionnaire"] == id_questionnaire) &
                    #     (form_option["field"] == field) &
                    #     (form_option["Meaning (de)"] == str(value))
                    #     ]
                    #
                    # if filtered.empty:
                    #     logger.info(f"No matching record found: value {str(value)}, field {field}")
                    #     continue
                    #
                    # code_value = filtered.iloc[0]["code"]
                    code_value = lookup.get((id_questionnaire, field, str(value)))
                    if code_value is None:
                        logger.warning(f"No matching record found: value {value!s}, field {field}")
                        continue

                    if pd.isna(container) or container == "":
                        result_rows.append(
                            {
                                "idQuestionnaire": id_questionnaire,
                                "field": field,
                                "code": int(code_value),
                                "Dokument": dokument,
                                "PatientID": patient_id,
                                "Meaning (de)": str(value),
                            }
                        )
                    else:
                        visit_order = data_row.get("Container Index", "")
                        result_rows_visit.append(
                            {
                                "idQuestionnaire": id_questionnaire,
                                "field": field,
                                "code": int(code_value),
                                "Dokument": dokument,
                                "Container": int(container),
                                "PatientID": patient_id,
                                "Meaning (de)": str(value),
                                "VisitOrder": int(visit_order),
                            }
                        )
                    flag = False

            row_processing_time = time.time() - row_processing_start
            logger.info(f"Row processing time for {filename}: {row_processing_time:.4f}s")

            if flag:
                logger.info(f"No valid data extracted from {filename}")
                files_to_skipp.append(filename)

        except Exception as e:
            logger.error(
                f"Error processing {filename}: {e!s}, field {field}, value {data_row.get(field, 'N/A') if 'data_row' in locals() else 'N/A'}"
            )
            continue

        file_time = time.time() - file_start
        file_processing_times.append((filename, file_time))
        logger.info(f"Total time for {filename}: {file_time:.4f}s")

    result_df = pd.DataFrame(result_rows)
    result_visit_df = pd.DataFrame(result_rows_visit)

    logger.info(f"Saved {len(result_rows)} processed records")
    logger.info(f"Saved {len(result_rows_visit)} processed records (visits)")

    result_df.to_csv("../KGCreation/Questions&Answers.csv", index=False)
    result_visit_df.to_csv("../KGCreation/Questions&Answers_visits.csv", index=False)

    total_time = time.time() - start_time
    logger.info(f"\nTotal processing time: {total_time:.4f}s")
    logger.info("File processing times:")
    for fname, ftime in file_processing_times:
        logger.info(f"  {fname}: {ftime:.4f}s")

    logger.info("\nProcessing complete!")
    return files_to_skipp


def main():
    # Step 1 — add age category to Personenvariablen.csv
    input_file = path + "Personenvariablen.csv"
    output_file = "../KGCreation/Personenvariablen_with_age_category.csv"
    df = process_csv(input_file, output_file, age_column="AlterBeiExport")

    # Step 2 — add age category to Container.csv
    input_file_container = path + "Container.csv"
    output_file_container = "../KGCreation/Container_with_age_category.csv"
    df_container = process_csv(
        input_file_container, output_file_container, age_column="AlterBeiContainer"
    )

    # Step 3 — process all questionnaire files
    # In Pipeline B these files are handled by map_column_to_id.py instead
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-mapped-files", action="store_true")
    args, _ = parser.parse_known_args()

    files_to_skipp = (
        [
            "medMedikamentenList.csv",
            "DiaBTICDselection.csv",
            "onsetInfektSympSonstigListe.csv",
            "DiagnoseBekannt.csv",
        ]
        if args.skip_mapped_files
        else []
    )
    files_to_skipp = process_questionnaire_files(summary_df, form_option, path, files_to_skipp)
    logger.info(f"\nSkipped files: {files_to_skipp}")


if __name__ == "__main__":
    main()
