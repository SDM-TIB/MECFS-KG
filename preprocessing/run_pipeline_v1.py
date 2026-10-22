"""
Pipeline A — Complete KG
Run from inside Questionnaire/process_data/: python run_pipeline_v1.py
"""

import subprocess, sys
from pathlib import Path

LOG_DIR = Path("../KGCreation/logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)

STEPS = [
    ("1_process_questionnaires.py", "1_process_questionnaires.log"),
    ("2_processing_Q_PD.py",        "2_processing_Q_PD.log"),
    ("add_category_column.py",      "add_category_column.log"),
    ("build_ddi_graph.py",      "build_ddi_graph.log"),
]

for script, log in STEPS:
    print(f"Running {script}...")
    with open(LOG_DIR / log, "w") as f:
        r = subprocess.run([sys.executable, script], stdout=f, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        print(f"FAILED — check {LOG_DIR / log}")
        sys.exit(r.returncode)

print("Running rdfizer...")
log_rdfizer = LOG_DIR / "rdfizer.log"
with open(log_rdfizer, "w") as f:
    subprocess.run([sys.executable, "-m", "rdfizer", "-c", "config_v1.ini"],
                   cwd="../KGCreation/Mappings", stdout=f, stderr=subprocess.STDOUT, check=True)
print(f"RDFizer completed. See {log_rdfizer}")

print("Done.")
