from django.urls import path
from . import views

urlpatterns = [
    # ==================== PAGE D'ACCUEIL ET AUTHENTIFICATION ====================
    path('', views.connexion, name='connexion'),
    path('inscription/', views.inscription, name='inscription'),
    path('deconnexion/', views.deconnexion, name='deconnexion'),
    
    # ==================== MOT DE PASSE OUBLIÉ ====================
    path('mot-passe-oublie/', views.mot_passe_oublie, name='mot_passe_oublie'),
    path('verifier-code/', views.verifier_code, name='verifier_code'),
    path('reinitialiser-mot-passe/', views.reinitialiser_mot_passe, name='reinitialiser_mot_passe'),
    
    # ==================== DASHBOARD ====================
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # ==================== PROFIL UTILISATEUR ====================
    path('mon-profil/', views.mon_profil, name='mon_profil'),
    path('modifier-profil/', views.modifier_profil, name='modifier_profil'),
    path('demande-espace/', views.demande_espace, name='demande_espace'),
    
    # ==================== GESTION DES PRODUITS ====================
    path('ajouter/', views.ajouter_produit, name='ajouter_produit'),
    path('liste/', views.liste_produits, name='liste_produits'),
    path('modifier/<int:produit_id>/', views.modifier_produit, name='modifier_produit'),
    path('supprimer/<int:produit_id>/', views.supprimer_produit, name='supprimer_produit'),
    
    # ==================== PANIER ====================
    path('panier/', views.voir_panier, name='voir_panier'),
    path('ajouter-panier/<int:produit_id>/', views.ajouter_au_panier, name='ajouter_au_panier'),
    path('supprimer-panier/<int:item_id>/', views.supprimer_du_panier, name='supprimer_du_panier'),
    path('maj-quantite/<int:item_id>/', views.mise_a_jour_quantite, name='mise_a_jour_quantite'),
    
    # ==================== CHECKOUT ET PAIEMENT ====================
    path('checkout-selection/', views.checkout_selection, name='checkout_selection'),
    path('checkout-temp/<int:panier_temp_id>/', views.checkout_temp, name='checkout_temp'),
    path('checkout/', views.checkout, name='checkout'),
    path('confirmation-paiement/<int:paiement_id>/', views.confirmation_paiement, name='confirmation_paiement'),
    path('webhook/stripe/', views.stripe_webhook, name='webhook_stripe'),
    
    # ==================== COMMANDES ET FACTURES ====================
    path('mes-commandes/', views.mes_commandes, name='mes_commandes'),
    path('mes-factures/', views.mes_factures, name='mes_factures'),
    path('telecharger-facture/<int:facture_id>/', views.telecharger_facture, name='telecharger_facture'),
    
    # ==================== ALERTES ET STATISTIQUES ====================
    path('alertes/', views.alertes, name='alertes'),
    path('statistiques/', views.statistiques, name='statistiques'),
    path('produits-perissables/', views.produits_perissables, name='produits_perissables'),
    
    # ==================== GESTION DES TARIFS (UTILISATEUR) ====================
    path('gestion-tarifs/', views.gestion_tarifs, name='gestion_tarifs'),
    
    # ==================== ADMIN PERSONNALISÉ ====================
    # Dashboard admin
    path('admin/', views.admin_dashboard, name='admin_dashboard'),

    path('admin/mon-profil/', views.admin_mon_profil, name='admin_mon_profil'),
    path('admin/modifier-profil/', views.admin_modifier_profil, name='admin_modifier_profil'),
    path('traiter-demande-espace/', views.traiter_demande_espace, name='traiter_demande_espace'),
    
    # Gestion utilisateurs
    path('admin/utilisateurs/', views.admin_utilisateurs, name='admin_utilisateurs'),
    path('admin/utilisateur/<int:user_id>/', views.admin_utilisateur_detail, name='admin_utilisateur_detail'),
    path('admin/utilisateur/supprimer/<int:user_id>/', views.admin_supprimer_utilisateur, name='admin_supprimer_utilisateur'),
    
    # Gestion produits
    path('admin/produits/', views.admin_produits, name='admin_produits'),
    path('admin/produit/supprimer/<int:produit_id>/', views.admin_supprimer_produit, name='admin_supprimer_produit'),
    
    # Gestion paiements
    path('admin/paiements/', views.admin_paiements, name='admin_paiements'),
    
    # Gestion tarifs (admin)
    path('admin/tarifs/', views.admin_tarifs, name='admin_tarifs'),
    
    # Statistiques admin
    path('admin/statistiques/', views.admin_statistiques, name='admin_statistiques'),
     # Codes promo (Admin)
    path('admin/codes-promo/', views.admin_codes_promo, name='admin_codes_promo'),
    path('admin/codes-promo/ajouter/', views.admin_ajouter_code_promo, name='admin_ajouter_code_promo'),
    path('admin/codes-promo/modifier/<int:code_id>/', views.admin_modifier_code_promo, name='admin_modifier_code_promo'),
    path('admin/codes-promo/supprimer/<int:code_id>/', views.admin_supprimer_code_promo, name='admin_supprimer_code_promo'),
    path('admin/codes-promo/activer-desactiver/<int:code_id>/', views.admin_activer_desactiver_code_promo, name='admin_activer_desactiver_code_promo'),
    path('admin/codes-promo/utilisations/<int:code_id>/', views.admin_utilisations_code_promo, name='admin_utilisations_code_promo'),
    
    # Appliquer code promo
    path('appliquer-code-promo/', views.appliquer_code_promo, name='appliquer_code_promo'),
    path('retirer-code-promo/', views.retirer_code_promo, name='retirer_code_promo'),
]