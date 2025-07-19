from django.urls import path
from . import views
from .views import LessonCreateView

# URL patterns for the courses application
urlpatterns = [
    # Course Management URLs
    path('', views.course_list_view, name='course_list'),  # List all courses
    path('create/', views.course_create_view,
         name='course_create'),  # Create new course
    path('<str:slug>/', views.course_detail_view,
         name='course_detail'),  # View course details
    path('<str:slug>/edit/', views.course_edit_view,
         name='course_edit'),  # Edit course details
    path('courses/<slug:slug>/update-training-dates/',
         # Update training course dates
         views.update_training_dates, name='update_training_dates'),

    # Module Management URLs
    path('courses/<slug:course_slug>/modules/create/',
         views.module_create, name='module_create'),  # Create new module

    # Course Content URLs
    path('<str:slug>/content/', views.course_detail_view, name='course_content'),
    path('<str:slug>/content/<int:module_id>/',
         views.course_detail_view, name='module_content'),
    path('<str:slug>/content/<int:module_id>/<int:lesson_id>/',
         views.course_detail_view, name='lesson_content'),

    # Lesson Management URLs
    path('<str:slug>/lessons/',
         views.manage_lessons, name='manage_lessons'),  # Manage course lessons
    path('<str:slug>/lessons/create/',
         LessonCreateView.as_view(), name='lesson_create'),  # Create new lesson
    path('<str:slug>/lessons/<int:lesson_id>/edit/',
         views.lesson_edit, name='lesson_edit'),  # Edit existing lesson
    path('<str:slug>/lessons/<int:lesson_id>/delete/',
         views.lesson_delete, name='lesson_delete'),  # Delete lesson

    # Regular Assignment URLs
    path('assignment/create/<slug:course_slug>/',
         views.create_assignment, name='create_assignment'),  # Create regular assignment
    path('assignment/edit/<int:assignment_id>/',
         views.edit_assignment, name='edit_assignment'),  # Edit regular assignment
    path('assignment/submit/<int:assignment_id>/',
         views.submit_assignment, name='submit_assignment'),  # Submit assignment
    path('assignment/submissions/<int:assignment_id>/',
         views.view_submissions, name='view_submissions'),  # View assignment submissions

    # Multiple Choice Quiz URLs
    path('assignment/multiple-choice/create/<slug:course_slug>/',
         views.create_multiple_choice_assignment, name='create_multiple_choice'),  # Create quiz
    path('assignment/multiple-choice/edit/<int:assignment_id>/',
         views.edit_multiple_choice, name='edit_multiple_choice'),  # Edit quiz
    path('assignment/multiple-choice/delete/<int:assignment_id>/',
         views.delete_multiple_choice, name='delete_multiple_choice'),  # Delete quiz
    path('assignment/multiple-choice/submit/<int:assignment_id>/',
         views.submit_multiple_choice, name='submit_multiple_choice'),  # Submit quiz answers
]
