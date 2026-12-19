"""Views for the to-do list API."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ToDoList
from .serializers import ListOrderSerializer, ToDoListSerializer


class ToDoListListCreateView(generics.ListCreateAPIView):
    """List the authenticated user's lists or create a new list."""

    serializer_class = ToDoListSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return ToDoList.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_create(self, serializer):
        user_model = get_user_model()
        user_model.objects.select_for_update().get(pk=self.request.user.pk)

        last_position = ToDoList.objects.filter(user=self.request.user).aggregate(
            last_position=Max("position")
        )["last_position"]
        next_position = 0 if last_position is None else last_position + 1

        serializer.save(user=self.request.user, position=next_position)


class ToDoListDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete one of the authenticated user's lists."""

    serializer_class = ToDoListSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return ToDoList.objects.filter(user=self.request.user)


class ToDoListOrderView(APIView):
    """Atomically replace the authenticated user's complete list ordering."""

    permission_classes = (IsAuthenticated,)

    @transaction.atomic
    def patch(self, request):
        serializer = ListOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        list_ids = serializer.validated_data["list_ids"]

        user_model = get_user_model()
        user_model.objects.select_for_update().get(pk=request.user.pk)

        owned_lists = ToDoList.objects.filter(user=request.user)
        owned_ids = set(owned_lists.values_list("id", flat=True))

        if set(list_ids) != owned_ids or len(list_ids) != len(owned_ids):
            return Response(
                {"error": "Provide every one of your list IDs exactly once."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        for position, list_id in enumerate(list_ids):
            ToDoList.objects.filter(
                user=request.user,
                pk=list_id,
            ).update(position=position)

        return Response({"list_ids": list_ids}, status=status.HTTP_200_OK)
