# 📚 Documentation Complète du Backend BuildManager

## 🎯 Vue d'Ensemble

Le backend BuildManager est une **API REST Django** complète pour la gestion de projets de construction. Il utilise **Django REST Framework**, **PostgreSQL**, **Redis**, **Celery**, et **Channels (WebSocket)** pour fournir une API robuste et performante.

---

## 🏗️ Architecture Générale

### Structure des Applications Django

Le backend est organisé en **11 applications Django** distinctes :

1. **`apps.users`** - Gestion des utilisateurs et authentification
2. **`apps.auth`** - Endpoints d'authentification (login, register) avec rate limiting
3. **`apps.projects`** - Gestion des projets, phases, tâches et médias
4. **`apps.plans`** - Gestion des plans et documents
5. **`apps.materials`** - Gestion des matériaux (catégories, emplacements, matériaux)
6. **`apps.payments`** - Gestion des paiements, factures PDF et transactions
7. **`apps.messaging`** - Système de messagerie avec WebSocket
8. **`apps.notifications`** - Système de notifications en temps réel
9. **`apps.reports`** - Gestion des rapports de chantier
10. **`apps.dashboard`** - Statistiques, KPIs et analytics pour l'admin
11. **`apps.audit`** - Système de logging et audit complet de toutes les actions

### Technologies Utilisées

- **Django 4.2+** - Framework web Python
- **Django REST Framework** - API REST avec rate limiting
- **PostgreSQL** - Base de données relationnelle (optimisée avec index)
- **Redis** - Cache, rate limiting, broker Celery et WebSocket (avec fallback automatique)
- **Celery** - Tâches asynchrones (emails, PDF, rappels, nettoyage)
- **Channels** - WebSocket pour la messagerie en temps réel
- **JWT** - Authentification par tokens (rotation automatique)
- **ReportLab** - Génération de PDF (factures)
- **Cryptography** - Chiffrement des numéros de téléphone
- **drf-spectacular** - Documentation API automatique (Swagger/ReDoc)

---

## 📦 Applications Django Détaillées

### 1. 🧑‍💼 `apps.users` - Gestion des Utilisateurs

#### Modèle `User` (Custom User Model)

**Fichier** : `apps/users/models.py`

**Caractéristiques principales** :
- Hérite de `AbstractBaseUser` et `PermissionsMixin` (remplace le modèle User par défaut de Django)
- **Champs personnalisés** :
  - `username` : Nom d'utilisateur unique
  - `email` : Email unique
  - `first_name`, `last_name` : Prénom et nom
  - `phone` : Numéro de téléphone **chiffré** (utilise `encrypt_phone()`)
  - `avatar` : Image de profil
  - `role` : Rôle utilisateur (`client`, `commercial`, `admin`)
  - `commercial` : Relation ForeignKey vers un commercial (pour les clients)

**Méthodes personnalisées** :
- `full_name` : Propriété retournant le nom complet
- `decrypted_phone` : Propriété retournant le numéro de téléphone déchiffré
- `set_phone(phone_number)` : Méthode pour définir un numéro de téléphone chiffré
- `is_client()`, `is_commercial()`, `is_admin()` : Méthodes de vérification de rôle

**UserManager personnalisé** :
- Hérite de `BaseUserManager` (corrigé pour fonctionner avec `createsuperuser`)
- `create_user()` : Crée un utilisateur normal
- `create_superuser()` : Crée un superutilisateur avec `is_staff=True` et `is_superuser=True`

**Index de base de données** :
- Index sur `email` pour les recherches rapides
- Index sur `role` pour filtrer par rôle

**Table** : `users`

---

### 2. 🔐 `apps.auth` - Authentification

#### Endpoints (`apps/auth/views.py`)

**1. `POST /api/auth/login/`** :
- **Permission** : `AllowAny` (public)
- **Rate Limiting** : `5 tentatives/minute` (protection brute-force)
- **Fonctionnalité** : Authentification avec username/password
- **Retour** : JWT tokens (`access`, `refresh`) + données utilisateur
- **Erreurs** : 401 si identifiants invalides
- **Audit** : Logging automatique des connexions (réussies et échouées) avec IP et user agent

**2. `POST /api/auth/register/`** :
- **Permission** : `AllowAny` (public)
- **Rate Limiting** : `3 tentatives/heure` (protection contre spam)
- **Fonctionnalité** : Inscription d'un nouvel utilisateur
- **Retour** : JWT tokens + données utilisateur créé
- **Note** : Les nouveaux utilisateurs sont créés avec le rôle `client` par défaut
- **Audit** : Logging automatique de l'inscription

**3. `GET /api/auth/me/`** :
- **Permission** : `IsAuthenticated`
- **Fonctionnalité** : Récupère les informations de l'utilisateur connecté
- **Retour** : Données utilisateur complètes

**Sérialiseurs** (`apps/auth/serializers.py`) :
- `LoginSerializer` : Validation des données de connexion
- `RegisterSerializer` : Validation et création d'utilisateur
- `UserSerializer` : Sérialisation des données utilisateur

---

### 3. 🏗️ `apps.projects` - Gestion des Projets

#### Modèles

**1. `Project`** (`apps/projects/models.py`) :
- **Champs** :
  - `name` : Nom du projet
  - `description` : Description du projet
  - `client` : ForeignKey vers User (rôle client)
  - `commercial` : ForeignKey vers User (rôle commercial, nullable)
  - `budget` : Budget du projet (DecimalField)
  - `progress` : Pourcentage d'avancement (calculé automatiquement)
  - `date_start`, `date_end` : Dates de début et fin
  - `state` : État du projet (`draft`, `active`, `on_hold`, `completed`, `archived`)
  - `payment_schedule` : Fréquence de paiement (`monthly`, `quarterly`, `semiannual`)
  - `last_report` : Date du dernier rapport
- **Méthode `save()`** : Calcule automatiquement `progress` en fonction des phases
- **Table** : `projects`
- **Index** : Sur `client`, `commercial`, `state`

**2. `Phase`** :
- **Champs** :
  - `project` : ForeignKey vers Project
  - `name` : Nom de la phase
  - `description` : Description
  - `order` : Ordre d'affichage
  - `start_date`, `end_date` : Dates de début/fin
  - `state` : État (`pending`, `in_progress`, `completed`)
  - `percent_complete` : Pourcentage de complétion
- **Table** : `phases`
- **Contrainte unique** : `(project, order)` - Un ordre unique par projet

**3. `Task`** :
- **Champs** :
  - `phase` : ForeignKey vers Phase
  - `name` : Nom de la tâche
  - `description` : Description
  - `order` : Ordre d'affichage
  - `state` : État (`todo`, `in_progress`, `done`, `blocked`)
- **Table** : `tasks`

**4. `ProjectMedia`** :
- **Champs** :
  - `project` : ForeignKey vers Project
  - `phase` : ForeignKey vers Phase (nullable)
  - `file` : Fichier (image, vidéo, document)
  - `file_type` : Type de fichier (`image`, `video`, `document`)
  - `uploaded_by` : ForeignKey vers User
- **Table** : `project_media`
- **Upload** : Fichiers stockés dans `media/projects/media/`

#### Vues (`apps/projects/views.py`)

**1. `ProjectViewSet`** (CRUD complet) :
- **Permissions** : `IsAuthenticated`, `IsAdminOrProjectMember`
- **Filtrage** : Par `state`, `client`, `commercial`
- **Recherche** : Sur `name`, `description`
- **Queryset personnalisé** :
  - **Admin** : Voit tous les projets
  - **Commercial** : Voit seulement ses projets assignés
  - **Client** : Voit seulement ses propres projets
- **Méthode `get_serializer_context()`** : Passe la requête au sérialiseur pour générer les URLs absolues

**2. `PhaseListView`** :
- **Endpoint** : `GET /api/projects/:id/phases/`
- **Fonctionnalité** : Liste toutes les phases d'un projet
- **Permissions** : `IsAuthenticated`, `IsAdminOrProjectMember`

**3. `ProjectMediaView`** :
- **Endpoints** :
  - `GET /api/projects/:id/media/` : Liste les médias
  - `POST /api/projects/:id/media/` : Upload un média
- **Fonctionnalité** : Gestion des photos/vidéos/documents d'un projet
- **Permissions** : `IsAuthenticated`, `IsAdminOrProjectMember`
- **Auto-assignation** : `uploaded_by` est automatiquement défini à l'utilisateur connecté

**4. `ProjectMaterialsView`** :
- **Endpoint** : `GET /api/projects/:id/materials/`
- **Fonctionnalité** : Liste les matériaux sélectionnés pour un projet
- **Retour** : Liste des `ProjectMaterial` avec détails complets

**5. `ValidateMaterialsView`** :
- **Endpoint** : `POST /api/projects/:id/materials/validate/`
- **Permissions** : `IsAuthenticated`, `IsProjectClient` (client uniquement)
- **Fonctionnalité** : Valide les matériaux sélectionnés par le client
- **Body** : `{"materials": {"category": {"location": "material_id"}}}`
- **Action** : Marque `validated_by_client=True` et enregistre `validated_at`
- **Endpoint** : `GET /api/projects/:id/materials/validated/` : Récupère les matériaux validés

**6. `ProposeMaterialsView`** :
- **Endpoint** : `POST /api/projects/:id/materials/propose/`
- **Permissions** : `IsAuthenticated`, `IsProjectCommercial` (commercial uniquement)
- **Fonctionnalité** : Propose les matériaux validés par le client à l'entreprise
- **Action** : Marque `proposed_by_commercial=True` et enregistre `proposed_at` pour tous les matériaux validés

**7. `ProjectPaymentsView`** :
- **Endpoint** : `GET /api/projects/:id/payments/`
- **Fonctionnalité** : Liste tous les paiements d'un projet
- **Permissions** : `IsAuthenticated`, `IsAdminOrProjectMember`

**8. `ProjectReportsView`** :
- **Endpoints** :
  - `GET /api/projects/:id/reports/` : Liste les rapports
  - `POST /api/projects/:id/reports/` : Crée un rapport
- **Permissions** : `IsAuthenticated`, `IsProjectCommercial` (commercial uniquement)
- **Auto-assignation** : `created_by` est automatiquement défini

**9. `NextPaymentDateView`** :
- **Endpoint** : `GET /api/projects/:id/next-payment-date/`
- **Fonctionnalité** : Calcule la date du prochain paiement en fonction du `payment_schedule`
- **Logique** : Utilise `get_next_payment_date()` de `core/utils.py`
- **Retour** : `{"next_payment_date": "...", "last_payment_date": "..."}`

#### Permissions (`apps/projects/permissions.py`)

- **`IsProjectClient`** : Vérifie que l'utilisateur est le client du projet
- **`IsProjectCommercial`** : Vérifie que l'utilisateur est le commercial assigné
- **`IsAdminOrProjectMember`** : Vérifie que l'utilisateur est admin OU membre du projet (client ou commercial)

---

### 4. 📋 `apps.plans` - Gestion des Plans

#### Modèle `Plan` (`apps/plans/models.py`)

- **Champs** :
  - `title` : Titre du plan
  - `description` : Description
  - `file` : Fichier PDF/image du plan
  - `version` : Version du plan (ex: "1.0", "2.0")
  - `uploaded_by` : ForeignKey vers User
  - `published` : Boolean (les clients voient seulement les plans publiés)
  - `project` : ForeignKey vers Project (nullable)
- **Table** : `plans`
- **Upload** : Fichiers stockés dans `media/plans/`

#### Vues

- **ViewSet CRUD** : Création, lecture, mise à jour, suppression des plans
- **Filtrage** : Les clients voient seulement les plans `published=True`
- **Permissions** : Lecture pour tous les utilisateurs authentifiés, écriture pour commerciaux/admin

---

### 5. 🧱 `apps.materials` - Gestion des Matériaux

#### Modèles

**1. `MaterialCategory`** :
- **Champs** :
  - `name` : Nom de la catégorie (unique)
- **Table** : `material_categories`
- **Exemples** : "Carreaux", "Portes", "Fenêtres", "Peinture"

**2. `MaterialLocation`** :
- **Champs** :
  - `category` : ForeignKey vers MaterialCategory
  - `name` : Nom de l'emplacement
- **Table** : `material_locations`
- **Contrainte unique** : `(category, name)` - Un emplacement unique par catégorie
- **Exemples** : "Douche", "Salon", "Chambres", "Cuisine", "Extérieur"

**3. `Material`** :
- **Champs** :
  - `category` : ForeignKey vers MaterialCategory
  - `location` : ForeignKey vers MaterialLocation
  - `name` : Nom du matériau
  - `price` : Prix (CharField, ex: "16 375 FCFA/m²")
  - `image` : Image du matériau
  - `available` : Boolean (disponibilité)
- **Table** : `materials`
- **Index** : Sur `category`, `available`
- **Upload** : Images stockées dans `media/materials/`

**4. `ProjectMaterial`** :
- **Champs** :
  - `project` : ForeignKey vers Project
  - `material` : ForeignKey vers Material
  - `validated_by_client` : Boolean (matériau validé par le client)
  - `validated_at` : DateTime (date de validation)
  - `proposed_by_commercial` : Boolean (matériau proposé à l'entreprise)
  - `proposed_at` : DateTime (date de proposition)
- **Table** : `project_materials`
- **Contrainte unique** : `(project, material)` - Un matériau unique par projet
- **Workflow** :
  1. Client sélectionne un matériau → `ProjectMaterial` créé
  2. Client valide → `validated_by_client=True`, `validated_at` défini
  3. Commercial propose → `proposed_by_commercial=True`, `proposed_at` défini

#### Vues (`apps/materials/views.py`)

**1. `MaterialCategoryViewSet`** :
- **CRUD complet** pour les catégories
- **Permissions** : Admin uniquement
- **Endpoints** : `/api/materials/categories/`

**2. `MaterialLocationViewSet`** :
- **CRUD complet** pour les emplacements
- **Permissions** : Admin uniquement
- **Filtrage** : Par `category`
- **Endpoints** : `/api/materials/locations/`

**3. `MaterialViewSet`** :
- **CRUD complet** pour les matériaux
- **Permissions** :
  - **Lecture** : Tous les utilisateurs authentifiés
  - **Écriture** : Admin uniquement
- **Filtrage** : Par `category`, `location`, `available`
- **Recherche** : Sur `name`
- **Action personnalisée** : `PATCH /api/materials/:id/toggle/` - Active/désactive un matériau
- **Endpoints** : `/api/materials/`

---

### 6. 💳 `apps.payments` - Gestion des Paiements

#### Modèle `Payment` (`apps/payments/models.py`)

- **Champs** :
  - `project` : ForeignKey vers Project
  - `phase` : ForeignKey vers Phase (nullable)
  - `amount` : Montant (DecimalField)
  - `description` : Description du paiement
  - `status` : Statut (`pending`, `paid`, `failed`, `cancelled`)
  - `method` : Méthode de paiement (`card`, `transfer`, `mobile_money`)
  - `invoice_file` : Fichier PDF de la facture
  - `due_date` : Date d'échéance
  - `paid_at` : DateTime de paiement
- **Table** : `payments`
- **Index** : Sur `project`, `status`

**Méthode `generate_invoice()`** :
- **Fonctionnalité** : Génère un PDF de facture avec ReportLab
- **Contenu** :
  - En-tête : "ITALIA CONSTRUCTION"
  - Numéro de facture, date, projet, client
  - Détails du paiement (description, montant, méthode)
- **Stockage** : Fichier sauvegardé dans `media/invoices/invoice_{id}.pdf`
- **Retour** : Chemin du fichier PDF

**Modèle `PaymentTransaction`** (Nouveau) :
- **Champs** :
  - `payment` : ForeignKey vers Payment
  - `transaction_id` : ID unique de transaction (indexé)
  - `provider` : Fournisseur de paiement (Stripe, Wave, Orange Money, etc.)
  - `amount` : Montant de la transaction
  - `status` : Statut (`pending`, `success`, `failed`, `cancelled`)
  - `provider_response` : Réponse du provider (JSON)
  - `error_message` : Message d'erreur si échec
  - `webhook_data` : Données webhook reçues (JSON)
  - `webhook_signature` : Signature de sécurité webhook
  - `completed_at` : DateTime de complétion
- **Table** : `payment_transactions`
- **Index** : Sur `payment`, `transaction_id`, `status`, `provider`
- **Fonctionnalité** : Tracking complet des transactions de paiement pour audit et debugging

#### Vues (`apps/payments/views.py`)

**1. `PaymentViewSet`** :
- **CRUD complet** pour les paiements
- **Permissions** : `IsAuthenticated`
- **Queryset personnalisé** :
  - **Admin** : Voit tous les paiements
  - **Commercial** : Voit les paiements de ses projets
  - **Client** : Voit ses propres paiements
- **Filtrage** : Par `project`, `status`, `method`
- **Auto-génération** : La facture PDF est générée automatiquement lors de la création

**2. `InvoiceView`** :
- **Endpoint** : `GET /api/payments/:id/invoice/`
- **Fonctionnalité** : Télécharge la facture PDF
- **Permissions** : `IsAuthenticated`, `IsPaymentOwner`
- **Action** : Génère la facture si elle n'existe pas, puis retourne le fichier

**3. `UpdatePaymentStatusView`** :
- **Endpoint** : `PATCH /api/payments/:id/status/`
- **Fonctionnalité** : Met à jour le statut d'un paiement
- **Permissions** : Admin uniquement
- **Action** : Si `status='paid'`, définit automatiquement `paid_at` à maintenant

#### Permissions (`apps/payments/permissions.py`)

- **`IsPaymentOwner`** : Vérifie que l'utilisateur est le client du projet OU le commercial assigné OU admin

---

### 7. 💬 `apps.messaging` - Messagerie en Temps Réel

#### Modèle `Message` (`apps/messaging/models.py`)

- **Champs** :
  - `project` : ForeignKey vers Project
  - `sender` : ForeignKey vers User (expéditeur)
  - `receiver` : ForeignKey vers User (destinataire, nullable pour messages de groupe)
  - `content` : Contenu du message (TextField)
  - `read` : Boolean (message lu)
- **Table** : `messages`
- **Index** : Sur `project`, `sender`

#### WebSocket Consumer (`apps/messaging/consumers.py`)

**Classe `ChatConsumer`** :
- **Fonctionnalité** : Gère les connexions WebSocket pour la messagerie en temps réel
- **Route** : `ws://host/ws/chat/<project_id>/`
- **Méthodes** :
  - `connect()` : Vérifie les permissions et rejoint le groupe de chat
  - `disconnect()` : Quitte le groupe
  - `receive()` : Reçoit un message, le sauvegarde en base, et le diffuse à tous les membres du groupe
  - `chat_message()` : Envoie le message à tous les clients connectés
  - `has_project_access()` : Vérifie que l'utilisateur a accès au projet
  - `save_message()` : Sauvegarde le message en base de données

**Sécurité** :
- Vérification des permissions avant connexion
- Authentification via JWT dans les headers WebSocket
- Seuls les membres du projet (client, commercial, admin) peuvent se connecter

#### Routing WebSocket (`apps/messaging/routing.py`)

- **Configuration** : Définit les routes WebSocket
- **Route** : `ws/chat/<project_id>/` → `ChatConsumer`

#### Vues REST (`apps/messaging/views.py`)

- **ViewSet CRUD** : Gestion des messages via REST API
- **Filtrage** : Par projet, expéditeur, destinataire
- **Permissions** : Seuls les membres du projet peuvent voir/envoyer des messages

---

### 8. 🔔 `apps.notifications` - Système de Notifications

#### Modèle `Notification` (`apps/notifications/models.py`)

- **Champs** :
  - `user` : ForeignKey vers User (destinataire)
  - `type` : Type de notification (`payment_reminder`, `message`, `report`, `project_update`)
  - `title` : Titre de la notification
  - `message` : Message de la notification
  - `project` : ForeignKey vers Project (nullable)
  - `read` : Boolean (notification lue)
- **Table** : `notifications`
- **Index** : Sur `(user, read)` pour les requêtes optimisées

#### Signaux (`apps/notifications/signals.py`)

- **Fonctionnalité** : Crée automatiquement des notifications lors d'événements
- **Événements déclencheurs** :
  - Nouveau message reçu
  - Nouveau rapport créé
  - Mise à jour de projet
  - Rappel de paiement (via Celery Beat)

#### Tâches Celery (`apps/notifications/tasks.py`)

- **Fonctionnalité** : Tâches asynchrones pour les notifications
- **Tâches** :
  - `send_payment_reminders()` : Envoie des rappels de paiement X jours avant l'échéance
  - `send_project_updates()` : Envoie des notifications de mise à jour de projet

#### Vues (`apps/notifications/views.py`)

- **ViewSet** : Liste, récupère, marque comme lue
- **Endpoints** :
  - `GET /api/notifications/` : Liste les notifications de l'utilisateur
  - `GET /api/notifications/:id/` : Détails d'une notification
  - `PATCH /api/notifications/:id/read/` : Marque comme lue
  - `POST /api/notifications/mark_all_read/` : Marque toutes comme lues

---

### 9. 📊 `apps.reports` - Rapports de Chantier

#### Modèles

**1. `Report`** :
- **Champs** :
  - `project` : ForeignKey vers Project
  - `comment` : Commentaire du rapport (TextField)
  - `created_by` : ForeignKey vers User
- **Table** : `reports`

**2. `ReportFile`** :
- **Champs** :
  - `report` : ForeignKey vers Report
  - `file` : Fichier attaché (image, document, vidéo)
  - `file_type` : Type de fichier
- **Table** : `report_files`
- **Upload** : Fichiers stockés dans `media/reports/`

#### Vues

- **ViewSet CRUD** : Gestion des rapports
- **Permissions** : Commercial peut créer, tous peuvent lire
- **Filtrage** : Par projet

---

### 10. 📈 `apps.dashboard` - Dashboard Admin

#### Vues (`apps/dashboard/views.py`)

**1. `AdminStatsView`** :
- **Endpoint** : `GET /api/dashboard/stats/`
- **Permissions** : `IsAuthenticated`, `IsAdminUser`
- **Retour** :
  - `total_projects` : Nombre total de projets
  - `active_projects` : Nombre de projets actifs
  - `total_clients` : Nombre total de clients
  - `total_commercials` : Nombre total de commerciaux
  - `total_revenue` : Revenus totaux (somme des paiements payés)
  - `monthly_revenue` : Revenus par mois (6 derniers mois)
  - `projects_by_status` : Nombre de projets par statut

**2. `DetailedStatsView`** :
- **Endpoint** : `GET /api/dashboard/stats/detailed/`
- **Permissions** : `IsAuthenticated`, `IsAdminUser`
- **Optimisations** : Utilise `annotate()`, `aggregate()`, `Extract()` pour requêtes PostgreSQL optimisées
- **Retour** :
  - `revenue_chart` : Données de graphique de revenus (12 derniers mois) avec group by mois/année
  - `projects_chart` : Données de graphique de projets (par statut) avec count optimisé
  - `top_projects` : Top 10 projets par budget avec `select_related()`

**3. `KPIsView`** (Nouveau - Version 2.0.0) :
- **Endpoint** : `GET /api/dashboard/kpis/`
- **Permissions** : `IsAuthenticated`, `IsAdminUser`
- **Optimisations** : Requêtes PostgreSQL optimisées avec `annotate()`, `aggregate()`, `Count()`, `Avg()`, `Sum()`, `F()`
- **Retour** :
  - `completion_rate` : % de projets terminés (calculé avec annotate)
  - `overdue_rate` : % de projets en retard (date_end dépassée et state != completed)
  - `avg_progress` : Avancement global moyen (moyenne des progress des projets actifs)
  - `total_payments` : Total des paiements reçus (sum optimisé des paiements payés)
  - `top_materials` : Top 5 matériaux consommés (group by avec count des matériaux validés)
  - `commercial_activity` : Activité par commercial (projets assignés, projets actifs par commercial)
  - `critical_notifications` : Nombre de notifications critiques non lues (payment_reminder, project_update)
  - `avg_phase_duration_days` : Temps moyen d'une phase en jours (calculé avec F() pour durée)
  - `team_load` : Chargement des équipes (tâches par phase, tâches complétées)

---

### 11. 🔍 `apps.audit` - Système d'Audit et Logging

#### Modèle `ActivityLog` (`apps/audit/models.py`)

- **Champs** :
  - `user` : ForeignKey vers User (nullable pour actions anonymes)
  - `action` : Type d'action (`login`, `logout`, `create`, `update`, `delete`, `view`, `payment`, `upload`, `download`, `status_change`, `permission_change`, `validate`, `reject`)
  - `target_type` : GenericForeignKey vers ContentType (pour tracker n'importe quel modèle)
  - `target_id` : ID de l'objet ciblé
  - `target` : GenericForeignKey vers l'objet réel
  - `description` : Description de l'action
  - `metadata` : Données supplémentaires (JSON)
  - `ip_address` : Adresse IP de la requête (indexé)
  - `user_agent` : User agent du navigateur/app
  - `request_path` : Chemin de la requête
  - `request_method` : Méthode HTTP (GET, POST, etc.)
  - `timestamp` : Date et heure de l'action (indexé)
- **Table** : `activity_logs`
- **Index** : Sur `user`, `action`, `target_type`, `target_id`, `ip_address`, `timestamp`

**Méthode `log()`** :
- **Fonctionnalité** : Helper pour créer un log d'activité
- **Paramètres** : `user`, `action`, `target`, `description`, `metadata`, `request`
- **Extraction IP** : Gère les proxies (X-Forwarded-For)
- **Utilisation** : Appelée automatiquement par middleware et signals

#### Middleware (`apps/audit/middleware.py`)

**Classe `AuditMiddleware`** :
- **Fonctionnalité** : Logging automatique de toutes les requêtes authentifiées
- **Méthodes loggées** : POST, PUT, PATCH, DELETE
- **Exclusions** : `/api/auth/refresh/`, `/health/`, `/api/schema/`, `/__debug__/`, `/api/notifications/`
- **Filtrage** : Ne log que les requêtes réussies (status < 400)
- **Action mapping** :
  - POST → `ACTION_CREATE`
  - PUT/PATCH → `ACTION_UPDATE`
  - DELETE → `ACTION_DELETE`

#### Signals (`apps/audit/signals.py`)

**Signals automatiques** :
- `post_save` sur `Project` → Log création/modification/changement de statut
- `post_save` sur `Payment` → Log création et confirmation de paiement
- `post_save` sur `ProjectMaterial` → Log validation de matériaux
- `post_delete` sur `Project` → Log suppression

#### Vues (`apps/audit/views.py`)

**1. `ActivityLogViewSet`** :
- **Endpoints** :
  - `GET /api/audit/` : Liste des logs (admin uniquement)
  - `GET /api/audit/{id}/` : Détails d'un log
  - `GET /api/audit/stats/` : Statistiques d'audit
- **Permissions** : `IsAuthenticated`, `IsAdminUser`
- **Filtrage** : Par `user_id`, `action`, `days` (derniers X jours), `search`
- **Recherche** : Sur `description`, `user__username`, `user__email`

**2. `stats()` Action** :
- **Retour** :
  - `total_actions` : Nombre total d'actions
  - `actions_by_type` : Actions groupées par type
  - `actions_by_user` : Top 10 utilisateurs par nombre d'actions
  - `recent_actions` : 20 dernières actions

#### Admin (`apps/audit/admin.py`)

- **Interface** : Lecture seule (pas de création/modification manuelle)
- **Filtres** : Par `action`, `timestamp`, `target_type`
- **Recherche** : Sur `user__username`, `user__email`, `description`, `ip_address`
- **Date hierarchy** : Navigation par date

---

## 🛠️ Utilitaires (`core/utils.py`)

### 1. Chiffrement des Numéros de Téléphone

**Fonction `get_encryption_key()`** :
- Génère une clé de chiffrement à partir de `SECRET_KEY` Django
- Utilise `hashlib.sha256()` et `base64.urlsafe_b64encode()`

**Fonction `encrypt_phone(phone_number)`** :
- Chiffre un numéro de téléphone avec `cryptography.fernet.Fernet`
- **Sécurité** : Les numéros de téléphone sont stockés chiffrés en base de données
- **Retour** : String chiffré

**Fonction `decrypt_phone(encrypted_phone)`** :
- Déchiffre un numéro de téléphone
- **Gestion d'erreurs** : Retourne `None` en cas d'erreur
- **Retour** : String déchiffré ou `None`

### 2. Formatage de Devise

**Fonction `format_currency(amount)`** :
- Formate un montant en FCFA
- **Format** : `"1 234 567 FCFA"` (espaces comme séparateurs de milliers)
- **Utilisation** : Utilisé dans les sérialiseurs pour formater les montants

### 3. Calcul de Progression de Projet

**Fonction `calculate_project_progress(project)`** :
- Calcule le pourcentage d'avancement d'un projet
- **Logique** : Moyenne des `percent_complete` de toutes les phases
- **Retour** : Float entre 0.0 et 100.0
- **Utilisation** : Appelé automatiquement dans `Project.save()`

### 4. Calcul de Date de Paiement

**Fonction `get_next_payment_date(project, last_payment_date=None)`** :
- Calcule la date du prochain paiement en fonction du `payment_schedule`
- **Paramètres** :
  - `project` : Objet Project
  - `last_payment_date` : Date du dernier paiement (ou `date_start` du projet si None)
- **Logique** :
  - `monthly` : Ajoute 1 mois
  - `quarterly` : Ajoute 3 mois
  - `semiannual` : Ajoute 6 mois
- **Utilise** : `dateutil.relativedelta` pour les calculs de dates
- **Retour** : Date ou `None`

---

## ⚙️ Configuration

### Settings (`config/settings/base.py`)

#### Base de Données
- **PostgreSQL** : Configuration via variables d'environnement
- **Connexion** : `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`

#### REST Framework
- **Authentification** : JWT uniquement (`rest_framework_simplejwt`)
- **Permissions** : `IsAuthenticated` par défaut
- **Pagination** : 20 éléments par page
- **Filtrage** : SearchFilter et OrderingFilter
- **Parsers** : JSON, MultiPart (pour upload de fichiers), FormParser
- **Exception Handler** : Handler personnalisé dans `core.exceptions`
- **Rate Limiting** : Throttling configuré globalement
  - `anon` : 100 requêtes/heure (utilisateurs anonymes)
  - `user` : 1000 requêtes/heure (utilisateurs authentifiés)
  - `login` : 5 tentatives/minute (protection brute-force)
  - `register` : 3 tentatives/heure (protection spam)

#### JWT Settings
- **Access Token** : Durée de vie de 1 heure
- **Refresh Token** : Durée de vie de 7 jours
- **Rotation** : Les refresh tokens sont rotés automatiquement
- **Blacklist** : Les tokens sont blacklistés après rotation

#### CORS
- **Configuration** : Via `django-cors-headers`
- **Origines autorisées** : Configurées via `CORS_ALLOWED_ORIGINS`
- **Credentials** : Autorisés

#### Channels (WebSocket)
- **Backend** : Redis Channel Layer (production)
- **Fallback** : En développement, si Redis indisponible → `InMemoryChannelLayer`
- **Configuration** : Via `CHANNEL_LAYERS` avec Redis
- **Routes** :
  - `ws://host/ws/chat/<project_id>/` : Messagerie par projet
  - `ws://host/ws/notifications/<user_id>/` : Notifications temps réel (à implémenter)

#### Redis
- **Cache** : Backend Redis pour le cache Django
- **Location** : `redis://host:port/1`
- **Fallback** : En développement, si Redis indisponible → `LocMemCache` (cache local)
- **Utilisation** :
  - Cache des requêtes fréquentes (dashboard, statistiques)
  - Rate limiting (compteurs de requêtes)
  - Broker Celery (file d'attente des tâches)
  - Channel Layer WebSocket (messages temps réel)

#### Celery
- **Broker** : Redis (`redis://host:port/0`)
- **Result Backend** : Redis (`redis://host:port/0`)
- **Sérialisation** : JSON
- **Timezone** : `Africa/Abidjan`
- **Fallback** : En développement, si Redis indisponible → Mode `eager` (tâches synchrones)
- **Tâches** :
  - `send_payment_reminders()` : Rappels de paiement (via Celery Beat)
  - Génération PDF de factures (asynchrone)
  - Envoi d'emails de confirmation
  - Nettoyage de fichiers
  - Archivage automatique

#### Email
- **Backend** : SMTP
- **Configuration** : Via variables d'environnement
- **TLS** : Activé

#### File Upload
- **Taille max** : 10MB
- **Types autorisés** :
  - Images : `jpg`, `jpeg`, `png`, `webp`
  - Documents : `pdf`
  - Vidéos : `mp4`, `mov`

#### API Documentation
- **drf-spectacular** : Documentation OpenAPI/Swagger
- **Endpoints** :
  - `/api/schema/` : Schema JSON
  - `/api/schema/swagger-ui/` : Interface Swagger
  - `/api/schema/redoc/` : Interface ReDoc

#### Logging
- **Fichier** : `logs/django.log`
- **Console** : Affichage dans la console
- **Format** : `{levelname} {asctime} {module} {message}`

### Settings Dev (`config/settings/dev.py`)

- **DEBUG** : `True`
- **ALLOWED_HOSTS** : `['*']` (tous les hosts autorisés)
- **Django Debug Toolbar** : Activé
- **CORS** : `CORS_ALLOW_ALL_ORIGINS = True` (développement uniquement)
- **Email** : Backend console (affiche les emails dans la console)
- **SSL** : Désactivé
- **Fallback Redis** : Détection automatique de Redis avec fallback vers :
  - Cache : `LocMemCache` (cache local en mémoire)
  - Celery : Mode `eager` (tâches synchrones)
  - Channels : `InMemoryChannelLayer` (WebSocket en mémoire)
- **Messages** : Affiche des warnings si Redis n'est pas disponible (normal en développement)

### URLs (`config/urls.py`)

**Routes principales** :
- `/admin/` : Interface d'administration Django
- `/api/schema/` : Documentation API (Swagger/ReDoc)
- `/api/auth/` : Authentification (avec rate limiting)
- `/api/users/` : Utilisateurs
- `/api/projects/` : Projets
- `/api/plans/` : Plans
- `/api/materials/` : Matériaux
- `/api/payments/` : Paiements (avec PaymentTransaction)
- `/api/messages/` : Messages
- `/api/notifications/` : Notifications
- `/api/reports/` : Rapports
- `/api/dashboard/` : Dashboard (stats, KPIs optimisés)
- `/api/audit/` : Logs d'audit (admin uniquement)
- `/health/` : Health check
- `/__debug__/` : Django Debug Toolbar (dev uniquement)

**Media/Static** : Servis automatiquement en mode DEBUG

---

## 🔧 Scripts et Outils

### `create_superuser.py`

**Fonctionnalité** : Crée un superutilisateur non-interactif

**Identifiants par défaut** :
- Username : `admin`
- Email : `admin@buildmanager.com`
- Password : `admin123`
- Role : `admin`

**Utilisation** :
```bash
python create_superuser.py
```

**Logique** :
- Si l'utilisateur existe déjà, met à jour le mot de passe
- Sinon, crée un nouveau superutilisateur

---

## 📦 Dépendances (`requirements.txt`)

### Django Core
- **Django** : 4.2+
- **djangorestframework** : API REST
- **django-cors-headers** : CORS
- **django-environ** : Gestion des variables d'environnement

### Authentification
- **djangorestframework-simplejwt** : JWT
- **django-allauth** : Authentification sociale (optionnel)

### WebSocket
- **channels** : WebSocket
- **channels-redis** : Backend Redis pour Channels
- **daphne** : Serveur ASGI

### Base de Données
- **psycopg2-binary** : Driver PostgreSQL

### Cache et Tâches
- **redis** : Redis client
- **celery** : Tâches asynchrones
- **django-celery-beat** : Planification de tâches

### Fichiers
- **Pillow** : Traitement d'images
- **django-storages** : Stockage cloud (optionnel)
- **boto3** : AWS S3 (optionnel)

### Sécurité
- **cryptography** : Chiffrement (pour les numéros de téléphone)
- **passlib** : Hachage de mots de passe
- **django-ratelimit** : Limitation de taux

### Documentation
- **drf-spectacular** : Documentation OpenAPI

### Utilitaires
- **python-dateutil** : Manipulation de dates
- **pytz** : Timezones
- **reportlab** : Génération de PDF (factures)
- **qrcode** : Génération de QR codes

### Monitoring
- **django-health-check** : Health checks

### Développement
- **django-debug-toolbar** : Debug toolbar
- **ipython** : Shell interactif amélioré

### Tests
- **pytest** : Framework de tests
- **pytest-django** : Intégration Django
- **pytest-cov** : Couverture de code
- **factory-boy** : Factories pour les tests

### Production
- **gunicorn** : Serveur WSGI
- **whitenoise** : Servir les fichiers statiques

---

## 🔐 Sécurité

### Chiffrement des Données Sensibles

**Numéros de téléphone** :
- **Méthode** : Chiffrement symétrique avec `cryptography.fernet`
- **Clé** : Générée à partir de `SECRET_KEY` Django
- **Stockage** : Champs `phone` dans la table `users` sont chiffrés
- **Accès** : Via propriété `decrypted_phone` du modèle User

### Authentification

**JWT Tokens** :
- **Access Token** : 1 heure de validité
- **Refresh Token** : 7 jours de validité
- **Rotation** : Automatique lors du refresh
- **Blacklist** : Tokens invalidés après rotation

### Permissions

**Système de permissions** :
- **Base** : `IsAuthenticated` par défaut
- **Personnalisées** :
  - `IsProjectClient` : Client du projet
  - `IsProjectCommercial` : Commercial assigné
  - `IsAdminOrProjectMember` : Admin OU membre du projet
  - `IsPaymentOwner` : Propriétaire du paiement
  - `IsAdminUser` : Admin uniquement

### Rate Limiting

**Protection contre les attaques** :
- **Global** : 100 req/h (anonymes), 1000 req/h (authentifiés)
- **Login** : 5 tentatives/minute (protection brute-force)
- **Register** : 3 tentatives/heure (protection spam)
- **Backend** : Redis (avec fallback LocMemCache si indisponible)
- **Logging** : Tentatives échouées loggées dans ActivityLog

### Audit Logging

**Traçabilité complète** :
- **Middleware** : Logging automatique de toutes les requêtes (POST, PUT, PATCH, DELETE)
- **Signals** : Logging des événements importants (création, modification, suppression)
- **Tracking** : IP address, user agent, timestamp, action, target
- **Consultation** : Endpoint `/api/audit/` pour admin (avec statistiques)
- **Recherche** : Filtrage par user, action, date, recherche textuelle

### Headers de Sécurité

- **XSS Protection** : Activé
- **Content Type Nosniff** : Activé
- **Frame Options** : DENY
- **HSTS** : Activé en production

---

## 📡 WebSocket

### Configuration ASGI (`config/asgi.py`)

- **ProtocolTypeRouter** : Route HTTP et WebSocket
- **AuthMiddlewareStack** : Authentification JWT pour WebSocket
- **AllowedHostsOriginValidator** : Validation des origines

### Consumer (`apps/messaging/consumers.py`)

- **Route** : `ws://host/ws/chat/<project_id>/`
- **Authentification** : JWT dans les headers
- **Permissions** : Vérification d'accès au projet
- **Group** : `chat_{project_id}` (tous les membres du projet)
- **Broadcast** : Messages diffusés à tous les membres connectés

---

## 🎯 Workflows Métier

### Workflow Matériaux

1. **Admin crée un matériau** → Disponible dans le catalogue
2. **Client sélectionne un matériau** → `ProjectMaterial` créé
3. **Client valide** → `validated_by_client=True`, `validated_at` défini
4. **Commercial propose** → `proposed_by_commercial=True`, `proposed_at` défini
5. **Entreprise commande** → Matériau commandé (logique métier à implémenter)

### Workflow Paiements

1. **Admin/Commercial crée un paiement** → Statut `pending`
2. **Client paie** → Statut `paid`, `paid_at` défini, facture PDF générée
3. **Prochain paiement calculé** → Basé sur `payment_schedule` et dernier paiement

### Workflow Notifications

1. **Événement déclencheur** → Signal Django ou tâche Celery
2. **Notification créée** → Enregistrée en base avec `read=False`
3. **Notification envoyée** → Via WebSocket ou push notification
4. **Utilisateur lit** → `read=True`

---

## 📝 Notes Importantes

### Migrations

- **Ordre d'application** : `users` d'abord (modèle User personnalisé), puis les autres
- **Relations** : Toutes les ForeignKey pointent vers `settings.AUTH_USER_MODEL`

### URLs Absolues

- **Sérialiseurs** : Utilisent `request.build_absolute_uri()` pour générer des URLs absolues
- **Images/Fichiers** : URLs complètes retournées dans les réponses API

### Calculs Automatiques

- **Progression projet** : Calculée automatiquement dans `Project.save()`
- **Factures PDF** : Générées automatiquement lors de la création d'un paiement

### Performance

- **select_related** : Utilisé pour éviter les requêtes N+1
- **prefetch_related** : Utilisé pour les relations many-to-many
- **Index** : Ajoutés sur les champs fréquemment filtrés
- **Cache Redis** : Mise en cache des requêtes fréquentes (dashboard, statistiques)
- **Requêtes optimisées** : Utilisation de `annotate()`, `aggregate()`, `Extract()` pour KPIs
- **Window Functions** : Prêt pour utilisation de fonctions window PostgreSQL
- **Pagination** : 20 éléments par page par défaut

---

## 🚀 Déploiement

### Variables d'Environnement Requises

```env
SECRET_KEY=...
DEBUG=False
ALLOWED_HOSTS=...
DB_NAME=...
DB_USER=...
DB_PASSWORD=...
DB_HOST=...
DB_PORT=...
REDIS_HOST=...
REDIS_PORT=...
CURRENCY=FCFA
```

### Services à Lancer

1. **PostgreSQL** : Base de données
2. **Redis** : Cache et broker Celery
3. **Django** : `python manage.py runserver` ou `gunicorn`
4. **Celery Worker** : `celery -A config worker`
5. **Celery Beat** : `celery -A config beat`
6. **Daphne** : Pour WebSocket (si utilisé)

---

## 📚 Documentation API

- **Swagger UI** : `http://localhost:8000/api/schema/swagger-ui/`
- **ReDoc** : `http://localhost:8000/api/schema/redoc/`
- **Schema JSON** : `http://localhost:8000/api/schema/`

---

---

## 🆕 Améliorations Récentes (Version 2.0.0)

### 1. Système d'Audit Complet ✅
- Modèle `ActivityLog` avec GenericForeignKey
- Middleware de logging automatique
- Signals pour événements importants
- ViewSet avec statistiques et recherche
- Endpoint `/api/audit/` pour consultation (admin)

### 2. Rate Limiting et Sécurité ✅
- Throttling DRF configuré globalement
- Protection brute-force login (5/min)
- Protection spam register (3/h)
- Logging des tentatives échouées
- Fallback automatique si Redis indisponible

### 3. Amélioration Payment ✅
- Modèle `PaymentTransaction` pour tracking complet
- Support multi-providers (Stripe, Wave, Orange Money)
- Logging des réponses providers et webhooks
- Gestion des erreurs de transaction

### 4. Dashboard Optimisé ✅
- Nouvelle vue `KPIsView` avec 9 KPIs
- Requêtes PostgreSQL optimisées (`annotate()`, `aggregate()`, `Extract()`)
- Calculs : projets terminés/en retard, avancement, paiements, matériaux
- Activité commerciale, notifications critiques, temps moyen phases
- Endpoint `/api/dashboard/kpis/`

### 5. Fallback Redis Automatique ✅
- Détection automatique de Redis
- Fallback vers cache local si indisponible
- Celery en mode eager si Redis indisponible
- WebSocket en mémoire si Redis indisponible
- Messages d'avertissement en développement

### 6. Authentification Améliorée ✅
- Logging des connexions (réussies/échouées)
- Logging des inscriptions
- Tracking IP et user agent
- Rate limiting sur login/register

---

## 📊 Architecture Redis

### Rôles de Redis dans BuildManager

1. **Cache Django** : Mise en cache des requêtes fréquentes (10-100x plus rapide)
2. **Rate Limiting** : Compteurs de requêtes par utilisateur/IP
3. **Celery Broker** : File d'attente pour tâches asynchrones
4. **Channels Layer** : Partage de messages WebSocket entre serveurs

**Voir** : `POURQUOI_REDIS.md` pour détails complets

---

**Documentation créée le** : 2024
**Version Backend** : 2.0.0 (Améliorée)
**Dernière mise à jour** : Après ajout du système d'audit, rate limiting, KPIs optimisés et fallback Redis

