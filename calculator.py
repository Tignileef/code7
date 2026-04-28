# -*- coding: utf-8 -*-

import sys

# PyQt6를 먼저 사용하고, 설치되어 있지 않으면 PyQt5로 실행
try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QFont, QFontMetrics
    from PyQt6.QtWidgets import (
        QApplication,
        QGridLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QSizePolicy,
        QVBoxLayout,
        QWidget,
    )

    ALIGN_RIGHT = Qt.AlignmentFlag.AlignRight
    ALIGN_VCENTER = Qt.AlignmentFlag.AlignVCenter
    SIZE_POLICY_EXPANDING = QSizePolicy.Policy.Expanding
except ImportError:
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont, QFontMetrics
    from PyQt5.QtWidgets import (
        QApplication,
        QGridLayout,
        QLabel,
        QLineEdit,
        QPushButton,
        QSizePolicy,
        QVBoxLayout,
        QWidget,
    )

    ALIGN_RIGHT = Qt.AlignRight
    ALIGN_VCENTER = Qt.AlignVCenter
    SIZE_POLICY_EXPANDING = QSizePolicy.Expanding


# 계산기 버튼에 표시할 특수 기호와 오류 메시지를 상수로 관리
DIVIDE_LABEL = '\u00f7'
MULTIPLY_LABEL = '\u00d7'
ERROR_MESSAGE = 'Error'
OVERFLOW_MESSAGE = 'Overflow'


# 실제 계산 상태와 사칙연산 기능을 담당하는 핵심 클래스
class Calculator:
    MAX_ABSOLUTE_VALUE = 10 ** 100
    MAX_INPUT_LENGTH = 16
    OPERATOR_LABELS = {
        '+': '+',
        '-': '-',
        '*': MULTIPLY_LABEL,
        '/': DIVIDE_LABEL,
    }

    def __init__(self):
        self.reset()

    def reset(self):
        # 계산기를 처음 켠 상태처럼 모든 값을 초기화
        self.current_input = '0'
        self.expression_text = ''
        self.stored_value = None
        self.operator = None
        self.waiting_for_number = False
        self.after_equal = False
        self.last_operand = None
        self.is_error = False
        return self.current_input

    def input_digit(self, digit):
        # 오류 상태나 계산 완료 상태에서 숫자를 누르면 새 입력을 시작
        if self.is_error or self.after_equal:
            self.reset()

        # 연산자 입력 직후에는 기존 값을 지우고 새 피연산자를 입력
        if self.waiting_for_number:
            self.current_input = digit
            self.waiting_for_number = False
            return self.current_input

        # 너무 긴 숫자는 더 이상 입력되지 않도록 제한
        if self._input_is_full():
            return self.current_input

        if self.current_input == '0':
            self.current_input = digit
        elif self.current_input == '-0':
            self.current_input = f'-{digit}'
        else:
            self.current_input += digit

        return self.current_input

    def input_decimal(self):
        # 소수점은 한 숫자 안에서 한 번만 입력되도록 처리
        if self.is_error or self.after_equal:
            self.reset()

        if self.waiting_for_number:
            self.current_input = '0.'
            self.waiting_for_number = False
            return self.current_input

        if '.' not in self.current_input:
            self.current_input += '.'

        return self.current_input

    def add(self):
        # 더하기 연산자를 현재 계산 상태에 저장
        return self._set_operator('+')

    def subtract(self):
        # 빼기 연산자를 현재 계산 상태에 저장
        return self._set_operator('-')

    def multiply(self):
        # 곱하기 연산자를 현재 계산 상태에 저장
        return self._set_operator('*')

    def divide(self):
        # 나누기 연산자를 현재 계산 상태에 저장
        return self._set_operator('/')

    def negative_positive(self):
        # 현재 입력된 숫자의 부호를 바꿈
        if self.is_error:
            self.reset()

        if self.current_input in {'0', '0.'}:
            return self.current_input

        if self.current_input.startswith('-'):
            self.current_input = self.current_input[1:]
        else:
            self.current_input = f'-{self.current_input}'

        return self.current_input

    def percent(self):
        # 현재 입력값을 100으로 나누어 퍼센트 값으로 바꿈
        value = self._current_value()

        if value is None:
            return self.current_input

        return self._set_display_value(value / 100)

    def equal(self):
        # 저장된 왼쪽 값과 현재 입력값을 사용해 최종 결과를 계산
        if self.is_error or self.operator is None:
            return self.current_input

        # '='를 반복해서 누르면 직전 오른쪽 값을 다시 사용
        if self.waiting_for_number:
            right_operand = self.last_operand

            if right_operand is None:
                right_operand = self.stored_value
        else:
            right_operand = self._current_value()

        if right_operand is None:
            return self.current_input

        left_operand = self.stored_value
        result = self._calculate(left_operand, right_operand, self.operator)

        if result is None:
            return self.current_input

        self.expression_text = (
            f'{self.format_display_value(left_operand)} '
            f'{self._operator_label(self.operator)} '
            f'{self.format_display_value(right_operand)} ='
        )
        self.current_input = self.format_number(result)
        self.stored_value = result
        self.waiting_for_number = True
        self.after_equal = True
        self.last_operand = right_operand
        return self.current_input

    def _set_operator(self, operator):
        # 연산자를 누르면 현재 숫자를 왼쪽 값으로 저장
        if self.is_error:
            return self.current_input

        current_value = self._current_value()

        if current_value is None:
            return self.current_input

        should_calculate = (
            self.operator
            and not self.waiting_for_number
            and not self.after_equal
        )

        if should_calculate:
            # 연산자를 연속으로 이어 누르면 앞 계산을 먼저 처리
            result = self._calculate(
                self.stored_value,
                current_value,
                self.operator,
            )

            if result is None:
                return self.current_input

            self.stored_value = result
            self.current_input = self.format_number(result)
        else:
            self.stored_value = current_value

        self.operator = operator
        self.expression_text = (
            f'{self.format_display_value(self.stored_value)} '
            f'{self._operator_label(operator)}'
        )
        self.waiting_for_number = True
        self.after_equal = False
        self.last_operand = None
        return self.current_input

    def _calculate(self, left_operand, right_operand, operator):
        # 실제 사칙연산을 수행하고 수학적 예외를 처리
        if left_operand is None or right_operand is None:
            return None

        try:
            if operator == '+':
                result = left_operand + right_operand
            elif operator == '-':
                result = left_operand - right_operand
            elif operator == '*':
                result = left_operand * right_operand
            elif operator == '/':
                if right_operand == 0:
                    # 0으로 나누는 경우는 계산할 수 없으므로 오류로 표시
                    self._set_error(ERROR_MESSAGE)
                    return None

                result = left_operand / right_operand
            else:
                return right_operand
        except (OverflowError, ArithmeticError):
            self._set_error(OVERFLOW_MESSAGE)
            return None

        if not self._is_valid_number(result):
            self._set_error(OVERFLOW_MESSAGE)
            return None

        return result

    def _current_value(self):
        # 화면에 입력된 문자열을 계산 가능한 숫자로 변환
        if self.is_error:
            return None

        try:
            value = float(self.current_input)
        except (OverflowError, ValueError):
            self._set_error(OVERFLOW_MESSAGE)
            return None

        if not self._is_valid_number(value):
            self._set_error(OVERFLOW_MESSAGE)
            return None

        return value

    def _set_display_value(self, value):
        # 계산 결과를 화면에 표시하기 좋은 문자열로 바꿔 저장
        if not self._is_valid_number(value):
            self._set_error(OVERFLOW_MESSAGE)
            return self.current_input

        self.current_input = self.format_number(value)
        return self.current_input

    def _set_error(self, message):
        # 오류가 발생하면 계산 상태를 정리하고 오류 메시지를 보여줌
        self.current_input = message
        self.expression_text = ''
        self.stored_value = None
        self.operator = None
        self.waiting_for_number = True
        self.after_equal = False
        self.last_operand = None
        self.is_error = True

    def _input_is_full(self):
        # 부호와 소수점을 제외한 실제 숫자 개수만 입력 제한에 사용한다.
        input_text = self.current_input.replace('-', '').replace('.', '')
        return len(input_text) >= self.MAX_INPUT_LENGTH

    @classmethod
    def _is_valid_number(cls, value):
        # NaN, 무한대, 지정 범위를 넘는 값은 허용하지 않음
        return (
            value == value
            and value not in {float('inf'), float('-inf')}
            and abs(value) <= cls.MAX_ABSOLUTE_VALUE
        )

    @classmethod
    def format_number(cls, value):
        # 결과는 소수점 6자리까지 반올림하고 불필요한 0을 제거
        if not cls._is_valid_number(value):
            return OVERFLOW_MESSAGE

        rounded_value = round(value, 6)

        if rounded_value == 0:
            rounded_value = 0

        if rounded_value == int(rounded_value):
            text = str(int(rounded_value))
        else:
            text = f'{rounded_value:.6f}'.rstrip('0').rstrip('.')

        if len(text) > cls.MAX_INPUT_LENGTH + 2:
            text = cls._format_scientific(value)

        return text

    @classmethod
    def format_display_value(cls, value):
        # 계산값을 콤마가 포함된 화면 표시용 문자열로 바꿈
        return cls.format_display_text(cls.format_number(value))

    @staticmethod
    def format_display_text(text):
        # 화면 표시용 숫자에는 천 단위 콤마를 추가
        if text in {ERROR_MESSAGE, OVERFLOW_MESSAGE}:
            return text

        if 'e' in text.lower():
            return text

        sign = ''

        if text.startswith('-'):
            sign = '-'
            text = text[1:]

        if '.' in text:
            integer_part, decimal_part = text.split('.', 1)
            decimal_part = f'.{decimal_part}'
        else:
            integer_part = text
            decimal_part = ''

        if integer_part == '':
            integer_part = '0'

        try:
            integer_part = f'{int(integer_part):,}'
        except ValueError:
            return f'{sign}{text}'

        return f'{sign}{integer_part}{decimal_part}'

    @staticmethod
    def _format_scientific(value):
        # 너무 긴 결과는 과학적 표기법으로 줄여서 보여줌
        mantissa, exponent = f'{value:.6e}'.split('e')
        mantissa = mantissa.rstrip('0').rstrip('.')
        return f'{mantissa}e{exponent}'

    @classmethod
    def _operator_label(cls, operator):
        return cls.OPERATOR_LABELS.get(operator, operator)


# PyQt 화면 구성과 버튼 이벤트 연결을 담당하는 클래스
class CalculatorWindow(QWidget):
    BUTTONS = [
        ['AC', '+/-', '%', DIVIDE_LABEL],
        ['7', '8', '9', MULTIPLY_LABEL],
        ['4', '5', '6', '-'],
        ['1', '2', '3', '+'],
        ['0', '.', '='],
    ]

    def __init__(self):
        super().__init__()
        self.calculator = Calculator()
        self.display_font_family = 'Arial'
        self.display_font_size = 34
        self.display_min_font_size = 18
        self.init_ui()

    def init_ui(self):
        # 아이폰 계산기와 비슷한 세로형 계산기 화면
        self.setWindowTitle('Calculator')
        self.setFixedSize(360, 620)
        self.setStyleSheet(
            '''
            QWidget {
                background-color: #000000;
            }
            QLabel {
                background-color: #000000;
                color: #8e8e93;
                padding: 0 12px 0 12px;
            }
            QLineEdit {
                background-color: #000000;
                border: none;
                color: #ffffff;
                padding: 12px;
            }
            QPushButton {
                border: none;
                border-radius: 34px;
                color: #ffffff;
                font-size: 24px;
                min-height: 68px;
                max-height: 68px;
            }
            QPushButton#numberButton {
                background-color: #333333;
            }
            QPushButton#utilityButton {
                background-color: #a5a5a5;
                color: #000000;
            }
            QPushButton#operatorButton {
                background-color: #f1a33c;
            }
            QPushButton:pressed {
                background-color: #d9d9d9;
                color: #000000;
            }
            '''
        )

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(16, 24, 16, 16)
        main_layout.setSpacing(6)

        self.expression_display = QLabel(self.calculator.expression_text)
        self.expression_display.setAlignment(ALIGN_RIGHT | ALIGN_VCENTER)
        self.expression_display.setFont(QFont('Arial', 16))
        self.expression_display.setMinimumHeight(28)
        main_layout.addWidget(self.expression_display)

        self.display = QLineEdit(self.calculator.current_input)
        self.display.setReadOnly(True)
        self.display.setAlignment(ALIGN_RIGHT | ALIGN_VCENTER)
        self.display.setFont(
            QFont(self.display_font_family, self.display_font_size),
        )
        self.display.setMinimumHeight(120)
        main_layout.addWidget(self.display)

        button_layout = QGridLayout()
        button_layout.setSpacing(12)

        # 버튼 목록을 순회하며 같은 규칙으로 버튼을 생성
        for row_index, row_buttons in enumerate(self.BUTTONS):
            column_index = 0

            for button_text in row_buttons:
                button = QPushButton(button_text)
                button.setSizePolicy(
                    SIZE_POLICY_EXPANDING,
                    SIZE_POLICY_EXPANDING,
                )
                button.clicked.connect(
                    # 람다 기본값으로 현재 버튼 글자를 고정
                    lambda checked=False, text=button_text: (
                        self.handle_button(text)
                    )
                )

                if button_text in {'AC', '+/-', '%'}:
                    button.setObjectName('utilityButton')
                elif button_text in {
                    DIVIDE_LABEL,
                    MULTIPLY_LABEL,
                    '-',
                    '+',
                    '=',
                }:
                    button.setObjectName('operatorButton')
                else:
                    button.setObjectName('numberButton')

                if button_text == '0':
                    # 아이폰 계산기처럼 0 버튼은 두 칸을 차지
                    button.setStyleSheet(
                        'text-align: left; padding-left: 28px;',
                    )
                    button_layout.addWidget(
                        button,
                        row_index,
                        column_index,
                        1,
                        2,
                    )
                    column_index += 2
                else:
                    button_layout.addWidget(button, row_index, column_index)
                    column_index += 1

        main_layout.addLayout(button_layout)
        self.setLayout(main_layout)

    def handle_button(self, text):
        # 눌린 버튼의 종류에 맞는 Calculator 메소드를 호출
        if text.isdigit():
            self.calculator.input_digit(text)
        elif text == '.':
            self.calculator.input_decimal()
        elif text == '+':
            self.calculator.add()
        elif text == '-':
            self.calculator.subtract()
        elif text == MULTIPLY_LABEL:
            self.calculator.multiply()
        elif text == DIVIDE_LABEL:
            self.calculator.divide()
        elif text == '=':
            self.calculator.equal()
        elif text == 'AC':
            self.calculator.reset()
        elif text == '+/-':
            self.calculator.negative_positive()
        elif text == '%':
            self.calculator.percent()

        self.update_display()

    def update_display(self):
        # 계산 상태가 바뀔 때마다 수식 표시와 결과 표시를 갱신
        display_text = self.calculator.format_display_text(
            self.calculator.current_input,
        )
        self.expression_display.setText(self.calculator.expression_text)
        self._fit_display_font(display_text)
        self.display.setText(display_text)

    def _fit_display_font(self, display_text):
        # 긴 결과도 한 줄에 보이도록 글자 크기를 자동으로 줄임
        available_width = max(self.display.width() - 24, 1)
        font_size = self.display_font_size

        while font_size > self.display_min_font_size:
            font = QFont(self.display_font_family, font_size)
            text_width = self._text_width(font, display_text)

            if text_width <= available_width:
                break

            font_size -= 1

        self.display.setFont(QFont(self.display_font_family, font_size))

    @staticmethod
    def _text_width(font, text):
        metrics = QFontMetrics(font)

        if hasattr(metrics, 'horizontalAdvance'):
            return metrics.horizontalAdvance(text)

        return metrics.width(text)


def main():
    # QApplication을 만들고 계산기 창을 실행
    app = QApplication(sys.argv)
    calculator = CalculatorWindow()
    calculator.show()

    if hasattr(app, 'exec'):
        sys.exit(app.exec())

    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
