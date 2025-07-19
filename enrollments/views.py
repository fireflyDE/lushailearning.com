from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Enrollment, LessonProgress
from courses.models import Course, Lesson
from .razorpay_integration import create_order, verify_payment_signature
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings


@login_required
def enroll_course_view(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)

    # For training courses, check if there's space available
    if course.is_training():
        current_enrollments = Enrollment.objects.filter(course=course).count()
        if course.max_students and current_enrollments >= course.max_students:
            messages.error(request, 'This training course is full.')
            return redirect('course_detail', slug=course_slug)

    # Get or create enrollment with pending payment status
    enrollment, created = Enrollment.objects.get_or_create(
        student=request.user,
        course=course,
        defaults={'payment_status': 'pending'}
    )

    # If existing enrollment found, update status to pending for new payment
    if not created:
        enrollment.payment_status = 'pending'
        enrollment.save()

    # Create lesson progress objects if they don't exist
    for module in course.modules.all():
        for lesson in module.lessons.all():
            LessonProgress.objects.get_or_create(
                enrollment=enrollment, lesson=lesson)

    # Redirect to payment
    return redirect('initiate_payment', course_slug=course_slug)


@login_required
def course_content_view(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)

    # Check if enrolled and payment completed
    try:
        enrollment = Enrollment.objects.get(student=request.user, course=course)
        if enrollment.payment_status != 'completed':
            messages.error(request, 'Please complete the payment to access course content.')
            return redirect('initiate_payment', course_slug=course_slug)
    except Enrollment.DoesNotExist:
        messages.error(request, 'You must enroll in this course to access its content.')
        return redirect('course_detail', slug=course_slug)

    # Get progress data
    progress_data = {}
    for module in course.modules.all():
        progress_data[module.id] = {
            'module': module,
            'lessons': []
        }
        for lesson in module.lessons.all():
            try:
                progress = LessonProgress.objects.get(
                    enrollment=enrollment, lesson=lesson)
                progress_data[module.id]['lessons'].append({
                    'lesson': lesson,
                    'completed': progress.completed
                })
            except LessonProgress.DoesNotExist:
                progress_data[module.id]['lessons'].append({
                    'lesson': lesson,
                    'completed': False
                })

    return render(request, 'courses/course_content.html', {
        'course': course,
        'progress_data': progress_data
    })


@login_required
def lesson_view(request, course_slug, lesson_id):
    course = get_object_or_404(Course, slug=course_slug)
    lesson = get_object_or_404(Lesson, id=lesson_id, module__course=course)

    # Check if enrolled
    try:
        enrollment = Enrollment.objects.get(
            student=request.user, course=course)
    except Enrollment.DoesNotExist:
        messages.error(
            request, 'You must enroll in this course to access its content.')
        return redirect('course_detail', slug=course_slug)

    # Update lesson progress
    progress, created = LessonProgress.objects.get_or_create(
        enrollment=enrollment,
        lesson=lesson
    )
    progress.last_accessed = timezone.now()
    progress.save()

    # Mark as completed if POST request
    if request.method == 'POST' and 'mark_complete' in request.POST:
        progress.completed = True
        progress.save()
        messages.success(request, 'Lesson marked as completed!')

        # Check if all lessons are completed
        all_completed = True
        for module in course.modules.all():
            for lesson in module.lessons.all():
                try:
                    lesson_progress = LessonProgress.objects.get(
                        enrollment=enrollment, lesson=lesson)
                    if not lesson_progress.completed:
                        all_completed = False
                        break
                except LessonProgress.DoesNotExist:
                    all_completed = False
                    break
            if not all_completed:
                break

        if all_completed:
            enrollment.completed = True
            enrollment.save()
            messages.success(
                request, f'Congratulations! You have completed the course "{course.title}"!')

    # Get next and previous lessons
    module = lesson.module
    lessons_in_module = list(module.lessons.all())

    try:
        next_lesson_index = lessons_in_module.index(lesson) + 1
        if next_lesson_index < len(lessons_in_module):
            next_lesson = lessons_in_module[next_lesson_index]
        else:
            # Look for first lesson in next module
            modules = list(course.modules.all())
            current_module_index = modules.index(module)
            if current_module_index + 1 < len(modules):
                next_module = modules[current_module_index + 1]
                next_module_lessons = next_module.lessons.all()
                if next_module_lessons.exists():
                    next_lesson = next_module_lessons.first()
                else:
                    next_lesson = None
            else:
                next_lesson = None
    except ValueError:
        next_lesson = None

    try:
        prev_lesson_index = lessons_in_module.index(lesson) - 1
        if prev_lesson_index >= 0:
            prev_lesson = lessons_in_module[prev_lesson_index]
        else:
            # Look for last lesson in previous module
            modules = list(course.modules.all())
            current_module_index = modules.index(module)
            if current_module_index > 0:
                prev_module = modules[current_module_index - 1]
                prev_module_lessons = prev_module.lessons.all()
                if prev_module_lessons.exists():
                    prev_lesson = prev_module_lessons.last()
                else:
                    prev_lesson = None
            else:
                prev_lesson = None
    except ValueError:
        prev_lesson = None

    return render(request, 'courses/lesson_view.html', {
        'course': course,
        'lesson': lesson,
        'module': module,
        'progress': progress,
        'next_lesson': next_lesson,
        'prev_lesson': prev_lesson
    })


@login_required
def process_payment(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)
    # Add your payment processing logic here
    return render(request, 'enrollments/payment.html', {'course': course})


@login_required
def initiate_payment(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)
    enrollment = get_object_or_404(
        Enrollment, student=request.user, course=course)

    # Create Razorpay Order
    order = create_order(course.price)

    # Update enrollment with order ID
    enrollment.razorpay_order_id = order['id']
    enrollment.save()

    context = {
        'course': course,
        'enrollment': enrollment,
        'razorpay_key': settings.RAZORPAY_KEY_ID,
        'order_id': order['id'],
        'amount': int(course.price * 100),  # in paise
        'currency': 'INR',
    }
    return render(request, 'enrollments/payment.html', context)


@csrf_exempt
@login_required
def payment_callback(request, course_slug):
    if request.method == "POST":
        razorpay_payment_id = request.POST.get('razorpay_payment_id')
        razorpay_order_id = request.POST.get('razorpay_order_id')
        razorpay_signature = request.POST.get('razorpay_signature')
        
        enrollment = get_object_or_404(
            Enrollment,
            razorpay_order_id=razorpay_order_id,
            student=request.user
        )
        
        # Verify payment signature
        if verify_payment_signature(razorpay_order_id, razorpay_payment_id, razorpay_signature):
            enrollment.payment_status = 'completed'
            enrollment.razorpay_payment_id = razorpay_payment_id
            enrollment.razorpay_signature = razorpay_signature
            enrollment.save()
            messages.success(request, 'Payment successful!')
            return redirect('courses:course_content', slug=course_slug)  # Fixed redirect
        else:
            enrollment.payment_status = 'failed'
            enrollment.save()
            messages.error(request, 'Payment verification failed!')
            return redirect('course_detail', slug=course_slug)
