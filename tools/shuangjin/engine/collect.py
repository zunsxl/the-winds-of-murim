"""Compatibility entry point for the non-destructive still batch audit."""

if __package__:
    from .recover import main
else:
    from recover import main

if __name__ == "__main__":
    raise SystemExit(main())
