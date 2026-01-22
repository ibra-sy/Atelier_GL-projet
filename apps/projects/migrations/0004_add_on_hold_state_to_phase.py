# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('projects', '0003_add_current_phase_to_project'),
    ]

    operations = [
        migrations.AlterField(
            model_name='phase',
            name='state',
            field=models.CharField(
                choices=[
                    ('pending', 'En attente'),
                    ('in_progress', 'En cours'),
                    ('on_hold', 'En attente de paiement'),
                    ('completed', 'Terminé'),
                ],
                default='pending',
                max_length=20
            ),
        ),
    ]
