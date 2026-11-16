from collections import defaultdict
from datetime import timedelta
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.db.models import OuterRef, Subquery
from django.http import FileResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe
from django.views.decorators.cache import never_cache
from openpyxl import Workbook
from openpyxl.styles import Font

from .calls import MOSCOW
from .exports import sheet
from .models import Act, Contract, Object, ObjectCall

HEADERS = ('Адрес', 'Всего', 'Действующий', 'Отказались', 'Недозвон', 'Перезвонят',
           'Отключены', 'Подходящий', 'Просрочено')


def add_years(day, years):
    try:
        return day.replace(year=day.year + years)
    except ValueError:  # 29 February in a non-leap year.
        return day.replace(year=day.year + years, day=28)



CITY_TYPES = {'г': 'город', 'гор': 'город', 'горо': 'город'}
STREET_TYPES = {'ул': 'улица', 'пер': 'переулок', 'пр-кт': 'проспект'}


def address_parts(obj):
    region, area, city_type, city, street_type, street, house = (
        ' '.join((part or '').split()) for part in
        (obj.region, obj.area, obj.type_of_city, obj.city, obj.street_type, obj.street, obj.house)
    )
    city_type = city_type.casefold().rstrip('.')
    street_type = street_type.casefold().rstrip('.')
    # Legacy records can carry the street type in the city-type field and repeat the street name.
    if city_type in ('ул', 'улица') and street and street_type == street.casefold():
        city_type, street_type = '', city_type
    return (region, area, city, street, house), (CITY_TYPES.get(city_type, city_type),
                                                STREET_TYPES.get(street_type, street_type))


def report_addresses(objects):
    entries = []
    known_types = defaultdict(lambda: (set(), set()))
    for obj in objects:
        parts, types = address_parts(obj)
        base_key = tuple(p.casefold() for p in parts)
        entries.append((obj, parts, base_key, types))
        if all(base_key[2:]):  # Infer only for the same known city, street and house number.
            for known, value in zip(known_types[base_key], types):
                if value:
                    known.add(value)

    for obj, parts, base_key, types in entries:
        city_type, street_type = (value or (next(iter(known)) if len(known) == 1 else '')
                                  for known, value in zip(known_types[base_key], types))
        region, area, city, street, house = parts
        address = ', '.join(filter(None, (region, area, f'{city_type} {city}'.strip(),
                                         f'{street_type} {street}'.strip(), f'д. {house}' if house else 'Без номера дома')))
        yield obj, (*base_key, city_type, street_type), address


def house_report(today):
    contracts = Contract.objects.filter(object_id=OuterRef('pk')).order_by('-date_of_contract', '-pk')
    acts = Act.objects.filter(object_id=OuterRef('pk'), is_posted=True).order_by('-date_of_act', '-pk')
    calls = ObjectCall.objects.filter(object_id=OuterRef('pk'))
    objects = (Object.objects.annotate(
        contract_date=Subquery(contracts.values('date_of_contract')[:1]),
        act_date=Subquery(acts.values('date_of_act')[:1]),
        call_outcome=Subquery(calls.values('outcome')[:1]),
    ).filter(contract_date__isnull=False).order_by('pk'))
    groups = {}
    totals = [0] * (len(HEADERS) - 1)
    for obj, key, address in report_addresses(objects.iterator()):
        _, counts = groups.setdefault(key, (address, [0] * len(totals)))
        deadline = add_years(obj.act_date, 1) if obj.act_date else add_years(obj.contract_date, 3)
        refused = obj.call_outcome == ObjectCall.Outcome.REFUSED
        eligible = not refused and not obj.gas_disconnected
        values = (1, eligible and deadline >= today, refused, obj.call_outcome == ObjectCall.Outcome.NO_ANSWER,
                  obj.call_outcome == ObjectCall.Outcome.CALLBACK, obj.gas_disconnected,
                  eligible and timedelta(0) <= deadline - today <= timedelta(days=10),
                  eligible and deadline < today)
        for i, value in enumerate(values):
            counts[i] += value
            totals[i] += value
    rows = [(address, *counts) for address, counts in sorted(groups.values(), key=lambda row: row[0].casefold())]
    return rows, ('ИТОГО', *totals)


@never_cache
@login_required
@require_safe
def reports_page(request):
    if request.GET.get('show') != '1' and request.GET.get('xlsx') != '1':
        return render(request, 'app/reports.html')

    today = timezone.localdate(timezone=MOSCOW)
    rows, total = house_report(today)
    if request.GET.get('xlsx') == '1':
        output = BytesIO()
        workbook = Workbook()
        workbook.remove(workbook.active)
        ws = sheet(workbook, 'По домам', HEADERS, [*rows, total])
        ws.auto_filter.ref = f'A1:I{len(rows) + 1}'
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
        workbook.save(output)
        workbook.close()
        output.seek(0)
        return FileResponse(output, as_attachment=True, filename=f'house-report-{today}.xlsx',
                            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    return render(request, 'app/reports.html', {
        'report_date': today, 'headers': HEADERS, 'rows': rows, 'total': total,
    })
