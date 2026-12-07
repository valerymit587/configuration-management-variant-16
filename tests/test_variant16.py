"""Проверки грамматики, трансляции и командного интерфейса."""

import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from translator import ConfigError, parse, translate


class TranslatorTests(unittest.TestCase):
    """Проверки синтаксиса и значения результата."""

    def test_nested_values_and_references(self):
        source = """
          A = 12;
          B = <<1, <<2, ^[A]>>, <<>>>>;
          C = ^[B];
          D = <<^[C], ^[A]>>;
        """
        parsed = tomllib.loads(translate(source))
        self.assertEqual(parsed, {
            "A": 12,
            "B": [1, [2, 12], []],
            "C": [1, [2, 12], []],
            "D": [[1, [2, 12], []], 12],
        })

    def test_empty_document(self):
        self.assertEqual(translate(" \n\t"), "")

    def test_integer_limits(self):
        limit = 2**63 - 1
        self.assertEqual(parse(f"A = {limit};"), {"A": limit})
        with self.assertRaisesRegex(ConfigError, "превышает"):
            translate(f"A = {limit + 1};")

    def test_invalid_syntax(self):
        cases = (
            "A = 0;", "A = 01;", "A = -1;", "A = 1.5;",
            "a = 1;", "A1 = 1;", "A = 1", "A = <<1,>>;",
            "A = <<1 2>>;", "A = <<1;", "A = ^[B;",
            "A = B;", "A = \"text\";", "# comment",
        )
        for source in cases:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "Строка 1"):
                    translate(source)

    def test_reference_must_follow_declaration(self):
        for source in ("A = ^[B];", "A = ^[B]; B = 2;", "A = ^[A];"):
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, "ещё не объявлена"):
                    translate(source)

    def test_duplicate_declaration(self):
        with self.assertRaisesRegex(ConfigError, "Строка 2.*уже объявлена"):
            translate("A = 1;\nA = 2;")

    def test_examples(self):
        for name in ("network", "greenhouse"):
            with self.subTest(name=name):
                stem = ROOT / "examples" / name
                source = stem.with_suffix(".cfg").read_text(encoding="utf-8")
                result = stem.with_suffix(".toml").read_text(encoding="utf-8")
                self.assertEqual(translate(source), result)
                self.assertTrue(tomllib.loads(result))


def run_cli(source, *args):
    """Запустить CLI как отдельный процесс."""
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "src/main.py"), *args],
        input=source, capture_output=True, text=True, encoding="utf-8",
        check=False,
    )


class CliTests(unittest.TestCase):
    """Проверки работы со стандартными потоками и выходным файлом."""

    def test_cli_writes_toml(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "result with spaces.toml"
            result = run_cli("A = 1;", "-o", str(output))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(output.read_bytes(), b"A = 1\n")

    def test_invalid_input_preserves_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "result.toml"
            output.write_bytes(b"existing")
            result = run_cli("A = 0;", "--output", str(output))
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertIn("Строка 1, столбец 5", result.stderr)
            self.assertEqual(output.read_bytes(), b"existing")

    def test_missing_output_flag(self):
        result = run_cli("A = 1;")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--output", result.stderr)
