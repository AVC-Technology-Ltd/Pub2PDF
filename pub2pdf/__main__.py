import sys


def entry() -> int:
    if "--self-test" in sys.argv:
        from pub2pdf.selftest import run
        i = sys.argv.index("--self-test")
        return run(sys.argv[i + 1] if len(sys.argv) > i + 1 else None)
    if "--convert" in sys.argv:
        from pub2pdf.cli import run
        return run([a for a in sys.argv[1:] if a != "--convert"])
    from pub2pdf.ui import main
    return main()


if __name__ == "__main__":
    sys.exit(entry())
