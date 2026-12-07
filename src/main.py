"""Командный интерфейс транслятора варианта 16."""

import argparse
import sys
from pathlib import Path

from translator import ConfigError, translate


def main():
    """Прочитать stdin и записать результат в указанный файл."""
    parser = argparse.ArgumentParser(description="Транслятор в TOML")
    parser.add_argument(
        "-o", "--output", required=True, type=Path, help="Путь к файлу TOML"
    )
    args = parser.parse_args()
    try:
        result = translate(sys.stdin.read())
        args.output.write_text(result, encoding="utf-8", newline="\n")
    except (ConfigError, OSError, UnicodeError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
