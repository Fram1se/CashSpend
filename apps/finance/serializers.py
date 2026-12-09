from rest_framework import serializers
from .models import Group, Membership, Expense, ExpenseShare, Settlement
from apps.accounts.serializers import UserSerializer

class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    class Meta:
        model = Membership
        fields = ['id', 'user', 'role', 'joined_at']

class GroupSerializer(serializers.ModelSerializer):
    memberships = MembershipSerializer(many=True, read_only=True)
    class Meta:
        model = Group
        fields = ['id', 'name', 'description', 'currency', 'owner', 'memberships', 'created_at']
        read_only_fields = ['owner', 'created_at']

class ExpenseShareSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    class Meta:
        model = ExpenseShare
        fields = ['id', 'user', 'amount']

class ExpenseSerializer(serializers.ModelSerializer):
    shares = ExpenseShareSerializer(many=True, read_only=True)
    paid_by_detail = UserSerializer(source='paid_by', read_only=True)
    class Meta:
        model = Expense
        fields = ['id', 'group', 'paid_by', 'paid_by_detail', 'amount',
                  'description', 'category', 'split_type', 'date',
                  'shares', 'created_at']
        read_only_fields = ['paid_by', 'created_at']

class ExpenseCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    description = serializers.CharField()
    category = serializers.CharField(required=False, allow_blank=True, default='')
    split_type = serializers.ChoiceField(choices=['equal', 'exact', 'shares'])
    date = serializers.DateField()
    participants = serializers.ListField(child=serializers.IntegerField(), allow_empty=False)
    split_data = serializers.DictField(required=False, default=dict)

class SettlementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Settlement
        fields = ['id', 'group', 'from_user', 'to_user', 'amount',
                  'date', 'note', 'created_at']
        read_only_fields = ['created_at']