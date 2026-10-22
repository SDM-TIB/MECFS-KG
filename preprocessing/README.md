# SemanticDataIntegration_KGC

## Prerequisites

Before running anything, make sure the following files exist:

- **Questionnaires:** `Questionnaire/data/export-2025-03-28-MECFSR_MLCR-CHARITECFC_MRI_CodesResolved/`
- **Metadata Excel:** `Questionnaire/data/consolidated_metadata.xlsx`

All scripts must be run from inside the `Questionnaire/process_data/` directory.

---

## Installation

Install the required Python dependencies before running any pipeline:

```bash
pip install -r ../requirements.txt
```

---

## Pipeline A — Complete KG

```bash
cd Questionnaire/process_data
python run_pipeline_v1.py
```

**Steps it runs:**
1. `1_process_questionnaires.py` — parses the metadata Excel, produces `questionnaire.csv`, `questionnaire_categories.csv`, `Form.csv`, `FormOption.csv`
2. `2_processing_Q_PD.py` — processes patient-level CSVs, produces `Questions&Answers.csv` and `Questions&Answers_visits.csv`
3. `add_category_column.py` — merges category info into the patient data files
4. `build_ddi_graph.py` — enriched DDI graph
5. `rdfizer -c config_v1.ini` — generates the KG

---

## Pipeline B — KG normalization

Same as Pipeline A but adds a mapping step that replaces symptom labels with UMLS CUIs and drug names with DrugBank IDs. Uses `config_v2.ini` to generate a KG.

```bash
cd Questionnaire/process_data
python run_pipeline_v2.py
```

**Steps it runs:**
1. `1_process_questionnaires.py`
2. `2_processing_Q_PD.py`
3. `map_column_to_id.py` — replaces symptom labels → CUI, drug names → DrugBank ID
4. `add_category_column.py`
5. `rdfizer -c config_v2.ini` — generates the KG

---

## Logs

Each pipeline writes a log per script to `Questionnaire/LongCovid_Final/logs/`.
Check those files if a step fails.

---

## Output files to commit to GitHub

After a successful run, commit these files from `Questionnaire/LongCovid_Final/`:

- `logs/1_process_questionnaires.log`
- `logs/2_processing_Q_PD.log`
- `logs/add_category_column.log`
- `logs/build_ddi_graph.log`
- `logs/map_column_to_id.log` *(Pipeline B only)*
