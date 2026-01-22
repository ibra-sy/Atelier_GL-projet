"""
Payment models
"""
import os
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from reportlab.lib.pagesizes import letter, A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
import logging

logger = logging.getLogger(__name__)


class Payment(models.Model):
    """Payment model"""
    
    STATUS_PENDING = 'pending'
    STATUS_PAID = 'paid'
    STATUS_FAILED = 'failed'
    STATUS_CANCELLED = 'cancelled'
    
    STATUS_CHOICES = [
        (STATUS_PENDING, 'En attente'),
        (STATUS_PAID, 'Payé'),
        (STATUS_FAILED, 'Échoué'),
        (STATUS_CANCELLED, 'Annulé'),
    ]
    
    METHOD_CARD = 'card'
    METHOD_TRANSFER = 'transfer'
    METHOD_MOBILE_MONEY = 'mobile_money'
    
    METHOD_CHOICES = [
        (METHOD_CARD, 'Carte bancaire'),
        (METHOD_TRANSFER, 'Virement bancaire'),
        (METHOD_MOBILE_MONEY, 'Mobile Money'),
    ]
    
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='payments')
    phase = models.ForeignKey('projects.Phase', on_delete=models.SET_NULL, null=True, blank=True)
    materials = models.ManyToManyField('materials.ProjectMaterial', blank=True, related_name='payments')
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    description = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, blank=True)
    invoice_file = models.FileField(upload_to='invoices/', blank=True, null=True)
    due_date = models.DateField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'payments'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['project']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"{self.project.name} - {self.amount} FCFA"
    
    def generate_invoice(self):
        """
        Génère une facture PDF professionnelle avec les couleurs de l'application.
        Utilise ReportLab avec un design moderne et coloré.
        """
        if self.invoice_file and os.path.exists(self.invoice_file.path):
            return self.invoice_file.path
        
        filename = f"invoice_{self.id}_{self.created_at.strftime('%Y%m%d')}.pdf"
        filepath = os.path.join(settings.MEDIA_ROOT, 'invoices', filename)
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        # Couleurs de l'application (converties de hex à RGB)
        # Primary: #6366F1 (Indigo)
        PRIMARY_COLOR = colors.HexColor('#6366F1')
        PRIMARY_DARK = colors.HexColor('#4F46E5')
        # Accent: #10B981 (Emerald)
        ACCENT_COLOR = colors.HexColor('#10B981')
        # Success: #10B981 (Green)
        SUCCESS_COLOR = colors.HexColor('#10B981')
        # Text colors
        TEXT_DARK = colors.HexColor('#0F172A')
        TEXT_SECONDARY = colors.HexColor('#64748B')
        # Background
        BG_LIGHT = colors.HexColor('#F8FAFC')
        
        # Créer le document PDF
        doc = SimpleDocTemplate(filepath, pagesize=A4,
                               rightMargin=72, leftMargin=72,
                               topMargin=72, bottomMargin=72)
        
        # Styles
        styles = getSampleStyleSheet()
        
        # Style personnalisé pour le titre principal
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=28,
            textColor=PRIMARY_COLOR,
            spaceAfter=30,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
        )
        
        # Style pour les sous-titres
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=PRIMARY_DARK,
            spaceAfter=12,
            spaceBefore=20,
            fontName='Helvetica-Bold',
        )
        
        # Style pour le texte normal
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontSize=10,
            textColor=TEXT_DARK,
            spaceAfter=10,
            leading=14,
        )
        
        # Style pour les informations secondaires
        secondary_style = ParagraphStyle(
            'CustomSecondary',
            parent=styles['Normal'],
            fontSize=9,
            textColor=TEXT_SECONDARY,
            spaceAfter=8,
        )
        
        # Style pour le statut payé
        paid_style = ParagraphStyle(
            'PaidStyle',
            parent=styles['Normal'],
            fontSize=14,
            textColor=SUCCESS_COLOR,
            fontName='Helvetica-Bold',
            spaceAfter=20,
        )
        
        # Contenu du PDF
        story = []
        
        # En-tête avec couleur de fond
        header_data = [
            [Paragraph("<b>ITALIA CONSTRUCTION</b>", title_style)],
            [Paragraph("Gestion de Projets de Construction", secondary_style)],
            [Paragraph("Email: contact@italia-construction.com | Tél: +225 XX XX XX XX XX", secondary_style)],
        ]
        header_table = Table(header_data, colWidths=[doc.width])
        header_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), PRIMARY_COLOR),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), TA_CENTER),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 20),
            ('RIGHTPADDING', (0, 0), (-1, -1), 20),
            ('TOPPADDING', (0, 0), (-1, -1), 15),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 15),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Titre FACTURE
        story.append(Paragraph("FACTURE", ParagraphStyle(
            'InvoiceTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=PRIMARY_COLOR,
            alignment=TA_CENTER,
            spaceAfter=30,
            fontName='Helvetica-Bold',
        )))
        
        # Informations de la facture
        invoice_info = [
            [Paragraph(f"<b>Facture N°:</b> INV-{self.id:05d}", normal_style),
             Paragraph(f"<b>Date d'émission:</b> {self.created_at.strftime('%d/%m/%Y à %H:%M')}", normal_style)],
        ]
        if self.paid_at:
            invoice_info.append([
                Paragraph(f"<b>Date de paiement:</b> {self.paid_at.strftime('%d/%m/%Y à %H:%M')}", normal_style),
                Paragraph("", normal_style)
            ])
        
        invoice_info_table = Table(invoice_info, colWidths=[doc.width/2, doc.width/2])
        invoice_info_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), TA_LEFT),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))
        story.append(invoice_info_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Informations Client
        client = self.project.client
        client_display_name = (
            getattr(client, "get_full_name", lambda: "")()
            or getattr(client, "full_name", "")
            or getattr(client, "username", "")
        )
        client_info = [
            [Paragraph("<b>Informations Client</b>", heading_style)],
            [Paragraph(f"<b>Nom:</b> {client_display_name}", normal_style)],
        ]
        if hasattr(client, 'email') and client.email:
            client_info.append([Paragraph(f"<b>Email:</b> {client.email}", normal_style)])
        if hasattr(client, 'phone') and client.phone:
            client_info.append([Paragraph(f"<b>Téléphone:</b> {client.phone}", normal_style)])
        
        client_table = Table(client_info, colWidths=[doc.width])
        client_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), BG_LIGHT),
            ('ALIGN', (0, 0), (-1, -1), TA_LEFT),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 15),
            ('RIGHTPADDING', (0, 0), (-1, -1), 15),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ]))
        story.append(client_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Informations Projet
        project_info = [
            [Paragraph("<b>Informations Projet</b>", heading_style)],
            [Paragraph(f"<b>Projet:</b> {self.project.name}", normal_style)],
        ]
        if self.phase:
            project_info.append([Paragraph(f"<b>Phase:</b> {self.phase.name}", normal_style)])
        else:
            # Vérifier si c'est un paiement de matériaux (si la table existe)
            try:
                if self.materials.exists():
                    materials_count = self.materials.count()
                    project_info.append([Paragraph(f"<b>Type:</b> Paiement de matériaux ({materials_count} article{'s' if materials_count > 1 else ''})", normal_style)])
            except Exception:
                # Si la table n'existe pas, ne rien ajouter
                pass
        
        project_table = Table(project_info, colWidths=[doc.width])
        project_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), BG_LIGHT),
            ('ALIGN', (0, 0), (-1, -1), TA_LEFT),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 15),
            ('RIGHTPADDING', (0, 0), (-1, -1), 15),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ]))
        story.append(project_table)
        story.append(Spacer(1, 0.3*inch))
        
        # Tableau des détails du paiement
        amount_str = f"{float(self.amount):,.0f} FCFA".replace(',', ' ')
        
        # Si c'est un paiement de matériaux, afficher la liste des matériaux
        # Vérifier si la relation materials existe (table payments_materials)
        try:
            has_materials = self.materials.exists()
        except Exception:
            # Si la table n'existe pas encore, traiter comme un paiement de phase
            has_materials = False
        
        if has_materials:
            payment_data = [
                [Paragraph("<b>Description</b>", ParagraphStyle('TableHeader', parent=normal_style, fontName='Helvetica-Bold')),
                 Paragraph("<b>Montant</b>", ParagraphStyle('TableHeader', parent=normal_style, fontName='Helvetica-Bold'))],
            ]
            # Ajouter chaque matériau
            for pm in self.materials.select_related('material', 'material__category', 'material__location').all():
                material = pm.material
                material_desc = f"{material.category.name} - {material.location.name} - {material.name}"
                payment_data.append([
                    Paragraph(material_desc, normal_style),
                    Paragraph(material.price, ParagraphStyle('TableAmount', parent=normal_style)),
                ])
            # Ajouter le total
            payment_data.append([
                Paragraph("<b>TOTAL</b>", ParagraphStyle('TableTotal', parent=normal_style, fontName='Helvetica-Bold')),
                Paragraph(amount_str, ParagraphStyle('TableAmount', parent=normal_style, fontName='Helvetica-Bold', textColor=PRIMARY_COLOR)),
            ])
        else:
            # Paiement de phase (comportement normal)
            payment_data = [
                [Paragraph("<b>Description</b>", ParagraphStyle('TableHeader', parent=normal_style, fontName='Helvetica-Bold')),
                 Paragraph("<b>Montant</b>", ParagraphStyle('TableHeader', parent=normal_style, fontName='Helvetica-Bold'))],
                [Paragraph(self.description, normal_style),
                 Paragraph(amount_str, ParagraphStyle('TableAmount', parent=normal_style, fontName='Helvetica-Bold'))],
            ]
        
        payment_table = Table(payment_data, colWidths=[doc.width*0.7, doc.width*0.3])
        payment_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), PRIMARY_COLOR),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (0, -1), TA_LEFT),
            ('ALIGN', (1, 0), (1, -1), TA_RIGHT),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            ('LEFTPADDING', (0, 0), (-1, -1), 15),
            ('RIGHTPADDING', (0, 0), (-1, -1), 15),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
        ]))
        story.append(payment_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Total
        total_data = [
            [Paragraph("<b>TOTAL</b>", ParagraphStyle('TotalLabel', parent=normal_style, fontName='Helvetica-Bold', fontSize=12)),
             Paragraph(f"<b>{amount_str}</b>", ParagraphStyle('TotalAmount', parent=normal_style, fontName='Helvetica-Bold', fontSize=12, textColor=PRIMARY_COLOR))],
        ]
        total_table = Table(total_data, colWidths=[doc.width*0.7, doc.width*0.3])
        total_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, 0), TA_LEFT),
            ('ALIGN', (1, 0), (1, 0), TA_RIGHT),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 15),
            ('RIGHTPADDING', (0, 0), (-1, -1), 15),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LINEABOVE', (0, 0), (-1, 0), 2, PRIMARY_COLOR),
        ]))
        story.append(total_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Méthode de paiement
        if self.method:
            story.append(Paragraph(f"<b>Méthode de paiement:</b> {self.get_method_display()}", normal_style))
            story.append(Spacer(1, 0.1*inch))
        
        # Statut
        if self.status == self.STATUS_PAID:
            story.append(Paragraph("✓ <b>PAYÉ</b>", paid_style))
            story.append(Spacer(1, 0.2*inch))
        
        # Pied de page
        story.append(Spacer(1, 0.3*inch))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=8,
            textColor=TEXT_SECONDARY,
            alignment=TA_CENTER,
            spaceBefore=20,
        )
        story.append(Paragraph("<b>Merci pour votre confiance!</b>", footer_style))
        story.append(Paragraph("Cette facture est générée automatiquement par le système de gestion.", footer_style))
        
        # Construire le PDF (avec fallback simple en cas d'erreur de mise en page)
        try:
            doc.build(story)
        except Exception as e:
            logger.error(
                f"[INVOICE] Erreur lors de la génération avancée du PDF: {e}. "
                f"Utilisation d'un layout simplifié.",
                exc_info=True,
            )
            # Fallback très simple pour garantir qu'un PDF est toujours généré
            from reportlab.pdfgen import canvas as rl_canvas

            c = rl_canvas.Canvas(filepath, pagesize=A4)
            c.setFont("Helvetica-Bold", 20)
            c.drawString(72, 800, "FACTURE")

            c.setFont("Helvetica", 12)
            c.drawString(72, 770, f"Facture N° INV-{self.id:05d}")
            c.drawString(72, 750, f"Projet : {self.project.name}")
            if self.phase:
                c.drawString(72, 730, f"Phase : {self.phase.name}")

            client = self.project.client
            client_display_name = (
                getattr(client, "get_full_name", lambda: "")()
                or getattr(client, "full_name", "")
                or getattr(client, "username", "")
            )
            c.drawString(72, 710, f"Client : {client_display_name}")
            if getattr(client, "email", None):
                c.drawString(72, 690, f"Email : {client.email}")

            amount_str = f"{float(self.amount):,.0f} FCFA".replace(",", " ")
            c.drawString(72, 660, f"Montant : {amount_str}")

            c.setFont("Helvetica", 10)
            c.drawString(72, 620, "Merci pour votre paiement et votre confiance.")
            c.drawString(72, 605, "Cette facture a été générée automatiquement par Italia Construction.")

            c.showPage()
            c.save()

        # Sauvegarder le chemin du fichier
        self.invoice_file.name = f'invoices/{filename}'
        self.save()
        
        return filepath
    
    def send_invoice_email(self):
        """
        Envoie la facture PDF par email au client avec un message de remerciement.
        """
        # S'assurer que le PDF existe
        if not self.invoice_file:
            logger.warning(f"[EMAIL] Aucun fichier de facture enregistré pour le paiement {self.id}, génération...")
            try:
                self.generate_invoice()
                self.refresh_from_db()  # Recharger depuis la DB pour avoir le chemin du fichier
            except Exception as e:
                logger.error(f"[EMAIL] Erreur lors de la génération de la facture: {e}", exc_info=True)
                return False
        
        # Vérifier que le fichier existe physiquement
        if not os.path.exists(self.invoice_file.path):
            logger.warning(f"[EMAIL] Fichier de facture non trouvé à {self.invoice_file.path}, régénération...")
            try:
                self.generate_invoice()
                self.refresh_from_db()
            except Exception as e:
                logger.error(f"[EMAIL] Erreur lors de la régénération de la facture: {e}", exc_info=True)
                return False
        
        # Récupérer l'email du client
        client = self.project.client
        if not client or not client.email:
            logger.warning(f"[EMAIL] Aucun email trouvé pour le client (ID: {self.project.client_id if self.project else None}, Username: {client.username if client else None})")
            return False
        
        logger.info(f"[EMAIL] ✅ Email du client trouvé: {client.email} pour le paiement {self.id}")

        # Récupérer un nom lisible pour le client, en évitant d'appeler une méthode inexistante
        client_display_name = (
            getattr(client, "get_full_name", lambda: "")()  # Si la méthode existe
            or getattr(client, "full_name", "")             # Si c'est un champ
            or getattr(client, "username", "")              # Fallback
        )
        
        try:
            # Préparer le contexte pour le template email
            context = {
                'client_name': client_display_name,
                'project_name': self.project.name,
                'phase_name': self.phase.name if self.phase else None,
                'amount': f"{float(self.amount):,.0f}".replace(',', ' '),
                'payment_date': self.paid_at.strftime('%d/%m/%Y à %H:%M') if self.paid_at else self.created_at.strftime('%d/%m/%Y à %H:%M'),
                'invoice_number': f"INV-{self.id:05d}",
                'payment_method': self.get_method_display() if self.method else 'Non spécifié',
            }
            
            # Rendre le template HTML
            try:
                html_content = render_to_string('payments/invoice_email.html', context)
                logger.info(f"[EMAIL] ✅ Template HTML rendu avec succès ({len(html_content)} caractères)")
            except Exception as template_error:
                logger.error(f"[EMAIL] ❌ Erreur lors du rendu du template: {template_error}", exc_info=True)
                # Utiliser un template HTML simple en fallback
                html_content = f"""
                <!DOCTYPE html>
                <html lang="fr">
                <head>
                    <meta charset="UTF-8">
                    <style>
                        body {{ font-family: Arial, sans-serif; padding: 20px; background-color: #F8FAFC; }}
                        .container {{ max-width: 600px; margin: 0 auto; background-color: #FFFFFF; padding: 30px; border-radius: 8px; }}
                        h1 {{ color: #6366F1; text-align: center; }}
                        h2 {{ color: #6366F1; }}
                        .amount {{ color: #10B981; font-size: 24px; font-weight: bold; }}
                    </style>
                </head>
                <body>
                    <div class="container">
                        <h1>ITALIA CONSTRUCTION</h1>
                        <h2>Facture {context['invoice_number']}</h2>
                        <p>Bonjour {context['client_name']},</p>
                        <p>Merci pour votre paiement de <span class="amount">{context['amount']} FCFA</span> pour le projet "<strong>{context['project_name']}</strong>".</p>
                        <p>Votre facture est jointe à cet email.</p>
                        <p style="margin-top: 30px;">Cordialement,<br><strong>L'équipe Italia Construction</strong></p>
                    </div>
                </body>
                </html>
                """
                logger.info(f"[EMAIL] ✅ Template HTML de fallback utilisé ({len(html_content)} caractères)")
            
            # Créer l'email
            subject = f'Facture #{context["invoice_number"]} - {self.project.name}'
            from_email = settings.DEFAULT_FROM_EMAIL
            to_email = [client.email]
            
            logger.info(f"[EMAIL] Création de l'email: De={from_email}, À={to_email}, Sujet={subject}")
            
            # Créer le message avec HTML et texte alternatif
            email = EmailMultiAlternatives(
                subject=subject,
                body=f"""
Bonjour {context['client_name']},

Merci pour votre paiement de {context['amount']} FCFA pour le projet "{context['project_name']}".

Votre facture est jointe à cet email.

Cordialement,
L'équipe Italia Construction
                """.strip(),
                from_email=from_email,
                to=to_email,
            )
            
            # Ajouter le contenu HTML
            email.attach_alternative(html_content, "text/html")
            
            # Attacher le PDF
            pdf_path = self.invoice_file.path
            logger.info(f"[EMAIL] 📎 Attachement du PDF depuis: {pdf_path}")
            
            if not os.path.exists(pdf_path):
                logger.error(f"[EMAIL] ❌ Le fichier PDF n'existe pas à {pdf_path}")
                # Essayer de régénérer le PDF
                try:
                    logger.info(f"[EMAIL] Tentative de régénération du PDF...")
                    self.generate_invoice()
                    self.refresh_from_db()
                    pdf_path = self.invoice_file.path
                    if not os.path.exists(pdf_path):
                        logger.error(f"[EMAIL] ❌ Impossible de générer le PDF à {pdf_path}")
                        return False
                    logger.info(f"[EMAIL] ✅ PDF régénéré avec succès à {pdf_path}")
                except Exception as pdf_error:
                    logger.error(f"[EMAIL] ❌ Erreur lors de la régénération du PDF: {pdf_error}", exc_info=True)
                    return False
            
            with open(pdf_path, 'rb') as pdf_file:
                pdf_content = pdf_file.read()
                logger.info(f"[EMAIL] ✅ PDF lu avec succès ({len(pdf_content)} bytes)")
                email.attach(
                    filename=f'facture_{self.id}_{self.created_at.strftime("%Y%m%d")}.pdf',
                    content=pdf_content,
                    mimetype='application/pdf'
                )
                logger.info(f"[EMAIL] ✅ PDF attaché à l'email")
            
            # Vérifier la configuration SMTP
            logger.info(f"[EMAIL] Configuration SMTP: HOST={settings.EMAIL_HOST}, PORT={settings.EMAIL_PORT}, USER={settings.EMAIL_HOST_USER}")
            logger.info(f"[EMAIL] Envoi de l'email en cours...")
            
            # Envoyer l'email
            try:
                email.send()
                logger.info(f"[EMAIL] ✅ Facture envoyée avec succès à {client.email} pour le paiement {self.id}")
                return True
            except Exception as send_error:
                logger.error(f"[EMAIL] ❌ Erreur lors de l'envoi SMTP: {send_error}", exc_info=True)
                # Afficher plus de détails sur l'erreur
                if hasattr(send_error, 'smtp_code'):
                    logger.error(f"[EMAIL] Code SMTP: {send_error.smtp_code}")
                if hasattr(send_error, 'smtp_error'):
                    logger.error(f"[EMAIL] Erreur SMTP: {send_error.smtp_error}")
                raise
            
        except Exception as e:
            logger.error(f"[EMAIL] Erreur lors de l'envoi de l'email pour le paiement {self.id}: {e}", exc_info=True)
            return False


class PaymentTransaction(models.Model):
    """Payment transaction log for tracking payment attempts"""
    
    STATUS_PENDING = 'pending'
    STATUS_SUCCESS = 'success'
    STATUS_FAILED = 'failed'
    STATUS_CANCELLED = 'cancelled'
    
    STATUS_CHOICES = [
        (STATUS_PENDING, 'En attente'),
        (STATUS_SUCCESS, 'Succès'),
        (STATUS_FAILED, 'Échoué'),
        (STATUS_CANCELLED, 'Annulé'),
    ]
    
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='transactions')
    transaction_id = models.CharField(max_length=255, unique=True, db_index=True)
    provider = models.CharField(max_length=50)  # stripe, wave, orange_money, etc.
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    
    # Provider response
    provider_response = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    
    # Webhook data
    webhook_data = models.JSONField(default=dict, blank=True)
    webhook_signature = models.CharField(max_length=500, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'payment_transactions'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payment']),
            models.Index(fields=['transaction_id']),
            models.Index(fields=['status']),
            models.Index(fields=['provider']),
        ]
    
    def __str__(self):
        return f"{self.payment.project.name} - {self.transaction_id} - {self.get_status_display()}"

