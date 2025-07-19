from django import template

register = template.Library()

@register.filter
def filter_by_student(queryset, user):
    return queryset.filter(student=user).exists()