from scoring.models import Submission

def pending_corrections(request):
    if not (request.user.has_perm('scoring.view_submission') or request.user.has_perm('scoring.change_submission')):
        return None
    return Submission.objects.filter(corrections__isnull=True, day__is_neutralized=False, day__calendar__is_finalized=False).count()
