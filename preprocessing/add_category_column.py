import logging
from pathlib import Path

import pandas as pd

# Configure logging
logs_dir = Path(__file__).parent.parent / "KGCreation" / "logs"
logs_dir.mkdir(exist_ok=True)
log_file = logs_dir / "add_category_column.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(log_file, mode="w"),
    ],
)
logger = logging.getLogger(__name__)

BASE = "../KGCreation/"

categories = pd.read_csv(BASE + "questionnaire_categories.csv")[["idQuestionnaire", "Category"]]

configs = [
    (
        "Questions&Answers.csv",
        ["idQuestionnaire", "PatientID", "Category"],
        "Questions&Answers_categories.csv",
    ),
    (
        "Questions&Answers_visits.csv",
        ["idQuestionnaire", "PatientID", "VisitOrder", "Category"],
        "Questions&Answers_visits_categories.csv",
    ),
]

for input_file, cols, output_file in configs:
    df = pd.read_csv(BASE + input_file)
    df = df.merge(categories, on="idQuestionnaire", how="left")[cols].drop_duplicates()
    df.to_csv(BASE + output_file, index=False)
    logger.info(f"Saved {len(df)} rows => {output_file}")
