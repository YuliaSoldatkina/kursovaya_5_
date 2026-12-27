import requests
from celery import shared_task
from django.conf import settings
from django.utils import timezone
from datetime import timedelta

from .models import Habit


@shared_task
def send_habit_reminder(habit_id):
    """
    Отправляет напоминание о привычке в Telegram.
    """
    try:
        habit = Habit.objects.get(id=habit_id)
    except Habit.DoesNotExist:
        return f'Привычка с id={habit_id} не найдена'

    token = settings.TELEGRAM_BOT_TOKEN
    chat_id = settings.TELEGRAM_CHAT_ID

    if not token or not chat_id:
        return 'Telegram не настроен (нет токена или chat_id)'

    text = (
        f'Напоминание о привычке!\n'
        f'Действие: {habit.action}\n'
        f'Место: {habit.place}\n'
        f'Время: {habit.time}\n'
    )

    try:
        response = requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            data={'chat_id': chat_id, 'text': text},
            timeout=30,
        )
        response.raise_for_status()
    except requests.RequestException as e:
        return f'Ошибка отправки в Telegram: {e}'

    return f'Напоминание отправлено для привычки {habit.id}'


@shared_task
def send_all_habit_reminders():
    """
    Периодическая задача: рассылает напоминания по всем привычкам,
    время которых наступило (в пределах текущей минуты).
    """
    now = timezone.localtime()
    current_time = now.time().replace(second=0, microsecond=0)

    # Привычки, у которых время совпадает с текущим (в пределах минуты)
    habits = Habit.objects.filter(
        time__hour=current_time.hour,
        time__minute=current_time.minute,
    )

    sent = 0
    for habit in habits:
        send_habit_reminder.delay(habit.id)
        sent += 1

    return f'Отправлено напоминаний: {sent}'