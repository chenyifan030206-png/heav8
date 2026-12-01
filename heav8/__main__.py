import argparse

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["audit","freeze-splits","benchmark"])
    parser.add_argument("--out")
    parser.add_argument("--datasets",nargs="+")
    parser.add_argument("--seeds",type=int,nargs="+")
    parser.add_argument("--models",nargs="+")
    args = parser.parse_args()
    if args.command == "audit":
        from .data import audit
        audit()
    if args.command == "freeze-splits":
        from .splits import freeze
        freeze()
    if args.command == "benchmark":
        from .benchmark import benchmark, MAIN, ABLATIONS
        from .splits import TARGETS, SEEDS
        if not args.out:
            parser.error("benchmark requires --out")
        benchmark(args.out,args.datasets or TARGETS,args.seeds or SEEDS,args.models or MAIN+ABLATIONS)

if __name__ == "__main__":
    main()
