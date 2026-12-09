import re

from django.utils.http import content_disposition_header


def attachment_content_disposition(filename):
    safe_filename = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        '-',
        filename,
    ).strip(' .')
    return content_disposition_header(
        True,
        safe_filename or 'download',
    )
