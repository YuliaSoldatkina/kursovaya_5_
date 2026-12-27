from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404

from .models import Habit
from .serializers import HabitSerializer
from .paginators import HabitPagination


class HabitViewSet(viewsets.ModelViewSet):
    serializer_class = HabitSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = HabitPagination

    def get_queryset(self):
        user = self.request.user
        if self.action == 'list':
            # Список текущего пользователя
            return Habit.objects.filter(user=user).order_by('id')
        if self.action == 'public':
            # Публичные привычки (все)
            return Habit.objects.filter(is_public=True).order_by('id')
        # Для retrieve/update/destroy — только свои
        return Habit.objects.filter(user=user).order_by('id')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=['get'], url_path='public')
    def public(self, request):
        """Список публичных привычек (только чтение)."""
        queryset = Habit.objects.filter(is_public=True).order_by('id')
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)