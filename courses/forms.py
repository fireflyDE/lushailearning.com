from django import forms
from django.forms import inlineformset_factory
from .models import (
    Course, Module, Lesson, Category,
    Assignment, AssignmentSubmission,
    MultipleChoiceQuestion, QuestionChoice
)


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ['title', 'category', 'course_type', 'description', 'price', 'thumbnail',
                  'start_date', 'end_date', 'max_students']

    def __init__(self, *args, **kwargs):
        super(CourseForm, self).__init__(*args, **kwargs)
        # Make training fields optional but show them conditionally with JavaScript
        self.fields['start_date'].required = False
        self.fields['end_date'].required = False
        self.fields['max_students'].required = False


class ModuleForm(forms.ModelForm):
    class Meta:
        model = Module
        fields = ['title', 'description', 'order']


class LessonForm(forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ['title', 'content', 'video_url', 'order']


class CategoryForm(forms.Form):
    category = forms.ModelMultipleChoiceField(
        queryset=Category.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=False
    )


class AssignmentForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ['title', 'description', 'due_date', 'points']
        widgets = {
            'due_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'description': forms.Textarea(attrs={'rows': 4}),
        }


class SubmissionForm(forms.ModelForm):
    class Meta:
        model = AssignmentSubmission
        fields = ['submission_file']


class MultipleChoiceQuestionForm(forms.ModelForm):
    class Meta:
        model = MultipleChoiceQuestion
        fields = ['text', 'explanation', 'points', 'order']
        widgets = {
            'text': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'explanation': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'points': forms.NumberInput(attrs={'class': 'form-control'}),
            'order': forms.HiddenInput()
        }


class QuestionChoiceForm(forms.ModelForm):
    class Meta:
        model = QuestionChoice
        fields = ['text', 'is_correct', 'order']
        widgets = {
            'text': forms.TextInput(attrs={'class': 'form-control'}),
            'is_correct': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'order': forms.HiddenInput()
        }


QuestionFormSet = inlineformset_factory(
    Assignment,
    MultipleChoiceQuestion,
    form=MultipleChoiceQuestionForm,
    extra=3,
    min_num=1,
    validate_min=True
)

ChoiceFormSet = inlineformset_factory(
    MultipleChoiceQuestion,
    QuestionChoice,
    form=QuestionChoiceForm,
    extra=4,
    min_num=2,
    validate_min=True
)
