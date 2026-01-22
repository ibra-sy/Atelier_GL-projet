"""
Dashboard views with optimized PostgreSQL queries
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django.db.models import Count, Sum, Q, Avg, F, Window, Case, When, IntegerField
from django.db.models.functions import Extract, TruncDate
from django.utils import timezone
from datetime import timedelta
from apps.projects.models import Project, Phase, Task
from apps.payments.models import Payment
from apps.users.models import User
from apps.materials.models import ProjectMaterial, Material
from apps.users.serializers import UserSerializer


class AdminStatsView(APIView):
    """Admin statistics"""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        total_projects = Project.objects.count()
        active_projects = Project.objects.filter(state=Project.STATE_ACTIVE).count()
        total_clients = User.objects.filter(role=User.ROLE_CLIENT).count()
        total_commercials = User.objects.filter(role=User.ROLE_COMMERCIAL).count()
        
        # Revenue - Utiliser STATUS_PAID au lieu de 'paid' pour éviter les erreurs
        total_revenue = Payment.objects.filter(status=Payment.STATUS_PAID).aggregate(
            total=Sum('amount')
        )['total'] or 0
        
        # Monthly revenue
        monthly_revenue = []
        for i in range(6):
            month_start = timezone.now().replace(day=1) - timedelta(days=30*i)
            month_end = month_start + timedelta(days=30)
            revenue = Payment.objects.filter(
                status=Payment.STATUS_PAID,
                paid_at__gte=month_start,
                paid_at__lt=month_end
            ).aggregate(total=Sum('amount'))['total'] or 0
            monthly_revenue.append({
                'month': month_start.strftime('%B'),
                'revenue': float(revenue)
            })
        
        # Projects by status
        projects_by_status = {
            'active': Project.objects.filter(state=Project.STATE_ACTIVE).count(),
            'completed': Project.objects.filter(state=Project.STATE_COMPLETED).count(),
            'on_hold': Project.objects.filter(state=Project.STATE_ON_HOLD).count(),
        }
        
        return Response({
            'total_projects': total_projects,
            'active_projects': active_projects,
            'total_clients': total_clients,
            'total_commercials': total_commercials,
            'total_revenue': float(total_revenue),
            'monthly_revenue': monthly_revenue,
            'projects_by_status': projects_by_status,
        })


class DetailedStatsView(APIView):
    """Detailed statistics with optimized PostgreSQL queries"""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        from apps.projects.serializers import ProjectSerializer
        
        # Revenue chart data (last 12 months) - Optimized with annotate
        revenue_chart = Payment.objects.filter(
            status=Payment.STATUS_PAID,
            paid_at__gte=timezone.now() - timedelta(days=365)
        ).annotate(
            month=Extract('paid_at', 'month'),
            year=Extract('paid_at', 'year')
        ).values('year', 'month').annotate(
            revenue=Sum('amount')
        ).order_by('year', 'month')[:12]
        
        revenue_chart_data = [
            {
                'month': f"{item['month']:02d}/{item['year']}",
                'revenue': float(item['revenue'] or 0)
            }
            for item in revenue_chart
        ]
        
        # Projects chart data (by status) - Optimized
        projects_chart = Project.objects.values('state').annotate(
            count=Count('id')
        ).values('state', 'count')
        
        # Top projects by budget - Optimized with select_related
        top_projects = Project.objects.select_related('client', 'commercial').order_by('-budget')[:10]
        top_projects_data = ProjectSerializer(top_projects, many=True, context={'request': request}).data
        
        return Response({
            'revenue_chart': revenue_chart_data,
            'projects_chart': list(projects_chart),
            'top_projects': top_projects_data,
        })


class KPIsView(APIView):
    """Advanced KPIs with PostgreSQL optimizations"""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        # % de projets terminés
        total_projects = Project.objects.count()
        completed_projects = Project.objects.filter(state=Project.STATE_COMPLETED).count()
        completion_rate = (completed_projects / total_projects * 100) if total_projects > 0 else 0
        
        # % de projets en retard (date_end dépassée et state != completed)
        overdue_projects = Project.objects.filter(
            date_end__lt=timezone.now().date(),
            state__in=[Project.STATE_ACTIVE, Project.STATE_ON_HOLD]
        ).count()
        overdue_rate = (overdue_projects / total_projects * 100) if total_projects > 0 else 0
        
        # Avancement global du chantier (moyenne des progress)
        avg_progress = Project.objects.filter(
            state=Project.STATE_ACTIVE
        ).aggregate(avg=Avg('progress'))['avg'] or 0
        
        # Total des paiements reçus
        total_payments = Payment.objects.filter(status=Payment.STATUS_PAID).aggregate(
            total=Sum('amount')
        )['total'] or 0
        
        # Top 5 matériaux consommés (validés)
        top_materials = ProjectMaterial.objects.filter(
            validated_by_client=True
        ).values(
            'material__name',
            'material__category__name'
        ).annotate(
            count=Count('id')
        ).order_by('-count')[:5]
        
        # Activité commerciale (projets assignés par commercial)
        commercial_activity = User.objects.filter(
            role=User.ROLE_COMMERCIAL
        ).annotate(
            projects_count=Count('commercial_projects'),
            active_projects=Count('commercial_projects', filter=Q(commercial_projects__state=Project.STATE_ACTIVE))
        ).values('id', 'username', 'projects_count', 'active_projects')[:10]
        
        # Notifications critiques (non lues)
        from apps.notifications.models import Notification
        critical_notifications = Notification.objects.filter(
            read=False,
            type__in=['payment_reminder', 'project_update']
        ).count()
        
        # Temps moyen d'une phase (en jours)
        avg_phase_duration = Phase.objects.filter(
            end_date__isnull=False,
            start_date__isnull=False
        ).annotate(
            duration=F('end_date') - F('start_date')
        ).aggregate(
            avg_days=Avg('duration')
        )['avg_days']
        
        # Chargement des équipes (tâches par phase)
        team_load = Phase.objects.annotate(
            tasks_count=Count('tasks'),
            completed_tasks=Count('tasks', filter=Q(tasks__state=Task.STATE_DONE))
        ).values('id', 'name', 'tasks_count', 'completed_tasks')[:20]
        
        return Response({
            'completion_rate': round(completion_rate, 2),
            'overdue_rate': round(overdue_rate, 2),
            'avg_progress': round(float(avg_progress), 2),
            'total_payments': float(total_payments),
            'top_materials': list(top_materials),
            'commercial_activity': list(commercial_activity),
            'critical_notifications': critical_notifications,
            'avg_phase_duration_days': avg_phase_duration.days if avg_phase_duration else 0,
            'team_load': list(team_load),
        })


class CommercialsOverviewView(APIView):
    """Liste des commerciaux avec leurs statistiques"""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        commercials = User.objects.filter(role=User.ROLE_COMMERCIAL).annotate(
            clients_count=Count('clients', distinct=True),
            projects_count=Count('commercial_projects', distinct=True),
            active_projects_count=Count(
                'commercial_projects',
                filter=Q(commercial_projects__state=Project.STATE_ACTIVE),
                distinct=True
            ),
            total_deposits=Sum(
                'commercial_projects__payments__amount',
                filter=Q(commercial_projects__payments__status=Payment.STATUS_PAID),
                distinct=True
            )
        ).order_by('-total_deposits')
        
        commercials_data = []
        for commercial in commercials:
            # Calculer la progression (comparaison avec le mois précédent)
            # Pour simplifier, on utilise une progression basée sur les projets actifs
            previous_month_projects = Project.objects.filter(
                commercial=commercial,
                state=Project.STATE_ACTIVE,
                created_at__lt=timezone.now() - timedelta(days=30)
            ).count()
            current_projects = commercial.active_projects_count or 0
            progression = 0
            if previous_month_projects > 0:
                progression = ((current_projects - previous_month_projects) / previous_month_projects) * 100
            elif current_projects > 0:
                progression = 100
            
            commercials_data.append({
                'id': commercial.id,
                'username': commercial.username,
                'first_name': commercial.first_name,
                'last_name': commercial.last_name,
                'full_name': commercial.full_name,
                'email': commercial.email,
                'clients_count': commercial.clients_count or 0,
                'projects_count': commercial.projects_count or 0,
                'active_projects_count': commercial.active_projects_count or 0,
                'total_deposits': float(commercial.total_deposits or 0),
                'progression': round(progression, 1),
                'is_active': commercial.is_active,
            })
        
        return Response(commercials_data)


class RecentActivityView(APIView):
    """Activité récente de la plateforme"""
    permission_classes = [IsAuthenticated, IsAdminUser]
    
    def get(self, request):
        activities = []
        
        # Projets créés récemment (7 derniers jours)
        recent_projects = Project.objects.filter(
            created_at__gte=timezone.now() - timedelta(days=7)
        ).select_related('client', 'commercial').order_by('-created_at')[:10]
        
        for project in recent_projects:
            activities.append({
                'type': 'project_created',
                'title': 'Nouveau projet créé',
                'description': project.name,
                'user': project.client.full_name if project.client else 'N/A',
                'timestamp': project.created_at,
                'icon': 'folder_outlined',
                'color': 'accent',
            })
        
        # Utilisateurs créés récemment (7 derniers jours)
        recent_users = User.objects.filter(
            date_joined__gte=timezone.now() - timedelta(days=7)
        ).exclude(role=User.ROLE_ADMIN).order_by('-date_joined')[:10]
        
        for user in recent_users:
            role_display = user.get_role_display()
            activities.append({
                'type': 'user_created',
                'title': f'Nouvel utilisateur créé',
                'description': f'{role_display} - {user.full_name}',
                'user': user.full_name,
                'timestamp': user.date_joined,
                'icon': 'person_add_outlined',
                'color': 'success',
            })
        
        # Paiements récents (7 derniers jours)
        recent_payments = Payment.objects.filter(
            paid_at__gte=timezone.now() - timedelta(days=7),
            status=Payment.STATUS_PAID
        ).select_related('project', 'project__client').order_by('-paid_at')[:10]
        
        for payment in recent_payments:
            activities.append({
                'type': 'payment_received',
                'title': 'Paiement reçu',
                'description': f'{payment.project.name if payment.project else "Paiement"} - {payment.amount} FCFA',
                'user': payment.project.client.full_name if payment.project and payment.project.client else 'N/A',
                'timestamp': payment.paid_at,
                'icon': 'account_balance_wallet',
                'color': 'success',
            })
        
        # Trier toutes les activités par timestamp décroissant
        activities.sort(key=lambda x: x['timestamp'], reverse=True)
        
        # Limiter à 20 activités les plus récentes
        activities = activities[:20]
        
        # Formater les timestamps pour le frontend
        for activity in activities:
            activity['timestamp'] = activity['timestamp'].isoformat() if activity['timestamp'] else None
            # Ajouter un format relatif (Aujourd'hui, Hier, etc.)
            if activity['timestamp']:
                activity_time = timezone.datetime.fromisoformat(activity['timestamp'].replace('Z', '+00:00'))
                if isinstance(activity_time, str):
                    activity_time = timezone.datetime.fromisoformat(activity['timestamp'].replace('Z', '+00:00'))
                now = timezone.now()
                diff = now - activity_time
                if diff.days == 0:
                    activity['relative_time'] = 'Aujourd\'hui'
                elif diff.days == 1:
                    activity['relative_time'] = 'Hier'
                elif diff.days < 7:
                    activity['relative_time'] = f'Il y a {diff.days} jours'
                else:
                    activity['relative_time'] = activity_time.strftime('%d/%m/%Y')
            else:
                activity['relative_time'] = 'N/A'
        
        return Response(activities)

