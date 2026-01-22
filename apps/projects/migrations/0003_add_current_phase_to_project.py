# Generated manually

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('projects', '0002_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='project',
            name='current_phase',
            field=models.ForeignKey(
                blank=True,
                help_text='Phase actuelle du projet (en cours ou prochaine à traiter)',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='current_projects',
                to='projects.phase'
            ),
        ),
    ]
