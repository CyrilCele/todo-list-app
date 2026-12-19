"""Views for the to-do list API."""

from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import ToDoList
from .serializers import ToDoListSerializer


class ToDoListListCreateView(generics.ListCreateAPIView):
    """List the authenticated user's lists or create a new list."""

    serializer_class = ToDoListSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return ToDoList.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ToDoListDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete one of the authenticated user's lists."""

    serializer_class = ToDoListSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return ToDoList.objects.filter(user=self.request.user)
