from django.conf import settings
from django.db import models
import datetime
import uuid

# Create your models here.

TYPE_OF_BUILDING__CHOICES = ({
    "Дом": "Дом",
    "Квартира": "Квартира",
})


TYPE_OF_MALE = ({
    "woman": "Женский",
    "man": "Мужской",
})

class Object(models.Model):
    class VisitType(models.TextChoices):
        INITIAL = 'initial', 'Первичный'
        RENEWAL = 'renewal', 'Продление'
        NEW_OWNER = 'new_owner', 'Новый собственник'

    gas_disconnected = models.BooleanField(default=False, verbose_name="Газ отключён")
    visit_type = models.CharField(max_length=16, choices=VisitType.choices, blank=True, default='', verbose_name='Тип обращения')
    type_of_building = models.CharField(max_length=255, verbose_name="Тип домовладения", choices=TYPE_OF_BUILDING__CHOICES)
    region = models.CharField(max_length=255, verbose_name="Область")
    area = models.CharField(max_length=255, verbose_name="Район")
    type_of_city = models.CharField(max_length=255, verbose_name="Тип населенного пункта")
    city = models.CharField(max_length=255, verbose_name="Город")
    street_type = models.CharField(max_length=255, verbose_name="Тип улицы", blank=True, null=True) 
    street = models.CharField(max_length=255, verbose_name="Улица")
    house = models.CharField(max_length=255, verbose_name="Дом")
    room = models.CharField(max_length=255, verbose_name="Квартира", blank=True)
    postcode = models.CharField(max_length=50, verbose_name="Индекс", blank=True)
    show_part = models.BooleanField(verbose_name="Отображать часть дома/квартиру в документах", blank=True, null=True)
    gas_date = models.DateField(verbose_name="Дата пуска газа", blank=True, null=True)
    comment = models.TextField(verbose_name="Примечание", blank=True, null=True)
    to_edit = models.BooleanField(verbose_name="Пометка на редактирование", blank=True, null=True)

    def get_full_address(self):
        address = f'{self.type_of_city} {self.city}, {self.street_type} {self.street}, д. {self.house}, кв. {self.room}'
        return address
    
    class Meta:
        verbose_name = 'Объект'
        verbose_name_plural = 'Объекты'

    
    def __str__(self): # new
        return f'Объект № {self.pk}'


class Client(models.Model):
    firstname = models.CharField(max_length=256, verbose_name="Имя")
    lastname = models.CharField(max_length=256, verbose_name="Фамилия")
    middlename = models.CharField(max_length=256, verbose_name="Отчество")
    is_main = models.BooleanField(verbose_name="Ответственное лицо?", default=True)
    role = models.CharField(max_length=256, verbose_name="Роль", default='Собственник')
    sex = models.CharField(max_length=20, verbose_name="Пол", choices=TYPE_OF_MALE)
    phone_number_1 = models.CharField(max_length=256, verbose_name="Номер телефона 1")
    phone_number_2 = models.CharField(max_length=256, verbose_name="Номер телефона 2", blank=True, null=True)
    phone_number_3 = models.CharField(max_length=256, verbose_name="Номер телефона 3", blank=True, null=True)
    object = models.ForeignKey(to=Object, verbose_name='Объект', on_delete=models.CASCADE)

    
    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'

    def __str__(self): # new
        return f'{self.firstname} {self.lastname} {self.middlename} № {self.pk}'


class ObjectCall(models.Model):
    class Outcome(models.TextChoices):
        REACHED = 'reached', 'Дозвонились'
        NO_ANSWER = 'no_answer', 'Недозвон'
        CALLBACK = 'callback', 'Перезвонят'
        REFUSED = 'refused', 'Отказались'

    object = models.ForeignKey(Object, on_delete=models.CASCADE, related_name='calls')
    contact = models.ForeignKey(Client, on_delete=models.SET_NULL, null=True, verbose_name='Контакт')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    outcome = models.CharField(max_length=10, choices=Outcome.choices, verbose_name='Результат')
    note = models.TextField(max_length=2000, blank=True, verbose_name='Комментарий')
    next_call_at = models.DateTimeField(null=True, blank=True, verbose_name='Следующий звонок')

    class Meta:
        ordering = ['-created_at', '-pk']
        indexes = [models.Index(fields=['object', '-created_at', '-id'], name='gas_call_object_latest')]


class Passport(models.Model):
    serial = models.CharField(max_length=12, verbose_name="Серия")
    passport_number = models.CharField(max_length=12, verbose_name="Номер")
    getted_by = models.CharField(max_length=255, verbose_name="Выдан")
    getted_date = models.DateField(verbose_name="Дата выдачи", blank=True, null=True)
    division = models.CharField(max_length=255, verbose_name="Код подразделения", blank=True, null=True)
    birthday_date = models.DateField(verbose_name="День рождения", blank=True, null=True)
    birthday_place = models.CharField(max_length=255, verbose_name="Место рождения")
    registration_adress = models.CharField(max_length=255, verbose_name="Адрес регистрации")
    object = models.OneToOneField(to=Object, verbose_name='Объект', on_delete=models.CASCADE)

    class Meta:
        verbose_name = 'Паспорт'
        verbose_name_plural = 'Паспорта'

    def __str__(self): # new
        return f'{self.serial} {self.passport_number}, Объект № {self.object.pk}'


class Master(models.Model):
    lastname = models.CharField(max_length=256, verbose_name="Фамилия")
    firstname = models.CharField(max_length=256, verbose_name="Имя")
    middlename = models.CharField(max_length=256, verbose_name="Отчество")
   
    class Meta:
        verbose_name = 'Мастер'
        verbose_name_plural = 'Мастера'
    
    def __str__(self): # new
        return f'{self.lastname} {self.firstname} {self.middlename}'

class Contract(models.Model):
    object = models.ForeignKey(Object, on_delete = models.CASCADE, blank=True, null=True)
    contract_number = models.CharField(max_length=10, verbose_name="Номер")
    status = models.CharField(max_length=50, verbose_name="Статус")
    uuid_number = models.UUIDField(primary_key = True, default = uuid.uuid4, editable = False)
    date_of_contract = models.DateField(verbose_name="Дата", default=datetime.date.today)
    summ = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Сумма")
    
    # positions = models.CharField(max_length=255, verbose_name="Выдан")
    
    class Meta:
        verbose_name = 'Договор'
        verbose_name_plural = 'Договора'
    
    def __str__(self): # new
        return f'Договор № {self.contract_number} от {self.date_of_contract}'

 

class FormSubmission(models.Model):
    key = models.CharField(primary_key=True, max_length=32)
    digest = models.CharField(max_length=64)
    result_url = models.TextField(default='')
    created_at = models.DateTimeField(auto_now_add=True)


class Act(models.Model):
    object = models.ForeignKey(Object, on_delete = models.CASCADE, blank=True, null=True)
    master = models.ForeignKey(Master, on_delete=models.PROTECT, verbose_name="Мастер", blank=True, null=True)
    is_posted = models.BooleanField(default=False, verbose_name="Проведён")
    to_edit = models.BooleanField(default=False, verbose_name="Помечен на редактирование")
    revision = models.PositiveIntegerField(default=0, editable=False)
    document_file = models.CharField(max_length=128, blank=True, editable=False)
    act_number = models.CharField(max_length=256, verbose_name="Номер")
    uuid_number = models.UUIDField(primary_key = True, default = uuid.uuid4, editable = False)
    date_of_act = models.DateField(verbose_name="Дата", default=datetime.date.today)
    total = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Сумма акта")
    
    # positions = models.CharField(max_length=255, verbose_name="Выдан")
    
    class Meta:
        verbose_name = 'Акт'
        verbose_name_plural = 'Акты'
        constraints = [models.CheckConstraint(condition=models.Q(is_posted=False) | models.Q(master__isnull=False), name='posted_act_requires_master')]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.is_posted and not self.master_id:
            raise ValidationError({'master': 'Для проведения акта выберите мастера.'})
    

class ActPosition(models.Model):
    act = models.ForeignKey(Act, on_delete = models.CASCADE, blank=True, null=True)
    name = models.CharField(max_length=256, verbose_name="Название")
    amount = models.IntegerField(verbose_name="Количество")
    price = models.DecimalField(decimal_places=2, max_digits=10, verbose_name="Цена")
    summ = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Сумма")
    
    # positions = models.CharField(max_length=255, verbose_name="Выдан")
    
    class Meta:
        verbose_name = 'Договор'
        verbose_name_plural = 'Договора'

class DeviceType(models.Model):
    name = models.CharField(max_length=256, verbose_name="Название")
    def __str__(self): # new
        return self.name
    
    class Meta:
        verbose_name = 'Категория оборудования'
        verbose_name_plural = 'Категории оборудования'

class DeviceKind(models.Model):
    name = models.CharField(max_length=256, verbose_name="Название")
    def __str__(self): # new
        return self.name
    
    class Meta:
        verbose_name = 'Тип оборудования'
        verbose_name_plural = 'Типы оборудования'

class DeviceModel(models.Model):
    name = models.CharField(max_length=256, verbose_name="Название")

    def __str__(self): # new
        return self.name
    
    class Meta:
        verbose_name = 'Модель оборудования'
        verbose_name_plural = 'Модели оборудования'

class DeviceManufacter(models.Model):
    name = models.CharField(max_length=256, verbose_name="Название")

    def __str__(self): # new
        return self.name
    
    class Meta:
        verbose_name = 'Производитель оборудования'
        verbose_name_plural = 'Производители оборудования'

class DeviceModification(models.Model):
    name = models.CharField(max_length=256, verbose_name="Название")

    def __str__(self): # new
        return self.name

    class Meta:
        verbose_name = 'Модификация оборудования'
        verbose_name_plural = 'Модификации оборудования'

class ObjectDevice(models.Model):
    object = models.ForeignKey(Object, on_delete = models.CASCADE, blank=True, null=True)
    words_in_contract = models.CharField(max_length=256, verbose_name="В договоре", null=True)
    type = models.ForeignKey(DeviceType, on_delete=models.PROTECT, verbose_name='Категория оборудования')
    kind = models.ForeignKey(DeviceKind, on_delete=models.PROTECT, verbose_name='Тип', blank=True, null=True)
    modification = models.ForeignKey(DeviceModification, on_delete=models.PROTECT, verbose_name='Модификация', blank=True, null=True)
    manufacter = models.ForeignKey(DeviceManufacter, on_delete=models.PROTECT, verbose_name='Производитель', blank=True, null=True)
    model = models.ForeignKey(DeviceModel, on_delete=models.PROTECT, verbose_name='Модель', blank=True, null=True)
    sn = models.CharField(max_length=256, verbose_name="Серийный номер", blank=True, null=True)
    date_of_manufacture = models.DateField(verbose_name="Дата изготовления", blank=True, null=True)
    date_of_commissioning = models.DateField(verbose_name="Дата ввода в эксплуатацию", blank=True, null=True)

    class Meta:
        verbose_name = 'Оборудование'
        verbose_name_plural = 'Оборудования'

    def __str__(self): # new

        full_name = f'Объект № {self.object.pk}, {self.type.name}'

        if self.kind:
            full_name += f' {self.kind.name}'
        if self.modification:
            full_name += f' {self.modification.name}'
        if self.manufacter:
            full_name += f' {self.manufacter.name}'
        if self.model:
            full_name += f' {self.model.name}'

        return full_name


class Price(models.Model):
    type = models.ForeignKey(DeviceType, on_delete=models.PROTECT, verbose_name='Тип оборудования', blank=True, null=True)
    name = models.CharField(max_length=256, verbose_name="Название")
    price = models.DecimalField(decimal_places=2, max_digits=10, verbose_name="Цена")
    
    class Meta:
        verbose_name = 'Цена'
        verbose_name_plural = 'Цены'
    
    def __str__(self): # new
        return f'{self.name} ({self.type}). Цена {self.price}'
