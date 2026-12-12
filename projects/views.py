import re
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, status, generics, parsers
from django.db.models import Q, Max, Count, Subquery, OuterRef
from .models import DesignRequest, Notification, Message, PreMadeDesign, DesignPurchase, DesignerProposal
from .serializers import DesignRequestSerializer, DesignRequestListSerializer, NotificationSerializer, MessageSerializer, PreMadeDesignSerializer, DesignPurchaseSerializer, DesignerProposalSerializer
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth, TruncDate
from datetime import datetime, timedelta
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
import csv
from django.http import HttpResponse
from openpyxl import Workbook
from .models import AppSettings
from .serializers import AppSettingsSerializer
from users.models import CustomUser
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from rest_framework.permissions import AllowAny
import cloudinary
import cloudinary.uploader
from django.db import transaction

User = get_user_model()

def broadcast_project_update(req):
    """Helper function to broadcast project status updates via WebSocket"""
    channel_layer = get_channel_layer()
    
    project_data = {
        "id": req.id,
        "status": req.status,
        "designer_name": f"{req.designer.first_name} {req.designer.last_name}" if req.designer else "Unassigned",
        "designer": req.designer.id if req.designer else None,
    }

    async_to_sync(channel_layer.group_send)(
        f"user_{req.client.id}",
        {
            "type": "project_status_updated",
            "project": project_data
        }
    )

    if req.designer:
        async_to_sync(channel_layer.group_send)(
            f"user_{req.designer.id}",
            {
                "type": "project_status_updated",
                "project": project_data
            }
        )

# 🔧 NEW: Helper function to move the .glb file from temp to its final destination
def organize_premade_design_file(instance):
    design_file_url = instance.design_file
    # Check if the file is still in the temporary upload folder
    if design_file_url and 'pre_made_designs/temp/' in design_file_url:
        # Extract the public_id from the Cloudinary URL
        # URL format: https://res.cloudinary.com/<cloud>/raw/upload/v123/pre_made_designs/temp/file.glb
        match = re.search(r'/upload/(?:v\d+/)?(.+)$', design_file_url)
        if match:
            old_public_id = match.group(1)
            filename = old_public_id.split('/')[-1]
            new_public_id = f"pre_made_designs/{instance.id}/house_models/{filename}"
            
            try:
                # Rename the file in Cloudinary (this moves it to the new folder)
                cloudinary.uploader.rename(old_public_id, new_public_id, resource_type='raw')
                
                # Generate the new secure URL and update the database
                new_url = cloudinary.utils.cloudinary_url(new_public_id, resource_type='raw', secure=True)[0]
                instance.design_file = new_url
                instance.save()
            except Exception as e:
                print(f"Cloudinary rename error for design {instance.id}: {e}")


class DesignRequestListView(generics.ListAPIView):
    serializer_class = DesignRequestListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role != 'client':
            return DesignRequest.objects.none()
        
        queryset = DesignRequest.objects.filter(client=user).order_by('-date_submitted')
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset

class DesignRequestCreateView(generics.CreateAPIView):
    serializer_class = DesignRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def create(self, request, *args, **kwargs):
        lot_images_files = request.FILES.getlist('lot_images')
        mutable_data = request.data.copy()
        if 'lot_images' in mutable_data:
            del mutable_data['lot_images']

        with transaction.atomic():
            serializer = self.get_serializer(data=mutable_data)
            serializer.is_valid(raise_exception=True)
            
            instance = serializer.save(client=request.user, status='waiting', lot_images=[])
            
            lot_image_urls = []
            for file in lot_images_files:
                try:
                    upload_result = cloudinary.uploader.upload(
                        file,
                        folder=f'projects/lot_images/design_{instance.id}',
                        resource_type='auto'
                    )
                    lot_image_urls.append(upload_result['secure_url'])
                except Exception as e:
                    print(f"Cloudinary upload error for lot image: {e}")
            
            if lot_image_urls:
                instance.lot_images = lot_image_urls
                instance.save()
                
            response_serializer = self.get_serializer(instance)
            headers = self.get_success_headers(response_serializer.data)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED, headers=headers)

class DesignRequestDetailView(generics.RetrieveAPIView):
    serializer_class = DesignRequestSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        request_id = self.kwargs.get('pk')
        
        if user.role == 'admin':
            qs = DesignRequest.objects.all()
        elif user.role == 'client':
            qs = DesignRequest.objects.filter(client=user)
        elif user.role == 'designer':
            qs = DesignRequest.objects.filter(
                Q(designer=user) | Q(status__in=['waiting', 'pending_requests'])
            )
        else:
            qs = DesignRequest.objects.none()
            
        return qs

class ClientDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        if user.role != 'client':
            return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)

        requests_qs = DesignRequest.objects.filter(client=user)
        analytics = {
            "total": requests_qs.count(),
            "waiting": requests_qs.filter(status='waiting').count(),
            "pending_requests": requests_qs.filter(status='pending_requests').count(),
            "in_progress": requests_qs.filter(status='in_progress').count(),
            "completed": requests_qs.filter(status='completed').count(),
        }

        recent_requests = requests_qs.order_by('-date_submitted')[:5]
        notifications = Notification.objects.filter(user=user).order_by('-created_at')[:5]
        messages = Message.objects.filter(Q(sender=user) | Q(receiver=user)).order_by('-timestamp')[:5]

        return Response({
            "analytics": analytics,
            "recent_requests": DesignRequestListSerializer(recent_requests, many=True).data,
            "notifications": NotificationSerializer(notifications, many=True).data,
            "messages": MessageSerializer(messages, many=True, context={'request': request}).data,
        })

class UnreadNotificationCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({"count": count})

class MarkNotificationsReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"message": "Notifications marked as read"})

class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by('-created_at')

class MarkSingleNotificationReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, notification_id):
        try:
            notification = Notification.objects.get(id=notification_id, user=request.user)
            notification.is_read = True
            notification.save()
            return Response({"message": "Notification marked as read"})
        except Notification.DoesNotExist:
            return Response({"error": "Notification not found"}, status=status.HTTP_404_NOT_FOUND)
        
class DesignerDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        user = request.user
        if user.role != 'designer':
            return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)

        my_requests = DesignRequest.objects.filter(designer=user)
        analytics = {
            "total_projects": my_requests.count(),
            "waiting_approval": my_requests.filter(status='pending_requests').count(),
            "in_progress": my_requests.filter(status='in_progress').count(),
            "completed": my_requests.filter(status='completed').count(),
        }
        return Response(analytics)
    
class AvailableRequestsListView(generics.ListAPIView):
    serializer_class = DesignRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return DesignRequest.objects.filter(
            status__in=['waiting', 'pending_requests'],
            designer__isnull=True
        ).order_by('-date_submitted')

class UploadDesignView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]

    def post(self, request, pk):
        if request.user.role != 'designer':
            return Response({"detail": "Only designers can upload."}, status=status.HTTP_403_FORBIDDEN)

        try:
            req = DesignRequest.objects.get(
                pk=pk, 
                designer=request.user, 
                status__in=['in_progress', 'revision_requested']
            )
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Request not found or not ready for upload."}, status=status.HTTP_404_NOT_FOUND)

        if 'design_file' not in request.FILES:
            return Response({"detail": "No file uploaded."}, status=status.HTTP_400_BAD_REQUEST)

        uploaded_file = request.FILES['design_file']
        
        try:
            upload_result = cloudinary.uploader.upload(
                uploaded_file,
                folder=f'architect/projects/{req.id}/house_models',
                resource_type='raw' 
            )
            
            req.design_file = upload_result['secure_url']
            
        except Exception as e:
            print(f"Cloudinary upload error for design file: {e}")
            return Response(
                {"detail": "Failed to upload file to Cloudinary."}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
        if req.status == 'in_progress':
            req.status = 'design_approval_waiting'
        elif req.status == 'revision_requested':
            req.status = 'design_reuploaded'
            
        req.save()

        Notification.objects.create(
            user=req.client,
            message=f"Designer {request.user.first_name} uploaded a new 3D design for '{req.project_title}'. Check it out!"
        )
        broadcast_project_update(req)

        return Response({
            "message": "Design uploaded successfully.",
            "url": req.design_file
        })

class ClientDesignActionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'client':
            return Response({"detail": "Only clients can perform this action."}, status=status.HTTP_403_FORBIDDEN)

        action = request.data.get('action')

        try:
            req = DesignRequest.objects.get(pk=pk, client=request.user, status__in=['design_approval_waiting', 'design_reuploaded'])
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Request not found or not ready for review."}, status=status.HTTP_404_NOT_FOUND)

        if action == 'approve':
            req.status = 'completed'
            req.save()
            msg = f"Client {request.user.first_name} approved the completion of '{req.project_title}'. Great job!"
        elif action == 'revision':
            req.status = 'revision_requested'
            req.save()
            msg = f"Client {request.user.first_name} requested revisions for '{req.project_title}'."
        else:
            return Response({"detail": "Invalid action."}, status=status.HTTP_400_BAD_REQUEST)

        broadcast_project_update(req)
        if req.designer:
            Notification.objects.create(user=req.designer, message=msg)

        return Response({"message": f"Project {action}d successfully."})

class DesignerProjectsListView(generics.ListAPIView):
    serializer_class = DesignRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return DesignRequest.objects.filter(designer=self.request.user).order_by('-date_submitted')
    
class CancelProjectView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            req = DesignRequest.objects.get(pk=pk)
            if request.user not in [req.client, req.designer]:
                return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)
                
            if req.status in ['completed', 'cancelled']:
                return Response({"detail": "Cannot cancel this project in its current state."}, status=status.HTTP_400_BAD_REQUEST)
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Project not found."}, status=status.HTTP_404_NOT_FOUND)

        req.status = 'cancellation_approval_waiting'
        req.cancellation_reason = request.data.get('reason', '')
        req.cancellation_requested_at = timezone.now() 
        req.save()

        broadcast_project_update(req)
        
        other_user = req.designer if request.user == req.client else req.client
        if other_user:
            Notification.objects.create(
                user=other_user,
                message=f"{'Client' if request.user == req.client else 'Designer'} requested to cancel '{req.project_title}'. Reason: {req.cancellation_reason}"
            )

        return Response({"message": "Cancellation requested. Waiting for approval."})

class ApproveCancellationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            req = DesignRequest.objects.get(pk=pk)
            if request.user not in [req.client, req.designer]:
                return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)
                
            if req.status != 'cancellation_approval_waiting':
                return Response({"detail": "Project is not pending cancellation."}, status=status.HTTP_400_BAD_REQUEST)
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Project not found."}, status=status.HTTP_404_NOT_FOUND)

        req.status = 'cancelled'
        req.save()
        broadcast_project_update(req)
        
        other_user = req.designer if request.user == req.client else req.client
        if other_user:
            Notification.objects.create(
                user=other_user,
                message=f"{'Client' if request.user == req.client else 'Designer'} approved the cancellation of '{req.project_title}'."
            )

        return Response({"message": "Project cancelled successfully."})

class ReopenRequestView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role != 'client':
            return Response({"detail": "Only clients can reopen requests."}, status=status.HTTP_403_FORBIDDEN)

        try:
            req = DesignRequest.objects.get(pk=pk, client=request.user, status='cancelled')
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Request not found or cannot be reopened."}, status=status.HTTP_404_NOT_FOUND)

        req.status = 'waiting'
        req.designer = None
        req.design_file = None
        req.cancellation_reason = None
        req.save()

        broadcast_project_update(req)
        return Response({"message": "Request reopened successfully."})
    
class ConversationListView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        user = request.user
        messages = Message.objects.filter(Q(sender=user) | Q(receiver=user)).select_related('sender', 'receiver')
        conversations = {}
        for msg in messages:
            other_user = msg.receiver if msg.sender == user else msg.sender
            if other_user.id not in conversations:
                conversations[other_user.id] = {'other_user': other_user, 'last_message': msg, 'unread_count': 0}
            else:
                if msg.timestamp > conversations[other_user.id]['last_message'].timestamp:
                    conversations[other_user.id]['last_message'] = msg
        
        for other_user_id, conv_data in conversations.items():
            unread_count = Message.objects.filter(sender_id=other_user_id, receiver=user, is_read=False).count()
            conv_data['unread_count'] = unread_count
        
        result = []
        for conv_data in conversations.values():
            other_user = conv_data['other_user']
            last_msg = conv_data['last_message']
            result.append({
                'other_user_id': other_user.id,
                'other_user_name': f"{other_user.first_name} {other_user.last_name}",
                'other_user_profile_picture': other_user.profile_picture,
                'last_message': last_msg.content,
                'last_message_time': last_msg.timestamp,
                'last_message_sender_id': last_msg.sender.id,
                'unread_count': conv_data['unread_count']
            })
        result.sort(key=lambda x: x['last_message_time'], reverse=True)
        return Response(result)

class MessageListView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, user_id):
        current_user = request.user
        try:
            other_user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        
        messages = Message.objects.filter(
            Q(sender=current_user, receiver=other_user) | Q(sender=other_user, receiver=current_user)
        ).select_related('sender', 'receiver').order_by('timestamp')
        
        Message.objects.filter(sender=other_user, receiver=current_user, is_read=False).update(is_read=True)
        return Response(MessageSerializer(messages, many=True).data)

class SendMessageView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        sender = request.user
        receiver_id = request.data.get('receiver_id')
        content = request.data.get('content', '').strip()
        
        if not receiver_id or not content:
            return Response({"error": "receiver_id and content are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            receiver = User.objects.get(id=receiver_id)
        except User.DoesNotExist:
            return Response({"error": "Receiver not found"}, status=status.HTTP_404_NOT_FOUND)
        
        if sender == receiver:
            return Response({"error": "Cannot send message to yourself"}, status=status.HTTP_400_BAD_REQUEST)
        
        message = Message.objects.create(sender=sender, receiver=receiver, content=content)
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)

class MarkMessagesReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, user_id):
        current_user = request.user
        updated_count = Message.objects.filter(sender_id=user_id, receiver=current_user, is_read=False).update(is_read=True)
        return Response({"message": f"Marked {updated_count} messages as read"})

class UnreadMessageCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        count = Message.objects.filter(receiver=request.user, is_read=False).count()
        return Response({"count": count})

class AdminDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        if request.user.role != 'admin':
            return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)

        users = User.objects.filter(role__in=['client', 'designer']) 
        total_users = users.count()
        thirty_days_ago = timezone.now() - timedelta(days=30)
        user_growth_qs = users.filter(created_at__gte=thirty_days_ago).annotate(date=TruncDate('created_at')).values('date').annotate(count=Count('id')).order_by('date')
        user_growth_chart = [{"date": item['date'].strftime('%b %d'), "count": item['count']} for item in user_growth_qs]

        projects = DesignRequest.objects.all()
        status_counts = projects.values('status').annotate(count=Count('id')).order_by('status')
        projects_by_status = [{"status": item['status'], "count": item['count']} for item in status_counts]

        six_months_ago = timezone.now() - timedelta(days=180)
        created_qs = projects.filter(date_submitted__gte=six_months_ago).annotate(month=TruncMonth('date_submitted')).values('month').annotate(count=Count('id')).order_by('month')
        completed_qs = projects.filter(status='completed', date_updated__gte=six_months_ago).annotate(month=TruncMonth('date_updated')).values('month').annotate(count=Count('id')).order_by('month')

        def get_month_data(qs):
            return {item['month'].strftime('%b %Y'): item['count'] for item in qs}
        
        created_data = get_month_data(created_qs)
        completed_data = get_month_data(completed_qs)
        project_activity = []
        for i in range(6):
            month_date = timezone.now() - timedelta(days=30*i)
            month_str = month_date.strftime('%b %Y')
            project_activity.insert(0, {"month": month_str, "created": created_data.get(month_str, 0), "completed": completed_data.get(month_str, 0)})

        total_projects = projects.count()
        completed_projects = projects.filter(status='completed').count()
        completion_rate = round((completed_projects / total_projects * 100), 1) if total_projects > 0 else 0

        top_designers_qs = projects.filter(designer__isnull=False).values('designer__first_name', 'designer__last_name').annotate(project_count=Count('id')).order_by('-project_count')[:5]
        top_designers = [{"name": f"{d['designer__first_name']} {d['designer__last_name']}", "projects": d['project_count']} for d in top_designers_qs]

        model_activity_qs = projects.filter(design_file__isnull=False, date_updated__gte=six_months_ago).annotate(month=TruncMonth('date_updated')).values('month').annotate(count=Count('id')).order_by('month')
        model_activity = [{"date": item['month'].strftime('%b %Y'), "uploads": item['count']} for item in model_activity_qs]

        completed_projects_list = projects.filter(status='completed')
        durations = []
        for p in completed_projects_list:
            if p.date_submitted and p.date_updated:
                duration = (p.date_updated - p.date_submitted).days
                if duration >= 0: durations.append(duration)
        avg_duration = round(sum(durations) / len(durations), 1) if durations else 0

        return Response({
            "total_users": total_users, "user_growth_chart": user_growth_chart, "projects_by_status": projects_by_status,
            "project_activity": project_activity, "completion_rate": completion_rate, "top_designers": top_designers,
            "model_activity": model_activity, "avg_project_duration": avg_duration
        })

class AdminUserListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        if self.request.user.role != 'admin': return User.objects.none()
        queryset = User.objects.all()
        role = self.request.query_params.get('role', None)
        status_filter = self.request.query_params.get('status', None)
        if role: queryset = queryset.filter(role=role)
        if status_filter: queryset = queryset.filter(status=status_filter)
        return queryset.order_by('-created_at')

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        users_data = []
        for user in queryset:
            users_data.append({
                "id": user.id, "name": f"{user.first_name} {user.last_name}".strip() or user.username, "email": user.email,
                "role": user.role, "status": user.status, "joined": user.created_at.strftime('%b %d, %Y'), "phone": user.phone_number or "N/A",
                "date_of_birth": user.date_of_birth.strftime('%Y-%m-%d') if user.date_of_birth else "N/A",
                "sex": user.get_sex_display() if user.sex else "N/A", "street_address": user.street_address or "N/A",
                "barangay": user.barangay or "N/A", "city": user.city or "N/A", "province": user.province or "N/A",
                "region": user.region or "N/A", "zip_code": user.zip_code or "N/A", "profession": user.profession or "N/A",
                "company": user.company_name or "N/A", "years_of_experience": str(user.years_of_experience) if user.years_of_experience else "N/A",
                "professional_bio": user.professional_bio or "N/A", "license_type": user.license_type or "N/A",
                "prc_license_number": user.prc_license_number or "N/A",
                "license_expiration_date": user.license_expiration_date.strftime('%Y-%m-%d') if user.license_expiration_date else "N/A",
                "gov_id_type": user.gov_id_type or "N/A", "gov_id_number": user.gov_id_number or "N/A",
                "gov_id_front": user.gov_id_front, "gov_id_back": user.gov_id_back, "selfie_with_id": user.selfie_with_id,
                "prc_license_front": user.prc_license_front, "prc_license_back": user.prc_license_back,
                "certificate_of_registration": user.certificate_of_registration,
            })
        return Response(users_data)

class AdminUserVerificationView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request, user_id):
        if request.user.role != 'admin':
            return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)
        action = request.data.get('action')
        reason = request.data.get('reason', '')
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        if action == 'verify':
            user.status = 'verified'
            user.verified_at = timezone.now()
            user.save()
            return Response({"message": "User verified successfully."})
        elif action == 'reject':
            user.status = 'rejected'
            user.rejected_at = timezone.now()
            user.rejection_reason = reason
            user.save()
            return Response({"message": "User rejected successfully."})
        return Response({"detail": "Invalid action."}, status=status.HTTP_400_BAD_REQUEST)
    
class AdminProjectsListView(generics.ListAPIView):
    serializer_class = DesignRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        if self.request.user.role != 'admin': return DesignRequest.objects.none()
        queryset = DesignRequest.objects.select_related('client', 'designer').order_by('-date_submitted')
        status_filter = self.request.query_params.get('status', None)
        if status_filter and status_filter != 'all':
            queryset = queryset.filter(status=status_filter)
        return queryset

class ExportReportView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, report_type):
        if request.user.role != 'admin': return HttpResponse("Unauthorized", status=403)
        format_type = request.query_params.get('format', 'csv')
        
        if report_type == 'users':
            data = User.objects.filter(role__in=['client', 'designer']).values('first_name', 'last_name', 'email', 'role', 'status', 'created_at')
            filename, headers = "users_report", ['First Name', 'Last Name', 'Email', 'Role', 'Status', 'Joined Date']
            rows = [[u['first_name'], u['last_name'], u['email'], u['role'], u['status'], u['created_at'].strftime('%Y-%m-%d')] for u in data]
        elif report_type == 'projects':
            data = DesignRequest.objects.select_related('client', 'designer').values('project_title', 'client__first_name', 'client__last_name', 'designer__first_name', 'designer__last_name', 'status', 'budget_min', 'budget_max', 'date_submitted')
            filename, headers = "projects_report", ['Project Title', 'Client', 'Designer', 'Status', 'Min Budget', 'Max Budget', 'Date Submitted']
            rows = []
            for p in data:
                designer = f"{p['designer__first_name']} {p['designer__last_name']}".strip() if p['designer__first_name'] else 'Unassigned'
                client = f"{p['client__first_name']} {p['client__last_name']}".strip()
                rows.append([p['project_title'], client, designer, p['status'], p['budget_min'], p['budget_max'], p['date_submitted'].strftime('%Y-%m-%d')])
        else:
            return HttpResponse("Invalid report type", status=400)

        if format_type == 'csv':
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'
            writer = csv.writer(response)
            writer.writerow(headers)
            writer.writerows(rows)
            return response
        elif format_type == 'xlsx':
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename="{filename}.xlsx"'
            wb = Workbook()
            ws = wb.active
            ws.title = "Report"
            ws.append(headers)
            for row in rows: ws.append(row)
            wb.save(response)
            return response
        return HttpResponse("Unsupported format", status=400)

class AppSettingsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        if request.user.role != 'admin': return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)
        return Response(AppSettingsSerializer(AppSettings.load()).data)
    def put(self, request):
        if request.user.role != 'admin': return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)
        serializer = AppSettingsSerializer(AppSettings.load(), data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class PublicAppSettingsView(APIView):
    permission_classes = [AllowAny]
    def get(self, request):
        settings = AppSettings.load()
        return Response({"app_name": settings.app_name, "app_version": settings.app_version, "terms_and_conditions": settings.terms_and_conditions, "privacy_policy": settings.privacy_policy})

class PreMadeDesignListView(generics.ListAPIView):
    serializer_class = PreMadeDesignSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Start with the base queryset of active, unsold designs
        queryset = PreMadeDesign.objects.filter(is_active=True, is_sold=False).order_by('-created_at')
        
        # 1. Exact Match Filters
        house_type = self.request.query_params.get('house_type')
        if house_type:
            queryset = queryset.filter(house_type=house_type)
            
        design_style = self.request.query_params.get('design_style')
        if design_style:
            queryset = queryset.filter(design_style=design_style)
            
        lot_classification = self.request.query_params.get('lot_classification')
        if lot_classification:
            queryset = queryset.filter(lot_classification=lot_classification)
            
        zoning_type = self.request.query_params.get('zoning_type')
        if zoning_type:
            queryset = queryset.filter(zoning_type=zoning_type)

        # 2. Range Filters (with safe float conversion to prevent crashes)
        min_floor_area = self.request.query_params.get('min_floor_area')
        if min_floor_area:
            try:
                queryset = queryset.filter(floor_area__gte=float(min_floor_area))
            except ValueError:
                pass
                
        max_floor_area = self.request.query_params.get('max_floor_area')
        if max_floor_area:
            try:
                queryset = queryset.filter(floor_area__lte=float(max_floor_area))
            except ValueError:
                pass

        min_lot_area = self.request.query_params.get('min_lot_area')
        if min_lot_area:
            try:
                queryset = queryset.filter(lot_area_min__gte=float(min_lot_area))
            except ValueError:
                pass
                
        max_lot_area = self.request.query_params.get('max_lot_area')
        if max_lot_area:
            try:
                queryset = queryset.filter(lot_area_max__lte=float(max_lot_area))
            except ValueError:
                pass

        min_budget = self.request.query_params.get('min_budget')
        if min_budget:
            try:
                queryset = queryset.filter(budget_min__gte=float(min_budget))
            except ValueError:
                pass
                
        max_budget = self.request.query_params.get('max_budget')
        if max_budget:
            try:
                queryset = queryset.filter(budget_max__lte=float(max_budget))
            except ValueError:
                pass

        return queryset

class PreMadeDesignDetailView(generics.RetrieveAPIView):
    serializer_class = PreMadeDesignSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = PreMadeDesign.objects.filter(is_active=True)

# 🔧 UPDATED: Override create to organize the file after saving
class DesignerPreMadeDesignListView(generics.ListCreateAPIView):
    serializer_class = PreMadeDesignSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        if self.request.user.role != 'designer': 
            return PreMadeDesign.objects.none()
        return PreMadeDesign.objects.filter(designer=self.request.user).order_by('-created_at')
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save(designer=self.request.user)
        
        # Organize the uploaded .glb file into the correct folder
        organize_premade_design_file(instance)
        
        headers = self.get_success_headers(serializer.data)
        return Response(PreMadeDesignSerializer(instance).data, status=status.HTTP_201_CREATED, headers=headers)

# 🔧 UPDATED: Override update to organize the file if a new one was uploaded during edit
class DesignerPreMadeDesignDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PreMadeDesignSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        if self.request.user.role != 'designer': 
            return PreMadeDesign.objects.none()
        return PreMadeDesign.objects.filter(designer=self.request.user)
        
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        
        # Organize the file in case the designer uploaded a new .glb during edit
        organize_premade_design_file(instance)
        
        return Response(PreMadeDesignSerializer(instance).data)

class UsePreMadeDesignView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, pk):
        if request.user.role != 'client':
            return Response({"detail": "Only clients can use designs."}, status=status.HTTP_403_FORBIDDEN)
        try:
            design = PreMadeDesign.objects.get(pk=pk, is_active=True)
        except PreMadeDesign.DoesNotExist:
            return Response({"detail": "Design not found."}, status=status.HTTP_404_NOT_FOUND)
        
        designer_name = f"{design.designer.first_name} {design.designer.last_name}"
        
        # 🔧 UPDATED: Safely get the first cover image, or None if the list is empty
        first_cover_image = design.cover_images[0] if design.cover_images else None
        
        design_request = DesignRequest.objects.create(
            client=request.user, project_title=f"Based on: {design.project_title}",
            house_type=design.house_type, design_style=design.design_style, floor_area=design.floor_area,
            num_storeys=design.num_storeys, num_rooms=design.num_rooms, budget_min=design.budget_min, budget_max=design.budget_max,
            cover_image=first_cover_image, # 🔧 UPDATED
            lot_area=design.lot_area_min, location_address="To be determined",
            preferred_preferences="Based on pre-made design specifications",
            additional_notes=f"Client selected pre-made design: {design.project_title} by {designer_name}.",
            status='waiting'
        )
        return Response(DesignRequestSerializer(design_request).data, status=status.HTTP_201_CREATED)

class RequestDesignPurchaseView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, pk):
        if request.user.role != 'client':
            return Response({"detail": "Only clients can request purchases."}, status=status.HTTP_403_FORBIDDEN)
        try:
            design = PreMadeDesign.objects.get(pk=pk, is_active=True, is_sold=False)
        except PreMadeDesign.DoesNotExist:
            return Response({"detail": "Design not found or already sold."}, status=status.HTTP_404_NOT_FOUND)
            
        if DesignPurchase.objects.filter(design=design, client=request.user, status='pending').exists():
            return Response({"detail": "You already have a pending request for this design."}, status=status.HTTP_400_BAD_REQUEST)
            
        purchase = DesignPurchase.objects.create(design=design, client=request.user, price_offered=request.data.get('price_offered'), message=request.data.get('message', ''))
        Notification.objects.create(user=design.designer, message=f"Client {request.user.first_name} wants to buy your design '{design.project_title}'!")
        return Response(DesignPurchaseSerializer(purchase).data, status=status.HTTP_201_CREATED)

class DesignerPendingPurchasesView(generics.ListAPIView):
    serializer_class = DesignPurchaseSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return DesignPurchase.objects.filter(design__designer=self.request.user, status='pending').select_related('design', 'client').order_by('-created_at')

class ApproveDesignPurchaseView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, pk):
        if request.user.role != 'designer':
            return Response({"detail": "Only designers can approve purchases."}, status=status.HTTP_403_FORBIDDEN)
        try:
            purchase = DesignPurchase.objects.get(pk=pk, design__designer=request.user, status='pending')
        except DesignPurchase.DoesNotExist:
            return Response({"detail": "Purchase request not found."}, status=status.HTTP_404_NOT_FOUND)
            
        purchase.status = 'approved'
        purchase.save()
        
        design = purchase.design
        design.is_sold = True
        design.sold_to = purchase.client
        design.sold_date = timezone.now()
        design.save()
        
        Notification.objects.create(user=purchase.client, message=f"Your request to buy '{purchase.design.project_title}' has been APPROVED! You can now create a project.")
        DesignPurchase.objects.filter(design=purchase.design, status='pending').exclude(pk=pk).update(status='rejected')
        return Response({"message": "Purchase approved successfully."})

class ClientApprovedPurchasesView(generics.ListAPIView):
    serializer_class = DesignPurchaseSerializer
    permission_classes = [permissions.IsAuthenticated]
    def get_queryset(self):
        return DesignPurchase.objects.filter(client=self.request.user, status='approved').select_related('design').order_by('-created_at')

class CreateProjectFromPurchaseView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    
    def post(self, request, pk):
        if request.user.role != 'client':
            return Response({"detail": "Only clients can create projects."}, status=status.HTTP_403_FORBIDDEN)
        try:
            purchase = DesignPurchase.objects.get(pk=pk, client=request.user, status='approved')
        except DesignPurchase.DoesNotExist:
            return Response({"detail": "Approved purchase not found."}, status=status.HTTP_404_NOT_FOUND)
            
        design = purchase.design
        
        # 🔧 UPDATED: Safely get the first cover image from the list
        fallback_cover = design.cover_images[0] if design.cover_images else None
        
        design_request = DesignRequest.objects.create(
            client=request.user, designer=design.designer, pre_made_design=design,
            project_title=request.data.get('project_title', f"Customization: {design.project_title}"),
            status='purchased',
            house_type=request.data.get('house_type', design.house_type), design_style=request.data.get('design_style', design.design_style),
            floor_area=request.data.get('floor_area', design.floor_area), num_storeys=request.data.get('num_storeys', design.num_storeys),
            num_rooms=request.data.get('num_rooms', design.num_rooms), budget_min=request.data.get('budget_min', design.budget_min),
            budget_max=request.data.get('budget_max', design.budget_max), 
            cover_image=request.data.get('cover_image') or fallback_cover, # 🔧 UPDATED
            design_file=request.data.get('design_file') or design.design_file, lot_area=request.data.get('lot_area', design.lot_area_min),
            location_address=request.data.get('location_address', "To be provided"), latitude=request.data.get('latitude'),
            longitude=request.data.get('longitude'), lot_classification=request.data.get('lot_classification'),
            terrain_type=request.data.get('terrain_type'), zoning_type=request.data.get('zoning_type'),
            has_hoa_rules=str(request.data.get('has_hoa_rules', False)).lower() in ['true', '1', 'yes'],
            hoa_rules_details=request.data.get('hoa_rules_details', ''),
            preferred_preferences=request.data.get('preferred_preferences', 'Based on pre-made design, open to revisions'),
            additional_notes=request.data.get('additional_notes', purchase.message or ''),
            target_completion_date=request.data.get('target_completion_date'), lot_images=[]
        )
        
        lot_images_files = request.FILES.getlist('lot_images')
        lot_image_urls = []
        for file in lot_images_files:
            try:
                upload_result = cloudinary.uploader.upload(file, folder=f'projects/lot_images/design_{design_request.id}', resource_type='auto')
                lot_image_urls.append(upload_result['secure_url'])
            except Exception as e:
                print(f"Cloudinary upload error for lot image: {e}")
        
        if lot_image_urls:
            design_request.lot_images = lot_image_urls
            design_request.save()

        purchase.status = 'used'
        purchase.save()
        Notification.objects.create(user=design.designer, message=f"Client {request.user.first_name} created a project from your design '{design.project_title}' and it is now in progress!")
        broadcast_project_update(design_request)
        return Response(DesignRequestSerializer(design_request).data, status=status.HTTP_201_CREATED)
    
class ProjectImageUploadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    
    def post(self, request):
        if 'document' not in request.FILES:
            return Response({'error': 'No file uploaded'}, status=status.HTTP_400_BAD_REQUEST)
        
        document_type = request.data.get('document_type', '')
        uploaded_file = request.FILES['document']
        
        try:
            folder = 'general_uploads'
            resource_type = 'auto'
            transformation = [{'quality': 'auto:good'}, {'fetch_format': 'auto'}]
            
            if document_type == 'project_cover_image': 
                folder = 'projects/cover_images'
            elif document_type == 'pre_made_design_cover': 
                folder = 'pre_made_designs/cover_images'
            elif document_type == 'pre_made_design_file': 
                # 🔧 Handle .glb files: use 'raw' resource type and temp folder
                folder = 'pre_made_designs/temp'
                resource_type = 'raw'
                transformation = None # No transformations for raw 3D files
            elif document_type == 'design_cover_image': 
                folder = 'designs/cover_images'
            elif document_type == 'design_file': 
                folder = 'designs/files'
                resource_type = 'raw'
                transformation = None
            elif document_type.startswith('project_lot_image/'):
                user_folder = document_type.split('project_lot_image/', 1)[1]
                folder = f'projects/lot_images/{user_folder}'
                
            upload_kwargs = {
                'file': uploaded_file,
                'folder': folder,
                'resource_type': resource_type
            }
            if transformation:
                upload_kwargs['transformation'] = transformation
                
            upload_result = cloudinary.uploader.upload(**upload_kwargs)
            
            return Response({
                'message': 'File uploaded successfully', 
                'url': upload_result['secure_url'], 
                'public_id': upload_result['public_id']
            })
        except Exception as e:
            print(f"Upload error: {e}")
            return Response({'error': f'Upload failed: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class DesignerProposeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, pk):
        if request.user.role != 'designer':
            return Response({"detail": "Only designers can submit proposals."}, status=status.HTTP_403_FORBIDDEN)
        try:
            req = DesignRequest.objects.get(pk=pk, status__in=['waiting', 'pending_requests'])
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Request not found or no longer accepting proposals."}, status=status.HTTP_404_NOT_FOUND)
            
        if DesignerProposal.objects.filter(request=req, designer=request.user, status='pending').exists():
            return Response({"detail": "You have already submitted a proposal for this request."}, status=status.HTTP_400_BAD_REQUEST)
            
        if req.status == 'waiting':
            req.status = 'pending_requests'
            req.save()
            
        proposal = DesignerProposal.objects.create(request=req, designer=request.user, proposal_message=request.data.get('proposal_message', ''), status='pending')
        Notification.objects.create(user=req.client, message=f"Designer {request.user.first_name} {request.user.last_name} has submitted a proposal for '{req.project_title}'.")
        return Response(DesignerProposalSerializer(proposal).data, status=status.HTTP_201_CREATED)

class ClientViewProposalsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, pk):
        try:
            req = DesignRequest.objects.get(pk=pk, client=request.user)
        except DesignRequest.DoesNotExist:
            return Response({"detail": "Request not found."}, status=status.HTTP_404_NOT_FOUND)
        proposals = req.proposals.select_related('designer').order_by('-created_at')
        return Response(DesignerProposalSerializer(proposals, many=True).data)

class ClientApproveProposalView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, pk, proposal_id):
        if request.user.role != 'client':
            return Response({"detail": "Only clients can approve proposals."}, status=status.HTTP_403_FORBIDDEN)
        try:
            req = DesignRequest.objects.get(pk=pk, client=request.user, status='pending_requests')
            proposal = DesignerProposal.objects.get(pk=proposal_id, request=req, status='pending')
        except (DesignRequest.DoesNotExist, DesignerProposal.DoesNotExist):
            return Response({"detail": "Request or proposal not found."}, status=status.HTTP_404_NOT_FOUND)
            
        with transaction.atomic():
            proposal.status = 'approved'
            proposal.save()
            DesignerProposal.objects.filter(request=req, status='pending').exclude(pk=proposal_id).update(status='rejected')
            
            req.designer = proposal.designer
            req.status = 'in_progress'
            req.save()
            Notification.objects.create(user=proposal.designer, message=f"Your proposal for '{req.project_title}' has been APPROVED! You can now start working.")
            
        broadcast_project_update(req)
        return Response({"message": "Designer approved successfully. Project is now in progress."})