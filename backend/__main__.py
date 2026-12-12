import argparse

from backend.core.models import ScenarioConfig
from backend.core.ownership import single_runtime
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the OPERATION BLACKOUT simulation")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--profile", choices=["classic", "district"], default="classic")
    parser.add_argument("--outages", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--planner", choices=["baseline", "mock", "ollama"], default="baseline")
    parser.add_argument("--objective", default=None, help="Supported text command, e.g. Restore simulated power")
    parser.add_argument("--repair-units", type=int, choices=range(4), default=3)
    parser.add_argument("--fault", choices=["none", "error", "timeout"], default="none")
    parser.add_argument("--fault-action", type=int, choices=[1, 2, 3])
    args = parser.parse_args()
    try:
        scenario = ScenarioConfig(profile=args.profile, outage_count=args.outages, repair_units=args.repair_units,
                                  fault_mode=args.fault, fault_action=args.fault_action)
    except ValueError as exc:
        parser.error(str(exc))
    store = ReportStore()
    with single_runtime(str(store.engine.url)):
        runtime = MissionRuntime(store)
        report = runtime.create(args.seed, scenario, args.objective, args.planner)
        runtime.run(report.id)
        result = runtime.store.job(report.id)
        if result is None:
            raise RuntimeError("Mission disappeared from storage")
        print(result[0].model_dump_json(indent=2))


if __name__ == "__main__":
    main()
