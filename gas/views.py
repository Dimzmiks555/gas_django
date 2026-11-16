from django.shortcuts import render, get_object_or_404
from django.views.generic import CreateView, ListView, DetailView, View, TemplateView
from .models import Object, Client, Passport, ObjectDevice, DeviceModel, DeviceType, Contract, DeviceKind, DeviceManufacter, DeviceModification, ActPosition, Act, Master
from .forms import LoginUserForm, ObjectCreateForm, PassportCreateForm, ClientFormSet, ContractCreateForm, ObjectDeviceFormSet, ActCreateForm, PositionFormSet, AddClientFormSet
from django.contrib.auth.views import LoginView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
import datetime
from .utils import generate_docx, get_pricelist_array, transform_date_month, get_full_address, generate_act
from num2words import num2words
from django.db.models import Q
import os
from django.conf import settings
from django.http import HttpResponse, Http404, FileResponse
from django.core.exceptions import ValidationError
from .forms import ActEditForm, ObjectVisitTypeForm
from .calls import ObjectCallForm
from .act_documents import document_path, initials, prepare_revision, store_revision







class Login(LoginView):
    form_class = LoginUserForm
    template_name = "login.html"

def Index(request):
    return redirect('/objects')

class PaginatedListView(LoginRequiredMixin, ListView):
    paginate_by = 50

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        query = self.request.GET.copy()
        query.pop('page', None)
        context['filter_query'] = query.urlencode()
        context['total'] = context['paginator'].count
        context['page_numbers'] = context['paginator'].get_elided_page_range(context['page_obj'].number, on_each_side=2, on_ends=1)
        return context


class ObjectListView(PaginatedListView):
    template_name = "app/object/list.html"
    model = Object

    def get_queryset(self):
        last_name = self.request.GET.get('last_name')
        first_name = self.request.GET.get('first_name')
        middle_name = self.request.GET.get('middle_name')
        phone_number = self.request.GET.get('phone_number')

        region = self.request.GET.get('region')
        city = self.request.GET.get('city')
        area = self.request.GET.get('area')
        street = self.request.GET.get('street')
        house = self.request.GET.get('house')
        room = self.request.GET.get('room')

        clients_filter = {}

        if last_name:
            clients_filter["lastname__contains"] = last_name
        if first_name:
            clients_filter["firstname__contains"] = first_name
        if middle_name:
            clients_filter["middlename__contains"] = middle_name

        clients_query = Q(**clients_filter)
        
        if phone_number:
            local_query = Q(phone_number_1__contains=phone_number)
            local_query.add(Q(phone_number_2__contains=phone_number), Q.OR)
            local_query.add(Q(phone_number_3__contains=phone_number), Q.OR)
            clients_query.add(local_query, Q.AND)


        clients = Client.objects.filter(clients_query)

        filter_object = {
            "client__in": clients
        }


        if region:
            filter_object["region__contains"] = region
        if area:
            filter_object["area__contains"] = area
        if city:
            filter_object["city__contains"] = city
        if street:
            filter_object["street__contains"] = street
        if house:
            filter_object["house__contains"] = house
        if room:
            filter_object["room__contains"] = room


        # print(last_name)

        return Object.objects.filter(Q(**filter_object)).order_by('-pk').distinct().prefetch_related('client_set', 'objectdevice_set__type')
    


class ObjectCreateView(LoginRequiredMixin, TemplateView):
    template_name = "app/object/create.html"
    extra_context = {
        'object_form': ObjectCreateForm,
        'passport_form': PassportCreateForm,
        # 'phone_form': PhoneCreateForm,
        # 'client_form' : ClientCreateForm,
    }
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['device_formset'] = ObjectDeviceFormSet(queryset=ObjectDevice.objects.none())
        context['client_formset'] = ClientFormSet(queryset=Client.objects.none(), prefix='client')
        return context

    def post(self, request):
        print(request.POST)

        data = request.POST.dict()

        new_object = Object.objects.create(
            type_of_building = data['type_of_building'],
            region = data['region'],
            area = data['area'],
            type_of_city = data['type_of_city'],
            city = data['city'],
            street_type = data['street_type'],
            street = data['street'],
            house = data['house'],
            room = data['room'],
            postcode = data['postcode'],
            show_part = None,
            comment = data['comment']
        )


        
        Passport.objects.create(
            serial = data['serial'],
            passport_number = data['passport_number'],
            getted_by = data['getted_by'],
            division = data['division'],
            getted_date = f'{data["getted_date_year"]}-{data["getted_date_month"]}-{data["getted_date_day"]}',
            birthday_date = f'{data["birthday_date_year"]}-{data["birthday_date_month"]}-{data["birthday_date_day"]}',
            birthday_place = data['birthday_place'],
            registration_adress = data['registration_adress'],
            object = new_object,
        )

        devices = {}


        for key in data.keys():
            if key.startswith('form') and key[5].isdigit():
                if key[5] in devices:
                    devices[key[5]][key[7:]] = data[key]
                else:
                    devices[key[5]] = {
                        key[7:]: data[key]
                    }
        for device in devices:

            device_type = DeviceType.objects.filter(pk=int(devices[device]['type']))[0]
            device_model = DeviceModel.objects.filter(pk=int(devices[device]['model']))[0] if devices[device]['model'] else  None
            device_kind = DeviceKind.objects.filter(pk=int(devices[device]['kind']))[0] if devices[device]['kind'] else  None
            device_manufacter = DeviceManufacter.objects.filter(pk=int(devices[device]['manufacter']))[0] if devices[device]['manufacter'] else  None
            device_modification = DeviceModification.objects.filter(pk=int(devices[device]['modification']))[0] if devices[device]['modification'] else  None

            date_of_manufacture__formatted = None
            date_of_commissioning__formatted = None

            if (devices[device]['date_of_manufacture']):
                if (len(devices[device]['date_of_manufacture']) >= 10):
                    date_of_manufacture__formatted = datetime.datetime.strptime(devices[device]['date_of_manufacture'], '%d.%m.%Y').strftime('%Y-%m-%d')
                else:
                    date_of_manufacture__formatted = datetime.datetime.strptime(devices[device]['date_of_manufacture'], '%d.%m.%y').strftime('%Y-%m-%d')

                if (len(devices[device]['date_of_commissioning']) >= 10):
                    date_of_commissioning__formatted = datetime.datetime.strptime(devices[device]['date_of_commissioning'], '%d.%m.%Y').strftime('%Y-%m-%d')
                else:
                    date_of_commissioning__formatted = datetime.datetime.strptime(devices[device]['date_of_commissioning'], '%d.%m.%y').strftime('%Y-%m-%d')

            

            ObjectDevice.objects.create(
                words_in_contract = devices[device]['words_in_contract'],
                type = device_type,
                model = device_model,   
                modification = device_modification,
                kind = device_kind,
                sn = devices[device]['sn'],
                date_of_manufacture = date_of_manufacture__formatted,
                date_of_commissioning = date_of_commissioning__formatted,
                manufacter = device_manufacter,
                object = new_object,
            )

        
        clients = {}


        for key in data.keys():
            if key.startswith('client') and key[7].isdigit():
                if key[7] in clients:
                    clients[key[7]][key[9:]] = data[key]
                else:
                    clients[key[7]] = {
                        key[9:]: data[key]
                    }
        for client in clients:
            print(clients[client])

            is_main_formatted = False

            if 'is_main' in clients[client]:
                is_main_formatted = True if clients[client]['is_main'] == 'on' else False

            Client.objects.create(
                firstname = clients[client]['firstname'],
                lastname = clients[client]['lastname'],
                middlename = clients[client]['middlename'],
                is_main = is_main_formatted,
                role = clients[client]['role'],
                sex = clients[client]['sex'],
                phone_number_1 = clients[client]['phone_number_1'],
                phone_number_2 = clients[client]['phone_number_2'],
                phone_number_3 = clients[client]['phone_number_3'],
                object = new_object,
            )
                
        return redirect(f'/objects/{new_object.pk}')
        


class ObjectIdView(LoginRequiredMixin, DetailView):
    model = Object
    pk_url_kwarg = 'id'
    template_name = "app/object/id.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault('visit_type_form', ObjectVisitTypeForm(instance=self.object))
        context.setdefault('call_form', ObjectCallForm(self.object))
        context['call_history'] = self.object.calls.select_related('contact', 'author')
        return context


    


class ObjectVisitTypeView(LoginRequiredMixin, View):
    def post(self, request, id):
        obj = get_object_or_404(Object, pk=id)
        form = ObjectVisitTypeForm(request.POST, instance=obj)
        if not form.is_valid():
            view = ObjectIdView()
            view.setup(request, id=id)
            view.object = obj
            return view.render_to_response(view.get_context_data(visit_type_form=form))
        obj.visit_type = form.cleaned_data['visit_type']
        obj.save(update_fields=['visit_type'])
        return redirect(f'/objects/{obj.pk}')


class ActCreateFromContractView(LoginRequiredMixin, TemplateView):
    @property
    def id(self):
       return self.kwargs['id']
    
    template_name = "app/act/create_from_contract.html"
    extra_context = {
        'act_form': ActCreateForm,
    }
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['position_formset'] = PositionFormSet()

        current_object = Object.objects.filter(pk=self.kwargs['id'])[0]
        
        prices = get_pricelist_array(current_object)

        total_summ = 0
        for p in prices:
            total_summ += prices[p]['total']

        positions = []
        for p in prices:
            if prices[p]['amount'] > 0:
                positions.append(prices[p])

        
        # actual_contract = Contract.objects.filter(object=current_object, status="active")[0]
        
        # context['actual_contract'] = actual_contract
        context['total_summ'] = total_summ
        context['positions'] = positions

        return context
    
    def post(self, request, id):

        form = ActCreateForm(request.POST)
        if not form.is_valid():
            context = self.get_context_data()
            context['act_form'] = form
            return self.render_to_response(context)

        current_object = Object.objects.filter(pk=id)
        client = Client.objects.filter(object=id, role="Собственник")
        actual_contract = Contract.objects.filter(object=current_object[0], status="active")[0]

        act_data = request.POST.dict()

        contract_full_date_month = transform_date_month(actual_contract.date_of_contract.strftime('%Y-%m-%d'), '-')
        act_full_date_str = '%02d.%02d.%d' % (int(act_data['date_day']), int(act_data['date_month']), int(act_data['date_year']))
        act_full_date_str_for_db = '%02d-%02d-%d' % (int(act_data['date_year']), int(act_data['date_month']), int(act_data['date_day']))
        act_full_date_month = transform_date_month(act_full_date_str, '.')


        number_month = str(actual_contract.date_of_contract.month)
        if (len(number_month) < 2):
            number_month = '0' + number_month

            
        getted_date_str = '%02d.%02d.%d' % (int(current_object[0].passport.getted_date.day), int(current_object[0].passport.getted_date.month), int(current_object[0].passport.getted_date.year))

        prices = get_pricelist_array(current_object[0])

        total_summ = 0

        for p in prices:
            total_summ += prices[p]['total']

        master = form.cleaned_data['master']

        data = {
            **act_data,
            'contract_number': actual_contract.contract_number,
            'contract_day': str(actual_contract.date_of_contract.day),
            'contract_full_month': contract_full_date_month,
            'full_month': act_full_date_month,
            'contract_year': str(actual_contract.date_of_contract.year),
            'number_month': number_month,
            'object_id': id,
            'f': client[0].lastname,
            'i': client[0].firstname,
            'o': client[0].middlename,
            'full_address': get_full_address(data=current_object[0]),
            'initials': f'{client[0].lastname} {client[0].firstname[:1]}. {client[0].middlename[:1]}.',
            'master_initials': initials(master),
            'phone_number': client[0].phone_number_1,
            'passport': current_object[0].passport,
            'getted_date': getted_date_str,
            'summ': total_summ,
            'devices': current_object[0].objectdevice_set.all(),
            'prices': prices

        }


        new_act = Act.objects.create(act_number=data['act_number'], date_of_act=act_full_date_str_for_db, total=total_summ, object=current_object[0], master = master)

        generate_act(data, new_act.uuid_number)

        

        return redirect(f'/objects/{id}')


class ContractCreateView(LoginRequiredMixin, TemplateView):

    @property
    def id(self):
       return self.kwargs['id']

    template_name = "app/contract/create.html"
    extra_context = {
        'contract_form': ContractCreateForm,
    }


    def post(self, request, id):

        current_object = Object.objects.filter(pk=id)

        client = Client.objects.filter(object=id, role="Собственник")
        # client = Client.objects.filter(object=id)


        contract_data = request.POST.dict()

        contract_full_date_str = '%02d.%02d.%d' % (int(contract_data['date_day']), int(contract_data['date_month']), int(contract_data['date_year']))
        contract_full_date_str_for_db = '%02d-%02d-%d' % (int(contract_data['date_year']), int(contract_data['date_month']), int(contract_data['date_day']))
        contract_full_date_month = transform_date_month(contract_full_date_str, '.')

        number_month = contract_data['date_month']
        if (len(number_month) < 2):
            number_month = '0' + number_month

            
        getted_date_str = '%02d.%02d.%d' % (int(current_object[0].passport.getted_date.day), int(current_object[0].passport.getted_date.month), int(current_object[0].passport.getted_date.year))


        prices = get_pricelist_array(current_object[0])

        total_summ = 0

        for p in prices:
            total_summ += prices[p]['total']

        summ_words = num2words(int(total_summ), lang='ru')

        data = {
            **contract_data,
            'full_month': contract_full_date_month,
            'number_month': number_month,
            'object_id': id,
            'f': client[0].lastname,
            'i': client[0].firstname,
            'o': client[0].middlename,
            'full_address': get_full_address(data=current_object[0]),
            'initials': f'{client[0].lastname} {client[0].firstname[:1]}. {client[0].middlename[:1]}.',
            'phone_number': client[0].phone_number_1,
            'passport': current_object[0].passport,
            'getted_date': getted_date_str,
            'summ': total_summ,
            'summ_words': summ_words,
            'devices': current_object[0].objectdevice_set.all(),
            'prices': prices

        }

        print(data)

        actual_contract = Contract.objects.filter(status="active", object=id)

        if actual_contract.count() > 0:
            # actual_contract[0].status = 'idle'
            actual_contract.update(status="idle")

        # print(actual_contract[0].status)

        new_contract = Contract.objects.create(contract_number=data['contract_number'], date_of_contract=contract_full_date_str_for_db, summ=total_summ, object=current_object[0], status="active")

        generate_docx(data, new_contract.uuid_number)



        

        return redirect(f'/objects/{id}')


def ToEditObject(request, id):
    print('ok')
    
    current_object = Object.objects.filter(pk=id)[0]
    current_object.to_edit = True
    current_object.save()
    return redirect(f'/objects/{id}')
        

def EditCommentObject(request, id):
    
    current_object = Object.objects.filter(pk=id)[0]
    current_object.comment = request.POST['comment']
    current_object.save()
    return redirect(f'/objects/{id}')



class AddContactView(LoginRequiredMixin, DetailView):
    template_name = "app/object/add_contact.html"
    model = Object
    pk_url_kwarg = 'id'
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['client_formset'] = AddClientFormSet(queryset=Client.objects.none(), prefix='client')
        return context

    def post(self, request, id):

        clients = {}

        data = request.POST.dict()
        
        current_object = Object.objects.filter(pk=id)[0]

        for key in data.keys():
            if key.startswith('client') and key[7].isdigit():
                if key[7] in clients:
                    clients[key[7]][key[9:]] = data[key]
                else:
                    clients[key[7]] = {
                        key[9:]: data[key]
                    }

        print(clients)
        for client in clients:
            print(clients[client])
            Client.objects.create(
                firstname = clients[client]['firstname'],
                lastname = clients[client]['lastname'],
                middlename = clients[client]['middlename'],
                role = clients[client]['role'],
                sex = clients[client]['sex'],
                phone_number_1 = clients[client]['phone_number_1'],
                phone_number_2 = clients[client]['phone_number_2'],
                phone_number_3 = clients[client]['phone_number_3'],
                object = current_object,
            )
        
        return redirect(f'/objects/{id}')



def DownloadContractView(request, id):
    

    actual_contract = Contract.objects.filter(status="active", object=id)[0]

    datee = actual_contract.date_of_contract
    # datee = datetime.datetime(a)
    

    contract_name = f"Договор № {actual_contract.contract_number} от {datee.day}.{datee.month}.{datee.year}.docx"

    print(contract_name)

    file_path = settings.GENERATED_DOCS_ROOT / f'contract-{actual_contract.uuid_number}.docx'
    if not file_path.exists():
        file_path = settings.GENERATED_DOCS_ROOT / contract_name

    print(file_path)

    if os.path.exists(file_path):
        with open(file_path, 'rb') as fh:
            # response = HttpResponse(fh.read(), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            # response['Content-Disposition'] = 'attachment; filename=' + contract_name
            response = FileResponse(open(file_path, 'rb'), as_attachment=True, filename=contract_name)
            

            return response
    raise Http404

def DownloadActView(request, uuid_number):
    

    actual_act = Act.objects.filter(uuid_number=uuid_number)[0]

    datee = actual_act.date_of_act
    # datee = datetime.datetime(a)
    

    act_name = f"Акт № {actual_act.act_number} от {datee.day}.{datee.month}.{datee.year}.docx"

    print(act_name)

    file_path = document_path(actual_act)

    print(file_path)

    if os.path.exists(file_path):
        with open(file_path, 'rb') as fh:
            # response = HttpResponse(fh.read(), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            # response['Content-Disposition'] = 'attachment; filename=' + contract_name
            response = FileResponse(open(file_path, 'rb'), as_attachment=True, filename=act_name)
            

            return response
    raise Http404


class ActEditView(LoginRequiredMixin, View):
    template_name = 'app/act/edit.html'

    def get_act(self, object_id, act_id):
        return get_object_or_404(Act.objects.select_related('master'), pk=act_id, object_id=object_id)

    def show(self, request, act, form=None, error=None):
        form = form or ActEditForm(instance=act, initial={'revision': act.revision})
        response = render(request, self.template_name, {'act': act, 'form': form, 'error': error,
                      'saved': request.GET.get('saved') == '1', 'standalone': getattr(self, 'standalone', False)})
        response['X-Frame-Options'] = 'SAMEORIGIN'
        return response

    def get(self, request, act_id, object_id=None):
        return self.show(request, self.get_act(object_id, act_id))

    def post(self, request, act_id, object_id=None):
        # SubmissionMiddleware holds the write transaction before this read.
        act = self.get_act(object_id, act_id)
        action = request.POST.get('action')
        if action == 'mark' and act.is_posted:
            act.to_edit = True
            act.save(update_fields=['to_edit'])
        else:
            if act.is_posted:
                return self.show(request, act, error='Проведённый акт нельзя редактировать. Пометьте его для администратора.')
            if action not in ('save', 'post'):
                return self.show(request, act, error='Неизвестное действие.')
            form = ActEditForm(request.POST, instance=act)
            previous = self.get_act(object_id, act_id)
            if not form.is_valid():
                return self.show(request, previous, form=form)
            if form.cleaned_data['revision'] != previous.revision:
                return self.show(request, previous, error='Акт уже изменён в другой вкладке. Проверьте актуальные данные и повторите действие.')
            if action == 'post' and not form.cleaned_data['master']:
                form.add_error('master', 'Для проведения акта выберите мастера.')
                return self.show(request, previous, form=form)
            changed = (act.date_of_act != previous.date_of_act or act.master_id != previous.master_id)
            if changed:
                try:
                    content = prepare_revision(previous, act.date_of_act, act.master)
                except ValidationError as error:
                    form.add_error(None, error)
                    return self.show(request, previous, form=form)
                store_revision(act, content)
            act.is_posted = action == 'post'
            act.revision += 1
            act.save(update_fields=['date_of_act', 'master', 'is_posted', 'revision', 'document_file'])
        return redirect(f'{request.path}?saved=1')


class ActDetailView(ActEditView):
    template_name = 'app/act/detail.html'
    standalone = True

    def get_act(self, object_id, act_id):
        return get_object_or_404(Act.objects.select_related('master', 'object'), pk=act_id)


class ActListView(PaginatedListView):
    template_name = 'app/act/list.html'
    model = Act

    def get_queryset(self):
        from .forms import ActFilterForm
        self.filter_form = ActFilterForm(self.request.GET)
        queryset = Act.objects.select_related('object', 'master').order_by('-date_of_act', '-pk')
        if not self.filter_form.is_valid():
            return queryset.none()
        data = self.filter_form.cleaned_data
        if data['number']:
            queryset = queryset.filter(act_number__icontains=data['number'])
        if data['object_id']:
            queryset = queryset.filter(object_id=data['object_id'])
        for word in data['address'].split():
            query = Q()
            for field in ('region', 'area', 'city', 'street', 'house', 'room'):
                query |= Q(**{f'object__{field}__icontains': word})
            queryset = queryset.filter(query)
        if data['date_from']:
            queryset = queryset.filter(date_of_act__gte=data['date_from'])
        if data['date_to']:
            queryset = queryset.filter(date_of_act__lte=data['date_to'])
        if data['master'] == 'none':
            queryset = queryset.filter(master__isnull=True)
        elif data['master']:
            queryset = queryset.filter(master_id=data['master'])
        if data['status']:
            queryset = queryset.filter(is_posted=data['status'] == 'posted')
        if data['to_edit']:
            queryset = queryset.filter(to_edit=True)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = self.filter_form
        return context
