from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum
from apps.finance.models import Expense

def _user_expenses(user, group_id=None):
    qs = Expense.objects.filter(group__memberships__user=user).distinct()
    if group_id:
        qs = qs.filter(group_id=group_id)
    return qs

class SummaryView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = _user_expenses(request.user, request.query_params.get('group'))
        total = qs.aggregate(total=Sum('amount'))['total'] or 0
        return Response({'total_spent': float(total), 'expenses_count': qs.count()})

class ByCategoryView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        qs = _user_expenses(request.user, request.query_params.get('group'))
        rows = qs.values('category').annotate(total=Sum('amount')).order_by('-total')
        return Response([
            {'category': r['category'] or 'Прочее', 'total': float(r['total'])}
            for r in rows
        ])