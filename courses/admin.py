from django.contrib import admin
from .models import Category, Course, CourseType, Module, Lesson

admin.site.register(Category)
admin.site.register(CourseType)
admin.site.register(Course)
admin.site.register(Module)
admin.site.register(Lesson)