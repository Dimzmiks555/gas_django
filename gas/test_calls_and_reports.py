import re
from datetime import date, datetime, timedelta
from io import BytesIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from openpyxl import load_workbook

from .models import Act, Client, Contract, Master, Object, ObjectCall


class CallsAndReportsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = get_user_model().objects.create_user('call-manager')
        cls.obj = Object.objects.create(city='Лиски', street='Ленина', house='43Б', room='3')
        cls.contact = Client.objects.create(object=cls.obj, firstname='Иван', phone_number_1='12345')

    def setUp(self):
        self.client.force_login(self.manager)

    def form_data(self, obj, suffix, data):
        url = f'/objects/{obj.pk}/{suffix}/'
        page = self.client.get(f'/objects/{obj.pk}')
        self.assertContains(page, f'action="{url}"')
        token = re.search(f'action="{url}"[^>]*>\\s*<input[^>]*name="_submission_token" value="([^"]+)"', page.content.decode())[1]
        return url, {**data, '_submission_token': token}

    def post_form(self, obj, suffix, data):
        url, data = self.form_data(obj, suffix, data)
        return self.client.post(url, data)

    def test_follow_up_is_replaced_and_history_is_retained(self):
        next_call = timezone.now().astimezone(ZoneInfo('Europe/Moscow')) + timedelta(days=2)
        result = self.post_form(self.obj, 'calls', {'contact': self.contact.pk, 'outcome': 'no_answer',
                                                    'note': 'Первый звонок', 'next_call_at': next_call.strftime('%Y-%m-%dT%H:%M')})
        self.assertEqual(result.status_code, 302)
        self.assertContains(self.client.get('/calls/'), '12345')
        result = self.post_form(self.obj, 'calls', {'contact': self.contact.pk, 'outcome': 'callback', 'note': 'Второй звонок'})
        self.assertEqual(result.status_code, 302)
        self.assertNotContains(self.client.get('/calls/'), '12345')
        self.assertEqual(list(ObjectCall.objects.values_list('note', flat=True)), ['Второй звонок', 'Первый звонок'])
        self.assertEqual(ObjectCall.objects.first().author, self.manager)
        self.assertContains(self.client.get(f'/objects/{self.obj.pk}'), 'Первый звонок')

    def test_same_call_submission_is_recorded_once(self):
        url, data = self.form_data(self.obj, 'calls', {'contact': self.contact.pk, 'outcome': 'reached'})
        first = self.client.post(url, data)
        second = self.client.post(url, data)
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertEqual(second['Location'], first['Location'])
        self.assertEqual(ObjectCall.objects.count(), 1)

    def test_queue_groups_follow_ups_by_moscow_date(self):
        now = datetime(2026, 11, 16, 21, 5, tzinfo=ZoneInfo('UTC'))
        expected = {}
        for title, offset in [('Просроченные', -1), ('Сегодня', 0), ('Предстоящие', 1)]:
            call = ObjectCall.objects.create(object=Object.objects.create(), outcome='no_answer',
                                             next_call_at=now + timedelta(days=offset))
            expected[title] = [call]
        with patch('django.utils.timezone.now', return_value=now):
            self.assertEqual(self.client.get('/calls/').context['groups'], expected)

    def test_contact_from_another_object_is_rejected(self):
        other = Client.objects.create(object=Object.objects.create(), firstname='Другой')
        response = self.post_form(self.obj, 'calls', {'contact': other.pk, 'outcome': 'no_answer'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ObjectCall.objects.exists())

    def test_disconnection_is_recorded_on_object(self):
        self.assertEqual(self.post_form(self.obj, 'gas-status', {'gas_disconnected': 'on'}).status_code, 302)
        self.obj.refresh_from_db()
        self.assertTrue(self.obj.gas_disconnected)

    def test_report_counts_latest_contract_and_posted_act_per_object(self):
        today = date(2026, 11, 17)
        master = Master.objects.create()
        # One latest contract per object. A later draft does not move the deadline.
        for year in [2021, 2024]:
            Contract.objects.create(object=self.obj, contract_number=str(year), date_of_contract=date(year, 12, 1), summ=0)
        for year, month, day, posted in [(2024, 10, 1, True), (2025, 11, 27, True), (2026, 10, 1, False)]:
            Act.objects.create(object=self.obj, act_number=str(year), date_of_act=date(year, month, day),
                               total=0, is_posted=posted, master=master)
        ObjectCall.objects.create(object=self.obj, contact=self.contact, author=self.manager, outcome='no_answer')
        for room, day, outcome, disconnected in [
            ('4', 28, 'callback', False),  # 11 days: active only
            ('5', 17, '', False),          # exact due date: active and upcoming
            ('6', 16, '', False),          # yesterday: overdue
            ('7', 16, 'refused', False),   # suppress overdue
            ('8', 27, '', True),           # suppress active and upcoming
            ('9', 27, 'refused', False),   # suppress active and upcoming
        ]:
            obj = Object.objects.create(city='Лиски', street='Ленина', house='43Б', room=room, gas_disconnected=disconnected)
            Contract.objects.create(object=obj, contract_number=room, date_of_contract=date(2023, 11, day), summ=0)
            if outcome:
                ObjectCall.objects.create(object=obj, author=self.manager, outcome=outcome)
        Object.objects.create(city='Лиски', street='Ленина', house='43Б', room='10')  # no contract
        other = Object.objects.create(city='Лиски', street='Кирова', house='43Б')
        Contract.objects.create(object=other, contract_number='10', date_of_contract=date(2023, 11, 16), summ=0)

        landing = self.client.get('/reports/')
        self.assertContains(landing, 'Сформировать отчёт')
        self.assertNotContains(landing, 'Скачать Excel')
        with patch('django.utils.timezone.now', return_value=datetime(2026, 11, 16, 21, 5, tzinfo=ZoneInfo('UTC'))):
            response = self.client.get('/reports/?show=1')
            rows = response.context['rows']
            self.assertEqual(response.context['report_date'], today)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1], ('Лиски, Ленина, д. 43Б', 7, 3, 2, 1, 1, 1, 2, 1))
            self.assertEqual(response.context['total'], ('ИТОГО', 8, 3, 2, 1, 1, 1, 2, 2))
            download = self.client.get('/reports/?xlsx=1')
            try:
                data = b''.join(download.streaming_content)
            finally:
                download.close()
            workbook = load_workbook(BytesIO(data), read_only=True)
            try:
                values = list(workbook.active.values)
                self.assertEqual(values[1:], [*rows, response.context['total']])
            finally:
                workbook.close()

    def test_report_handles_leap_day_anniversary(self):
        from .reports import add_years
        self.assertEqual(add_years(date(2024, 2, 29), 1), date(2025, 2, 28))
        self.assertEqual(add_years(date(2024, 2, 29), 3), date(2027, 2, 28))

    def test_new_pages_require_login(self):
        self.client.logout()
        for url in ['/calls/', '/reports/', '/reports/?xlsx=1']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)

    def test_report_combines_address_spellings_without_combining_distinct_houses(self):
        from .reports import house_report

        today = date(2026, 11, 17)
        for city_type, street_type, house in [
            ('город', 'ул', '32в/1'), ('горо', 'улица', '32В/1'), ('город', '', '32в/1'),
            ('город', 'ул.', '32в/2'), ('улица', 'Коминтерна', '32в/2'), ('город', 'улица', '32в/3'),
        ]:
            obj = Object.objects.create(region='Воронежская', area='Лискинский', city='Лиски',
                                        street='Коминтерна', type_of_city=city_type, street_type=street_type, house=house)
            Contract.objects.create(object=obj, contract_number='1', date_of_contract=today, summ=0)
        rows, total = house_report(today)
        self.assertEqual([(address.split('д. ')[1].casefold(), count) for address, count, *_ in rows],
                         [('32в/1', 3), ('32в/2', 2), ('32в/3', 1)])
        self.assertEqual(total[1], 6)
        self.assertTrue(all('город Лиски, улица Коминтерна' in address for address, *_ in rows))

    def test_report_does_not_guess_an_ambiguous_missing_street_type(self):
        from .reports import house_report

        today = date(2026, 11, 17)
        for street_type in ['ул', 'переулок', '']:
            obj = Object.objects.create(city='Лиски', street='Коминтерна', street_type=street_type, house='32в/1')
            Contract.objects.create(object=obj, contract_number='1', date_of_contract=today, summ=0)
        rows, _ = house_report(today)
        self.assertCountEqual([(address, count) for address, count, *_ in rows], [
            ('Лиски, улица Коминтерна, д. 32в/1', 1),
            ('Лиски, переулок Коминтерна, д. 32в/1', 1),
            ('Лиски, Коминтерна, д. 32в/1', 1),
        ])
