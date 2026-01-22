# Script de Test d'Envoi d'Email de Facture

Ce script permet de tester l'envoi d'email de facture après un paiement.

## Utilisation

### 1. Tester avec un paiement existant

```bash
# Utiliser le dernier paiement payé
python manage.py test_email_invoice

# Utiliser un paiement spécifique
python manage.py test_email_invoice --payment-id 17

# Envoyer à un email de test différent
python manage.py test_email_invoice --payment-id 17 --email votre-email@example.com
```

### 2. Créer un paiement de test

```bash
# Créer automatiquement un paiement de test si aucun n'existe
python manage.py test_email_invoice --create-test
```

## Ce que fait le script

1. ✅ Trouve ou crée un paiement
2. ✅ Vérifie que le paiement est marqué comme payé
3. ✅ Génère le PDF de la facture si nécessaire
4. ✅ Vérifie que le client a un email
5. ✅ Envoie l'email avec le PDF en pièce jointe
6. ✅ Affiche les résultats et les erreurs éventuelles

## Vérification

Après l'exécution du script :
- Vérifiez votre boîte de réception
- Vérifiez aussi les spams/courrier indésirable
- Consultez les logs Django pour plus de détails

## Dépannage

Si l'email n'est pas reçu :
1. Vérifiez les logs Django (`backend/logs/django.log`)
2. Vérifiez que la configuration SMTP est correcte dans `backend/config/settings/base.py`
3. Vérifiez que le compte Gmail `djangotest831@gmail.com` est actif
4. Vérifiez que le mot de passe d'application est correct : `vmug qbxs ixrz zfjp`
