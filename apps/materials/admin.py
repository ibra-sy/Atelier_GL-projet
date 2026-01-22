"""
Materials admin
"""
from django.contrib import admin
from apps.materials.models import MaterialCategory, MaterialLocation, Material


@admin.register(MaterialCategory)
class MaterialCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at']


@admin.register(MaterialLocation)
class MaterialLocationAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'created_at']
    list_filter = ['category']


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'location', 'price', 'available']
    list_filter = ['category', 'location', 'available']
    search_fields = ['name']

