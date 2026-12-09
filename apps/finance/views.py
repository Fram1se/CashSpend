from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Group, Membership, Settlement
from .serializers import (
    GroupSerializer, ExpenseSerializer, ExpenseCreateSerializer, SettlementSerializer,
)
from .services import create_expense, calculate_balances, simplify_debts
from apps.accounts.models import User

class GroupViewSet(viewsets.ModelViewSet):
    serializer_class = GroupSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Group.objects.filter(memberships__user=self.request.user).distinct()

    def perform_create(self, serializer):
        group = serializer.save(owner=self.request.user)
        Membership.objects.create(group=group, user=self.request.user, role='owner')

    @action(detail=True, methods=['post'])
    def invite(self, request, pk=None):
        group = self.get_object()
        user = User.objects.filter(username=request.data.get('username')).first()
        if not user:
            return Response({'detail': 'Пользователь не найден'}, status=404)
        Membership.objects.get_or_create(group=group, user=user)
        return Response({'detail': 'ok'})

    @action(detail=True, methods=['get'])
    def balances(self, request, pk=None):
        group = self.get_object()
        bals = calculate_balances(group)
        users = {u.id: u.username for u in User.objects.filter(id__in=bals.keys())}
        return Response([
            {'user_id': uid, 'username': users.get(uid, ''), 'amount': float(b)}
            for uid, b in bals.items()
        ])

    @action(detail=True, methods=['get'])
    def plan(self, request, pk=None):
        group = self.get_object()
        txns = simplify_debts(calculate_balances(group))
        users = {u.id: u.username for u in User.objects.filter(
            id__in={t['from_user'] for t in txns} | {t['to_user'] for t in txns}
        )}
        for t in txns:
            t['from_username'] = users.get(t['from_user'], '')
            t['to_username'] = users.get(t['to_user'], '')
        return Response(txns)

    @action(detail=True, methods=['get', 'post'], url_path='expenses')
    def expenses(self, request, pk=None):
        group = self.get_object()
        if request.method == 'GET':
            return Response(ExpenseSerializer(group.expenses.all(), many=True).data)

        ser = ExpenseCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        try:
            exp = create_expense(
                group=group, paid_by=request.user,
                amount=d['amount'], description=d['description'],
                split_type=d['split_type'], date=d['date'],
                participants=d['participants'], split_data=d.get('split_data', {}),
                category=d.get('category', ''),
            )
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(ExpenseSerializer(exp).data, status=201)

    @action(detail=True, methods=['get', 'post'], url_path='settlements')
    def settlements(self, request, pk=None):
        group = self.get_object()
        if request.method == 'GET':
            return Response(SettlementSerializer(group.settlements.all(), many=True).data)
        data = {**request.data, 'group': group.id}
        ser = SettlementSerializer(data=data)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data, status=201)