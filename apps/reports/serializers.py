"""
Report serializers
"""
from rest_framework import serializers
from apps.reports.models import Report, ReportFile
from apps.users.serializers import UserSerializer


class ReportFileSerializer(serializers.ModelSerializer):
    file_url = serializers.SerializerMethodField()
    
    class Meta:
        model = ReportFile
        fields = ['id', 'file', 'file_url', 'file_type', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def get_file_url(self, obj):
        if obj.file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.file.url)
        return None


class ReportSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    files = ReportFileSerializer(many=True, read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    
    class Meta:
        model = Report
        fields = ['id', 'project', 'project_name', 'comment', 'files', 'created_by', 'created_at']
        read_only_fields = ['id', 'created_by', 'created_at']
    
    def create(self, validated_data):
        """
        Crée un rapport avec les fichiers associés.
        Les fichiers peuvent être des images, documents ou PDF.
        """
        files_data = self.context['request'].FILES.getlist('files')
        report = Report.objects.create(**validated_data)
        
        for file_data in files_data:
            # Déterminer le type de fichier
            file_name = file_data.name.lower()
            if file_name.endswith('.pdf'):
                file_type = ReportFile.FILE_TYPE_PDF
            elif file_name.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                file_type = ReportFile.FILE_TYPE_IMAGE
            elif file_name.endswith(('.mp4', '.avi', '.mov', '.mkv')):
                file_type = ReportFile.FILE_TYPE_VIDEO
            else:
                file_type = ReportFile.FILE_TYPE_DOCUMENT
            
            ReportFile.objects.create(
                report=report,
                file=file_data,
                file_type=file_type
            )
        
        return report

