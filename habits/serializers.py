from rest_framework import serializers
from .models import Habit
from .validators import validate_habit


class HabitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Habit
        fields = '__all__'
        read_only_fields = ('user',)

    def validate(self, attrs):
        # Собираем данные для валидатора: объединяем attrs с текущими значениями объекта
        data = {}
        if self.instance:
            data.update({
                'is_pleasant': self.instance.is_pleasant,
                'linked_habit': self.instance.linked_habit,
                'reward': self.instance.reward,
                'duration': self.instance.duration,
                'periodicity': self.instance.periodicity,
            })
        data.update(attrs)
        validate_habit(data)
        return attrs