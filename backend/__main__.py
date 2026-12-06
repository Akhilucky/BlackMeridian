import argparse

from backend.core.ownership import single_runtime
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the OPERATION BLACKOUT simulation")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    store = ReportStore()
    with single_runtime(str(store.engine.url)):
        runtime = MissionRuntime(store)
        report = runtime.create(args.seed)
        runtime.run(report.id)
        result = runtime.store.job(report.id)
        if result is None:
            raise RuntimeError("Mission disappeared from storage")
        print(result[0].model_dump_json(indent=2))


if __name__ == "__main__":
    main()
