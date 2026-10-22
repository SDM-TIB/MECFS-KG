import logging
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# Configure logging
logs_dir = Path(__file__).parent.parent / "KGCreation" / "logs"
logs_dir.mkdir(exist_ok=True)
log_file = logs_dir / "1_process_questionnaires.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_file, mode="w"),
    ],
)
logger = logging.getLogger(__name__)


def remove_accents(text):
    if isinstance(text, str):
        return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return text


def process_questionnaire_data(excel_file_path):
    """
    Process the Excel file to create two CSV files:
    1. Modified Summary sheet with idQuestionnaire column
    2. Expanded categories table with one row per category per questionnaire
    """

    # Read the Summary sheet with engine_kwargs to fix read_only mode issues
    summary_df = pd.read_excel(
        excel_file_path,
        sheet_name="Summary",
        engine="openpyxl",
        engine_kwargs={"keep_links": False},
    )

    # Step 1: Add idQuestionnaire column at the first position
    summary_df.insert(0, "idQuestionnaire", [f"q{i + 1:02d}" for i in range(len(summary_df))])

    # Apply to all string columns in the DataFrame
    summary_df = summary_df.applymap(remove_accents)
    summary_df.to_csv("../KGCreation/questionnaire.csv", index=False, encoding="utf-8")

    #     summary_df.to_csv('questionnaire.csv', index=False, encoding='utf-8-sig')
    logger.info(f"Created questionnaire.csv with {len(summary_df)} rows")

    # Step 2: Create expanded categories table
    expanded_rows = []

    for _, row in summary_df.iterrows():
        questionnaire_id = row["idQuestionnaire"]
        categories_str = row["Categories"]

        # Split categories by comma and strip whitespace
        if pd.notna(categories_str):  # Check if not NaN
            categories = [cat.strip() for cat in categories_str.split(",")]

            for category in categories:
                expanded_rows.append({"idQuestionnaire": questionnaire_id, "Category": category})

    # Create DataFrame from expanded rows
    expanded_df = pd.DataFrame(expanded_rows)

    # Save the expanded categories table
    expanded_df = expanded_df.applymap(remove_accents)
    expanded_df.to_csv(
        "../KGCreation/questionnaire_categories.csv", index=False, encoding="utf-8"
    )
    #     expanded_df.to_csv('questionnaire_categories.csv', index=False, encoding='utf-8-sig')
    logger.info(f"Created questionnaire_categories.csv with {len(expanded_df)} rows")

    return summary_df, expanded_df


def create_form_tables(excel_file_path, summary_csv_path):
    """
    Create two tables from the Excel questionnaire data:
    1. Form table with questionnaire structure
    2. FormOption table with option meanings
    """

    # Read the summary file to get the mapping
    summary_df = pd.read_csv(summary_csv_path)

    # Create a mapping from filename (without .csv) to idQuestionnaire
    filename_to_id = {}
    for _, row in summary_df.iterrows():
        filename = row["Filename"]
        if pd.notna(filename) and filename.endswith(".csv"):
            clean_filename = filename.replace(".csv", "")
            filename_to_id[clean_filename] = row["idQuestionnaire"]

    logger.info(f"Found {len(filename_to_id)} questionnaires to process")

    # Get all sheet names from Excel file
    excel_file = pd.ExcelFile(excel_file_path, engine="openpyxl")
    all_sheets = excel_file.sheet_names

    # Remove 'Summary' sheet
    data_sheets = [sheet for sheet in all_sheets if sheet != "Summary"]

    # Find matching sheets
    matching_sheets = [sheet for sheet in data_sheets if sheet in filename_to_id]

    logger.info(f"Found {len(matching_sheets)} matching sheets")

    # Initialize lists to store data
    form_data = []
    form_option_data = []

    # Process each matching sheet
    for sheet_name in matching_sheets:
        try:
            # Read the sheet with engine_kwargs  to avoid read_only issues
            sheet_df = pd.read_excel(
                excel_file_path,
                sheet_name=sheet_name,
                engine="openpyxl",
                engine_kwargs={"keep_links": False},
            )

            # Get the questionnaire ID
            questionnaire_id = filename_to_id[sheet_name]

            # Check if required columns exist
            required_columns = [
                "Field",
                "Label (de)",
                "Label (en)",
                "FieldType",
                "IsCategorical",
                "Ontology Class",
                "Ontology Property",
                "Code",
                "Meaning (de)",
                "Meaning (en)",
            ]
            if not all(col in sheet_df.columns for col in required_columns):
                logger.warning(f"Sheet {sheet_name} missing required columns. Skipping.")
                continue

            # Process Form table data
            #             form_sheet_data = sheet_df[required_columns].copy()
            form_sheet_data = sheet_df.copy()
            form_sheet_data["idQuestionnaire"] = questionnaire_id

            # Rename columns to match target schema
            form_sheet_data = form_sheet_data.rename(
                columns={
                    "Label (en)": "label",
                    "Label (de)": "label (de)",
                    "Field": "field",
                    "FieldType": "fieldType",
                    "IsCategorical": "isCategory",
                    "Ontology Class": "ontologyClass",
                    "Ontology Property": "ontologyProperty",
                }
            )

            # Filter and Reorder columns
            form_sheet_data = form_sheet_data[
                [
                    "idQuestionnaire",
                    "field",
                    "label",
                    "label (de)",
                    "fieldType",
                    "isCategory",
                    "ontologyClass",
                    "ontologyProperty",
                ]
            ]

            # Remove duplicates for this sheet
            form_sheet_data = form_sheet_data.drop_duplicates()
            form_data.append(form_sheet_data)

            # Process FormOption table data (only if 'Meaning (en)' column exists)
            #             if 'Meaning (en)' in sheet_df.columns:
            # Filter rows that have meaning (not null and not empty)
            # option_data = sheet_df[sheet_df['Meaning (en)'].notna() & (sheet_df['Meaning (en)'] != '')].copy()
            option_data = sheet_df[
                sheet_df["Meaning (de)"].notna() & (sheet_df["Meaning (de)"] != "")
            ].copy()

            if not option_data.empty:
                option_sheet_data = option_data[
                    ["Field", "Meaning (en)", "Meaning (de)", "Code"]
                ].copy()
                option_sheet_data["idQuestionnaire"] = questionnaire_id

                # Rename columns
                option_sheet_data = option_sheet_data.rename(
                    columns={"Field": "field", "Code": "code"}
                )

                # Reorder columns
                option_sheet_data = option_sheet_data[
                    ["idQuestionnaire", "field", "Meaning (en)", "Meaning (de)", "code"]
                ]
                # Remove duplicates for this sheet
                option_sheet_data = option_sheet_data.drop_duplicates()
                # Handle NA values in code column with pd.to_numeric
                option_sheet_data["code"] = pd.to_numeric(
                    option_sheet_data["code"], errors="coerce"
                ).astype("Int64")
                form_option_data.append(option_sheet_data)
            else:
                logger.info(f"option_data.empty {sheet_name} (ID: {questionnaire_id})")

            logger.info(f"Processed {sheet_name} (ID: {questionnaire_id})")

        except Exception as e:
            logger.error(f"Error processing sheet {sheet_name}: {e!s}")
            continue

    # Combine all data
    if form_data:
        form_df = pd.concat(form_data, ignore_index=True)
        # Remove duplicates across all sheets
        original_count = len(form_df)
        form_df = form_df.drop_duplicates()
        deduplicated_count = len(form_df)

        # Convert empty strings to NaN
        form_df = form_df.replace("", np.nan)
        # Drop rows with any NaN values
        form_df = form_df.dropna()
        # Save Form table
        form_df = form_df.applymap(remove_accents)
        form_df.to_csv("../KGCreation/Form.csv", index=False, encoding="utf-8")
        logger.info(
            f"\nCreated Form.csv with {deduplicated_count} rows (removed {original_count - deduplicated_count} duplicates)"
        )
    else:
        logger.info("No form data found")
        form_df = pd.DataFrame()

    if form_option_data:
        form_option_df = pd.concat(form_option_data, ignore_index=True)
        # Remove duplicates across all sheets
        original_count = len(form_option_df)
        form_option_df = form_option_df.drop_duplicates()
        deduplicated_count = len(form_option_df)
        # form_option_df['code'] = form_option_df['code'].astype(int)

        # Save FormOption table
        text_cols = form_option_df.select_dtypes(include="object").columns
        form_option_df[text_cols] = form_option_df[text_cols].applymap(remove_accents)

        # form_option_df = form_option_df.applymap(remove_accents)
        # logger.info('final form:')
        # display(form_option_df.dtypes, form_option_df)
        form_option_df.to_csv("../KGCreation/FormOption.csv", index=False, encoding="utf-8")
        logger.info(
            f"Created FormOption.csv with {deduplicated_count} rows (removed {original_count - deduplicated_count} duplicates)"
        )
    else:
        logger.info("No form option data found")
        form_option_df = pd.DataFrame()

    # Print summary statistics
    logger.info("\n=== PROCESSING SUMMARY ===")
    logger.info(f"Total questionnaires in summary: {len(summary_df)}")
    logger.info(f"Sheets found in Excel file: {len(data_sheets)}")
    logger.info(f"Matching sheets processed: {len(matching_sheets)}")

    if not form_df.empty:
        logger.info(f"Unique questionnaires in Form table: {form_df['idQuestionnaire'].nunique()}")
        logger.info(f"Unique fields in Form table: {form_df['field'].nunique()}")
    #         logger.info(f"Field types: {sorted(form_df['fieldType'].unique())}")

    if not form_option_df.empty:
        logger.info(
            f"Unique questionnaires in FormOption table: {form_option_df['idQuestionnaire'].nunique()}"
        )
        logger.info(f"Unique fields in FormOption table: {form_option_df['field'].nunique()}")

    return form_df, form_option_df


def show_sample_data(form_df, form_option_df, n_samples=5):
    """Display sample data from both tables"""
    logger.info("\n=== FORM TABLE SAMPLE ===")
    if not form_df.empty:
        logger.info(f"\nForm table shape: {form_df.shape}")
        logger.info(f"Unique questionnaires in Form: {form_df['idQuestionnaire'].nunique()}")
        logger.info(f"Unique fields in Form: {form_df['field'].nunique()}")

    logger.info("\n=== FORM OPTION TABLE SAMPLE ===")
    if not form_option_df.empty:
        logger.info(f"\nFormOption table shape: {form_option_df.shape}")
        logger.info(
            f"Unique questionnaires in FormOption: {form_option_df['idQuestionnaire'].nunique()}"
        )
        logger.info(f"Unique fields in FormOption: {form_option_df['field'].nunique()}")


def main():
    # Step 1 — Process the Excel file to create two CSV files
    summary_df, expanded_df = process_questionnaire_data("../data/consolidated_metadata.xlsx")

    # Step 2 — Create two tables from the Excel questionnaire data
    form_df, form_option_df = create_form_tables(
        "../data/consolidated_metadata.xlsx", "../KGCreation/questionnaire.csv"
    )

    # Step 3 — Display statistics from both tables
    show_sample_data(form_df, form_option_df)


if __name__ == "__main__":
    main()
