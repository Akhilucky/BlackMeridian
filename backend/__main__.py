import argparse

from backend.core.mission import run_blackout
from backend.core.persistence import ReportStore

parser = argparse.ArgumentParser(description="Run the OPERATION BLACKOUT simulation")
parser.add_argument("--seed", type=int, default=0)
args = parser.parse_args()
report = run_blackout(args.seed)
ReportStore().save(report)
print(report.model_dump_json(indent=2))
