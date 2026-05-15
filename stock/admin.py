# Importation des modules nécessaires pour l'interface d'administration
from django.contrib import admin  # Module principal d'administration de Django
from django.contrib.auth.admin import UserAdmin  # Gestionnaire par défaut des utilisateurs
from django.contrib.auth.models import User, Group  # Modèles User et Group de Django
from .models import Produit, Entrepot, CategorieTarif, Panier, PanierItem, Paiement, Facture  # Nos modèles personnalisés

# ==================== CONFIGURATION ADMIN ====================
# Personnalisation de l'apparence de l'interface d'administration
admin.site.site_header = "StockFlow Administration"  # Titre affiché en haut de l'interface admin
admin.site.site_title = "StockFlow Admin"  # Titre de l'onglet du navigateur
admin.site.index_title = "Tableau de bord - Gestion complete"  # Titre de la page d'accueil admin

# ==================== GESTION DES TARIFS ====================
# Enregistrement du modèle CategorieTarif dans l'admin avec une configuration personnalisée
@admin.register(CategorieTarif)
class CategorieTarifAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des tarifs
    list_display = ['categorie', 'get_categorie_display', 'prix_par_jour', 'prix_semaine', 'prix_mois']
    list_editable = ['prix_par_jour']  # Permet de modifier le prix directement dans la liste
    list_filter = ['categorie']  # Filtre sur la catégorie (barre latérale droite)
    search_fields = ['categorie']  # Champ de recherche sur la catégorie
    list_per_page = 20  # Nombre d'éléments affichés par page
    
    # Méthode personnalisée pour afficher le nom lisible de la catégorie
    def get_categorie_display(self, obj):
        return obj.get_categorie_display()  # Appelle la méthode du modèle
    get_categorie_display.short_description = 'Categorie'  # Nom de la colonne dans l'admin
    
    # Méthode pour calculer et afficher le prix pour une semaine
    def prix_semaine(self, obj):
        return f"{float(obj.prix_par_jour) * 7:.2f} €"  # Prix par jour × 7 jours
    prix_semaine.short_description = 'Prix/semaine'  # Nom de la colonne
    
    # Méthode pour calculer et afficher le prix pour un mois
    def prix_mois(self, obj):
        return f"{float(obj.prix_par_jour) * 30:.2f} €"  # Prix par jour × 30 jours
    prix_mois.short_description = 'Prix/mois'  # Nom de la colonne

# ==================== GESTION DES PRODUITS ====================
# Enregistrement du modèle Produit dans l'admin
@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des produits
    list_display = ['id', 'nom', 'quantite', 'date_expiration', 'utilisateur', 'est_paye', 'categorie']
    list_filter = ['date_expiration', 'utilisateur', 'est_paye', 'categorie']  # Filtres disponibles
    search_fields = ['nom', 'utilisateur__username']  # Recherche par nom ou nom d'utilisateur
    list_per_page = 20  # 20 produits par page

# ==================== GESTION DES ENTREPOTS ====================
# Enregistrement du modèle Entrepot dans l'admin
@admin.register(Entrepot)
class EntrepotAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des entrepôts
    list_display = ['id', 'nom', 'capacite_max', 'places_utilisees', 'places_restantes', 'taux_occupation']
    list_editable = ['capacite_max']  # Permet de modifier la capacité max directement
    
    # Méthode pour afficher le nombre de places utilisées
    def places_utilisees(self, obj):
        return obj.places_utilisees()  # Appelle la méthode du modèle
    places_utilisees.short_description = 'Places utilisees'  # Nom de la colonne
    
    # Méthode pour afficher le nombre de places restantes
    def places_restantes(self, obj):
        return obj.places_restantes()  # Appelle la méthode du modèle
    places_restantes.short_description = 'Places restantes'  # Nom de la colonne
    
    # Méthode pour afficher le taux d'occupation en pourcentage
    def taux_occupation(self, obj):
        return f"{obj.taux_occupation():.1f}%"  # Format avec 1 décimale
    taux_occupation.short_description = 'Taux occupation'  # Nom de la colonne

# ==================== GESTION DES PAIEMENTS ====================
# Enregistrement du modèle Paiement dans l'admin
@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des paiements
    list_display = ['id', 'utilisateur', 'montant', 'statut', 'date_paiement']
    list_filter = ['statut', 'date_paiement']  # Filtres par statut et date
    search_fields = ['utilisateur__username']  # Recherche par nom d'utilisateur
    list_per_page = 20  # 20 paiements par page

# ==================== GESTION DES FACTURES ====================
# Enregistrement du modèle Facture dans l'admin
@admin.register(Facture)
class FactureAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des factures
    list_display = ['id', 'numero_facture', 'utilisateur', 'total', 'date_creation']
    list_filter = ['date_creation']  # Filtre par date de création
    search_fields = ['numero_facture', 'utilisateur__username']  # Recherche par numéro ou utilisateur

# ==================== GESTION DES PANIERS ====================
# Enregistrement du modèle Panier dans l'admin
@admin.register(Panier)
class PanierAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des paniers
    list_display = ['id', 'utilisateur', 'date_creation', 'est_valide']
    list_filter = ['est_valide', 'date_creation']  # Filtres par validité et date

# Enregistrement du modèle PanierItem (lignes du panier) dans l'admin
@admin.register(PanierItem)
class PanierItemAdmin(admin.ModelAdmin):
    # Colonnes affichées dans la liste des articles du panier
    list_display = ['id', 'panier', 'produit', 'quantite']

# ==================== GESTION DES UTILISATEURS ====================
# Classe personnalisée pour la gestion des utilisateurs dans l'admin
class CustomUserAdmin(UserAdmin):
    # Colonnes affichées dans la liste des utilisateurs
    list_display = ['username', 'email', 'first_name', 'last_name', 'is_staff', 'is_superuser']
    list_filter = ['is_staff', 'is_superuser']  # Filtres par rôle (staff/admin)
    search_fields = ['username', 'email']  # Recherche par nom d'utilisateur ou email
    list_per_page = 20  # 20 utilisateurs par page

# ==================== ENREGISTREMENT ====================
# Désenregistrement des modèles par défaut de Django
admin.site.unregister(User)  # Supprime le gestionnaire par défaut des utilisateurs
admin.site.unregister(Group)  # Supprime le gestionnaire par défaut des groupes

# Enregistrement de nos versions personnalisées
admin.site.register(User, CustomUserAdmin)  # Utilise notre classe CustomUserAdmin
admin.site.register(Group)  # Réenregistre le modèle Group (gestionnaire par défaut)