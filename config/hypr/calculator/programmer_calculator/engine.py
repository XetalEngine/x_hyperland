"""Decimal arithmetic and fixed-width programmer operations."""

from dataclasses import dataclass
from decimal import Context, Decimal, DecimalException, ROUND_FLOOR, Subnormal, localcontext
import re


class CalculatorError(ValueError):
    """A recoverable input or arithmetic error."""


OPERATORS = {"OR": 1, "XOR": 2, "AND": 3, "<<": 4, ">>": 4,
             "+": 5, "-": 5, "*": 6, "/": 6, "MOD": 6}
SYMBOLS = {"*": "×", "/": "÷", "-": "−", "<<": "≪", ">>": "≫"}
BIT_OPERATORS = {"AND", "OR", "XOR", "<<", ">>"}
Number = int | Decimal
Token = Number | str
DECIMAL_CONTEXT = Context(prec=34, Emin=-128, Emax=256)
DECIMAL_CONTEXT.traps[Subnormal] = True


@dataclass(frozen=True)
class HistoryEntry:
    expression: str
    result: Number
    base: int
    bits: int


def format_number(value: Number, base: int = 10, bits: int = 64,
                  grouped: bool = False) -> str:
    if base == 16:
        if not isinstance(value, int):
            return "—"
        text = format(value & ((1 << bits) - 1), "X")
        if grouped:
            first = len(text) % 4 or 4
            return " ".join([text[:first]] + [text[i:i + 4]
                                             for i in range(first, len(text), 4)])
        return text
    if isinstance(value, Decimal):
        text = format(value, ",f" if grouped else "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    return format(value, ",") if grouped else str(value)


def format_decimal_entry(text: str, grouped: bool = False) -> str:
    whole, point, fraction = text.lstrip("+-").partition(".")
    magnitude = format(int(whole or "0"), "," if grouped else "d")
    return ("-" if text.startswith("-") else "") + magnitude + point + fraction


class Calculator:
    MAX_TOKENS = 160

    def __init__(self, bits: int = 64, base: int = 10):
        if bits not in (8, 16, 32, 64) or base not in (10, 16):
            raise ValueError("Unsupported word size or base")
        self.bits = bits
        self.base = base
        self.history: list[HistoryEntry] = []
        self.clear()

    @property
    def mask(self) -> int:
        return (1 << self.bits) - 1

    def normalize(self, value: Number) -> Number:
        if isinstance(value, Decimal):
            whole = int(value.to_integral_value(rounding=ROUND_FLOOR))
            word = self.normalize(whole)
            if value == whole:
                return word
            # Wrap the integer part and retain the fraction at word boundaries.
            return value if whole == word else DECIMAL_CONTEXT.add(value, word - whole)
        value &= self.mask
        return value - (1 << self.bits) if value >> (self.bits - 1) else value

    def formatted(self, base: int | None = None, grouped: bool = False) -> str:
        return format_number(self.value, base or self.base, self.bits, grouped)

    def clear(self) -> None:
        self.value = 0
        self.entry: str | None = "0"
        self.tokens: list[Token] = []
        self.just_evaluated = False
        self.last_expression = ""
        self.repeat: tuple[str, Number] | None = None

    def _start_entry(self) -> None:
        if self.just_evaluated:
            self.tokens = []
            self.entry = None
            self.just_evaluated = False
            self.repeat = None
            self.last_expression = ""
        if self.entry is None and self.tokens and self.tokens[-1] == ")":
            self._check_length()
            self.tokens.append("*")

    def _check_length(self) -> None:
        if len(self.tokens) >= self.MAX_TOKENS:
            raise CalculatorError("Expression is too long")

    def input_digit(self, digit: str) -> None:
        digit = digit.upper()
        # Validate before mutating state, so a rejected digit preserves the input.
        prefix = "" if self.just_evaluated else (self.entry or "")
        if digit == "." and self.base == 10:
            if "." in prefix:
                return
            candidate = (prefix or "0") + "."
        elif len(digit) == 1 and digit in "0123456789ABCDEF"[:self.base]:
            if "." in prefix:
                candidate = prefix + digit
            else:
                magnitude = prefix.lstrip("-").lstrip("0") + digit
                candidate = ("-" if prefix.startswith("-") else "") + magnitude
        else:
            return
        value = self._parse_number(candidate, self.base)
        self._start_entry()
        self.entry = candidate
        self.value = value
        self.last_expression = ""

    def _parse_number(self, text: str, base: int) -> Number:
        if len(text) > 256:
            raise CalculatorError("Number is too long")
        if base == 10 and "." in text:
            raw = Decimal(text)
            if len(raw.as_tuple().digits) > DECIMAL_CONTEXT.prec:
                raise CalculatorError(f"Enter up to {DECIMAL_CONTEXT.prec} significant digits")
            if raw and raw.adjusted() < DECIMAL_CONTEXT.Emin:
                raise CalculatorError("Decimal value is too small")
        else:
            raw = int(text, base)
        limit = 1 << (self.bits - 1)
        if not -limit <= raw < (self.mask + 1 if base == 16 else limit):
            raise CalculatorError(f"Input exceeds {self.bits}-bit range")
        return self.normalize(raw)

    def _commit_entry(self) -> None:
        if self.entry is not None:
            self._check_length()
            self.tokens.append(self.value)
            self.entry = None

    def operator(self, operator: str) -> None:
        if operator not in OPERATORS:
            raise ValueError("Unknown operator")
        if operator in BIT_OPERATORS and not isinstance(self.value, int):
            raise CalculatorError("Bitwise operations require whole numbers")
        self._check_length()
        self.just_evaluated = False
        self.repeat = None
        self.last_expression = ""
        self._commit_entry()
        if not self.tokens:
            self.tokens.append(self.value)
        if self.tokens[-1] in OPERATORS:
            self.tokens[-1] = operator
        elif self.tokens[-1] == "(":
            if operator == "-":
                self.entry = "-0"
                self.value = 0
            elif operator != "+":
                raise CalculatorError("Enter a number first")
        else:
            self.tokens.append(operator)

    def open_parenthesis(self) -> None:
        self._check_length()
        if self.just_evaluated:
            self.clear()
        if not self.tokens and self.entry == "0":
            self.entry = None
        self._commit_entry()
        if self.tokens and (isinstance(self.tokens[-1], Number) or self.tokens[-1] == ")"):
            self.tokens.append("*")
        self.tokens.append("(")
        self.entry = None
        self.value = 0

    def close_parenthesis(self) -> None:
        depth = 0
        start = None
        for index in range(len(self.tokens) - 1, -1, -1):
            token = self.tokens[index]
            if token == ")":
                depth += 1
            elif token == "(":
                if depth == 0:
                    start = index
                    break
                depth -= 1
        if start is None:
            raise CalculatorError("No open parenthesis")
        candidate = self.tokens[start + 1:] + ([self.value] if self.entry is not None else [])
        result, _ = self._evaluate(candidate)
        self._commit_entry()
        self.tokens.append(")")
        self.value = result

    def _replace_operand(self, value: Number) -> None:
        if self.just_evaluated:
            self.tokens = []
        elif self.entry is None and self.tokens and self.tokens[-1] == ")":
            depth = 0
            for index in range(len(self.tokens) - 1, -1, -1):
                token = self.tokens[index]
                if token == ")":
                    depth += 1
                elif token == "(":
                    depth -= 1
                    if depth == 0:
                        self.tokens = self.tokens[:index]
                        break
        self.value = self.normalize(value)
        self.entry = self.formatted()
        self.just_evaluated = False
        self.repeat = None
        self.last_expression = ""

    def clear_entry(self) -> None:
        self._replace_operand(0)

    def negate(self) -> None:
        entry = self.entry if self.entry is not None else self.formatted()
        negative = self.value.copy_negate() if isinstance(self.value, Decimal) else -self.value
        self._replace_operand(negative)
        if self.base == 10 and self.value == negative:
            self.entry = entry[1:] if entry.startswith("-") else "-" + entry

    def bitwise_not(self) -> None:
        if not isinstance(self.value, int):
            raise CalculatorError("Bitwise operations require whole numbers")
        self._replace_operand(~self.value)

    def toggle_bit(self, bit: int) -> None:
        if not 0 <= bit < self.bits:
            raise ValueError("Bit is outside the selected word")
        if not isinstance(self.value, int):
            raise CalculatorError("Bitwise operations require whole numbers")
        self._replace_operand(self.value ^ (1 << bit))

    def backspace(self) -> None:
        if self.just_evaluated:
            self._replace_operand(self.value)
        if self.entry is None:
            if self.tokens and self.tokens[-1] in OPERATORS:
                self.tokens.pop()
                if self.tokens and isinstance(self.tokens[-1], Number):
                    self.value = self.tokens.pop()
                    self.entry = self.formatted()
            elif self.tokens and self.tokens[-1] == "(":
                self.tokens.pop()
            return
        text = self.entry[:-1]
        self.entry = text if text not in ("", "-") else "0"
        self.value = self._parse_number(self.entry, self.base)

    @property
    def can_use_hex(self) -> bool:
        return isinstance(self.value, int) and not any(isinstance(t, Decimal) for t in self.tokens)

    def set_base(self, base: int) -> None:
        if base not in (10, 16):
            raise ValueError("Unsupported base")
        if base == self.base:
            return
        if base == 16:
            if not self.can_use_hex:
                raise CalculatorError("HEX requires whole numbers")
            if self.repeat and not isinstance(self.repeat[1], int):
                self.repeat = None
        self.base = base
        if self.entry is not None:
            self.entry = self.formatted()

    def set_bits(self, bits: int) -> None:
        if bits not in (8, 16, 32, 64):
            raise ValueError("Unsupported word size")
        previous = self.value
        self.bits = bits
        self.value = self.normalize(self.value)
        self.tokens = [self.normalize(token) if isinstance(token, Number) else token
                       for token in self.tokens]
        if self.entry is not None and (self.base == 16 or self.value != previous):
            self.entry = self.formatted()
        self.repeat = None
        self.last_expression = ""

    def paste(self, text: str) -> None:
        if len(text) > 256:
            raise CalculatorError("Paste a single number")
        compact = re.sub(r"[\s_]", "", text).upper()
        source_base = 16 if compact.lstrip("+-").startswith("0X") else self.base
        if source_base == 16:
            compact = compact.replace(",", "")
            pattern = r"[+-]?(?:0X)?[0-9A-F]+"
        else:
            if re.fullmatch(r"[+-]?[1-9][0-9]{0,2}(?:,[0-9]{3})+(?:\.[0-9]*)?", compact):
                compact = compact.replace(",", "")
            else:
                compact = compact.replace(",", ".")
            pattern = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
        if not re.fullmatch(pattern, compact):
            raise CalculatorError("Paste a valid DEC or HEX number")
        self._replace_operand(self._parse_number(compact, source_base))
        if source_base == 10 and "." in compact:
            self.entry = format_decimal_entry(compact)

    def _apply(self, operator: str, left: Number, right: Number) -> Number:
        if operator in ("/", "MOD") and right == 0:
            raise CalculatorError("Cannot divide by zero")
        if isinstance(left, Decimal) or isinstance(right, Decimal) or (operator == "/" and self.base == 10):
            if operator in BIT_OPERATORS:
                raise CalculatorError("Bitwise operations require whole numbers")
            try:
                with localcontext(DECIMAL_CONTEXT) as context:
                    operation = {"+": context.add, "-": context.subtract, "*": context.multiply,
                                 "/": context.divide, "MOD": context.remainder}[operator]
                    return self.normalize(operation(left, right))
            except DecimalException as error:
                raise CalculatorError("Decimal result is out of range") from error
        if operator == "+":
            result = left + right
        elif operator == "-":
            result = left - right
        elif operator == "*":
            result = left * right
        elif operator in ("/", "MOD"):
            quotient = abs(left) // abs(right)
            if (left < 0) != (right < 0):
                quotient = -quotient
            result = quotient if operator == "/" else left - quotient * right
        elif operator == "AND":
            result = left & right
        elif operator == "OR":
            result = left | right
        elif operator == "XOR":
            result = left ^ right
        elif operator in ("<<", ">>"):
            if right < 0:
                raise CalculatorError("Shift count must be positive or zero")
            # Bound large shifts before creating an unnecessarily large integer.
            if right >= self.bits:
                result = -1 if operator == ">>" and left < 0 else 0
            else:
                result = left << right if operator == "<<" else left >> right
        else:
            raise ValueError("Unknown operator")
        return self.normalize(result)

    def _evaluate(self, tokens: list[Token]) -> tuple[Number, tuple[str, Number] | None]:
        position = 0

        def expression(minimum: int = 0) -> tuple[Number, tuple[str, Number] | None]:
            nonlocal position
            if position >= len(tokens):
                raise CalculatorError("Complete the expression")
            token = tokens[position]
            position += 1
            repeat = None
            if isinstance(token, Number):
                left = token
            elif token == "(":
                left, repeat = expression()
                if position >= len(tokens) or tokens[position] != ")":
                    raise CalculatorError("Close the parenthesis")
                position += 1
            else:
                raise CalculatorError("Enter a number first")
            while position < len(tokens):
                operator = tokens[position]
                if operator not in OPERATORS or OPERATORS[operator] < minimum:
                    break
                position += 1
                right, _ = expression(OPERATORS[operator] + 1)
                left = self._apply(operator, left, right)
                repeat = (operator, right)
            return left, repeat

        value, repeat = expression()
        if position != len(tokens):
            raise CalculatorError("Check the expression")
        return value, repeat

    def _format_tokens(self, tokens: list[Token]) -> str:
        return " ".join(format_number(token, self.base, self.bits) if isinstance(token, Number)
                        else SYMBOLS.get(token, token) for token in tokens)

    @property
    def expression_text(self) -> str:
        return self.last_expression or self._format_tokens(self.tokens)

    @property
    def live_expression_text(self) -> str:
        if self.just_evaluated or not self.tokens:
            return self.expression_text
        expression = self._format_tokens(self.tokens)
        return expression if self.entry is None else f"{expression} {self.entry}"

    def _preview_tokens(self) -> list[Token]:
        tokens = self.tokens + ([self.value] if self.entry is not None else [])
        # A trailing operator or empty group is still awaiting an operand.
        while tokens and (tokens[-1] in OPERATORS or tokens[-1] == "("):
            tokens.pop()
        if not tokens:
            return [self.value]
        tokens += [")"] * (tokens.count("(") - tokens.count(")"))
        return tokens

    def preview(self) -> Number:
        """Evaluate the entered portion without committing or changing the input."""
        if self.just_evaluated:
            return self.value
        value, _ = self._evaluate(self._preview_tokens())
        return value

    def calculate(self, *, auto: bool = False) -> Number:
        if self.just_evaluated and self.repeat:
            operator, right = self.repeat
            tokens = [self.value, operator, right]
        elif auto:
            tokens = self._preview_tokens()
        else:
            tokens = self.tokens[:] + ([self.value] if self.entry is not None else [])
            if not tokens:
                tokens = [self.value]
            if tokens[-1] in OPERATORS:
                tokens.append(self.value)
            tokens += [")"] * (tokens.count("(") - tokens.count(")"))
        value, repeat = self._evaluate(tokens)
        description = self._format_tokens(tokens) + " ="
        self.value = value
        self.repeat = repeat
        self.last_expression = description
        self.tokens = []
        self.entry = self.formatted()
        self.just_evaluated = True
        if repeat or len(tokens) > 1:
            self.history.insert(0, HistoryEntry(description, value, self.base, self.bits))
            del self.history[50:]
        return value

    def restore(self, item: HistoryEntry) -> None:
        self.clear()
        self.base = item.base
        self.bits = item.bits
        self.value = item.result
        self.entry = self.formatted()
        self.just_evaluated = True
