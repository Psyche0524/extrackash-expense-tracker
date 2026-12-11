
from django.conf import settings
from django.http import FileResponse, Http404


def service_worker(request):
    file_path = settings.BASE_DIR / 'static' / 'service-worker.js'

    if not file_path.is_file():
        raise Http404('Service worker not found')

    response = FileResponse(
        file_path.open('rb'),
        content_type='application/javascript'
    )

    response['Service-Worker-Allowed'] = '/'
    response['Cache-Control'] = 'no-cache'

    return response
