from django.test import TestCase

from calculator.models import MyUser, Task, TaskDetail, TypeStages
from calculator.services import claim_task, create_task_detail
from methodologies.models import Methodology

from .forms import TimeEntryForm
from .models import TaskDetailStatusHistory, TaskStatusHistory, TimeEntry


class TaskTrackingWorkflowTests(TestCase):
    def setUp(self):
        self.owner = MyUser.objects.create_user(
            username='tracking-owner',
            password='password',
        )
        self.performer = MyUser.objects.create_user(
            username='tracking-performer',
            password='password',
        )
        self.other_user = MyUser.objects.create_user(
            username='tracking-other',
            password='password',
        )
        methodology = Methodology.objects.create(
            name='Tracking methodology',
            description='Workflow tests',
        )
        self.stage = TypeStages.objects.create(
            numb=1,
            name_stage='Разработка',
        )
        self.task = Task.objects.create(
            title='Tracking task',
            methodology=methodology,
            created_by=self.owner,
            updated_by=self.owner,
        )
        self.detail = TaskDetail.objects.create(
            task=self.task,
            stage='Implement feature',
            description='Feature implementation',
            time_spent=0,
            name_stage_task=self.stage,
            assigned_to=self.performer,
            created_by=self.owner,
            updated_by=self.owner,
        )

    def test_status_changes_record_history_and_work_dates(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': 'Started work'},
        )
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.IN_PROGRESS)
        self.assertIsNotNone(self.task.started_at)
        started_at = self.task.started_at
        self.assertIsNone(self.task.completed_at)
        history = TaskStatusHistory.objects.get(task=self.task)
        self.assertEqual(history.previous_status, Task.Status.NEW)
        self.assertEqual(history.new_status, Task.Status.IN_PROGRESS)
        self.assertEqual(history.changed_by, self.owner)
        self.assertEqual(history.comment, 'Started work')

        self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.COMPLETED, 'comment': 'Done'},
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.COMPLETED)
        completed_at = self.task.completed_at
        self.assertIsNotNone(completed_at)

        self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': 'Reopened'},
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.IN_PROGRESS)
        self.assertIsNone(self.task.completed_at)
        self.assertEqual(self.task.started_at, started_at)
        self.assertEqual(
            TaskStatusHistory.objects.filter(task=self.task).count(),
            3,
        )

    def test_assigned_subtask_performer_can_log_time(self):
        self.client.force_login(self.performer)

        page = self.client.get(
            f'/tracking/detail/{self.detail.pk}/time/',
        )
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Зафиксировать время')

        response = self.client.post(
            f'/tracking/detail/{self.detail.pk}/time/',
            {'duration': '1.25', 'note': 'Implemented the endpoint'},
        )

        self.assertRedirects(
            response,
            f'/tracking/detail/{self.detail.pk}/time/',
            fetch_redirect_response=False,
        )
        self.detail.refresh_from_db()
        self.task.refresh_from_db()
        entry = TimeEntry.objects.get(task_detail=self.detail)
        self.assertEqual(str(entry.duration), '1.25')
        self.assertEqual(entry.logged_by, self.performer)
        self.assertEqual(entry.note, 'Implemented the endpoint')
        self.assertEqual(self.detail.time_spent, 1.25)
        self.assertEqual(self.task.total_time, 1.25)
        page = self.client.get(
            f'/tracking/detail/{self.detail.pk}/time/',
        )
        self.assertContains(page, 'Implemented the endpoint')

    def test_executor_is_inherited_by_new_and_unassigned_subtasks(self):
        self.task.assigned_to = self.performer
        self.task.save()
        new_detail = create_task_detail(
            task=self.task,
            actor=self.owner,
            stage='Second feature',
            description='Another feature',
            time_spent=0,
            name_stage_task=self.stage,
        )
        self.assertEqual(new_detail.assigned_to, self.performer)

        unassigned_task = Task.objects.create(
            title='Claimable task',
            methodology=self.task.methodology,
            created_by=self.owner,
            updated_by=self.owner,
        )
        unassigned_detail = TaskDetail.objects.create(
            task=unassigned_task,
            stage='Claimable stage',
            description='',
            time_spent=0,
            name_stage_task=self.stage,
            created_by=self.owner,
            updated_by=self.owner,
        )
        self.assertTrue(claim_task(unassigned_task.pk, self.performer))
        unassigned_detail.refresh_from_db()
        self.assertEqual(unassigned_detail.assigned_to, self.performer)

    def test_unassigned_user_cannot_log_time_or_change_task_status(self):
        self.client.force_login(self.other_user)

        response = self.client.post(
            f'/tracking/detail/{self.detail.pk}/time/',
            {'duration': '2', 'note': ''},
        )
        self.assertEqual(response.status_code, 403)

        response = self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': ''},
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(TimeEntry.objects.exists())
        self.assertFalse(TaskStatusHistory.objects.exists())

    def test_status_history_page_shows_previous_changes(self):
        self.client.force_login(self.owner)
        self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': 'Work started'},
        )

        response = self.client.get(
            f'/tracking/task/{self.task.pk}/history/'
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Новая')
        self.assertContains(response, 'В работе')
        self.assertContains(response, 'Work started')

    def test_task_status_can_be_reverted_to_a_previous_status(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': 'Start'},
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.post(
            f'/tracking/task/{self.task.pk}/status/',
            {'status': Task.Status.NEW, 'comment': 'Return to backlog'},
        )
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.NEW)
        self.assertEqual(TaskStatusHistory.objects.count(), 2)

    def test_stage_status_can_be_changed_back_and_is_recorded(self):
        self.client.force_login(self.owner)
        self.detail.status = Task.Status.COMPLETED
        self.detail.save()

        response = self.client.post(
            f'/tracking/detail/{self.detail.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': 'Need more work'},
        )

        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.detail.refresh_from_db()
        history = TaskDetailStatusHistory.objects.get(
            task_detail=self.detail,
        )
        self.assertEqual(self.detail.status, Task.Status.IN_PROGRESS)
        self.assertEqual(history.previous_status, Task.Status.COMPLETED)
        self.assertEqual(history.new_status, Task.Status.IN_PROGRESS)
        self.assertEqual(history.changed_by, self.owner)
        self.assertEqual(history.comment, 'Need more work')
        history_response = self.client.get(
            f'/tracking/task/{self.task.pk}/history/',
        )
        self.assertContains(history_response, 'История статусов этапов')
        self.assertContains(history_response, self.detail.stage)
        self.assertContains(history_response, 'Need more work')

    def test_assigned_subtask_performer_can_change_stage_status(self):
        self.client.force_login(self.performer)

        response = self.client.post(
            f'/tracking/detail/{self.detail.pk}/status/',
            {'status': Task.Status.IN_PROGRESS, 'comment': 'Started'},
        )

        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.detail.refresh_from_db()
        self.assertEqual(self.detail.status, Task.Status.IN_PROGRESS)
        self.assertTrue(
            TaskDetailStatusHistory.objects.filter(
                task_detail=self.detail,
                changed_by=self.performer,
            ).exists()
        )

    def test_time_form_accepts_whole_hours_and_uses_centihour_steps(self):
        form = TimeEntryForm({'duration': '2', 'note': ''})

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['duration'], 2)
        self.assertEqual(form.fields['duration'].widget.attrs['step'], '0.01')

    def test_time_entry_can_be_corrected_and_deleted(self):
        self.client.force_login(self.performer)
        self.client.post(
            f'/tracking/detail/{self.detail.pk}/time/',
            {'duration': '2', 'note': 'Initial log'},
        )
        entry = TimeEntry.objects.get(task_detail=self.detail)

        self.client.force_login(self.other_user)
        self.assertEqual(
            self.client.post(
                f'/tracking/time/{entry.pk}/edit/',
                {'duration': '4', 'note': 'Unauthorized'},
            ).status_code,
            403,
        )

        self.client.force_login(self.performer)
        response = self.client.post(
            f'/tracking/time/{entry.pk}/edit/',
            {'duration': '3', 'note': 'Corrected log'},
        )
        self.assertRedirects(
            response,
            f'/tracking/detail/{self.detail.pk}/time/',
            fetch_redirect_response=False,
        )
        entry.refresh_from_db()
        self.detail.refresh_from_db()
        self.task.refresh_from_db()
        self.assertEqual(entry.duration, 3)
        self.assertEqual(entry.note, 'Corrected log')
        self.assertEqual(entry.updated_by, self.performer)
        self.assertEqual(self.detail.time_spent, 3)
        self.assertEqual(self.task.total_time, 3)

        response = self.client.post(
            f'/tracking/time/{entry.pk}/delete/',
        )
        self.assertRedirects(
            response,
            f'/tracking/detail/{self.detail.pk}/time/',
            fetch_redirect_response=False,
        )
        self.detail.refresh_from_db()
        self.task.refresh_from_db()
        self.assertFalse(TimeEntry.objects.filter(pk=entry.pk).exists())
        self.assertEqual(self.detail.time_spent, 0)
        self.assertEqual(self.task.total_time, 0)

    def test_previous_entry_author_can_review_and_correct_after_reassignment(
        self,
    ):
        self.client.force_login(self.performer)
        self.client.post(
            f'/tracking/detail/{self.detail.pk}/time/',
            {'duration': '1', 'note': 'Logged before reassignment'},
        )
        entry = TimeEntry.objects.get(task_detail=self.detail)
        self.detail.assigned_to = self.other_user
        self.detail.save()

        page = self.client.get(
            f'/tracking/detail/{self.detail.pk}/time/',
        )
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'Logged before reassignment')
        self.assertNotContains(page, 'name="duration"')

        response = self.client.post(
            f'/tracking/time/{entry.pk}/edit/',
            {'duration': '2', 'note': 'Corrected after reassignment'},
        )
        self.assertRedirects(
            response,
            f'/tracking/detail/{self.detail.pk}/time/',
            fetch_redirect_response=False,
        )
        entry.refresh_from_db()
        self.assertEqual(entry.duration, 2)

    def test_nonpositive_time_is_not_recorded(self):
        self.client.force_login(self.performer)

        response = self.client.post(
            f'/tracking/detail/{self.detail.pk}/time/',
            {'duration': '0', 'note': 'Invalid duration'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Укажите корректное время')
        self.detail.refresh_from_db()
        self.task.refresh_from_db()
        self.assertEqual(self.detail.time_spent, 0)
        self.assertEqual(self.task.total_time, 0)
        self.assertFalse(TimeEntry.objects.exists())
