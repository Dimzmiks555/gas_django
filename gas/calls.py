from zoneinfo import ZoneInfo

from django import forms
from django.contrib.auth.decorators import login_required
from django.db.models import OuterRef, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe

from .models import Object, ObjectCall

MOSCOW = ZoneInfo('Europe/Moscow')


class ObjectCallForm(forms.ModelForm):
    class Meta:
        model = ObjectCall
        fields = ['contact', 'outcome', 'note', 'next_call_at']
        widgets = {
            'contact': forms.Select(attrs={'class': 'input'}),
            'outcome': forms.Select(attrs={'class': 'input'}),
            'note': forms.Textarea(attrs={'class': 'textarea', 'rows': 2}),
            'next_call_at': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'input'},
                                               format='%Y-%m-%dT%H:%M'),
        }

    def __init__(self, obj, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['contact'].queryset = obj.client_set.order_by('-is_main', 'lastname', 'firstname', 'pk')
        self.fields['next_call_at'].help_text = 'Московское время. Оставьте пустым, если звонок не нужен.'


def latest_calls():
    return ObjectCall.objects.filter(object_id=OuterRef('object_id')).values('pk')[:1]


@login_required
@require_safe
def calls_page(request):
    today = timezone.localdate(timezone=MOSCOW)
    groups = {'Просроченные': [], 'Сегодня': [], 'Предстоящие': []}
    queue = (ObjectCall.objects.filter(pk=Subquery(latest_calls()), next_call_at__isnull=False)
             .select_related('object', 'contact').order_by('next_call_at', 'pk'))
    for call in queue:
        day = timezone.localdate(call.next_call_at, MOSCOW)
        group = 'Просроченные' if day < today else 'Сегодня' if day == today else 'Предстоящие'
        groups[group].append(call)
    return render(request, 'app/calls.html', {'groups': groups})


@login_required
@require_POST
def add_object_call(request, id):
    from .views import ObjectIdView

    obj = get_object_or_404(Object, pk=id)
    with timezone.override(MOSCOW):
        form = ObjectCallForm(obj, request.POST)
        if not form.is_valid():
            view = ObjectIdView()
            view.setup(request, id=id)
            view.object = obj
            return view.render_to_response(view.get_context_data(call_form=form))
        call = form.save(commit=False)
        call.object = obj
        call.author = request.user
        call.save()
    return redirect(reverse('object-detail', args=[obj.pk]) + '#calls')


@login_required
@require_POST
def save_gas_status(request, id):
    obj = get_object_or_404(Object, pk=id)
    obj.gas_disconnected = request.POST.get('gas_disconnected') == 'on'
    obj.save(update_fields=['gas_disconnected'])
    return redirect(reverse('object-detail', args=[obj.pk]) + '#gas-status')
