from io import BytesIO

from django.test import TestCase
from docx import Document

from methodologies.models import Methodology
from users.models import MyUser

from calculator.models import (
    Task,
    TaskDetail,
    TaskDetailOrder,
    TypeStages,
)

from .models import Specification, SpecificationSection


class SpecificationWorkflowTests(TestCase):
    def setUp(self):
        self.user = MyUser.objects.create_user(
            username='spec-author',
            password='test-password',
        )
        self.methodology = Methodology.objects.create(
            name='Classic test',
            description='Test methodology',
        )
        self.task = Task.objects.create(
            title='Calculator task',
            methodology=self.methodology,
            created_by=self.user,
            updated_by=self.user,
        )
        self.development_stage = TypeStages.objects.create(
            numb=1,
            name_stage='Разработка',
        )
        self.client.force_login(self.user)

    def create_specification_with_item(self):
        response = self.client.post(
            '/specifications/create/',
            {
                'title': 'Customer portal',
                'description': 'Develop a customer portal.',
            },
        )
        self.assertEqual(response.status_code, 302)
        specification = Specification.objects.get(title='Customer portal')
        self.assertEqual(specification.created_by, self.user)

        response = self.client.post(
            f'/specifications/{specification.pk}/items/add/',
            {
                'title': 'Add customer search',
                'description': 'Search customers by name and identifier.',
                'position': 1,
            },
        )
        self.assertEqual(response.status_code, 302)
        return specification, specification.items.get()

    def test_specification_list_searches_title_and_filters_related_task(self):
        specification, _ = self.create_specification_with_item()
        self.task.customer = 'Northwind'
        self.task.assigned_to = self.user
        self.task.status = Task.Status.IN_PROGRESS
        self.task.save()
        specification.task = self.task
        specification.save()

        response = self.client.get(
            '/specifications/',
            {
                'q': 'customer portal',
                'customer': 'north',
                'assigned_to': self.user.pk,
                'status': Task.Status.IN_PROGRESS,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, specification.title)
        self.assertEqual(
            list(response.context['specifications']),
            [specification],
        )

        response = self.client.get(
            '/specifications/',
            {'q': 'not a matching title'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, specification.title)

    def test_transfers_specification_items_and_syncs_updates(self):
        specification, item = self.create_specification_with_item()
        response = self.client.get(
            f'/specifications/{specification.pk}/'
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Add customer search')

        response = self.client.get(
            f'/specifications/{specification.pk}/transfer/'
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Стадия разработки')

        response = self.client.post(
            f'/specifications/{specification.pk}/transfer/',
            {
                'task': self.task.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        self.assertRedirects(
            response,
            f'/task/{self.task.pk}/',
            fetch_redirect_response=False,
        )
        item.refresh_from_db()
        detail = item.task_detail
        self.assertEqual(detail.task, self.task)
        self.assertEqual(detail.stage, item.title)
        self.assertEqual(detail.description, item.description)
        self.assertEqual(detail.name_stage_task, self.development_stage)
        self.assertIsNone(detail.estimated_time)
        self.assertEqual(detail.time_spent, 0)
        self.assertEqual(detail.created_by, self.user)
        response = self.client.get(f'/task/{self.task.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Оценка, ч')

        response = self.client.post(
            f'/specifications/items/{item.pk}/edit/',
            {
                'title': 'Search and filter customers',
                'description': 'Search by name, identifier, and status.',
                'position': 1,
            },
        )
        self.assertEqual(response.status_code, 302)
        detail.refresh_from_db()
        self.assertEqual(detail.stage, 'Search and filter customers')
        self.assertEqual(
            detail.description,
            'Search by name, identifier, and status.',
        )

        response = self.client.post(
            f'/task/edit/{self.task.pk}/',
            {
                'title': self.task.title,
                'customer': '',
                'methodology': self.methodology.pk,
            },
        )
        self.assertEqual(response.status_code, 302)
        response = self.client.post(
            f'/detail/edit/{detail.pk}/',
            {
                'stage': detail.stage,
                'description': detail.description,
                'name_stage_task': self.development_stage.pk,
                'estimated_time': '4.50',
                'time_spent': '1.25',
            },
        )
        self.assertEqual(response.status_code, 302)
        detail.refresh_from_db()
        self.assertEqual(str(detail.estimated_time), '4.50')
        self.assertEqual(detail.time_spent, 0)
        self.assertEqual(detail.updated_by, self.user)

        response = self.client.post(
            f'/specifications/{specification.pk}/transfer/',
            {
                'task': self.task.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        self.assertEqual(response.status_code, 302)
        detail.refresh_from_db()
        self.assertEqual(str(detail.estimated_time), '4.50')
        self.assertEqual(detail.time_spent, 0)
        self.assertEqual(self.task.details.count(), 1)

    def test_transferred_items_follow_specification_position(self):
        specification, later_item = self.create_specification_with_item()
        response = self.client.post(
            f'/specifications/items/{later_item.pk}/edit/',
            {
                'title': later_item.title,
                'description': later_item.description,
                'position': 2,
            },
        )
        self.assertEqual(response.status_code, 302)
        response = self.client.post(
            f'/specifications/{specification.pk}/items/add/',
            {
                'title': 'Earlier specification item',
                'description': 'This item should appear first.',
                'position': 1,
            },
        )
        self.assertEqual(response.status_code, 302)
        earlier_item = specification.items.get(
            title='Earlier specification item',
        )

        response = self.client.post(
            f'/specifications/{specification.pk}/transfer/',
            {
                'task': self.task.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        self.assertEqual(response.status_code, 302)

        ordered_details = self.task.details.select_related(
            'task_order',
        ).order_by('task_order__number')
        self.assertEqual(
            list(ordered_details.values_list('stage', flat=True)),
            [earlier_item.title, later_item.title],
        )
        self.assertEqual(
            list(
                ordered_details.values_list(
                    'task_order__source',
                    'task_order__source_position',
                )
            ),
            [
                (TaskDetailOrder.Source.SPECIFICATION, 1),
                (TaskDetailOrder.Source.SPECIFICATION, 2),
            ],
        )

    def test_exports_complete_docx_specification_with_estimate(self):
        specification, item = self.create_specification_with_item()
        technology_stack = specification.sections.get(
            section_type=SpecificationSection.SectionType.TECH_STACK,
        )
        self.assertEqual(technology_stack.title, 'Технологический стек')
        self.assertEqual(technology_stack.position, 1)

        response = self.client.post(
            f'/specifications/{specification.pk}/sections/add/',
            {
                'title': 'Security considerations',
                'content': 'Use single sign-on and role-based access.',
                'position': 2,
            },
        )
        self.assertEqual(response.status_code, 302)
        custom_section = specification.sections.get(
            title='Security considerations',
        )
        self.assertEqual(
            custom_section.content,
            'Use single sign-on and role-based access.',
        )

        detail = TaskDetail.objects.create(
            task=self.task,
            stage=item.title,
            description=item.description,
            name_stage_task=self.development_stage,
            estimated_time='4.50',
            time_spent=1,
            created_by=self.user,
            updated_by=self.user,
        )
        item.task_detail = detail
        item.save(update_fields=('task_detail',))
        specification.task = self.task
        specification.save(update_fields=('task',))

        response = self.client.get(
            f'/specifications/{specification.pk}/export.docx'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.'
            'wordprocessingml.document',
        )
        self.assertEqual(
            response['Content-Disposition'],
            "attachment; filename*=utf-8''%D0%A4%D0%A1%20"
            f"{specification.pk}%20-%20Customer%20portal.docx",
        )
        document = Document(BytesIO(response.content))
        text = '\n'.join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn('Customer portal', text)
        self.assertIn('Add customer search', text)
        self.assertIn('Search customers by name and identifier.', text)
        self.assertIn('3. Технологический стек', text)
        self.assertIn('4. Security considerations', text)
        self.assertIn('Use single sign-on and role-based access.', text)
        self.assertIn('5. Оценка трудозатрат', text)
        self.assertIn('6. Согласование', text)
        self.assertIn('4.50', '\n'.join(
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
        ))

    def test_export_filename_sanitizes_reserved_filename_characters(self):
        specification, _ = self.create_specification_with_item()
        specification.title = 'Portal: API/Тест?'
        specification.save(update_fields=('title',))

        response = self.client.get(
            f'/specifications/{specification.pk}/export.docx'
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Disposition'],
            "attachment; filename*=utf-8''%D0%A4%D0%A1%20"
            f"{specification.pk}%20-%20Portal-%20API-%D0%A2%D0%B5%D1%81"
            "%D1%82-.docx",
        )
        self.assertNotIn('/', response['Content-Disposition'])
        self.assertNotIn(':', response['Content-Disposition'])

    def test_technology_stack_section_is_required_and_title_is_fixed(self):
        specification, _ = self.create_specification_with_item()
        section = specification.sections.get(
            section_type=SpecificationSection.SectionType.TECH_STACK,
        )

        response = self.client.post(
            f'/specifications/sections/{section.pk}/edit/',
            {
                'title': 'Custom title',
                'content': 'Python, Django, PostgreSQL',
                'position': 1,
            },
        )
        self.assertEqual(response.status_code, 302)
        section.refresh_from_db()
        self.assertEqual(section.title, 'Технологический стек')
        self.assertEqual(section.content, 'Python, Django, PostgreSQL')

        response = self.client.post(
            f'/specifications/sections/{section.pk}/delete/',
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            specification.sections.filter(pk=section.pk).exists(),
        )

    def test_user_cannot_access_another_users_specification(self):
        other_user = MyUser.objects.create_user(
            username='other-author',
            password='test-password',
        )
        specification = Specification.objects.create(
            title='Private specification',
            description='Private description',
            created_by=other_user,
            updated_by=other_user,
        )
        response = self.client.get(
            f'/specifications/{specification.pk}/'
        )
        self.assertEqual(response.status_code, 403)

    def test_creates_only_one_task_and_transfers_specification_items(self):
        specification, item = self.create_specification_with_item()
        response = self.client.get(
            f'/specifications/{specification.pk}/create-task/'
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Создать задачу')

        response = self.client.post(
            f'/specifications/{specification.pk}/create-task/',
            {
                'title': 'Customer portal implementation',
                'customer': 'Example customer',
                'methodology': self.methodology.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        created_task = Task.objects.get(
            title='Customer portal implementation',
        )
        self.assertRedirects(
            response,
            f'/task/{created_task.pk}/',
            fetch_redirect_response=False,
        )
        specification.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(specification.task, created_task)
        self.assertEqual(specification.updated_by, self.user)
        self.assertEqual(item.task_detail.task, created_task)
        self.assertEqual(item.task_detail.stage, item.title)
        self.assertEqual(item.task_detail.description, item.description)

        response = self.client.post(
            f'/specifications/{specification.pk}/create-task/',
            {
                'title': 'Duplicate task',
                'customer': '',
                'methodology': self.methodology.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        self.assertRedirects(
            response,
            f'/task/{created_task.pk}/',
            fetch_redirect_response=False,
        )
        self.assertEqual(
            Task.objects.filter(
                title__in=(
                    'Customer portal implementation',
                    'Duplicate task',
                )
            ).count(),
            1,
        )

    def test_deleting_created_task_does_not_allow_a_second_task(self):
        specification, _ = self.create_specification_with_item()
        response = self.client.post(
            f'/specifications/{specification.pk}/create-task/',
            {
                'title': 'First task',
                'customer': '',
                'methodology': self.methodology.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get(title='First task')
        task.delete()

        response = self.client.post(
            f'/specifications/{specification.pk}/create-task/',
            {
                'title': 'Second task',
                'customer': '',
                'methodology': self.methodology.pk,
                'development_stage': self.development_stage.pk,
            },
        )
        self.assertRedirects(
            response,
            f'/specifications/{specification.pk}/',
            fetch_redirect_response=False,
        )
        self.assertFalse(Task.objects.filter(title='Second task').exists())

    def test_specification_author_cannot_bypass_task_edit_permissions(self):
        other_user = MyUser.objects.create_user(
            username='task-owner',
            password='test-password',
        )
        task = Task.objects.create(
            title='Owned by another user',
            methodology=self.methodology,
            created_by=other_user,
            updated_by=other_user,
        )
        detail = TaskDetail.objects.create(
            task=task,
            stage='Original task stage',
            description='Original description',
            time_spent=0,
            name_stage_task=self.development_stage,
            created_by=other_user,
            updated_by=other_user,
        )
        specification = Specification.objects.create(
            title='My specification',
            description='Specification description',
            created_by=self.user,
            updated_by=self.user,
        )
        item = specification.items.create(
            title='Original task stage',
            description='Original description',
            task_detail=detail,
            created_by=self.user,
            updated_by=self.user,
        )

        response = self.client.post(
            f'/specifications/items/{item.pk}/edit/',
            {
                'title': 'Unauthorized change',
                'description': 'Unauthorized description',
                'position': 1,
            },
        )
        self.assertEqual(response.status_code, 403)
        detail.refresh_from_db()
        self.assertEqual(detail.stage, 'Original task stage')

    def test_transfer_requires_development_stage(self):
        Specification.objects.create(
            title='Without development stage',
            description='This must not be transferred.',
            created_by=self.user,
        )
        self.development_stage.delete()
        specification = Specification.objects.get(
            title='Without development stage'
        )
        response = self.client.get(
            f'/specifications/{specification.pk}/transfer/'
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'Сначала добавьте стадию с названием «Разработка»',
        )
