# MECFS-KG: A Semantically Integrated Knowledge Graph of the German ME/CFS Registry

This repository holds the code, semantic mappings, ontology, SHACL shapes and SPARQL queries used to validate **MECFS-KG**.

MECFS-KG integrates longitudinal data on **1,132 patients** from the German ME/CFS Registry (MECFSR) and the Multicenter Long COVID Registry (MLCR). It covers demographics, diagnoses, symptoms, laboratory findings, medications, questionnaires (e.g. SF-36, Bell Disability Scale, MBSQ, PHQ), drug–drug interactions and biospecimen metadata. Patients data are linked to UMLS, DrugBank, Wikidata and DBpedia.

> **Patient data is not included.** The registry data is confidential, so this repository contains no patient records and no generated knowledge graph. To run the pipeline you need either authorised access to the registry export or the openly available synthetic dataset (see [Data availability](#data-availability)).


## Overview

<p align="center">
  <a href="docs/images/graphical_abstract.pdf"><img src="docs/images/graphical_abstract.png" alt="MECFS-KG workflow" width="100%"></a>
</p>

**Figure 1. MECFS-KG workflow.** Heterogeneous registry data are cleaned, annotated with standard vocabularies (UMLS, DrugBank, ICD-10) and transformed into a longitudinal knowledge graph. Knowledge graph analytics then identify drug–drug interactions and potential symptom-worsening risks.

<p align="center">
  <a href="docs/images/ontology_classes.pdf"><img src="docs/images/ontology_classes.png" alt="MECFS-KG ontology classes" width="100%"></a>
</p>

**Figure 2. Core ontology classes and relationships.** `lc:Patient` is the central class and is linked to visits, questionnaire answers, symptoms, diagnoses and medications. Symptoms and diagnoses are grounded in UMLS concepts, and drugs and drug–drug interactions are aligned with DBpedia, Wikidata and Bio2RDF.

---

## Repository structure

```
MECFS-KG/
├── preprocessing/            # Python pipeline
│   ├── run_pipeline_v1.py    # entry point (runs every step below + the RDFizer)
│   ├── 1_process_questionnaires.py
│   ├── 2_processing_Q_PD.py
│   ├── add_category_column.py
│   ├── build_ddi_graph.py    # drug-drug interaction graph (pyDatalog)
│   ├── process_drug_treatment_ids.py
│   ├── map_column_to_id.py   # symptom labels -> UMLS CUI, drug names -> DrugBank ID
│   └── filter_cuis_pipeline.py
├── KGCreation/
│   ├── Mappings/             # RML mappings (*.ttl) + RDFizer config (config_v1.ini)
│   ├── Metadata/             # ontology (LC-ontology.ttl), DDI tables, UMLS/DrugBank lookups
│   └── logs/                 # logs of the pipeline run
├── SHACL_SHAPE/              # SHACL shapes for KG validation
├── KGAnalytics/
│   ├── queries/
│   │   ├── 001_ ... 011_/query.sparql     # analytical SPARQL queries
│   │   └── competency_questions/anonymized/cq1 ... cq10/   # competency questions (CQ1-CQ10)
│   └── notebooks/            # query execution, statistics and figures
├── data/
│   └── consolidated_metadata.xlsx   # registry data dictionary (no patient data)
└── requirements.txt
```

---

## Requirements

- Python ≥ 3.10
- A SPARQL 1.1 triple store to load and query the KG

```bash
pip install -r requirements.txt
```

---

## Building the knowledge graph

1. **Add the input data** (not distributed here):
   - Registry export (or the synthetic dataset): `data/export-2025-03-28-MECFSR_MLCR-CHARITECFC_MRI_CodesResolved/`
2. **Run the pipeline** from the `preprocessing/` folder:

   ```bash
   cd preprocessing
   python run_pipeline_v1.py
   ```

   This runs, in order:

   | Step | Script | Output |
   |------|--------|--------|
   | 1 | `1_process_questionnaires.py` | `KGCreation/questionnaire.csv`, `questionnaire_categories.csv`, `Form.csv`, `FormOption.csv` |
   | 2 | `2_processing_Q_PD.py` | `KGCreation/Questions&Answers*.csv` (patient level) |
   | 3 | `add_category_column.py` | adds questionnaire categories to the patient files |
   | 4 | `build_ddi_graph.py` | enriched drug–drug interaction tables |
   | 5 | SDM-RDFizer (`KGCreation/Mappings/config_v1.ini`) | `KGCreation/Mappings/output/LongCovidKG.nt` |

   Each step writes a log to `KGCreation/logs/`. If a step fails, check its log there.

3. **Validate** the KG with the shapes in `SHACL_SHAPE/` (e.g. with TravSHACL or pySHACL).

---

## Querying the knowledge graph

Load `LongCovidKG.nt` into a SPARQL endpoint and run the queries in `KGAnalytics/queries/`. All queries use the prefix `lc: <http://long-covid.eu/vocab/>`.

### Competency questions (`competency_questions/anonymized/`)

| CQ | Folder | Question |
|----|--------|----------|
| CQ1 | `cq1_patient_characterization` | Which symptoms, laboratory findings, medications and diagnoses, stratified by confirmation status (confirmed, excluded, suspected, history of), are recorded for a patient? |
| CQ2 | `cq2_longitudinal_analysis` | How do diagnoses and medications evolve, visit by visit, for patients with more than one visit? |
| CQ3 | `cq3_symptom_analysis` | Does functional status (Bell Disability Scale, MBSQ, SF-36) persist, improve or worsen between first and last visit? |
| CQ4 | `cq4_patient_similarity` | Which pairs of patients share an uncommon onset symptom, diagnosis or medication? |
| CQ5 | `cq5_explainable_similarity` | For two patients sharing an onset symptom, do they also share a diagnosis or medication that explains the match? |
| CQ6 | `cq6_treatment_analysis` | Which medications were prescribed during each clinical visit? |
| CQ7 | `cq7_drug_safety` | Are there known drug–drug interactions among the medications prescribed to a patient? |
| CQ8 | `cq8_evidence_retrieval` | Is an observed drug–drug interaction backed by an external source (e.g. DrugBank) or deduced locally? |
| CQ9 | `cq9_cohort_discovery` | Which patients have demographic, symptom, diagnosis and medication data, enabling cohort selection across these domains? |
| CQ10 | `cq10_integrated_patient_profile` | Which observations, laboratory measurements, questionnaires, treatments and visits are linked to a patient? |

CQ3 trends are computed from the query results with `compute_sf36_trend.py` and `compute_mbsq_trend.py` (`sf36_answer_dict.json` holds the SF-36 answer coding).

### Analytical queries (`001_` – `011_`)

| Folder | Query |
|--------|-------|
| `001_onset_patient` | Patient demographics and onset information |
| `002_patient_characterization` | Symptoms, diagnoses and medications per patient |
| `003_treatment_per_visit` | Medications prescribed at each visit |
| `004_treatment_ddi` | Drug–drug interactions within each visit's treatment |
| `005_SF36Scores_G933` | SF-36 scores per visit, with G93.3 diagnosis status |
| `006_OnsetProfile` | Onset trigger, symptoms, age category and treatment per visit |
| `007_BellScores_G933` | Bell Score for G93.3 patients |
| `008_PSYCH_Quality_Assurance` | PHQ-9 / PHQ-4 data-quality check |
| `009_DDI_Symptom` | DDI effects and impacts grouped by onset symptom |
| `010_PatientDrug_Age` | Drugs prescribed per visit, with patient age |
| `011_Depression_Treatment` | Patients with depressed mood, F32.0 diagnosis and DB00370 |

The notebook `KGAnalytics/notebooks/competency_question_validation.ipynb` runs every competency question and recomputes the figures reported in the paper.

---

## Data availability

| Resource | Availability                                                                         |
|----------|--------------------------------------------------------------------------------------|
| Registry patient data (MECFSR / MLCR) | Restricted; access on request from the registry, subject to data-protection approval |
| Synthetic patient data (same files and schema as the registry export) | Open, CC BY 4.0: `<ADD LDM DOI>`                                                     |
| Ontology, mappings, SHACL shapes, queries, code | This repository                                                                      |

---

## Citation


```bibtex
@article{mecfskg2026,
  title   = {MECFS-KG: A Semantically Integrated Knowledge Graph of the German ME/CFS Registry},
  author  = {Heinicke, Jonas Immanuel and Rivas, Ariam and Purohit, Disha and
             Iglesias, Enrique and Moazemi, Sobhan and Stra{\ss}burger, Sarah and
             Irani, Ehsan and Khailaie, Sahamoddin and Zimmermann, David and
             Freitag, Helma and Mihatsch, Lorenz and Hartmann, Carina and
             Meyer-Hermann, Michael and Behrends, Uta and Scheibenbogen, Carmen and
             Vidal, Maria-Esther},
  journal = {Scientific Data},
  year    = {2026},
  note    = {under review}
}
```

## License

| Content | License |
|---------|---------|
| Source code (`preprocessing/`, `*.py`, `KGAnalytics/notebooks/`) | [MIT License](LICENSE) |
| Ontology, RML mappings, SHACL shapes, SPARQL queries, registry metadata (`KGCreation/`, `SHACL_SHAPE/`, `KGAnalytics/queries/`, `data/consolidated_metadata.xlsx`) | [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/) |
| Synthetic patient data (LDM) | CC BY 4.0 |

