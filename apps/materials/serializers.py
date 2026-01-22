"""
Material serializers
"""
from rest_framework import serializers
from apps.materials.models import MaterialCategory, MaterialLocation, Material, ProjectMaterial


class MaterialSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    location_name = serializers.CharField(source='location.name', read_only=True)
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Material
        fields = ['id', 'category', 'category_name', 'location', 'location_name',
                  'name', 'price', 'image', 'image_url', 'available', 'created_at']
        read_only_fields = ['id', 'created_at']
    
    def get_image_url(self, obj):
        if obj.image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
        return None


class ProjectMaterialSerializer(serializers.ModelSerializer):
    material = MaterialSerializer(read_only=True)
    material_id = serializers.IntegerField(write_only=True)
    
    class Meta:
        model = ProjectMaterial
        fields = ['id', 'project', 'material', 'material_id', 'validated_by_client',
                  'validated_at', 'proposed_by_commercial', 'proposed_at', 'created_at']
        read_only_fields = ['id', 'created_at']


class MaterialLocationSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    materials_count = serializers.IntegerField(source='materials.count', read_only=True)
    
    class Meta:
        model = MaterialLocation
        fields = ['id', 'category', 'category_name', 'name', 'materials_count', 'created_at']
        read_only_fields = ['id', 'created_at']


class MaterialCategorySerializer(serializers.ModelSerializer):
    locations = MaterialLocationSerializer(many=True, read_only=True)
    materials_count = serializers.IntegerField(source='materials.count', read_only=True)
    
    class Meta:
        model = MaterialCategory
        fields = ['id', 'name', 'locations', 'materials_count', 'created_at']
        read_only_fields = ['id', 'created_at']

