from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from projects.models import DesignRequest, Notification

class Command(BaseCommand):
    help = 'Automatically approves project cancellations after 48 hours of inactivity'

    def handle(self, *args, **kwargs):
        # Calculate the time 48 hours ago
        threshold = timezone.now() - timedelta(hours=48)
        
        # Find all requests waiting for cancellation approval that are older than 48 hours
        expired_cancellations = DesignRequest.objects.filter(
            status='cancellation_approval_waiting',
            cancellation_requested_at__lte=threshold
        )

        count = 0
        for req in expired_cancellations:
            # Update status to cancelled
            req.status = 'cancelled'
            req.save()
            
            # Notify the client
            Notification.objects.create(
                user=req.client,
                message=f"The cancellation request for '{req.project_title}' has been automatically approved due to 48 hours of inactivity."
            )
            
            # Notify the designer (if assigned)
            if req.designer:
                Notification.objects.create(
                    user=req.designer,
                    message=f"The cancellation request for '{req.project_title}' has been automatically approved due to 48 hours of inactivity."
                )
            
            count += 1

        if count > 0:
            self.stdout.write(self.style.SUCCESS(f'Successfully auto-approved {count} cancellation(s).'))
        else:
            self.stdout.write(self.style.SUCCESS('No expired cancellation requests found.'))