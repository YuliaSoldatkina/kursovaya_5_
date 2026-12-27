from django.core.exceptions import ValidationError


def validate_habit(data):
    """
    Общая валидация привычки.
    data — словарь с полями привычки.
    """
    is_pleasant = data.get('is_pleasant', False)
    linked_habit = data.get('linked_habit')
    reward = data.get('reward')
    duration = data.get('duration')
    periodicity = data.get('periodicity', 1)

    # 1. Нельзя одновременно указать связанную привычку и вознаграждение
    if linked_habit and reward:
        raise ValidationError(
            'Нельзя одновременно указать связанную привычку и вознаграждение. '
            'Выберите что-то одно.'
        )

    # 2. Время выполнения не больше 120 секунд
    if duration is not None and duration > 120:
        raise ValidationError(
            'Время выполнения привычки не должно превышать 120 секунд.'
        )

    # 3. В связанные привычки могут попадать только приятные привычки
    if linked_habit and not linked_habit.is_pleasant:
        raise ValidationError(
            'В связанные привычки можно указывать только приятные привычки.'
        )

    # 4. У приятной привычки не может быть вознаграждения или связанной привычки
    if is_pleasant and (reward or linked_habit):
        raise ValidationError(
            'У приятной привычки не может быть вознаграждения или связанной привычки.'
        )

    # 5. Нельзя выполнять привычку реже, чем 1 раз в 7 дней
    if periodicity is not None and (periodicity < 1 or periodicity > 7):
        raise ValidationError(
            'Периодичность должна быть от 1 до 7 дней.'
        )