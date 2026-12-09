from decimal import Decimal, ROUND_DOWN
from django.db import transaction
from .models import Expense, ExpenseShare


@transaction.atomic
def create_expense(group, paid_by, amount, description, split_type, date,
                   participants, split_data=None, category=''):
    amount = Decimal(str(amount))
    participants = list(dict.fromkeys(participants))
    if not participants:
        raise ValueError('Не указаны участники')

    split_data = split_data or {}
    shares = {}

    if split_type == 'equal':
        base = (amount / len(participants)).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
        acc = Decimal('0')
        for uid in participants[:-1]:
            shares[uid] = base
            acc += base
        shares[participants[-1]] = amount - acc

    elif split_type == 'exact':
        acc = Decimal('0')
        for uid in participants:
            v = Decimal(str(split_data.get(str(uid), split_data.get(uid, 0))))
            shares[uid] = v
            acc += v
        if abs(acc - amount) > Decimal('0.01'):
            raise ValueError(f'Сумма долей {acc} ≠ сумме расхода {amount}')

    elif split_type == 'shares':
        weights = {
            uid: Decimal(str(split_data.get(str(uid), split_data.get(uid, 1))))
            for uid in participants
        }
        total_w = sum(weights.values())
        if total_w == 0:
            raise ValueError('Сумма весов = 0')
        acc = Decimal('0')
        for uid in participants[:-1]:
            v = (amount * weights[uid] / total_w).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
            shares[uid] = v
            acc += v
        shares[participants[-1]] = amount - acc
    else:
        raise ValueError(f'Неизвестный split_type: {split_type}')

    exp = Expense.objects.create(
        group=group, paid_by=paid_by, amount=amount,
        description=description, split_type=split_type,
        date=date, category=category,
    )
    ExpenseShare.objects.bulk_create([
        ExpenseShare(expense=exp, user_id=uid, amount=amt)
        for uid, amt in shares.items()
    ])
    return exp


def calculate_balances(group):
    from django.db.models import Sum
    balances = {m['user_id']: Decimal('0') for m in group.memberships.values('user_id')}

    for row in group.expenses.values('paid_by').annotate(total=Sum('amount')):
        balances[row['paid_by']] = balances.get(row['paid_by'], Decimal('0')) + row['total']

    for row in ExpenseShare.objects.filter(expense__group=group) \
            .values('user').annotate(total=Sum('amount')):
        balances[row['user']] = balances.get(row['user'], Decimal('0')) - row['total']

    for row in group.settlements.values('from_user').annotate(total=Sum('amount')):
        balances[row['from_user']] = balances.get(row['from_user'], Decimal('0')) + row['total']

    for row in group.settlements.values('to_user').annotate(total=Sum('amount')):
        balances[row['to_user']] = balances.get(row['to_user'], Decimal('0')) - row['total']

    return {uid: b for uid, b in balances.items() if abs(b) > Decimal('0.005')}


def simplify_debts(balances):
    creditors = [[uid, amt] for uid, amt in balances.items() if amt > 0]
    debtors   = [[uid, -amt] for uid, amt in balances.items() if amt < 0]
    creditors.sort(key=lambda x: -x[1])
    debtors.sort(key=lambda x: -x[1])

    txns = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        amount = min(debtors[i][1], creditors[j][1])
        if amount > Decimal('0.005'):
            txns.append({
                'from_user': debtors[i][0],
                'to_user': creditors[j][0],
                'amount': float(amount.quantize(Decimal('0.01'))),
            })
        debtors[i][1] -= amount
        creditors[j][1] -= amount
        if debtors[i][1] < Decimal('0.005'): i += 1
        if creditors[j][1] < Decimal('0.005'): j += 1
    return txns