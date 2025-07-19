from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import UserRegistrationForm, UserProfileForm, CustomAuthenticationForm
from .models import User
from courses.models import Course, Lesson, Category, Module
from enrollments.models import Enrollment, LessonProgress
from django.db.models import Avg, Count
from django.utils import timezone


def register_view(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Registration successful!')
            return redirect('home')
    else:
        form = UserRegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            # Redirect based on user type
            if user.is_admin():
                return redirect('dashboard')
            elif user.is_instructor():
                return redirect('dashboard')
            else:
                return redirect('dashboard')
    else:
        form = CustomAuthenticationForm()

    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have successfully logged out.')
    return redirect('home')


@login_required
def dashboard_view(request):
    user = request.user

    if user.is_admin():
        # Admin dashboard view
        user_count = User.objects.count()
        course_count = Course.objects.count()

        # Get enrollment count (assuming an Enrollment model exists)
        enrollment_count = Enrollment.objects.count() if 'Enrollment' in globals() else 0

        # Get user statistics
        admin_count = User.objects.filter(user_type='admin').count()
        instructor_count = User.objects.filter(user_type='instructor').count()
        student_count = User.objects.filter(user_type='student').count()

        # Get course type statistics
        self_learning_count = Course.objects.filter(
            course_type__type='self_learning').count()
        training_count = Course.objects.filter(
            course_type__type='training').count()

        # Get category statistics
        categories = Category.objects.annotate(num_courses=Count('courses'))

        context = {
            'user_count': user_count,
            'course_count': course_count,
            'enrollment_count': enrollment_count,
            'admin_count': admin_count,
            'instructor_count': instructor_count,
            'student_count': student_count,
            'self_learning_count': self_learning_count,
            'training_count': training_count,
            'categories': categories,
        }

        return render(request, 'accounts/admin_dashboard.html', context)

    elif user.is_instructor():
        # Instructor dashboard view
        courses = Course.objects.filter(instructor=user)

        # Count modules and lessons
        total_modules = Module.objects.filter(course__instructor=user).count()
        total_lessons = Lesson.objects.filter(
            module__course__instructor=user).count()

        # Assuming an Enrollment model with proper relationships
        enrollments = Enrollment.objects.filter(course__instructor=user)
        total_students = enrollments.values('student').distinct().count()

        # Categorize courses by type
        self_learning_courses = courses.filter(
            course_type__type='self_learning')
        training_courses = courses.filter(course_type__type='training')

        # Get upcoming training courses
        today = timezone.now().date()
        upcoming_trainings = training_courses.filter(
            start_date__gt=today).order_by('start_date')
        active_trainings = training_courses.filter(
            start_date__lte=today, end_date__gte=today)

        context = {
            'courses': courses,
            'total_courses': courses.count(),
            'self_learning_courses': self_learning_courses,
            'training_courses': training_courses,
            'total_modules': total_modules,
            'total_lessons': total_lessons,
            'total_students': total_students,
            'upcoming_trainings': upcoming_trainings,
            'active_trainings': active_trainings,
        }

        return render(request, 'accounts/instructor_dashboard.html', context)

    else:
        # Student dashboard view
        enrollments = Enrollment.objects.filter(student=user)

        # Calculate progress for each enrollment
        for enrollment in enrollments:
            enrollment.progress_percentage = enrollment.get_progress_percentage()
            enrollment.current_lesson = enrollment.current_lesson()
            enrollment.update_time_spent()

        # Separate enrollments by progress status
        in_progress_enrollments = [e for e in enrollments if 0 < e.progress_percentage < 100]
        completed_enrollments = [e for e in enrollments if e.progress_percentage == 100]
        not_started_enrollments = [e for e in enrollments if e.progress_percentage == 0]

        # Get the most recently accessed course
        current_course = None
        if in_progress_enrollments:
            current_course = max(in_progress_enrollments, 
                               key=lambda e: e.lesson_progress.order_by('-last_accessed').first().last_accessed 
                               if e.lesson_progress.exists() else timezone.make_aware(timezone.datetime.min))

        # Separate enrollments by course type
        self_learning_enrollments = enrollments.filter(course__course_type__type='self_learning')
        training_enrollments = enrollments.filter(course__course_type__type='training')

        # Get active and upcoming training courses
        today = timezone.now().date()
        active_training_enrollments = training_enrollments.filter(
            course__start_date__lte=today,
            course__end_date__gte=today
        )
        upcoming_training_enrollments = training_enrollments.filter(
            course__start_date__gt=today
        ).order_by('course__start_date')

        context = {
            'enrollments': enrollments,
            'in_progress_enrollments': in_progress_enrollments,
            'completed_enrollments': completed_enrollments,
            'not_started_enrollments': not_started_enrollments,
            'current_course': current_course,
            'self_learning_enrollments': self_learning_enrollments,
            'training_enrollments': training_enrollments,
            'active_training_enrollments': active_training_enrollments,
            'upcoming_training_enrollments': upcoming_training_enrollments,
        }

        return render(request, 'accounts/student_dashboard.html', context)


@login_required
def profile_view(request):
    edit_mode = request.GET.get('edit', False)

    if request.method == 'POST':
        # Handle form submission
        user = request.user
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.bio = request.POST.get('bio', '')

        # Handle profile picture upload
        if 'profile_picture' in request.FILES:
            user.profile_picture = request.FILES['profile_picture']

        user.save()
        messages.success(request, 'Profile updated successfully!')
        return redirect('profile')

    context = {
        'edit_mode': edit_mode,
        'user': request.user
    }
    return render(request, 'accounts/profile.html', context)
    # Try to get user profile
    try:
        profile = request.user.profile_picture
        profile_exists = True
    except:
        profile_exists = False

    if request.method == 'POST':
        form = UserProfileForm(
            request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('dashboard_view')
    else:
        form = UserProfileForm(instance=request.user)

    context = {
        'form': form,
        'profile_exists': profile_exists
    }

    return render(request, 'accounts/profile.html', context)
