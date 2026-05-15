from django.db import models
from django.contrib.auth.models import User
from datetime import date, timedelta
import uuid
from django.db import models
from django.utils import timezone
from decimal import Decimal

# ==================== ENTREPÔT ====================
# Ce modèle gère l'espace de stockage de chaque utilisateur
class Entrepot(models.Model):
    nom = models.CharField(max_length=100, default="Dépôt principal")  # Nom de l'entrepôt
    capacite_max = models.IntegerField(default=100)  # Capacité maximale en places (par défaut 100)
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='entrepot')  # Lien vers l'utilisateur propriétaire
    
    def __str__(self):
        # Affichage personnalisé : si l'entrepôt appartient à un utilisateur, on affiche son nom
        if self.utilisateur:
            return f"{self.utilisateur.username} - {self.nom} ({self.capacite_max} places)"
        return f"{self.nom} ({self.capacite_max} places)"
    
    def places_utilisees(self):
        """Nombre de places actuellement utilisées (produits payés)"""
        # Compte le nombre de produits payés stockés dans cet entrepôt
        return Produit.objects.filter(entrepot=self, est_paye=True).count()
    
    def places_restantes(self):
        """Nombre de places encore disponibles"""
        # Capacité totale - places déjà utilisées
        return self.capacite_max - self.places_utilisees()
    
    def taux_occupation(self):
        """Pourcentage d'occupation de l'entrepôt"""
        # Calcul du pourcentage d'occupation
        if self.capacite_max > 0:
            return (self.places_utilisees() / self.capacite_max) * 100
        return 0
    
    def est_plein(self):
        """Vérifie si l'entrepôt est plein"""
        # Retourne True si plus de place disponible
        return self.places_utilisees() >= self.capacite_max


# ==================== TARIFS PAR CATÉGORIE ====================
# Ce modèle définit les prix de stockage selon la catégorie du produit
class CategorieTarif(models.Model):
    # Liste des catégories de produits disponibles
    CATEGORIES = [
        ('fruits_legumes', 'Fruits & Legumes'),
        ('produits_laitiers', 'Produits laitiers'),
        ('viandes_poissons', 'Viandes et Poissons'),
        ('medicaments', 'Medicaments (refrigeres)'),
        ('surgeles', 'Surgeles'),
        ('epicerie', 'Epicerie seche'),
        ('cosmetiques', 'Cosmetiques'),
    ]
    
    categorie = models.CharField(max_length=50, choices=CATEGORIES, unique=True)  # Nom de la catégorie (unique)
    prix_par_jour = models.DecimalField(max_digits=6, decimal_places=2, default=0.50, help_text="Prix par jour de stockage (€)")  # Prix par jour en euros
    description = models.TextField(blank=True)  # Description optionnelle
    
    def get_categorie_display(self):
        """Retourne l'affichage de la catégorie"""
        # Convertit le code catégorie en texte lisible
        return dict(self.CATEGORIES).get(self.categorie, self.categorie)
    
    def __str__(self):
        # Affichage : "Fruits & Legumes - 0.50€/jour"
        return f"{self.get_categorie_display()} - {self.prix_par_jour}€/jour"


# ==================== PRODUIT ====================
# Ce modèle représente un produit ajouté par un utilisateur
class Produit(models.Model):
    nom = models.CharField(max_length=200)  # Nom du produit
    quantite = models.IntegerField(default=1)  # Quantité
    date_achat = models.DateField()  # Date d'achat
    date_expiration = models.DateField()  # Date d'expiration
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE)  # Utilisateur propriétaire
    entrepot = models.ForeignKey(Entrepot, on_delete=models.SET_NULL, null=True)  # Entrepôt où il est stocké
    categorie = models.ForeignKey(CategorieTarif, on_delete=models.SET_NULL, null=True)  # Catégorie du produit
    date_creation = models.DateTimeField(auto_now_add=True)  # Date d'ajout (auto)
    est_paye = models.BooleanField(default=False)  # Indique si le produit est payé ou non
    
    def __str__(self):
        return f"{self.nom} x{self.quantite}"
    
    def est_expire(self):
        """Vérifie si le produit est expiré"""
        # True si la date d'expiration est passée
        return date.today() > self.date_expiration
    
    def est_proche_expiration(self):
        """Vérifie si le produit expire bientôt (dans 3 jours ou moins)"""
        delta = (self.date_expiration - date.today()).days
        return 0 <= delta <= 3
    
    def jours_restants(self):
        """Calcule le nombre de jours restants avant expiration"""
        delta = (self.date_expiration - date.today()).days
        return delta if delta >= 0 else 0  # Retourne 0 si déjà expiré
    
    def prix_stockage(self):
        """Calcule le prix de stockage basé sur la catégorie et la durée jusqu'à expiration"""
        # Formule : Quantité × Prix_par_jour × Jours_restants
        if not self.categorie:
            return 0
        jours = self.jours_restants()
        if jours <= 0:
            return 0
        return float(self.quantite) * float(self.categorie.prix_par_jour) * jours
    
    def prix_total(self):
        """Retourne le prix total du stockage"""
        return self.prix_stockage()
    
    def save(self, *args, **kwargs):
        """Surcharge de save pour vérifier la capacité de l'entrepôt"""
        # Si c'est un nouveau produit payé, vérifier la capacité disponible
        if self.est_paye and not self.pk:
            if self.entrepot and self.entrepot.est_plein():
                raise ValueError(f"L'entrepôt est plein ! Capacité maximum : {self.entrepot.capacite_max} places")
        super().save(*args, **kwargs)


# ==================== PANIER ====================
# Ce modèle représente le panier d'achat d'un utilisateur
class Panier(models.Model):
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='paniers')  # Propriétaire
    date_creation = models.DateTimeField(auto_now_add=True)  # Date de création
    est_valide = models.BooleanField(default=True)  # Panier actif ou non
    
    def total(self):
        """Calcule le total du panier (somme de tous les items)"""
        total = 0
        for item in self.items.all():
            total += item.prix_total()
        return total
    
    def nombre_articles(self):
        """Calcule le nombre total d'articles dans le panier"""
        return sum(item.quantite for item in self.items.all())
    
    def __str__(self):
        return f"Panier de {self.utilisateur.username} - {self.total()}€"


# ==================== PANIER ITEM ====================
# Ce modèle représente un élément (produit) dans le panier
class PanierItem(models.Model):
    panier = models.ForeignKey(Panier, on_delete=models.CASCADE, related_name='items')  # Panier parent
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE)  # Produit concerné
    quantite = models.IntegerField(default=1)  # Quantité
    
    def prix_unitaire(self):
        """Retourne le prix unitaire du produit (stockage par jour * jours restants)"""
        if self.produit and self.quantite > 0:
            prix_total = self.produit.prix_stockage()
            return prix_total / self.quantite if self.quantite > 0 else 0
        return 0
    
    def prix_total(self):
        """Retourne le prix total pour cette ligne"""
        if self.produit:
            return self.produit.prix_stockage()
        return 0
    
    def __str__(self):
        return f"{self.produit.nom} x{self.quantite}"


# ==================== PAIEMENT ====================
# Ce modèle enregistre les paiements effectués via Stripe
class Paiement(models.Model):
    # Liste des statuts possibles
    STATUTS = [
        ('en_attente', 'En attente'),
        ('paye', 'Paye'),
        ('echoue', 'Echoue'),
        ('rembourse', 'Rembourse'),
    ]
    
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE)  # Utilisateur qui paie
    panier = models.ForeignKey(Panier, on_delete=models.SET_NULL, null=True)  # Panier associé
    montant = models.DecimalField(max_digits=10, decimal_places=2)  # Montant payé
    stripe_payment_intent_id = models.CharField(max_length=200, blank=True)  # ID Stripe du paiement
    statut = models.CharField(max_length=20, choices=STATUTS, default='en_attente')  # Statut du paiement
    date_paiement = models.DateTimeField(auto_now_add=True)  # Date du paiement
    
    def __str__(self):
        return f"Paiement #{self.id} - {self.montant}€ - {self.get_statut_display()}"


# ==================== FACTURE ====================
# Ce modèle génère les factures après paiement réussi
class Facture(models.Model):
    numero_facture = models.CharField(max_length=50, unique=True, blank=True)  # Numéro unique de facture
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE)  # Client
    paiement = models.OneToOneField(Paiement, on_delete=models.CASCADE)  # Paiement associé (1-1)
    produits = models.TextField(help_text="Liste des produits au format JSON")  # Liste des produits en JSON
    sous_total = models.DecimalField(max_digits=10, decimal_places=2)  # Sous-total HT
    tva = models.DecimalField(max_digits=10, decimal_places=2, default=0)  # TVA (20%)
    total = models.DecimalField(max_digits=10, decimal_places=2)  # Total TTC
    date_creation = models.DateTimeField(auto_now_add=True)  # Date de création
    fichier_pdf = models.FileField(upload_to='factures/', blank=True, null=True)  # Fichier PDF stocké
    
    def save(self, *args, **kwargs):
        # Génère automatiquement un numéro de facture unique si non fourni
        # Format: FACT-YYYYMMDD-XXXXXX (ex: FACT-20260509-4C103F)
        if not self.numero_facture:
            self.numero_facture = f"FACT-{date.today().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Facture {self.numero_facture} - {self.utilisateur.username}"


# ==================== PROFIL UTILISATEUR ====================
# Ce modèle étend le modèle User avec des informations supplémentaires
class ProfilUtilisateur(models.Model):
    # Secteurs d'activité possibles
    SECTEURS = [
        ('particulier', 'Particulier'),
        ('professionnel', 'Professionnel'),
        ('entreprise', 'Entreprise'),
        ('restaurant', 'Restaurant'),
        ('commerce', 'Commerce de détail'),
        ('autre', 'Autre'),
    ]
    
    # Types de produits préférés
    TYPES_PRODUITS = [
        ('fruits_legumes', 'Fruits et Légumes'),
        ('produits_laitiers', 'Produits laitiers'),
        ('viandes_poissons', 'Viandes et Poissons'),
        ('epicerie', 'Épicerie salée'),
        ('surgeles', 'Surgelés'),
        ('autres', 'Autres'),
    ]
    
    utilisateur = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil')  # Lien 1-1 avec User
    nom = models.CharField(max_length=100)  # Nom
    prenom = models.CharField(max_length=100)  # Prénom
    cin = models.CharField(max_length=20, unique=True, verbose_name="CIN")  # CIN unique
    telephone = models.CharField(max_length=20, blank=True)  # Téléphone (optionnel)
    adresse = models.TextField(blank=True)  # Adresse (optionnel)
    secteur = models.CharField(max_length=50, choices=SECTEURS, default='particulier')  # Secteur d'activité
    type_produit_prefere = models.CharField(max_length=50, choices=TYPES_PRODUITS, default='autres')  # Type de produit préféré
    type_produit_manuel = models.CharField(max_length=200, blank=True)  # Si "autres", précision manuelle
    date_inscription = models.DateTimeField(auto_now_add=True)  # Date d'inscription
    
    def __str__(self):
        return f"{self.prenom} {self.nom} - {self.cin}"


# ==================== CODES PROMO ====================

# Ce modèle enregistre chaque utilisation d'un code promo
class UtilisationCodePromo(models.Model):
    """Enregistre chaque utilisation d'un code promo"""
    code_promo = models.ForeignKey('CodePromo', on_delete=models.CASCADE, related_name='utilisations')  # Code utilisé
    utilisateur = models.ForeignKey(User, on_delete=models.CASCADE, related_name='utilisations_codes')  # Qui l'a utilisé
    panier = models.ForeignKey('Panier', on_delete=models.SET_NULL, null=True, blank=True)  # Panier concerné
    montant_reduction = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Montant réduit")  # Réduction obtenue
    date_utilisation = models.DateTimeField(auto_now_add=True, verbose_name="Date d'utilisation")  # Date d'utilisation
    
    class Meta:
        verbose_name = "Utilisation de code promo"
        verbose_name_plural = "Utilisations de codes promo"
    
    def __str__(self):
        return f"{self.code_promo.code} - {self.utilisateur.username} - {self.date_utilisation.strftime('%d/%m/%Y')}"


# Ce modèle gère les codes promotionnels
class CodePromo(models.Model):
    # Types de réduction possibles
    TYPE_REDUCTION = (
        ('pourcentage', 'Pourcentage (%)'),
        ('fixe', 'Montant fixe (€)'),
    )
    
    # Statuts possibles
    STATUT_CHOICES = (
        ('actif', 'Actif'),
        ('inactif', 'Inactif'),
        ('epuise', 'Épuisé'),
        ('expire', 'Expiré'),
    )
    
    # Informations générales
    code = models.CharField(max_length=50, unique=True, verbose_name="Code promo")  # Code unique
    description = models.TextField(blank=True, null=True, verbose_name="Description")  # Description optionnelle
    
    # Type et valeur de réduction
    type_reduction = models.CharField(max_length=20, choices=TYPE_REDUCTION, default='pourcentage', verbose_name="Type de réduction")
    valeur_reduction = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Valeur de réduction")
    
    # Dates de validité
    date_debut = models.DateTimeField(verbose_name="Date de début")
    date_fin = models.DateTimeField(verbose_name="Date de fin")
    
    # Limitations
    montant_minimum = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Montant minimum d'achat")  # Montant mini requis
    montant_maximum_reduction = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Réduction maximale (€)")  # Plafond de réduction
    
    # Utilisation
    utilisation_max = models.IntegerField(default=1, verbose_name="Nombre max d'utilisations")  # Limite totale
    utilisation_actuelle = models.IntegerField(default=0, verbose_name="Nombre d'utilisations actuelles")  # Utilisations compteur
    utilisation_par_utilisateur = models.IntegerField(default=1, verbose_name="Max par utilisateur")  # Limite par utilisateur
    
    # Ciblage
    premier_achat = models.BooleanField(default=False, verbose_name="Uniquement premier achat")  # Réservé premier achat
    
    # Statut
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='actif', verbose_name="Statut")
    
    # Métadonnées
    cree_le = models.DateTimeField(auto_now_add=True, verbose_name="Créé le")
    cree_par = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='codes_promos_created', verbose_name="Créé par")
    
    class Meta:
        ordering = ['-cree_le']  # Tri par date décroissante
        verbose_name = "Code promo"
        verbose_name_plural = "Codes promo"
    
    def __str__(self):
        return self.code
    
    def est_valide(self, utilisateur=None, montant_total=None):
        """Vérifie si le code promo est valide selon plusieurs critères"""
        from django.utils import timezone
        from decimal import Decimal
        from .models import UtilisationCodePromo, Paiement
        
        maintenant = timezone.now()
        
        # 1. Vérifier le statut
        if self.statut != 'actif':
            return False, "Ce code promo n'est pas actif"
        
        # 2. Vérifier les dates de validité
        if maintenant < self.date_debut:
            return False, f"Ce code promo sera valide à partir du {self.date_debut.strftime('%d/%m/%Y')}"
        
        if maintenant > self.date_fin:
            return False, "Ce code promo a expiré"
        
        # 3. Vérifier le nombre total d'utilisations
        if self.utilisation_actuelle >= self.utilisation_max:
            return False, "Ce code promo a atteint sa limite d'utilisations"
        
        # 4. Vérifier le montant minimum d'achat
        if montant_total and self.montant_minimum:
            if Decimal(str(montant_total)) < Decimal(str(self.montant_minimum)):
                return False, f"Montant minimum d'achat requis: {self.montant_minimum}€"
        
        # 5. Vérifier si c'est un premier achat
        if self.premier_achat and utilisateur:
            if Paiement.objects.filter(utilisateur=utilisateur, statut='paye').exists():
                return False, "Ce code promo est réservé au premier achat"
        
        # 6. Vérifier la limite par utilisateur
        if utilisateur and self.utilisation_par_utilisateur > 0:
            utilisations = UtilisationCodePromo.objects.filter(
                code_promo=self,
                utilisateur=utilisateur
            ).count()
            if utilisations >= self.utilisation_par_utilisateur:
                return False, f"Vous avez déjà utilisé ce code promo {self.utilisation_par_utilisateur} fois maximum"
        
        return True, "Code promo valide"
    
    def calculer_reduction(self, montant_total):
        """Calcule le montant de la réduction à appliquer"""
        from decimal import Decimal
        
        # Convertir montant_total en Decimal
        if not isinstance(montant_total, Decimal):
            montant_total = Decimal(str(montant_total))
        
        # Convertir la valeur de réduction en Decimal
        valeur = Decimal(str(self.valeur_reduction))
        
        # Calcul selon le type de réduction
        if self.type_reduction == 'pourcentage':
            reduction = montant_total * (valeur / 100)  # Ex: 100€ x 20% = 20€
        else:  # fixe
            reduction = valeur  # Ex: 10€ de réduction directe
        
        # Appliquer la réduction maximale si définie
        if self.montant_maximum_reduction:
            max_reduction = Decimal(str(self.montant_maximum_reduction))
            if reduction > max_reduction:
                reduction = max_reduction
        
        # Ne pas dépasser le montant total (éviter les prix négatifs)
        if reduction > montant_total:
            reduction = montant_total
        
        # Retourner en float pour compatibilité
        return float(reduction)
    
    def utiliser(self, utilisateur, panier=None, montant_reduction=None):
        """Enregistre l'utilisation du code promo"""
        from .models import UtilisationCodePromo
        
        if self.utilisation_actuelle < self.utilisation_max:
            # Incrémenter le compteur d'utilisations
            self.utilisation_actuelle += 1
            self.save()
            
            # Enregistrer l'utilisation dans l'historique
            UtilisationCodePromo.objects.create(
                code_promo=self,
                utilisateur=utilisateur,
                panier=panier,
                montant_reduction=montant_reduction or 0
            )
            
            # Mettre à jour le statut si la limite est atteinte
            if self.utilisation_actuelle >= self.utilisation_max:
                self.statut = 'epuise'
                self.save()
            
            return True
        return False


# ==================== DEMANDE D'ESPACE ====================
# Ce modèle permet aux utilisateurs de demander plus d'espace de stockage
class DemandeEspace(models.Model):
    # Statuts possibles
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('confirmee', 'Confirmée'),
        ('refusee', 'Refusée'),
    ]
    
    utilisateur = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='demandes_espace')  # Demandeur
    places_demandees = models.IntegerField()  # Nombre de places supplémentaires demandées
    remarque = models.TextField(blank=True, null=True)  # Remarque optionnelle
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')  # Statut de la demande
    date_demande = models.DateTimeField(auto_now_add=True)  # Date de la demande
    date_traitement = models.DateTimeField(null=True, blank=True)  # Date de traitement (confirmation/refus)
    
    def __str__(self):
        return f"{self.utilisateur.username} - {self.places_demandees} places - {self.statut}"