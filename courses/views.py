from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import CreateView
from django.urls import reverse
from enrollments.models import Enrollment
from .models import (
    Course, CourseType, Module, Lesson, Category,
    Assignment, AssignmentSubmission,
    MultipleChoiceQuestion, QuestionChoice,
    MultipleChoiceSubmission, SubmittedAnswer
)
from .forms import (
    CourseForm, ModuleForm, LessonForm, CategoryForm,
    AssignmentForm, SubmissionForm,
    MultipleChoiceQuestionForm, QuestionChoiceForm,
    QuestionFormSet, ChoiceFormSet
)


def index(request):
    return render(request, 'index.html')


def course_list_view(request):
    courses = Course.objects.all()
    categories = Category.objects.all()
    course_types = CourseType.objects.all()

    # Apply filters
    category = request.GET.get('category')
    course_type = request.GET.get('type')

    if category:
        courses = courses.filter(category__slug=category)

    if course_type:
        courses = courses.filter(course_type__type=course_type)

    return render(request, 'courses/course_list.html', {
        'courses': courses,
        'categories': categories,
        'course_types': course_types,
    })


def course_detail_view(request, slug, module_id=None, lesson_id=None):
    course = get_object_or_404(Course, slug=slug)
    
    # Check if user is authenticated
    if not request.user.is_authenticated:
        messages.info(request, 'Please login to access course content.')
        return redirect('login')

    is_instructor = request.user == course.instructor
    current_module = None
    current_lesson = None
    enrollment = None

    # Check enrollment and payment status for students
    if not is_instructor:
        try:
            enrollment = Enrollment.objects.get(student=request.user, course=course)
            if enrollment.payment_status != 'completed':
                messages.warning(request, 'Please complete payment to access this course.')
                return redirect('initiate_payment', course_slug=slug)
        except Enrollment.DoesNotExist:
            if module_id or lesson_id:  # Trying to access content without enrollment
                messages.info(request, 'Please enroll in this course to access content.')
                return redirect('course_detail', slug=slug)

    # Set current module and lesson if provided
    if module_id:
        current_module = get_object_or_404(Module, id=module_id, course=course)
        if lesson_id:
            current_lesson = get_object_or_404(Lesson, id=lesson_id, module=current_module)
            # Update lesson progress when a student accesses a lesson
            if not is_instructor and enrollment:
                enrollment.set_current_lesson(current_lesson)
                # Update lesson completion status if needed
                progress = enrollment.lesson_progress.get(lesson=current_lesson)
                if not progress.completed:
                    progress.completed = True
                    progress.save()
                # Update time spent
                enrollment.update_time_spent()

    # Determine which template to use
    template = 'courses/course_content.html' if '/content/' in request.path else 'courses/course_detail.html'

    return render(request, template, {
        'course': course,
        'is_instructor': is_instructor,
        'enrollment': enrollment,
        'current_module': current_module,
        'current_lesson': current_lesson
    })

    # If accessing lesson content, only allow instructors
    if module_id or lesson_id:
        if not is_instructor:
            messages.error(request, 'Only instructors can access course content at this time.')
            return redirect('courses:course_detail', slug=slug)
        
        return render(request, 'courses/course_content.html', {
            'course': course,
            'current_module': current_module,
            'current_lesson': current_lesson,
            'is_instructor': is_instructor
        })

    # For course overview page
    return render(request, 'courses/course_detail.html', {
        'course': course,
        'is_instructor': is_instructor
    })


@login_required
def course_create_view(request):
    if not request.user.is_instructor() and not request.user.is_admin():
        return HttpResponseForbidden("Only instructors can create courses.")

    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES)
        if form.is_valid():
            course = form.save(commit=False)
            course.instructor = request.user
            course.save()
            messages.success(request, 'Course created successfully!')
            return redirect('course_detail', slug=course.slug)
    else:
        form = CourseForm()

    return render(request, 'courses/course_form.html', {'form': form})


@login_required
def course_edit_view(request, slug):
    course = get_object_or_404(Course, slug=slug)

    # Check permissions
    if request.user != course.instructor and not request.user.is_admin():
        return HttpResponseForbidden("You don't have permission to edit this course.")

    if request.method == 'POST':
        form = CourseForm(request.POST, request.FILES, instance=course)
        if form.is_valid():
            form.save()
            messages.success(request, 'Course updated successfully!')
            return redirect('courses:course_detail', slug=course.slug)
    else:
        form = CourseForm(instance=course)

    return render(request, 'courses/course_edit.html', {'form': form, 'course': course})


@login_required
def module_create_view(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)

    # Check permissions
    if request.user != course.instructor and not request.user.is_admin():
        return HttpResponseForbidden("You don't have permission to add modules to this course.")

    if request.method == 'POST':
        form = ModuleForm(request.POST)
        if form.is_valid():
            module = form.save(commit=False)
            module.course = course
            module.save()

            # Check if it's an AJAX request
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'module': {
                        'id': module.id,
                        'title': module.title,
                        'order': module.order
                    }
                })

            messages.success(request, 'Module added successfully!')
            # Instead of redirecting to course_detail, redirect to the module form
            return render(request, 'courses/module_form.html', {
                'form': ModuleForm(),  # Fresh form for next module
                'course': course,
                'success_message': 'Module added successfully! You can add another module.'
            })
    else:
        form = ModuleForm()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': False, 'error': form.errors})

    return render(request, 'courses/module_form.html', {'form': form, 'course': course})


@login_required
def lesson_create_view(request, course_slug, module_id):
    course = get_object_or_404(Course, slug=course_slug)
    module = get_object_or_404(Module, id=module_id, course=course)

    # Check permissions
    if request.user != course.instructor and not request.user.is_admin():
        return HttpResponseForbidden("You don't have permission to add lessons to this module.")

    if request.method == 'POST':
        form = LessonForm(request.POST)
        if form.is_valid():
            lesson = form.save(commit=False)
            lesson.module = module
            lesson.save()
            messages.success(request, 'Lesson added successfully!')
            return redirect('courses:course_detail', slug=course.slug)
    else:
        form = LessonForm()

    return render(request, 'courses/lesson_create.html', {
        'form': form,
        'course': course,
        'module': module
    })


class ModuleCreateView(LoginRequiredMixin, CreateView):
    model = Module
    fields = ['title', 'description']
    template_name = 'courses/module_form.html'

    def form_valid(self, form):
        form.instance.course = get_object_or_404(
            Course, id=self.kwargs['course_id'], owner=self.request.user)
        return super().form_valid(form)


class LessonCreateView(LoginRequiredMixin, CreateView):
    model = Lesson
    template_name = 'courses/lesson_form.html'
    fields = ['title', 'content', 'video_url', 'order']

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        course = get_object_or_404(Course, slug=self.kwargs['slug'])
        context['course'] = course
        context['modules'] = course.modules.all()
        return context

    def form_valid(self, form):
        course = get_object_or_404(Course, slug=self.kwargs['slug'])
        if self.request.user != course.instructor and not self.request.user.is_staff:
            return HttpResponseForbidden()

        # Get the selected module from the form
        module_id = self.request.POST.get('module')
        if not module_id:
            form.add_error(None, 'Please select a module')
            return self.form_invalid(form)

        module = get_object_or_404(Module, id=module_id, course=course)

        # Set the module before saving
        form.instance.module = module
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('courses:manage_lessons', kwargs={'slug': self.kwargs['slug']})

    # Added by Sam from here


@login_required
def manage_lessons(request, slug):
    course = get_object_or_404(Course, slug=slug)
    if request.user != course.instructor and not request.user.is_staff:
        return HttpResponseForbidden()

    modules = course.modules.all().prefetch_related('lessons')
    return render(request, 'courses/manage_lessons.html', {
        'course': course,
        'modules': modules
    })


@login_required
def module_create(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)

    if request.user != course.instructor and not request.user.is_staff:
        return HttpResponseForbidden()

    if request.method == 'POST':
        title = request.POST.get('title')
        order = request.POST.get('order')
        next_url = request.POST.get('next', '')

        if title and order:
            Module.objects.create(
                course=course,
                title=title,
                order=int(order)
            )
            messages.success(request, 'Module created successfully!')
            return redirect(next_url if next_url else 'course_detail', slug=course_slug)

    messages.error(request, 'Failed to create module.')
    return redirect('course_detail', slug=course.slug)

    if request.method == 'POST':
        form = LessonForm(request.POST)
        if form.is_valid():
            lesson = form.save(commit=False)
            module_id = request.POST.get('module')
            module = get_object_or_404(Module, id=module_id, course=course)
            lesson.module = module
            lesson.save()
            messages.success(request, 'Lesson created successfully!')
            return redirect('course_detail', slug=course.slug)
    else:
        form = LessonForm()

    return render(request, 'courses/lesson_form.html', {
        'form': form,
        'course': course
    })


@login_required
def lesson_edit(request, slug, lesson_id):
    course = get_object_or_404(Course, slug=slug)
    lesson = get_object_or_404(Lesson, id=lesson_id, module__course=course)

    if request.user != course.instructor and not request.user.is_staff:
        return HttpResponseForbidden()

    if request.method == 'POST':
        form = LessonForm(request.POST, instance=lesson)
        if form.is_valid():
            lesson = form.save()
            messages.success(request, 'Lesson updated successfully!')
            # Remove the namespace
            return redirect('manage_lessons', slug=course.slug)
    else:
        form = LessonForm(instance=lesson)

    return render(request, 'courses/lesson_form.html', {
        'form': form,
        'course': course,
        'lesson': lesson
    })


@login_required
def lesson_delete(request, slug, lesson_id):
    course = get_object_or_404(Course, slug=slug)
    lesson = get_object_or_404(Lesson, id=lesson_id, module__course=course)

    if request.user != course.instructor and not request.user.is_staff:
        return HttpResponseForbidden()

    if request.method == 'POST':
        lesson.delete()
        messages.success(request, 'Lesson deleted successfully!')

    return redirect('manage_lessons', slug=course.slug)


@login_required
def create_multiple_choice_assignment(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)

    # Check permissions
    if request.user != course.instructor and not request.user.is_staff:
        return HttpResponseForbidden()

    if request.method == 'POST':
        assignment_form = AssignmentForm(request.POST)
        question_formset = QuestionFormSet(request.POST, prefix='questions')

        if assignment_form.is_valid() and question_formset.is_valid():
            # Save the assignment
            assignment = assignment_form.save(commit=False)
            assignment.course = course
            assignment.save()

            # Save the questions
            questions = question_formset.save(commit=False)
            for question in questions:
                question.assignment = assignment
                question.save()

            messages.success(
                request, 'Multiple choice assignment created successfully!')
            return redirect('courses:course_detail', slug=course_slug)
    else:
        assignment_form = AssignmentForm()
        question_formset = QuestionFormSet(prefix='questions')

    return render(request, 'courses/multiple_choice_form.html', {
        'assignment_form': assignment_form,
        'question_formset': question_formset,
        'course': course
    })


@login_required
def edit_multiple_choice(request, assignment_id):
    # Get the assignment first
    assignment = get_object_or_404(Assignment, id=assignment_id)
    course = assignment.course

    if request.user != course.instructor:
        return HttpResponseForbidden("You don't have permission to edit this assignment.")

    if request.method == 'POST':
        # Update basic assignment details
        assignment.title = request.POST.get('title')
        assignment.description = request.POST.get('description')
        assignment.due_date = request.POST.get('due_date')
        assignment.time_limit = request.POST.get('time_limit')
        assignment.points_per_question = request.POST.get(
            'points_per_question')

        # Calculate total points based on points per question and number of questions
        question_count = len(request.POST.getlist('question_ids'))
        assignment.points = float(request.POST.get(
            'points_per_question', 0)) * question_count

        # Update assignment settings
        assignment.shuffle_questions = request.POST.get(
            'shuffle_questions') == 'on'
        assignment.shuffle_choices = request.POST.get(
            'shuffle_choices') == 'on'
        assignment.show_correct_answers = request.POST.get(
            'show_correct_answers') == 'on'
        assignment.save()

        # Handle question updates
        existing_questions = set(
            assignment.questions.all().values_list('id', flat=True))
        updated_questions = set()

        # Process each question in the form
        question_ids = request.POST.getlist('question_ids')
        for question_id in question_ids:
            question_text = request.POST.get(f'question_{question_id}')
            explanation = request.POST.get(f'explanation_{question_id}')

            try:
                question = MultipleChoiceQuestion.objects.get(
                    id=question_id, assignment=assignment)
                question.text = question_text
                question.explanation = explanation
                question.save()
                updated_questions.add(question.id)

                # Update choices for this question
                correct_choice = request.POST.get(f'correct_{question_id}')
                for choice in question.choices.all():
                    choice_text = request.POST.get(
                        f'choice_{question_id}_{choice.id}')
                    if choice_text:
                        choice.text = choice_text
                        choice.is_correct = str(choice.id) == correct_choice
                        choice.save()
            except MultipleChoiceQuestion.DoesNotExist:
                continue

        # Delete questions that were removed
        questions_to_delete = existing_questions - updated_questions
        MultipleChoiceQuestion.objects.filter(
            id__in=questions_to_delete, assignment=assignment).delete()

        messages.success(request, 'Quiz updated successfully!')
        return redirect('courses:course_detail', slug=course.slug)

    # For GET requests, render the form with existing data
    return render(request, 'courses/multiple_choice_edit.html', {
        'assignment': assignment,
        'course': course,
        'questions': assignment.questions.all().prefetch_related('choices')
    })


@login_required
def edit_multiple_choice_assignment(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id)
    course = assignment.course

    if request.user != course.instructor:
        return HttpResponseForbidden("You don't have permission to edit this assignment.")

    if request.method == 'POST':
        # Update basic assignment details
        assignment.title = request.POST.get('title')
        assignment.description = request.POST.get('description')
        assignment.due_date = request.POST.get('due_date')
        assignment.points = request.POST.get('points')
        assignment.save()

        # Handle question updates
        existing_questions = set(
            assignment.questions.values_list('id', flat=True))
        updated_questions = set()

        # Process each question in the form
        question_ids = request.POST.getlist('question_ids')
        for question_id in question_ids:
            question_text = request.POST.get(f'question_{question_id}')
            explanation = request.POST.get(f'explanation_{question_id}')

            question = MultipleChoiceQuestion.objects.get(id=question_id)
            question.text = question_text
            question.explanation = explanation
            question.save()
            updated_questions.add(question.id)

            # Update choices for this question
            correct_choice = request.POST.get(f'correct_{question_id}')
            for choice in question.choices.all():
                choice_text = request.POST.get(
                    f'choice_{question_id}_{choice.id}')
                if choice_text:
                    choice.text = choice_text
                    choice.is_correct = str(choice.id) == correct_choice
                    choice.save()

        # Delete questions that were removed
        questions_to_delete = existing_questions - updated_questions
        MultipleChoiceQuestion.objects.filter(
            id__in=questions_to_delete).delete()

        # Add new question if requested
        if 'add_question' in request.POST:
            new_question = MultipleChoiceQuestion.objects.create(
                assignment=assignment,
                text='New Question',
                order=assignment.questions.count()
            )
            # Add default choices
            for i in range(4):
                QuestionChoice.objects.create(
                    question=new_question,
                    text=f'Choice {i+1}',
                    order=i
                )

        # Add new choice to a question if requested
        if 'add_choice' in request.POST:
            question_id = request.POST.get('add_choice')
            question = MultipleChoiceQuestion.objects.get(id=question_id)
            QuestionChoice.objects.create(
                question=question,
                text='New Choice',
                order=question.choices.count()
            )

        # Remove last choice from a question if requested
        if 'remove_choice' in request.POST:
            question_id = request.POST.get('remove_choice')
            question = MultipleChoiceQuestion.objects.get(id=question_id)
            if question.choices.count() > 2:
                question.choices.last().delete()

        messages.success(request, 'Quiz updated successfully!')
        # Fixed: Added 'courses:' namespace
        return redirect('courses:course_detail', slug=course.slug)

    return render(request, 'courses/multiple_choice_edit.html', {
        'assignment': assignment,
        'course': course
    })


@login_required
def submit_multiple_choice(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id)
    course = assignment.course

    # Check if student is enrolled
    if not Enrollment.objects.filter(student=request.user, course=course).exists():
        messages.error(
            request, "You must be enrolled in this course to submit assignments.")
        return redirect('course_detail', slug=course.slug)

    # Check if assignment is past due
    if assignment.is_past_due:  # Remove the parentheses here
        messages.error(
            request, "This assignment is past due and can no longer be submitted.")
        return redirect('course_detail', slug=course.slug)

    # Check if already submitted
    existing_submission = MultipleChoiceSubmission.objects.filter(
        student=request.user,
        assignment=assignment
    ).first()

    if request.method == 'POST':
        if existing_submission:
            messages.error(request, "You have already submitted this quiz.")
            return redirect('course_detail', slug=course.slug)

        # Create submission
        submission = MultipleChoiceSubmission.objects.create(
            student=request.user,
            assignment=assignment
        )

        # Process answers
        total_points = 0
        for question in assignment.questions.all():
            selected_choice_id = request.POST.get(f'question_{question.id}')
            if selected_choice_id:
                selected_choice = QuestionChoice.objects.get(
                    id=selected_choice_id)
                SubmittedAnswer.objects.create(
                    submission=submission,
                    question=question,
                    selected_choice=selected_choice
                )
                if selected_choice.is_correct:
                    total_points += question.points

        submission.score = total_points
        submission.save()

        messages.success(
            request, f'Quiz submitted successfully! Score: {total_points}')
        return redirect('course_detail', slug=course.slug)

    show_answers = False  # This could be controlled by course settings or time
    submitted_answers = {}
    if existing_submission:
        submitted_answers = {
            answer.question_id: answer.selected_choice_id
            for answer in existing_submission.answers.all()
        }

    return render(request, 'courses/assignmentsubmission_form.html', {
        'assignment': assignment,
        'show_answers': show_answers,
        'submitted_answers': submitted_answers,
        'existing_submission': existing_submission
    })


@login_required
def edit_assignment(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id)
    if request.user != assignment.course.instructor:
        return redirect('course_detail', slug=assignment.course.slug)

    if request.method == 'POST':
        form = AssignmentForm(request.POST, instance=assignment)
        if form.is_valid():
            form.save()
            return redirect('course_detail', slug=assignment.course.slug)
    else:
        form = AssignmentForm(instance=assignment)

    return render(request, 'courses/assignment_form.html', {'form': form, 'assignment': assignment})


@login_required
def submit_assignment(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id)
    submission = AssignmentSubmission.objects.filter(
        assignment=assignment, student=request.user).first()

    if request.method == 'POST':
        form = SubmissionForm(request.POST, request.FILES, instance=submission)
        if form.is_valid():
            submission = form.save(commit=False)
            submission.assignment = assignment
            submission.student = request.user
            submission.save()
            return redirect('course_detail', slug=assignment.course.slug)
    else:
        form = SubmissionForm(instance=submission)

    return render(request, 'courses/submission_form.html', {
        'form': form,
        'assignment': assignment,
        'submission': submission
    })


@login_required
def view_submissions(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id)
    if request.user != assignment.course.instructor:
        return redirect('course_detail', slug=assignment.course.slug)

    submissions = assignment.submissions.all()
    return render(request, 'courses/view_submissions.html', {
        'assignment': assignment,
        'submissions': submissions
    })


@login_required
def create_assignment(request, course_slug):
    course = get_object_or_404(Course, slug=course_slug)
    if request.user != course.instructor:
        return redirect('course_detail', slug=course_slug)

    if request.method == 'POST':
        form = AssignmentForm(request.POST)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.course = course
            assignment.save()
            messages.success(request, 'Assignment created successfully!')
            return redirect('course_detail', slug=course_slug)
    else:
        form = AssignmentForm()

    return render(request, 'courses/assignment_form.html', {
        'form': form,
        'course': course
    })


@login_required
def delete_multiple_choice(request, assignment_id):
    assignment = get_object_or_404(Assignment, id=assignment_id)
    course = assignment.course

    if request.user != course.instructor:
        return HttpResponseForbidden("You don't have permission to delete this assignment.")

    if request.method == 'POST':
        # Store the course slug before deleting the assignment
        course_slug = course.slug
        # Delete the assignment
        assignment.delete()
        messages.success(request, 'Assignment deleted successfully!')
        return redirect('courses:course_detail', slug=course_slug)

    return HttpResponseForbidden("Invalid request method.")


def update_training_dates(request, slug):
    if request.method == 'POST':
        course = get_object_or_404(Course, slug=slug)
        if request.user == course.instructor:
            course.start_date = request.POST.get('start_date')
            course.end_date = request.POST.get('end_date')
            course.save()
            messages.success(request, 'Training dates updated successfully.')
        else:
            messages.error(
                request, 'You do not have permission to update this course.')
    return redirect('course_detail', slug=slug)
