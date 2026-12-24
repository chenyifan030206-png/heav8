import argparse

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["audit","freeze-splits","benchmark","learning-curves","active-replay","functional","report","null","stress"])
    parser.add_argument("--out")
    parser.add_argument("--datasets",nargs="+")
    parser.add_argument("--seeds",type=int,nargs="+")
    parser.add_argument("--models",nargs="+")
    parser.add_argument("--targets",nargs="+")
    parser.add_argument("--folds",type=int,nargs="+")
    args = parser.parse_args()
    if args.command == "audit":
        from .data import audit
        audit()
        return
    if args.command == "freeze-splits":
        from .splits import freeze
        freeze()
        return
    if not args.out:
        parser.error(f"{args.command} requires --out")
    if args.command == "benchmark":
        from .benchmark import benchmark, MAIN, ABLATIONS
        from .splits import TARGETS, SEEDS
        benchmark(args.out,args.datasets or TARGETS,args.seeds or SEEDS,args.models or MAIN+ABLATIONS,args.targets,args.folds)
    if args.command == "learning-curves":
        from .learning import learning, DEFAULTS
        learning(args.out,args.datasets or ["HEA25","HEA16"],args.models or DEFAULTS,args.targets,args.folds)
    if args.command == "active-replay":
        from .active import replay
        replay(args.out,args.datasets or ["HEA25","HEA16","IN71820"],args.folds)
    if args.command == "functional":
        from .functional import run
        run(args.out)
    if args.command in {"null","stress"}:
        from .diagnostics import run
        run(args.out,args.datasets or ["HEA25","HEA16","IN71820"],args.command)
    if args.command == "report":
        from .report import report
        report(args.out)

if __name__ == "__main__":
    main()




