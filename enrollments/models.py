from django.db import models
from accounts.models import User
from courses.models import Course
from django.utils import timezone

class Enrollment(models.Model):
    PAYMENT_STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed')
    )
    
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='student_enrollments')
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='course_enrollments')
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed = models.BooleanField(default=False)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_order_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=200, blank=True, null=True)
    time_spent = models.FloatField(default=0.0, help_text='Total time spent on course in hours')
    
    class Meta:
        unique_together = ('student', 'course')
    
    def __str__(self):
        return f"{self.student.username} enrolled in {self.course.title}"
    
    def get_progress_percentage(self):
        total_lessons = sum(module.lessons.count() for module in self.course.modules.all())
        if total_lessons == 0:
            return 0
        completed_lessons = self.lesson_progress.filter(completed=True).count()
        return int((completed_lessons / total_lessons) * 100)

    def current_lesson(self):
        last_progress = self.lesson_progress.order_by('-last_accessed').first()
        return last_progress.lesson if last_progress else None

    def set_current_lesson(self, lesson):
        from courses.models import Lesson
        if isinstance(lesson, Lesson):
            progress, created = self.lesson_progress.get_or_create(lesson=lesson)
            progress.last_accessed = timezone.now()
            progress.save()

    def get_time_spent(self):
        return self.time_spent
    
    def update_time_spent(self):
        # Calculate total time spent based on lesson progress timestamps
        first_access = self.lesson_progress.order_by('last_accessed').first()
        last_access = self.lesson_progress.order_by('-last_accessed').first()
        if first_access and last_access:
            self.time_spent = (last_access.last_accessed - first_access.last_accessed).total_seconds() / 3600  # in hours
            self.save(update_fields=['time_spent'])
        return self.time_spent


class LessonProgress(models.Model):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='lesson_progress')
    lesson = models.ForeignKey('courses.Lesson', on_delete=models.CASCADE)
    completed = models.BooleanField(default=False)
    last_accessed = models.DateTimeField(default=timezone.now)
    video_progress = models.FloatField(default=0.0, help_text='Video progress percentage')
    video_completed = models.BooleanField(default=False)

    class Meta:
        unique_together = ('enrollment', 'lesson')

    def __str__(self):
        return f"{self.enrollment.student.username} - {self.lesson.title}"

    def mark_completed(self):
        self.completed = True
        self.save()

    def update_video_progress(self, progress_percentage):
        self.video_progress = progress_percentage
        if progress_percentage >= 90:  # Mark as completed when 90% watched
            self.video_completed = True
            self.completed = True
        self.save()