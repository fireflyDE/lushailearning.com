from django.urls import path
from . import views

urlpatterns = [
    path('enroll/<slug:course_slug>/',
         views.enroll_course_view, name='enroll_course'),
    path('payment/<slug:course_slug>/', views.initiate_payment, name='initiate_payment'),
    path('payment/<slug:course_slug>/callback/', views.payment_callback, name='payment_callback'),
]
