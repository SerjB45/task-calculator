import csv
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from calculator.models import TypeStages
from methodologies.models import InfoByRate, Methodology


DATA_DIR = settings.BASE_DIR
METHODOLOGIES_FILE = DATA_DIR / 'calculator_methodologies.csv'
STAGES_FILE = DATA_DIR / 'calculator_methodology_stages.csv'
CLASSIC_ESTIMATES_FILE = DATA_DIR / 'calculator_infobyrate.csv'
CALCULATIONS_FILE = DATA_DIR / 'calculator_methodology_calculations.csv'


def read_csv(path, required_columns, optional_columns=()):
    try:
        with path.open(encoding='utf-8-sig', newline='') as source:
            reader = csv.DictReader(source, strict=True)
            expected_columns = set(required_columns) | set(optional_columns)
            if not reader.fieldnames or not expected_columns.issubset(
                reader.fieldnames
            ):
                raise CommandError(
                    f'{path.name}: expected columns '
                    f'{", ".join(required_columns)}.'
                )
            rows = list(reader)
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise CommandError(f'Cannot read {path.name}: {error}') from error

    for line_number, row in enumerate(rows, start=2):
        if None in row:
            raise CommandError(
                f'{path.name}:{line_number}: unexpected extra CSV columns.'
            )
        for column in row:
            row[column] = (row[column] or '').strip()
        for column in required_columns:
            if not row[column]:
                raise CommandError(
                    f'{path.name}:{line_number}: {column} cannot be empty.'
                )
            row[column] = row[column].strip()
        if 'has_estimate_template' in row:
            value = row['has_estimate_template'].lower()
            if value not in {'true', 'false'}:
                raise CommandError(
                    f'{METHODOLOGIES_FILE.name}:{line_number}: '
                    'has_estimate_template must be true or false.'
                )
            row['has_estimate_template'] = value == 'true'
    return rows


def load_catalog():
    methodologies = read_csv(
        METHODOLOGIES_FILE,
        ('code', 'name', 'description', 'has_estimate_template'),
    )
    stages = read_csv(STAGES_FILE, ('number', 'name'))
    estimates = read_csv(
        CLASSIC_ESTIMATES_FILE,
        (
            'methodology_code',
            'stage_number',
            'stage',
            'rate',
            'note',
        ),
        optional_columns=('legacy_stage',),
    )
    calculations = read_csv(
        CALCULATIONS_FILE,
        ('methodology_code', 'stage', 'calculation_type'),
        optional_columns=(
            'min_percent',
            'max_percent',
            'default_percent',
            'minimum_hours',
            'default_multiplier',
        ),
    )
    if not methodologies or not stages or not estimates:
        raise CommandError(
            'Methodology and stage CSV files must not be empty.',
        )

    methods_by_code = {}
    required_codes = {'classic', 'ai', 'pert', 'free'}
    for row in methodologies:
        if row['code'] in methods_by_code:
            raise CommandError(
                f'{METHODOLOGIES_FILE.name}: duplicate code {row["code"]}.'
            )
        methods_by_code[row['code']] = row
    missing_codes = required_codes - methods_by_code.keys()
    if missing_codes:
        raise CommandError(
            f'{METHODOLOGIES_FILE.name}: missing methodology codes '
            f'{", ".join(sorted(missing_codes))}.'
        )
    names = [row['name'] for row in methodologies]
    if len(names) != len(set(names)):
        raise CommandError(f'{METHODOLOGIES_FILE.name}: duplicate name.')

    stages_by_number = {}
    for row in stages:
        try:
            number = int(row['number'])
        except ValueError as error:
            raise CommandError(
                f'{STAGES_FILE.name}: invalid stage number {row["number"]!r}.'
            ) from error
        if number <= 0 or number in stages_by_number:
            raise CommandError(
                f'{STAGES_FILE.name}: invalid or duplicate stage number '
                f'{row["number"]!r}.'
            )
        stages_by_number[number] = row['name']

    seen_estimates = set()
    for row in estimates:
        code = row['methodology_code']
        if code not in methods_by_code:
            raise CommandError(
                f'{CLASSIC_ESTIMATES_FILE.name}: unknown methodology '
                f'code {code!r}.'
            )
        try:
            stage_number = int(row['stage_number'])
        except ValueError as error:
            raise CommandError(
                f'Invalid stage number {row["stage_number"]!r} in '
                f'{row.get("stage", "an estimate")!r}.'
            ) from error
        if stage_number not in stages_by_number:
            raise CommandError(
                f'Unknown stage number {stage_number} in {row["stage"]!r}.'
            )
        key = (code, stage_number, row['stage'])
        if key in seen_estimates:
            raise CommandError(
                f'Duplicate estimate for {code!r}: {row["stage"]!r}.'
            )
        seen_estimates.add(key)
        row['stage_number'] = stage_number

    estimate_keys = {
        (row['methodology_code'], row['stage'])
        for row in estimates
    }
    calculations_by_key = {}
    supported_calculation_types = {
        'base',
        'percent',
        'minimum_percent',
        'coordination',
        'ai_multiplier',
        'pert',
    }
    for row in calculations:
        key = (row['methodology_code'], row['stage'])
        if key in calculations_by_key:
            raise CommandError(
                f'{CALCULATIONS_FILE.name}: duplicate calculation rule '
                f'for {row["methodology_code"]!r}, {row["stage"]!r}.'
            )
        if key[0] not in methods_by_code:
            raise CommandError(
                f'{CALCULATIONS_FILE.name}: unknown methodology '
                f'code {key[0]!r}.'
            )
        if key not in estimate_keys:
            raise CommandError(
                f'{CALCULATIONS_FILE.name}: unknown estimate stage '
                f'{key[1]!r}.'
            )
        if row['calculation_type'] not in supported_calculation_types:
            raise CommandError(
                f'{CALCULATIONS_FILE.name}: unsupported calculation type '
                f'{row["calculation_type"]!r}.'
            )

        parameters = {}
        for parameter in (
            'min_percent',
            'max_percent',
            'default_percent',
            'minimum_hours',
            'default_multiplier',
        ):
            value = row.get(parameter)
            if value:
                try:
                    parameters[parameter] = Decimal(value)
                except InvalidOperation as error:
                    raise CommandError(
                        f'{CALCULATIONS_FILE.name}: invalid {parameter} '
                        f'value {value!r} for {row["stage"]!r}.'
                    ) from error
        if row['calculation_type'] in {'percent', 'minimum_percent'}:
            required = {'min_percent', 'max_percent', 'default_percent'}
            if not required.issubset(parameters):
                raise CommandError(
                    f'{CALCULATIONS_FILE.name}: percentage calculation for '
                    f'{row["stage"]!r} needs min, max and default values.'
                )
            minimum = parameters['min_percent']
            maximum = parameters['max_percent']
            default = parameters['default_percent']
            if minimum < 0 or minimum > default or default > maximum:
                raise CommandError(
                    f'{CALCULATIONS_FILE.name}: invalid percentage range '
                    f'for {row["stage"]!r}.'
                )
            if (
                row['calculation_type'] == 'minimum_percent'
                and 'minimum_hours' not in parameters
            ):
                raise CommandError(
                    f'{CALCULATIONS_FILE.name}: minimum_hours is required '
                    f'for {row["stage"]!r}.'
                )
        if (
            row['calculation_type'] == 'ai_multiplier'
            and 'default_multiplier' not in parameters
        ):
            raise CommandError(
                f'{CALCULATIONS_FILE.name}: default_multiplier is required '
                f'for {row["stage"]!r}.'
            )
        row['parameters'] = parameters
        calculations_by_key[key] = row

    codes_with_estimates = {row['methodology_code'] for row in estimates}
    missing_estimates = {
        code
        for code, method in methods_by_code.items()
        if method['has_estimate_template'] and code not in codes_with_estimates
    }
    if missing_estimates:
        raise CommandError(
            'No estimate rows for methodology codes: '
            f'{", ".join(sorted(missing_estimates))}.'
        )
    unexpected_estimates = {
        row['methodology_code']
        for row in estimates
        if not methods_by_code[row['methodology_code']][
            'has_estimate_template'
        ]
    }
    if unexpected_estimates:
        raise CommandError(
            'Methodologies without estimate templates must not have estimate '
            f'rows: {", ".join(sorted(unexpected_estimates))}.'
        )

    return methodologies, stages_by_number, estimates, calculations_by_key


class Command(BaseCommand):
    help = 'Create or update the bundled methodologies, stages, and estimates.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate the CSV files without changing the database.',
        )

    def handle(self, *args, **options):
        methodologies, stages, estimates, calculations = load_catalog()
        if options['dry_run']:
            self.stdout.write(
                self.style.SUCCESS(
                    f'CSV validation successful: {len(methodologies)} '
                    f'methodologies, {len(stages)} stages, '
                    f'{len(estimates)} estimates, and '
                    f'{len(calculations)} calculation rules. '
                    'No database changes made.'
                )
            )
            return

        with transaction.atomic():
            classic = next(
                item for item in methodologies if item['code'] == 'classic'
            )
            old_default = Methodology.objects.filter(
                name='Методика по умолчанию'
            ).first()
            if (
                old_default
                and not Methodology.objects.filter(
                    name=classic['name'],
                ).exists()
            ):
                old_default.name = classic['name']
                old_default.description = classic['description']
                old_default.save()

            methods_by_code = {}
            for item in methodologies:
                method, _ = Methodology.objects.update_or_create(
                    name=item['name'],
                    defaults={
                        'description': item['description'],
                        'has_estimate_template': item[
                            'has_estimate_template'
                        ],
                    },
                )
                methods_by_code[item['code']] = method

            stages_by_number = {}
            for number, name in stages.items():
                stage, _ = TypeStages.objects.update_or_create(
                    numb=number,
                    defaults={'name_stage': name},
                )
                stages_by_number[number] = stage

            for item in estimates:
                method = methods_by_code[item['methodology_code']]
                stage = stages_by_number[item['stage_number']]
                estimate = InfoByRate.objects.filter(
                    methodology=method,
                    stage=item['stage'],
                    name_stage_info=stage,
                ).first()
                if estimate is None and item.get('legacy_stage'):
                    estimate = InfoByRate.objects.filter(
                        methodology=method,
                        stage=item['legacy_stage'],
                        name_stage_info__numb=item['stage_number'],
                    ).first()

                if estimate is None:
                    estimate = InfoByRate(
                        methodology=method,
                        stage=item['stage'],
                        name_stage_info=stage,
                        rate=item['rate'],
                        note=item['note'],
                    )
                else:
                    estimate.stage = item['stage']
                    estimate.name_stage_info = stage
                    estimate.rate = item['rate']
                    estimate.note = item['note']
                calculation = calculations.get(
                    (item['methodology_code'], item['stage']),
                )
                estimate.calculation_type = (
                    calculation['calculation_type']
                    if calculation
                    else InfoByRate.CalculationType.MANUAL
                )
                parameters = (
                    calculation['parameters'] if calculation else {}
                )
                for parameter in (
                    'min_percent',
                    'max_percent',
                    'default_percent',
                    'minimum_hours',
                    'default_multiplier',
                ):
                    setattr(estimate, parameter, parameters.get(parameter))
                estimate.save()

        self.stdout.write(
            self.style.SUCCESS(
                f'Loaded {len(methodologies)} methodologies, '
                f'{len(stages)} stages, {len(estimates)} estimates, and '
                f'{len(calculations)} calculation rules.'
            )
        )
