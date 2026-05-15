# Importation des modules nécessaires
from io import BytesIO  # Pour manipuler des fichiers en mémoire (création de PDF)
from django.http import HttpResponse  # Pour renvoyer des réponses HTTP (téléchargement PDF)
from django.template.loader import get_template  # Pour charger un template HTML
from django.core.mail import EmailMessage  # Pour envoyer des emails avec pièces jointes
from django.template.loader import render_to_string  # Pour convertir un template en string HTML
from django.utils.html import strip_tags  # Pour supprimer les balises HTML d'un texte
from django.conf import settings  # Pour accéder aux paramètres du projet (email, etc.)
from xhtml2pdf import pisa  # Bibliothèque pour convertir HTML en PDF
import json  # Pour manipuler les données JSON des produits

def render_to_pdf(template_src, context_dict={}):
    """
    Convertit un template HTML en fichier PDF
    - template_src : chemin du template HTML (ex: 'stock/facture_pdf.html')
    - context_dict : dictionnaire des données à injecter dans le template
    - Retourne : HttpResponse (PDF) ou None en cas d'erreur
    """
    # 1. Charger le template HTML
    template = get_template(template_src)
    
    # 2. Remplir le template avec les données (contexte)
    html = template.render(context_dict)
    
    # 3. Créer un buffer en mémoire pour stocker le PDF
    result = BytesIO()
    
    # 4. Convertir le HTML en PDF (pisa = xhtml2pdf)
    pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
    
    # 5. Si la conversion réussit, retourner le PDF en téléchargement
    if not pdf.err:
        return HttpResponse(result.getvalue(), content_type='application/pdf')
    return None  # En cas d'erreur

def generer_facture_pdf(facture):
    """
    Génère le PDF de la facture pour affichage/téléchargement
    - facture : objet Facture (modèle Django)
    - Retourne : HttpResponse (PDF) ou None
    """
    # 1. Charger les produits stockés en JSON dans la facture
    produits = json.loads(facture.produits)
    
    # 2. Nettoyer et formater les données des produits
    produits_corriges = []
    for produit in produits:
        # Récupérer le prix unitaire (avec fallback si la clé n'existe pas)
        prix = produit.get('prix_unitaire', produit.get('prix', 0))
        produits_corriges.append({
            'nom': produit.get('nom', 'Produit'),  # Nom du produit
            'quantite': produit.get('quantite', 1),  # Quantité
            'prix_unitaire': prix,  # Prix unitaire
            'sous_total': produit.get('sous_total', produit.get('total', 0))  # Total pour cette ligne
        })
    
    # 3. Préparer le contexte pour le template PDF
    context = {
        'facture': facture,  # Objet facture complet
        'produits': produits_corriges,  # Liste des produits formatée
        'utilisateur': facture.utilisateur,  # Client
        'sous_total': float(facture.sous_total),  # Sous-total HT
        'tva': float(facture.tva),  # TVA (20%)
        'total': float(facture.total),  # Total TTC
    }
    
    # 4. Générer et retourner le PDF
    return render_to_pdf('stock/facture_pdf.html', context)

#  FONCTION MANQUANTE AJOUTÉE
def generer_facture_pdf_bytes(facture):
    """
    Génère le PDF de la facture et retourne les bytes (pour attachement email)
    - facture : objet Facture
    - Retourne : bytes du PDF ou None
    """
    # 1. Charger et formater les produits (identique à la fonction précédente)
    produits = json.loads(facture.produits)
    
    produits_corriges = []
    for produit in produits:
        prix = produit.get('prix_unitaire', produit.get('prix', 0))
        produits_corriges.append({
            'nom': produit.get('nom', 'Produit'),
            'quantite': produit.get('quantite', 1),
            'prix_unitaire': prix,
            'sous_total': produit.get('sous_total', produit.get('total', 0))
        })
    
    # 2. Préparer le contexte
    context = {
        'facture': facture,
        'produits': produits_corriges,
        'utilisateur': facture.utilisateur,
        'sous_total': float(facture.sous_total),
        'tva': float(facture.tva),
        'total': float(facture.total),
    }
    
    # 3. Charger le template et générer le HTML
    template = get_template('stock/facture_pdf.html')
    html = template.render(context)
    
    # 4. Convertir HTML en PDF et stocker dans un buffer
    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
    
    # 5. Retourner les bytes du PDF (pour attachement email)
    if not pdf.err:
        return result.getvalue()  # Retourne les bytes bruts
    return None  # En cas d'erreur

#  FONCTION ENVOI EMAIL CORRIGÉE
def envoyer_facture_email(facture):
    """
    Envoie la facture par email au client avec le PDF en pièce jointe
    - facture : objet Facture
    - Retourne : True si succès, False si erreur
    """
    # 1. Vérifier que la facture existe et que l'utilisateur a un email
    if not facture or not facture.utilisateur.email:
        print(" Pas d'email pour l'utilisateur")
        return False
    
    # 2. Générer le PDF en bytes
    pdf_content = generer_facture_pdf_bytes(facture)
    if not pdf_content:
        print(" Erreur génération PDF")
        return False
    
    # 3. Récupérer les informations du client
    utilisateur = facture.utilisateur
    sujet = f"StockFlow - Votre facture {facture.numero_facture}"  # Objet de l'email
    
    # 4. Préparer le contexte pour le template HTML de l'email
    context = {
        'utilisateur': utilisateur,  # Informations du client
        'facture': facture,  # Objet facture
        'date': facture.date_creation,  # Date de création
        'total': facture.total,  # Montant total
        'numero_facture': facture.numero_facture,  # Numéro de facture
        'site_url': 'http://127.0.0.1:8000',  # URL du site (pour les liens)
    }
    
    try:
        # 5. Générer le message HTML à partir du template
        html_message = render_to_string('stock/email_facture.html', context)
        plain_message = strip_tags(html_message)  # Version texte sans HTML (fallback)
    except Exception as e:
        # 6. Si le template n'existe pas, utiliser un message par défaut
        print(f" Erreur rendu template email: {str(e)}")
        html_message = f"""
        <html>
            <body>
                <h2>Bonjour {utilisateur.username},</h2>
                <p>Votre facture {facture.numero_facture} est en pièce jointe.</p>
                <p>Montant: {facture.total} €</p>
            </body>
        </html>
        """
        plain_message = f"Bonjour {utilisateur.username},\n\nVotre facture {facture.numero_facture} est en pièce jointe.\n\nMontant: {facture.total} €"
    
    # 7. Créer l'objet EmailMessage
    email = EmailMessage(
        subject=sujet,  # Objet de l'email
        body=plain_message,  # Corps du message (version texte)
        from_email=settings.DEFAULT_FROM_EMAIL,  # Expéditeur (depuis settings.py)
        to=[utilisateur.email],  # Destinataire
        reply_to=[settings.DEFAULT_FROM_EMAIL],  # Adresse de réponse
    )
    
    # 8. Ajouter la version HTML (plus riche)
    email.content_subtype = 'html'
    email.body = html_message
    
    # 9. Attacher le PDF généré
    email.attach(f'facture_{facture.numero_facture}.pdf', pdf_content, 'application/pdf')
    
    # 10. Envoyer l'email et gérer les erreurs
    try:
        email.send()  # Envoi effectif
        print(f"Email envoyé à {utilisateur.email}")
        return True
    except Exception as e:
        print(f" Erreur envoi email: {str(e)}")
        return False