from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch

from .models import Habit
from .tasks import send_habit_reminder, send_all_habit_reminders


class HabitTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser', password='testpass123', email='test@example.com'
        )
        self.other_user = User.objects.create_user(
            username='otheruser', password='testpass123'
        )
        self.habit = Habit.objects.create(
            user=self.user,
            place='Дом',
            time='08:00:00',
            action='Выпить воду',
            duration=60,
            periodicity=1,
        )

    # ---------- CRUD привычек ----------

    def test_habit_list(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/habits/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_habit_retrieve(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(f'/api/habits/{self.habit.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['action'], 'Выпить воду')

    def test_habit_create(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'place': 'Офис',
            'time': '09:00:00',
            'action': 'Сделать зарядку',
            'duration': 60,
            'periodicity': 1,
        }
        response = self.client.post('/api/habits/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Habit.objects.filter(action='Сделать зарядку').exists())

    def test_habit_update(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'place': 'Дом',
            'time': '08:00:00',
            'action': 'Обновлённое действие',
            'duration': 60,
            'periodicity': 1,
        }
        response = self.client.put(f'/api/habits/{self.habit.id}/', data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.habit.refresh_from_db()
        self.assertEqual(self.habit.action, 'Обновлённое действие')

    def test_habit_delete(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.delete(f'/api/habits/{self.habit.id}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Habit.objects.filter(id=self.habit.id).exists())

    # ---------- Валидаторы ----------

    def test_habit_create_invalid_duration(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'place': 'Дом',
            'time': '08:00:00',
            'action': 'Долгая привычка',
            'duration': 150,  # больше 120
            'periodicity': 1,
        }
        response = self.client.post('/api/habits/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_habit_create_invalid_periodicity(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'place': 'Дом',
            'time': '08:00:00',
            'action': 'Редкая привычка',
            'duration': 60,
            'periodicity': 10,  # больше 7
        }
        response = self.client.post('/api/habits/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # ---------- Права доступа ----------

    def test_habit_create_anonymous(self):
        response = self.client.post('/api/habits/', {
            'place': 'Дом',
            'time': '08:00:00',
            'action': 'Анонимная',
            'duration': 60,
            'periodicity': 1,
        })
        self.assertIn(response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_habit_other_user_cannot_retrieve(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get(f'/api/habits/{self.habit.id}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_habit_other_user_cannot_delete(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.delete(f'/api/habits/{self.habit.id}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # ---------- Публичные привычки ----------

    def test_public_habits(self):
        Habit.objects.create(
            user=self.user,
            place='Парк',
            time='10:00:00',
            action='Прогулка',
            duration=60,
            periodicity=1,
            is_public=True,
        )
        self.client.force_authenticate(user=self.other_user)
        response = self.client.get('/api/habits/public/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    # ---------- Пагинация ----------

    def test_habits_pagination(self):
        for i in range(7):
            Habit.objects.create(
                user=self.user,
                place='Дом',
                time='08:00:00',
                action=f'Привычка {i}',
                duration=60,
                periodicity=1,
            )
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/habits/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # По умолчанию 5 на страницу
        self.assertEqual(len(response.data['results']), 5)
        self.assertEqual(response.data['count'], 8)  # 1 старый + 7 новых

    # ---------- Задачи Celery ----------

    @patch('habits.tasks.requests.post')
    def test_send_habit_reminder(self, mock_post):
        mock_post.return_value.status_code = 200
        mock_post.return_value.raise_for_status = lambda: None
        result = send_habit_reminder(self.habit.id)
        self.assertIn('Напоминание отправлено', result)
        mock_post.assert_called_once()

    def test_send_habit_reminder_not_found(self):
        result = send_habit_reminder(99999)
        self.assertIn('не найдена', result)

    def test_send_all_habit_reminders(self):
        # Привычка на текущее время
        now = timezone.localtime()
        Habit.objects.create(
            user=self.user,
            place='Дом',
            time=now.time().replace(second=0, microsecond=0),
            action='Сейчас',
            duration=60,
            periodicity=1,
        )
        with patch('habits.tasks.send_habit_reminder.delay') as mock_delay:
            result = send_all_habit_reminders()
            self.assertIn('Отправлено напоминаний', result)
            mock_delay.assert_called()