from decimal import Decimal
from io import BytesIO
from io import StringIO
from urllib.parse import unquote

from django.core.management import call_command
from django.test import TestCase
from openpyxl import load_workbook

from methodologies.models import InfoByRate, Methodology
from users.models import MyUser

from .models import Task, TaskDetail, TaskDetailOrder, TypeStages
from .forms import TaskForm
from .services import (
    create_task_detail,
    create_task_with_methodology,
    delete_task_detail,
    update_task_detail,
)
from task_tracking.models import TaskDetailStatusHistory, TaskStatusHistory


class TaskDetailOrderingTests(TestCase):
    def setUp(self):
        self.user = MyUser.objects.create_user(
            username='ordering-user',
            password='password',
        )
        self.methodology = Methodology.objects.create(
            name='Ordering methodology',
            description='Methodology used to test stage ordering',
        )
        self.first_stage = TypeStages.objects.create(
            numb=1,
            name_stage='Analysis',
        )
        self.second_stage = TypeStages.objects.create(
            numb=2,
            name_stage='Development',
        )
        InfoByRate.objects.create(
            methodology=self.methodology,
            name_stage_info=self.first_stage,
            stage='Methodology estimate',
            rate='1',
            note='',
        )

    def create_detail(
        self,
        task,
        title,
        stage,
        *,
        source=TaskDetailOrder.Source.MANUAL,
        source_position=None,
    ):
        return create_task_detail(
            task=task,
            actor=self.user,
            stage=title,
            name_stage_task=stage,
            time_spent=0,
            order_source=source,
            order_source_position=source_position,
        )

    def test_orders_by_stage_then_spec_manual_and_methodology(self):
        task = create_task_with_methodology(
            Task(title='Task ordering test', methodology=self.methodology),
            self.user,
        )
        self.create_detail(
            task,
            'Specification second',
            self.first_stage,
            source=TaskDetailOrder.Source.SPECIFICATION,
            source_position=2,
        )
        self.create_detail(
            task,
            'Manual first',
            self.first_stage,
        )
        self.create_detail(
            task,
            'Specification first',
            self.first_stage,
            source=TaskDetailOrder.Source.SPECIFICATION,
            source_position=1,
        )
        self.create_detail(
            task,
            'Manual second',
            self.first_stage,
        )
        self.create_detail(
            task,
            'Later stage',
            self.second_stage,
        )

        details = task.details.select_related(
            'task_order',
        ).order_by('task_order__number')
        self.assertEqual(
            list(details.values_list('stage', flat=True)),
            [
                'Specification first',
                'Specification second',
                'Manual first',
                'Manual second',
                'Methodology estimate',
                'Later stage',
            ],
        )
        self.assertEqual(
            list(details.values_list('task_order__number', flat=True)),
            [1, 2, 3, 4, 5, 6],
        )
        self.client.force_login(self.user)
        response = self.client.get(f'/task/{task.pk}/')
        self.assertContains(response, '<th scope="col">№</th>', html=True)
        self.assertEqual(
            [
                detail.task_order.number
                for detail in response.context['details']
            ],
            [1, 2, 3, 4, 5, 6],
        )

    def test_recalculates_numbers_after_addition_and_deletion(self):
        task = create_task_with_methodology(
            Task(title='Task resequencing test', methodology=self.methodology),
            self.user,
        )
        later_stage_detail = self.create_detail(
            task,
            'Later stage',
            self.second_stage,
        )
        new_first_stage_detail = self.create_detail(
            task,
            'New first-stage detail',
            self.first_stage,
        )

        later_stage_detail.refresh_from_db()
        new_first_stage_detail.refresh_from_db()
        self.assertEqual(new_first_stage_detail.task_order.number, 1)
        self.assertEqual(
            task.details.get(stage='Methodology estimate').task_order.number,
            2,
        )
        self.assertEqual(later_stage_detail.task_order.number, 3)

        delete_task_detail(new_first_stage_detail, self.user)
        later_stage_detail.refresh_from_db()
        self.assertEqual(
            task.details.get(stage='Methodology estimate').task_order.number,
            1,
        )
        self.assertEqual(later_stage_detail.task_order.number, 2)


class TaskAssignmentPermissionTests(TestCase):
    def setUp(self):
        self.creator = MyUser.objects.create_user(
            username='creator',
            password='password',
        )
        self.assignee = MyUser.objects.create_user(
            username='assignee',
            password='password',
        )
        self.other_user = MyUser.objects.create_user(
            username='other',
            password='password',
        )
        self.manager = MyUser.objects.create_user(
            username='manager',
            password='password',
            is_manager=True,
        )
        methodology = Methodology.objects.create(
            name='Permission test method',
            description='Test methodology',
        )
        self.stage = TypeStages.objects.create(
            numb=1,
            name_stage='Development',
        )
        self.task = Task.objects.create(
            title='Permission test task',
            methodology=methodology,
            created_by=self.creator,
            updated_by=self.creator,
        )
        self.detail = TaskDetail.objects.create(
            task=self.task,
            stage='Implementation',
            time_spent=0,
            name_stage_task=self.stage,
            created_by=self.creator,
            updated_by=self.creator,
        )

    def test_homepage_requires_login_and_login_redirects_to_tasks(self):
        response = self.client.get('/')
        self.assertRedirects(
            response,
            '/accounts/login/?next=/',
            fetch_redirect_response=False,
        )

        login_page = self.client.get('/accounts/login/?next=/')
        self.assertEqual(login_page.status_code, 200)

        response = self.client.post(
            '/accounts/login/?next=/',
            {'username': self.other_user.username, 'password': 'password'},
        )
        self.assertRedirects(response, '/')
        self.assertEqual(self.client.get('/').status_code, 200)
        response = self.client.get('/accounts/login/')
        self.assertRedirects(response, '/')

    def edit_task_response(self, user):
        self.client.force_login(user)
        return self.client.get(f'/task/edit/{self.task.pk}/')

    def test_only_creator_assignee_or_manager_can_edit_task(self):
        creator_response = self.edit_task_response(self.creator)
        manager_response = self.edit_task_response(self.manager)
        other_response = self.edit_task_response(self.other_user)
        self.assertEqual(creator_response.status_code, 200)
        self.assertEqual(manager_response.status_code, 200)
        self.assertEqual(other_response.status_code, 403)
        self.assertContains(manager_response, 'name="assigned_to"')
        self.assertContains(manager_response, 'name="status"')
        self.assertNotContains(creator_response, 'name="assigned_to"')
        self.assertContains(creator_response, 'name="status"')
        self.task.assigned_to = self.assignee
        self.task.save()
        assignee_response = self.edit_task_response(self.assignee)
        other_response = self.edit_task_response(self.other_user)
        self.assertEqual(assignee_response.status_code, 200)
        self.assertEqual(other_response.status_code, 403)

    def test_task_edit_page_updates_status_and_manager_assignment(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            f'/task/edit/{self.task.pk}/',
            {
                'title': 'Updated task',
                'customer': 'Customer',
                'methodology': self.task.methodology_id,
                'status': Task.Status.IN_PROGRESS,
                'status_comment': 'Starting now',
                'assigned_to': self.assignee.pk,
            },
        )

        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.task.refresh_from_db()
        self.detail.refresh_from_db()
        self.assertEqual(self.task.title, 'Updated task')
        self.assertEqual(self.task.status, Task.Status.IN_PROGRESS)
        self.assertEqual(self.task.assigned_to, self.assignee)
        self.assertEqual(self.detail.assigned_to, self.assignee)
        self.assertEqual(
            TaskStatusHistory.objects.get(task=self.task).comment,
            'Starting now',
        )

    def test_stage_edit_page_excludes_actual_time_and_tracks_status(self):
        self.detail.time_spent = 4
        self.detail.save()
        self.client.force_login(self.creator)

        edit_page = self.client.get(f'/detail/edit/{self.detail.pk}/')
        self.assertEqual(edit_page.status_code, 200)
        self.assertContains(edit_page, 'Статус этапа')
        self.assertNotContains(edit_page, 'name="time_spent"')

        response = self.client.post(
            f'/detail/edit/{self.detail.pk}/',
            {
                'stage': 'Revised implementation',
                'description': 'Expanded details',
                'name_stage_task': self.stage.pk,
                'assigned_to': self.assignee.pk,
                'estimated_time': '6.50',
                'status': Task.Status.BLOCKED,
            },
        )
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.detail.refresh_from_db()
        self.assertEqual(self.detail.stage, 'Revised implementation')
        self.assertEqual(self.detail.description, 'Expanded details')
        self.assertEqual(self.detail.assigned_to, self.assignee)
        self.assertEqual(str(self.detail.estimated_time), '6.50')
        self.assertEqual(self.detail.status, Task.Status.BLOCKED)
        self.assertEqual(self.detail.time_spent, 4)
        self.assertTrue(
            TaskDetailStatusHistory.objects.filter(
                task_detail=self.detail,
                new_status=Task.Status.BLOCKED,
            ).exists()
        )

    def test_task_page_hides_stage_description_and_detail_page_shows_it(self):
        self.detail.description = 'Private implementation details'
        self.detail.save()
        self.client.force_login(self.creator)

        response = self.client.get(f'/task/{self.task.pk}/')
        self.assertNotContains(response, 'Private implementation details')
        self.assertContains(
            response,
            f'href="/detail/{self.detail.pk}/"',
        )
        self.assertContains(response, 'Фиксация трудозатрат')

        response = self.client.get(f'/detail/{self.detail.pk}/')
        self.assertContains(response, 'Private implementation details')
        self.assertContains(response, 'Изменить этап')

    def test_task_list_can_search_and_filter_customer_assignee_and_status(
        self,
    ):
        self.task.customer = 'Northwind'
        self.task.assigned_to = self.assignee
        self.task.status = Task.Status.IN_PROGRESS
        self.task.save()
        Task.objects.create(
            title='Different task',
            customer='Contoso',
            methodology=self.task.methodology,
            created_by=self.creator,
            updated_by=self.creator,
        )
        self.client.force_login(self.creator)

        response = self.client.get(
            '/',
            {
                'q': 'permission test',
                'customer': 'north',
                'assigned_to': self.assignee.pk,
                'status': Task.Status.IN_PROGRESS,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Permission test task')
        self.assertNotContains(response, 'Different task')

    def test_task_stages_can_be_filtered_by_assignee_and_status(self):
        self.detail.assigned_to = self.assignee
        self.detail.status = Task.Status.NEW
        self.detail.save()
        matching = TaskDetail.objects.create(
            task=self.task,
            stage='Matching stage',
            time_spent=0,
            name_stage_task=self.stage,
            assigned_to=self.assignee,
            status=Task.Status.BLOCKED,
            created_by=self.creator,
            updated_by=self.creator,
        )
        TaskDetail.objects.create(
            task=self.task,
            stage='Other status',
            time_spent=0,
            name_stage_task=self.stage,
            assigned_to=self.assignee,
            status=Task.Status.NEW,
            created_by=self.creator,
            updated_by=self.creator,
        )
        self.client.force_login(self.creator)

        response = self.client.get(
            f'/task/{self.task.pk}/',
            {
                'assigned_to': self.assignee.pk,
                'status': Task.Status.BLOCKED,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, matching.stage)
        self.assertNotContains(response, 'Other status')
        self.assertNotContains(response, self.detail.stage)

    def test_percentage_stage_estimate_can_be_calculated_and_manually_adjusted(
        self,
    ):
        base_rule = InfoByRate.objects.create(
            methodology=self.task.methodology,
            stage='Base implementation',
            rate='Base hours',
            note='Enter the direct implementation estimate.',
            calculation_type=InfoByRate.CalculationType.BASE,
            name_stage_info=self.stage,
        )
        base_detail = TaskDetail.objects.create(
            task=self.task,
            stage=base_rule.stage,
            estimated_time='20.00',
            time_spent=0,
            name_stage_task=self.stage,
            created_by=self.creator,
            updated_by=self.creator,
        )
        InfoByRate.objects.create(
            methodology=self.task.methodology,
            stage=self.detail.stage,
            rate='10% of B',
            note='Percentage test.',
            calculation_type=InfoByRate.CalculationType.PERCENT,
            min_percent='5',
            max_percent='15',
            default_percent='10',
            name_stage_info=self.stage,
        )
        self.client.force_login(self.creator)

        estimate_page = self.client.get(
            f'/detail/{self.detail.pk}/estimate/',
        )
        self.assertEqual(
            estimate_page.context['form']['base_hours'].value(),
            Decimal('20.00'),
        )

        task_page = self.client.get(f'/task/{self.task.pk}/')
        self.assertContains(task_page, 'Рассчитать')

        response = self.client.post(
            f'/detail/{self.detail.pk}/estimate/',
            {
                'base_hours': '20',
                'percent': '10',
                'action': 'calculate',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Оценка рассчитана')
        self.assertEqual(
            response.context['form']['estimated_time'].value(),
            '2.00',
        )

        response = self.client.post(
            f'/detail/{self.detail.pk}/estimate/',
            {
                'base_hours': '20',
                'percent': '10',
                'estimated_time': '2.50',
                'action': 'save',
            },
        )
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.detail.refresh_from_db()
        base_detail.refresh_from_db()
        self.assertEqual(str(self.detail.estimated_time), '2.50')
        self.assertEqual(str(base_detail.estimated_time), '20.00')
        self.assertEqual(self.detail.estimate_inputs['base_hours'], '20')
        self.assertEqual(self.detail.estimate_inputs['percent'], '10')

    def test_pert_stage_calculates_expected_estimate(self):
        InfoByRate.objects.create(
            methodology=self.task.methodology,
            stage=self.detail.stage,
            rate='E = (O + 4M + P) / 6',
            note='PERT test.',
            calculation_type=InfoByRate.CalculationType.PERT,
            name_stage_info=self.stage,
        )
        self.client.force_login(self.creator)

        response = self.client.post(
            f'/detail/{self.detail.pk}/estimate/',
            {
                'optimistic_hours': '2',
                'most_likely_hours': '4',
                'pessimistic_hours': '8',
                'action': 'calculate',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context['form']['estimated_time'].value(),
            '4.33',
        )

    def test_percentage_stage_rejects_value_outside_rule_range(self):
        InfoByRate.objects.create(
            methodology=self.task.methodology,
            stage=self.detail.stage,
            rate='5-15% of B',
            note='Percentage test.',
            calculation_type=InfoByRate.CalculationType.PERCENT,
            min_percent='5',
            max_percent='15',
            default_percent='10',
            name_stage_info=self.stage,
        )
        self.client.force_login(self.creator)

        response = self.client.post(
            f'/detail/{self.detail.pk}/estimate/',
            {
                'base_hours': '20',
                'percent': '20',
                'action': 'calculate',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'percent',
            'Значение должно быть в диапазоне 5.00–15.00%.',
        )

    def test_task_edit_and_stage_changes_are_restricted(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            f'/task/edit/{self.task.pk}/',
            {
                'title': 'Unauthorized change',
                'customer': '',
                'methodology': self.task.methodology_id,
            },
        )
        self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, 'Permission test task')

        response = self.client.get(f'/task/add-detail/{self.task.pk}/')
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            f'/detail/edit/{self.detail.pk}/',
            {
                'stage': 'Unauthorized stage',
                'description': '',
                'name_stage_task': self.stage.pk,
                'estimated_time': '',
                'time_spent': 0,
            },
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.post(f'/detail/delete/{self.detail.pk}/')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(TaskDetail.objects.filter(pk=self.detail.pk).exists())

    def test_manager_can_assign_and_unassign_user(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            f'/task/{self.task.pk}/assign/',
            {'assigned_to': self.assignee.pk},
        )
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.manager)
        response = self.client.post(
            f'/task/{self.task.pk}/assign/',
            {'assigned_to': self.assignee.pk},
        )
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.assigned_to, self.assignee)
        self.assertEqual(self.task.updated_by, self.manager)

        response = self.client.post(
            f'/task/{self.task.pk}/assign/',
            {'assigned_to': ''},
        )
        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assigned_to)

    def test_user_can_claim_only_an_unassigned_task(self):
        self.client.force_login(self.other_user)
        response = self.client.post(f'/task/{self.task.pk}/claim/')
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.assigned_to, self.other_user)
        self.assertEqual(self.task.updated_by, self.other_user)

        self.client.force_login(self.assignee)
        response = self.client.post(f'/task/{self.task.pk}/claim/')
        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.assigned_to, self.other_user)

    def test_claim_requires_post(self):
        self.client.force_login(self.other_user)
        response = self.client.get(f'/task/{self.task.pk}/claim/')
        self.assertEqual(response.status_code, 403)
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assigned_to)

    def test_excel_report_contains_stages_and_total_time(self):
        self.detail.time_spent = 2.5
        self.detail.estimated_time = Decimal('1.75')
        self.detail.save()
        create_task_detail(
            task=self.task,
            actor=self.creator,
            stage='Review',
            name_stage_task=self.stage,
            estimated_time=None,
            time_spent=4,
        )
        self.client.force_login(self.creator)

        response = self.client.get(f'/task/{self.task.pk}/export/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.sheet',
        )
        self.assertEqual(
            unquote(response['Content-Disposition'].split("''", 1)[1]),
            f'Задача {self.task.pk} - {self.task.title}. '
            'Трудозатраты.xlsx',
        )
        worksheet = load_workbook(
            BytesIO(response.content),
            read_only=True,
        ).active
        stage_estimates = {
            worksheet.cell(row=row_number, column=2).value:
            worksheet.cell(row=row_number, column=3).value
            for row_number in (10, 11)
        }
        self.assertEqual(stage_estimates['Implementation'], 1.75)
        self.assertEqual(stage_estimates['Review'], '—')
        self.assertEqual(worksheet['B12'].value, 'Итого')
        self.assertEqual(worksheet['C12'].value, 1.75)

    def test_excel_report_filename_sanitizes_reserved_characters(self):
        self.task.title = 'Portal: API/Тест?'
        self.task.save(update_fields=('title',))
        self.client.force_login(self.creator)

        response = self.client.get(f'/task/{self.task.pk}/export/')

        self.assertEqual(response.status_code, 200)
        disposition = response['Content-Disposition']
        filename = unquote(disposition.split("''", 1)[1])
        self.assertEqual(
            filename,
            f'Задача {self.task.pk} - Portal- API-Тест-. '
            'Трудозатраты.xlsx',
        )
        self.assertNotIn('/', filename)
        self.assertNotIn(':', filename)
        self.assertNotIn('?', filename)

    def test_detail_services_recompute_totals(self):
        created = create_task_detail(
            task=self.task,
            actor=self.creator,
            stage='Review',
            description='Code review',
            name_stage_task=self.stage,
            estimated_time='1.50',
            time_spent=2.5,
        )
        self.task.refresh_from_db()
        self.assertEqual(self.task.total_time, 2.5)

        created.time_spent = 3
        update_task_detail(created, self.creator)
        self.task.refresh_from_db()
        self.assertEqual(self.task.total_time, 3)

        other_task = Task.objects.create(
            title='Second task',
            methodology=self.task.methodology,
            created_by=self.creator,
            updated_by=self.creator,
        )
        created.task = other_task
        update_task_detail(created, self.creator)
        self.task.refresh_from_db()
        other_task.refresh_from_db()
        self.assertEqual(self.task.total_time, 0)
        self.assertEqual(other_task.total_time, 3)

        delete_task_detail(created, self.creator)
        other_task.refresh_from_db()
        self.assertEqual(other_task.total_time, 0)


class AdminUserCreationTests(TestCase):
    def setUp(self):
        self.admin = MyUser.objects.create_superuser(
            username='site-admin',
            email='admin@example.com',
            password='Admin-password-123!',
        )

    def test_only_superusers_can_open_user_creation_page(self):
        response = self.client.get('/users/create/')
        self.assertRedirects(
            response,
            '/accounts/login/?next=/users/create/',
            fetch_redirect_response=False,
        )

        regular_user = MyUser.objects.create_user(
            username='regular',
            password='password',
        )
        self.client.force_login(regular_user)
        self.assertEqual(self.client.get('/users/create/').status_code, 403)

        manager = MyUser.objects.create_user(
            username='manager',
            password='password',
            is_manager=True,
        )
        self.client.force_login(manager)
        self.assertEqual(self.client.get('/users/create/').status_code, 403)

        self.client.force_login(self.admin)
        response = self.client.get('/users/create/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Создать пользователя')

    def test_admin_can_create_user_with_manager_role_and_secure_password(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            '/users/create/',
            {
                'username': 'new-manager',
                'first_name': 'New',
                'last_name': 'Manager',
                'email': 'new-manager@example.com',
                'is_manager': 'on',
                'password1': 'Safe-password-456!',
                'password2': 'Safe-password-456!',
            },
        )

        user = MyUser.objects.get(username='new-manager')
        self.assertRedirects(response, '/users/create/')
        self.assertEqual(user.first_name, 'New')
        self.assertEqual(user.last_name, 'Manager')
        self.assertEqual(user.email, 'new-manager@example.com')
        self.assertTrue(user.is_manager)
        self.assertTrue(user.check_password('Safe-password-456!'))
        self.assertFalse(user.is_superuser)

    def test_invalid_password_confirmation_does_not_create_user(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            '/users/create/',
            {
                'username': 'invalid-user',
                'password1': 'Safe-password-456!',
                'password2': 'Different-password-789!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].errors.get('password2'))
        self.assertFalse(
            MyUser.objects.filter(username='invalid-user').exists(),
        )


class LoadMethodologiesCommandTests(TestCase):
    def test_command_loads_methodologies_stages_and_estimates_idempotently(
        self,
    ):
        output = StringIO()
        call_command('load_methodologies', stdout=output)

        self.assertEqual(Methodology.objects.count(), 4)
        self.assertEqual(TypeStages.objects.count(), 5)
        self.assertEqual(InfoByRate.objects.count(), 32)
        classic = Methodology.objects.get(
            name='Классическая разработка без ИИ (SAP-подобная)'
        )
        self.assertEqual(
            InfoByRate.objects.filter(methodology=classic).count(),
            11,
        )
        self.assertEqual(
            InfoByRate.objects.filter(
                calculation_type=InfoByRate.CalculationType.PERT,
            ).count(),
            8,
        )
        free = Methodology.objects.get(
            name='Свободная оценка без шаблонных этапов',
        )
        self.assertFalse(free.has_estimate_template)
        self.assertFalse(InfoByRate.objects.filter(methodology=free).exists())
        self.assertEqual(
            TypeStages.objects.get(numb=2).name_stage,
            'Тестирование',
        )

        call_command('load_methodologies', stdout=StringIO())
        self.assertEqual(Methodology.objects.count(), 4)
        self.assertEqual(TypeStages.objects.count(), 5)
        self.assertEqual(InfoByRate.objects.count(), 32)

    def test_free_method_creates_no_default_stages_but_allows_manual_estimates(
        self,
    ):
        call_command('load_methodologies', stdout=StringIO())
        methodology = Methodology.objects.get(
            name='Свободная оценка без шаблонных этапов',
        )
        user = MyUser.objects.create_user(
            username='free-estimate-user',
            password='password',
        )
        task = create_task_with_methodology(
            Task(
                title='Free-form estimate',
                methodology=methodology,
            ),
            user,
        )

        self.assertFalse(task.details.exists())
        self.assertIn(
            methodology,
            TaskForm().fields['methodology'].queryset,
        )
        stage = TypeStages.objects.get(numb=1)
        detail = create_task_detail(
            task=task,
            actor=user,
            stage='Custom implementation',
            description='Estimate entered by the user',
            name_stage_task=stage,
            estimated_time='3.50',
        )
        self.assertEqual(task.details.count(), 1)
        self.assertEqual(str(detail.estimated_time), '3.50')

    def test_dry_run_validates_without_changing_database(self):
        output = StringIO()
        call_command('load_methodologies', '--dry-run', stdout=output)

        self.assertIn('CSV validation successful', output.getvalue())
        self.assertEqual(Methodology.objects.count(), 1)
        self.assertEqual(TypeStages.objects.count(), 0)
        self.assertEqual(InfoByRate.objects.count(), 0)

    def test_command_updates_legacy_estimate_instead_of_duplicating_it(self):
        methodology = Methodology.objects.get(name='Методика по умолчанию')
        stage = TypeStages.objects.create(numb=1, name_stage='Разработка')
        legacy_estimate = InfoByRate.objects.create(
            methodology=methodology,
            name_stage_info=stage,
            stage='Разработка (сделать развернутое описание)',
            rate='-',
            note='Старая запись',
        )

        call_command('load_methodologies', stdout=StringIO())

        self.assertEqual(InfoByRate.objects.count(), 32)
        legacy_estimate.refresh_from_db()
        self.assertEqual(
            legacy_estimate.stage,
            'Разработка (основная декомпозированная работа)',
        )
        self.assertIn('обозначается B', legacy_estimate.rate)
