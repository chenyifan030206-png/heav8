import argparse

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["audit","freeze-splits"])
    args = parser.parse_args()
    if args.command == "audit":
        from .data import audit
        audit()
    if args.command == "freeze-splits":
        from .splits import freeze
        freeze()

if __name__ == "__main__":
    main()
