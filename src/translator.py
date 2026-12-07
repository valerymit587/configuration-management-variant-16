"""Разбор учебного языка и формирование TOML."""

from lark import Lark, Transformer, v_args
from lark.exceptions import UnexpectedInput, VisitError

PARSER = Lark.open(
    "syntax.lark",
    rel_to=__file__,
    parser="lalr",
    maybe_placeholders=False,
)
MAX_TOML_INTEGER = (1 << 63) - 1
MAX_TOML_LITERAL = str(MAX_TOML_INTEGER)


class ConfigError(ValueError):
    """Ошибка трансляции пользовательской конфигурации."""


def fail(token, message):
    """Прервать трансляцию с координатами исходного токена."""
    raise ConfigError(f"Строка {token.line}, столбец {token.column}: {message}")


@v_args(inline=True)
class Evaluator(Transformer):
    """Вычисляет объявления в порядке следования."""

    def __init__(self):
        super().__init__()
        self.constants = {}

    def integer(self, token):
        """Преобразовать литерал в целое число в диапазоне TOML."""
        literal = str(token)
        if (len(literal), literal) > (len(MAX_TOML_LITERAL), MAX_TOML_LITERAL):
            fail(token, f"Число превышает {MAX_TOML_INTEGER}.")
        return int(literal)

    def array(self, *values):
        """Собрать значения массива."""
        return list(values)

    def reference(self, name):
        """Подставить значение ранее объявленной константы."""
        if name not in self.constants:
            fail(name, f"Константа {name} ещё не объявлена.")
        return self.constants[name]

    def declaration(self, name, value):
        """Сохранить вычисленное значение имени."""
        if name in self.constants:
            fail(name, f"Константа {name} уже объявлена.")
        self.constants[str(name)] = value

    def start(self, *_declarations):
        """Вернуть все вычисленные объявления."""
        return self.constants


def parse(source):
    """Вернуть словарь констант или поднять ConfigError."""
    try:
        return Evaluator().transform(PARSER.parse(source))
    except UnexpectedInput as error:
        line, column = error.line, error.column
        token = getattr(error, "token", None)
        if token is not None and token.type == "$END":
            line = source.count("\n") + 1
            column = len(source.rsplit("\n", 1)[-1]) + 1
        context = error.get_context(source).rstrip()
        raise ConfigError(
            f"Строка {line}, столбец {column}: синтаксическая ошибка.\n"
            f"{context}"
        ) from error
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigError):
            raise error.orig_exc from error
        raise


def toml_value(value):
    """Записать целое число или массив по синтаксису TOML."""
    if isinstance(value, list):
        return "[" + ", ".join(map(toml_value, value)) + "]"
    return str(value)


def translate(source):
    """Преобразовать исходный текст в документ TOML."""
    return "".join(
        f"{name} = {toml_value(value)}\n"
        for name, value in parse(source).items()
    )
