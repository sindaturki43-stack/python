from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.contrib.auth.models import User
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.admin.views.decorators import staff_member_required
from django.conf import settings
from datetime import date, timedelta
from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth
import stripe
import json
import random
from django.db import models
from django.core.paginator import Paginator
from django.db.models import Sum
from django.db.models import Sum, Count
from django.db.models.functions import TruncMonth
from datetime import date
from .models import DemandeEspace 
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone

from .models import (
    Produit, Entrepot, CategorieTarif, 
    Panier, PanierItem, Paiement, Facture, ProfilUtilisateur
)

# Configuration Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

# ==================== AUTHENTIFICATION ====================

def inscription(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        nom = request.POST.get('nom')
        prenom = request.POST.get('prenom')
        email = request.POST.get('email')
        cin = request.POST.get('cin')
        telephone = request.POST.get('telephone', '')
        adresse = request.POST.get('adresse', '')
        secteur = request.POST.get('secteur')
        type_produit_prefere = request.POST.get('type_produit_prefere')
        type_produit_manuel = request.POST.get('type_produit_manuel', '')
        password = request.POST.get('password')
        password2 = request.POST.get('password2')
        
        if not username or not email or not password:
            messages.error(request, "Tous les champs obligatoires doivent être remplis")
            return redirect('inscription')
        
        if password != password2:
            messages.error(request, "Les mots de passe ne correspondent pas")
            return redirect('inscription')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, "Ce nom d'utilisateur existe déjà")
            return redirect('inscription')
        
        if User.objects.filter(email=email).exists():
            messages.error(request, "Cet email est déjà utilisé")
            return redirect('inscription')
        
        if ProfilUtilisateur.objects.filter(cin=cin).exists():
            messages.error(request, "Ce CIN est déjà enregistré")
            return redirect('inscription')
        
        user = User.objects.create_user(username=username, email=email, password=password, first_name=prenom, last_name=nom)
        
        ProfilUtilisateur.objects.create(
            utilisateur=user,
            nom=nom,
            prenom=prenom,
            cin=cin,
            telephone=telephone,
            adresse=adresse,
            secteur=secteur,
            type_produit_prefere=type_produit_prefere,
            type_produit_manuel=type_produit_manuel if type_produit_prefere == 'autres' else ''
        )
        
        login(request, user)
        messages.success(request, f"Bienvenue {prenom} {nom} !")
        return redirect('dashboard')
    
    return render(request, 'stock/inscription.html')

def connexion(request):
    if request.user.is_authenticated:
        if request.user.is_superuser or request.user.is_staff:
            return redirect('admin_dashboard')
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            messages.success(request, f"Bonjour {user.username} !")
            if user.is_superuser or user.is_staff:
                return redirect('admin_dashboard')
            return redirect('dashboard')
        else:
            messages.error(request, "Identifiants incorrects")
    
    return render(request, 'stock/connexion.html')


@login_required
def deconnexion(request):
    logout(request)
    return redirect('connexion')


# ==================== DASHBOARD ====================
@login_required
def dashboard(request):
    if request.user.is_superuser or request.user.is_staff:
        return redirect('admin_dashboard')
    
    # ✅ Récupère ou crée l'entrepôt de l'utilisateur
    entrepot, created = Entrepot.objects.get_or_create(
        utilisateur=request.user,
        defaults={'capacite_max': 1000, 'nom': f"Entrepôt de {request.user.username}"}
    )
    
    produits_payes = Produit.objects.filter(utilisateur=request.user, est_paye=True)
    
    total_unites = sum([p.quantite for p in produits_payes])
    
    demandes = DemandeEspace.objects.filter(utilisateur=request.user).order_by('-date_demande')
    
    context = {
        'nb_produits': total_unites,
        'capacite_max': entrepot.capacite_max,
        'places_restantes': entrepot.capacite_max - total_unites,
        'pourcentage': (total_unites / entrepot.capacite_max * 100) if entrepot.capacite_max > 0 else 0,
        'produits_proches': produits_payes.filter(date_expiration__lte=date.today() + timedelta(days=3)).count(),
        'demandes': demandes,
    }
    return render(request, 'stock/dashboard.html', context)

# ==================== GESTION DES PRODUITS ====================

@login_required
def ajouter_produit(request):
    categories = CategorieTarif.objects.all()
    
    if request.method == 'POST':
        nom = request.POST.get('nom')
        quantite = int(request.POST.get('quantite', 1))
        date_achat = request.POST.get('date_achat')
        date_expiration = request.POST.get('date_expiration')
        categorie_id = request.POST.get('categorie')
        
        categorie = get_object_or_404(CategorieTarif, id=categorie_id)
        
        produit = Produit.objects.create(
            nom=nom, quantite=quantite,
            date_achat=date_achat, date_expiration=date_expiration,
            utilisateur=request.user, categorie=categorie, est_paye=False
        )
        
        panier = Panier.objects.filter(utilisateur=request.user, est_valide=True).first()
        if not panier:
            panier = Panier.objects.create(utilisateur=request.user, est_valide=True)
        
        PanierItem.objects.create(panier=panier, produit=produit, quantite=quantite)
        
        messages.success(request, f"✅ {nom} ajouté au panier")
        return redirect('voir_panier')
    
    return render(request, 'stock/ajouter_produit.html', {'categories': categories})

@login_required
def liste_produits(request):
    produits = Produit.objects.filter(
        utilisateur=request.user, 
        est_paye=True
    ).order_by('date_expiration')
    
    return render(request, 'stock/liste_produits.html', {'produits': produits})

@login_required
def modifier_produit(request, produit_id):
    produit = get_object_or_404(Produit, id=produit_id, utilisateur=request.user)
    
    if request.method == 'POST':
        produit.nom = request.POST.get('nom')
        produit.quantite = int(request.POST.get('quantite', 1))
        produit.date_achat = request.POST.get('date_achat')
        produit.date_expiration = request.POST.get('date_expiration')
        produit.save()
        messages.success(request, "Produit modifié")
        return redirect('liste_produits')
    
    return render(request, 'stock/modifier_produit.html', {'produit': produit})


@login_required
def supprimer_produit(request, produit_id):
    produit = get_object_or_404(Produit, id=produit_id, utilisateur=request.user)
    produit.delete()
    messages.success(request, "Produit supprimé")
    return redirect('liste_produits')


# ==================== PANIER ====================

@login_required
def voir_panier(request):
    Panier.objects.filter(utilisateur=request.user, est_valide=False, items__isnull=True).delete()
    
    panier = Panier.objects.filter(utilisateur=request.user, est_valide=True).first()
    
    if not panier:
        panier = Panier.objects.create(utilisateur=request.user, est_valide=True)
    
    # ✅ CALCULER LA RÉDUCTION POUR LE PANIER
    reduction = 0
    total_initial = panier.total()
    total_apres_reduction = total_initial
    
    if 'code_promo' in request.session:
        try:
            from .models import CodePromo
            code_promo_obj = CodePromo.objects.get(id=request.session['code_promo']['id'])
            montant_total = panier.total()
            est_valide, message = code_promo_obj.est_valide(request.user, montant_total)
            
            if est_valide:
                reduction = code_promo_obj.calculer_reduction(montant_total)
                total_apres_reduction = total_initial - reduction
                # Mettre à jour la session
                request.session['code_promo']['reduction'] = float(reduction)
            else:
                # Code expiré ou invalide, le supprimer
                del request.session['code_promo']
                messages.warning(request, message)
        except:
            if 'code_promo' in request.session:
                del request.session['code_promo']
    
    if total_apres_reduction < 0:
        total_apres_reduction = 0
    
    return render(request, 'stock/panier.html', {
        'panier': panier,
        'reduction': reduction,
        'total_initial': total_initial,
        'total_apres_reduction': total_apres_reduction,
        'code_promo_applique': 'code_promo' in request.session
    })

@login_required
def ajouter_au_panier(request, produit_id):
    produit = get_object_or_404(Produit, id=produit_id)
    panier, _ = Panier.objects.get_or_create(utilisateur=request.user, est_valide=True)
    item, created = PanierItem.objects.get_or_create(panier=panier, produit=produit, defaults={'quantite': 1})
    if not created:
        item.quantite += 1
        item.save()
    messages.success(request, f"{produit.nom} ajouté au panier")
    return redirect('voir_panier')


@login_required
def supprimer_du_panier(request, item_id):
    item = get_object_or_404(PanierItem, id=item_id, panier__utilisateur=request.user)
    item.delete()
    messages.success(request, "Article supprimé")
    return redirect('voir_panier')


@login_required
def mise_a_jour_quantite(request, item_id):
    if request.method == 'POST':
        item = get_object_or_404(PanierItem, id=item_id, panier__utilisateur=request.user)
        quantite = int(request.POST.get('quantite', 1))
        if quantite > 0:
            item.quantite = quantite
            item.save()
        else:
            item.delete()
        messages.success(request, "Quantité mise à jour")
    return redirect('voir_panier')


# ==================== PAIEMENT STRIPE ====================
@login_required
def checkout(request):
    panier = get_object_or_404(Panier, utilisateur=request.user, est_valide=True)
    
    if panier.items.count() == 0:
        messages.error(request, "Votre panier est vide")
        return redirect('voir_panier')
    
    # ✅ Calculer la réduction
    reduction = 0
    total_initial = panier.total()
    total_apres_reduction = total_initial
    
    if 'code_promo' in request.session:
        try:
            from .models import CodePromo
            code_promo_obj = CodePromo.objects.get(id=request.session['code_promo']['id'])
            montant_total = panier.total()
            est_valide, message = code_promo_obj.est_valide(request.user, montant_total)
            
            if est_valide:
                reduction = code_promo_obj.calculer_reduction(montant_total)
                total_apres_reduction = montant_total - reduction
                request.session['code_promo']['reduction'] = float(reduction)
            else:
                del request.session['code_promo']
                messages.warning(request, message)
        except:
            if 'code_promo' in request.session:
                del request.session['code_promo']
    
    if total_apres_reduction < 0:
        total_apres_reduction = 0
    
    if request.method == 'POST':
        total = float(total_apres_reduction)
        
        try:
            intent = stripe.PaymentIntent.create(
                amount=int(total * 100),
                currency='eur',
                metadata={
                    'user_id': request.user.id,
                    'username': request.user.username,
                    'panier_id': panier.id,
                    'code_promo': request.session.get('code_promo', {}).get('code', '')
                }
            )
            
            paiement = Paiement.objects.create(
                utilisateur=request.user,
                panier=panier,
                montant=total,
                stripe_payment_intent_id=intent.id,
                statut='en_attente'
            )
            
            # ✅ Enregistrer l'utilisation du code promo
            if 'code_promo' in request.session and reduction > 0:
                try:
                    from .models import CodePromo
                    code_promo_obj = CodePromo.objects.get(id=request.session['code_promo']['id'])
                    code_promo_obj.utiliser(request.user, panier, reduction)
                except:
                    pass
                del request.session['code_promo']
            
            return render(request, 'stock/paiement_stripe.html', {
                'panier': panier,
                'paiement': paiement,
                'client_secret': intent.client_secret,
                'stripe_publishable_key': settings.STRIPE_PUBLISHABLE_KEY,
                'reduction': reduction,
                'total_initial': total_initial,
                'total_apres_reduction': total_apres_reduction
            })
            
        except stripe.error.StripeError as e:
            messages.error(request, f"Erreur de paiement: {str(e)}")
            return redirect('voir_panier')
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
            return redirect('voir_panier')
    
    return render(request, 'stock/checkout.html', {
        'panier': panier,
        'reduction': reduction,
        'total_initial': total_initial,
        'total_apres_reduction': total_apres_reduction,
        'code_promo_applique': 'code_promo' in request.session
    })
@csrf_exempt
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return JsonResponse({'error': 'Invalid signature'}, status=400)
    
    if event['type'] == 'payment_intent.succeeded':
        payment_intent = event['data']['object']
        paiement = Paiement.objects.get(stripe_payment_intent_id=payment_intent['id'])
        paiement.statut = 'paye'
        paiement.save()
        
        panier = paiement.panier
        
        if panier:
            produits_list = []
            for item in panier.items.all():
                produit = item.produit
                produit.est_paye = True
                entrepot, _ = Entrepot.objects.get_or_create(id=1)
                produit.entrepot = entrepot
                produit.save()
                produits_list.append({
                    'nom': produit.nom,
                    'quantite': item.quantite,
                    'prix': float(produit.prix_stockage()),
                    'sous_total': float(item.prix_total())
                })
            
            # ✅ CORRECTION : Stocker la facture dans une variable
            facture = Facture.objects.create(
                utilisateur=paiement.utilisateur,
                paiement=paiement,
                produits=json.dumps(produits_list),
                sous_total=float(panier.total()),
                tva=float(panier.total() * 0.2),
                total=float(panier.total() * 1.2)
            )
            
            # ✅ CORRECTION : Utiliser la variable 'facture' maintenant définie
            try:
                from .utils import envoyer_facture_email
                envoyer_facture_email(facture)  # ← Maintenant 'facture' existe !
                print(f"✅ Email envoyé pour la facture {facture.numero_facture}")
            except Exception as e:
                print(f"⚠️ Erreur envoi email: {str(e)}")
            
            panier.est_valide = False
            panier.save()
    
    return JsonResponse({'status': 'success'})
@login_required
def confirmation_paiement(request, paiement_id):
    paiement = get_object_or_404(Paiement, id=paiement_id, utilisateur=request.user)
    
    panier = paiement.panier
    entrepot, _ = Entrepot.objects.get_or_create(id=1, defaults={'capacite_max': 100, 'nom': 'Dépôt principal'})
    
    # Calculer le nombre total de produits à stocker
    total_produits_a_stocker = 0
    for item in panier.items.all():
        total_produits_a_stocker += item.quantite
    
    # VERIFIER LA CAPACITE DE L'ENTREPOT
    places_utilisees = Produit.objects.filter(entrepot=entrepot, est_paye=True).count()
    places_restantes = entrepot.capacite_max - places_utilisees
    
    if total_produits_a_stocker > places_restantes:
        messages.error(request, f"Impossible de stocker {total_produits_a_stocker} produits. Places restantes: {places_restantes}")
        return redirect('voir_panier')
    
    # STOCKER LES PRODUITS
    if panier:
        for item in panier.items.all():
            produit = item.produit
            produit.est_paye = True
            produit.entrepot = entrepot
            produit.save()
    
    # Récupérer la réduction depuis la session
    reduction = request.session.get('derniere_reduction', 0)
    total_initial = float(paiement.montant) + float(reduction)
    
    # Récupérer ou créer la facture
    facture = Facture.objects.filter(paiement=paiement).first()
    
    produits_details = []
    sous_total = 0
    tva = 0
    total = 0
    
    if facture:
        produits_details = json.loads(facture.produits)
        sous_total = float(facture.sous_total)
        tva = float(facture.tva)
        total = float(facture.total)
    elif panier:
        for item in panier.items.all():
            if item.produit:
                prix_unitaire = float(item.prix_unitaire())
                prix_total = float(item.prix_total())
                produits_details.append({
                    'nom': item.produit.nom,
                    'quantite': item.quantite,
                    'prix_unitaire': prix_unitaire,
                    'sous_total': prix_total
                })
        
        sous_total_ht = float(paiement.montant)
        tva = sous_total_ht * 0.2
        total_ttc = sous_total_ht + tva
        
        if not facture and produits_details:
            facture = Facture.objects.create(
                utilisateur=request.user,
                paiement=paiement,
                produits=json.dumps(produits_details),
                sous_total=sous_total_ht,
                tva=tva,
                total=total_ttc
            )
            facture.refresh_from_db()
        
        sous_total = sous_total_ht
        total = total_ttc
    
    # ✅ ENVOI DE L'EMAIL
    if facture:
        try:
            from .utils import envoyer_facture_email
            email_envoye = envoyer_facture_email(facture)
            if email_envoye:
                print(f"✅ Email envoyé pour la facture {facture.numero_facture}")
                # Optionnel: ajouter un message à l'utilisateur
                # messages.success(request, "Un email avec votre facture vous a été envoyé !")
            else:
                print(f"⚠️ Échec envoi email pour {facture.numero_facture}")
        except Exception as e:
            print(f"⚠️ Erreur envoi email: {str(e)}")
    
    # Nettoyer la session
    if 'derniere_reduction' in request.session:
        del request.session['derniere_reduction']
    if 'code_promo' in request.session:
        del request.session['code_promo']
    
    return render(request, 'stock/confirmation.html', {
        'paiement': paiement,
        'facture': facture,
        'produits_details': produits_details,
        'sous_total': sous_total,
        'tva': tva,
        'total': total,
        'reduction': reduction,
        'total_initial': total_initial
    })
@login_required
def telecharger_facture(request, facture_id):
    """Télécharger la facture en PDF (admin peut tout voir)"""
    # Si l'utilisateur est admin, il peut voir toutes les factures
    if request.user.is_superuser or request.user.is_staff:
        facture = get_object_or_404(Facture, id=facture_id)
    else:
        facture = get_object_or_404(Facture, id=facture_id, utilisateur=request.user)
    
    try:
        from .utils import generer_facture_pdf
        pdf = generer_facture_pdf(facture)
        if pdf:
            response = pdf
            response['Content-Disposition'] = f'inline; filename="facture_{facture.numero_facture}.pdf"'
            return response
        else:
            messages.error(request, "Erreur lors de la génération du PDF")
            if request.user.is_superuser or request.user.is_staff:
                return redirect('admin_paiements')
            return redirect('mes_factures')
    except Exception as e:
        messages.error(request, f"Erreur: {str(e)}")
        if request.user.is_superuser or request.user.is_staff:
            return redirect('admin_paiements')
        return redirect('mes_factures')

@login_required
def mes_commandes(request):
    paiements = Paiement.objects.filter(utilisateur=request.user, statut='paye').order_by('-date_paiement')
    
    paiements_valides = []
    for paiement in paiements:
        if paiement.panier and paiement.panier.items.count() > 0:
            paiements_valides.append(paiement)
    
    return render(request, 'stock/mes_commandes.html', {'paiements': paiements_valides})

@login_required
def mes_factures(request):
    factures = Facture.objects.filter(utilisateur=request.user).order_by('-date_creation')
    
    for facture in factures:
        facture.produits_list = json.loads(facture.produits)
    
    return render(request, 'stock/mes_factures.html', {'factures': factures})

@login_required
def checkout_selection(request):
    if request.method == 'POST':
        selected_item_ids = request.POST.getlist('selected_items')
        
        if not selected_item_ids:
            messages.error(request, "Veuillez sélectionner au moins un produit à payer")
            return redirect('voir_panier')
        
        panier = Panier.objects.filter(utilisateur=request.user, est_valide=True).first()
        
        if not panier:
            messages.error(request, "Votre panier est vide")
            return redirect('voir_panier')
        
        # Récupérer le total après réduction depuis le formulaire
        total_apres_reduction = request.POST.get('total_apres_reduction', '0')
        try:
            total_apres_reduction = float(total_apres_reduction)
        except:
            total_apres_reduction = 0
        
        # Créer un panier temporaire avec les produits sélectionnés
        panier_temp = Panier.objects.create(utilisateur=request.user, est_valide=True)
        
        produits_selectionnes = []
        total_selectionne = 0  # ✅ Initialiser le total
        
        for item_id in selected_item_ids:
            item = get_object_or_404(PanierItem, id=item_id, panier=panier)
            PanierItem.objects.create(
                panier=panier_temp,
                produit=item.produit,
                quantite=item.quantite
            )
            
            prix_total = float(item.prix_total())  # ✅ Récupérer le prix total
            total_selectionne += prix_total  # ✅ Additionner
            
            produits_selectionnes.append({
                'id': item.id,
                'nom': item.produit.nom,
                'quantite': item.quantite,
                'prix_unitaire': float(item.prix_unitaire()),
                'total': prix_total
            })
        
        print(f"DEBUG - Total sélectionné calculé: {total_selectionne}")  # ✅ Debug
        
        # Transférer le code promo
        if 'code_promo' in request.session:
            request.session['temp_code_promo'] = request.session['code_promo'].copy()
            request.session['temp_total_apres_reduction'] = total_apres_reduction
        
        # Stocker dans la session
        request.session['produits_selectionnes'] = produits_selectionnes
        request.session['total_selectionne'] = total_selectionne  # ✅ Stocker le vrai total
        
        return redirect('checkout_temp', panier_temp_id=panier_temp.id)
    
    return redirect('voir_panier')
@login_required
def checkout_temp(request, panier_temp_id):
    panier_temp = get_object_or_404(Panier, id=panier_temp_id, utilisateur=request.user, est_valide=True)
    
    if panier_temp.items.count() == 0:
        messages.error(request, "Votre panier est vide")
        return redirect('voir_panier')
    
    # ✅ Récupérer le total sélectionné depuis la session
    total_selectionne = request.session.get('total_selectionne', panier_temp.total())
    
    # Récupérer les informations de réduction
    reduction = 0
    total_initial = panier_temp.total()
    total_apres_reduction = total_initial
    
    # Vérifier si on a un code promo
    if 'code_promo' in request.session:
        try:
            from .models import CodePromo
            code_promo_obj = CodePromo.objects.get(id=request.session['code_promo']['id'])
            montant_total = panier_temp.total()
            est_valide, message = code_promo_obj.est_valide(request.user, montant_total)
            
            if est_valide:
                reduction = code_promo_obj.calculer_reduction(montant_total)
                total_apres_reduction = montant_total - reduction
                request.session['code_promo']['reduction'] = float(reduction)
            else:
                del request.session['code_promo']
                messages.warning(request, message)
        except:
            if 'code_promo' in request.session:
                del request.session['code_promo']
    
    if total_apres_reduction < 0:
        total_apres_reduction = 0
    
    print(f"DEBUG - total_selectionne dans checkout_temp: {total_selectionne}")  # ✅ Debug
    
    if request.method == 'POST':
        total = float(total_apres_reduction)
        
        if total <= 0:
            messages.error(request, "Le montant à payer est invalide")
            return redirect('voir_panier')
        
        try:
            intent = stripe.PaymentIntent.create(
                amount=int(total * 100),
                currency='eur',
                metadata={
                    'user_id': request.user.id,
                    'username': request.user.username,
                    'temp_panier_id': panier_temp.id,
                    'code_promo': request.session.get('code_promo', {}).get('code', ''),
                    'reduction_appliquee': str(reduction)
                }
            )
            
            paiement = Paiement.objects.create(
                utilisateur=request.user,
                panier=panier_temp,
                montant=total,
                stripe_payment_intent_id=intent.id,
                statut='en_attente'
            )
            request.session['derniere_reduction'] = reduction
            
            if 'code_promo' in request.session and reduction > 0:
                try:
                    from .models import CodePromo
                    code_promo_obj = CodePromo.objects.get(id=request.session['code_promo']['id'])
                    code_promo_obj.utiliser(request.user, panier_temp, reduction)
                except:
                    pass
                del request.session['code_promo']
            
            return render(request, 'stock/paiement_stripe.html', {
                'panier': panier_temp,
                'paiement': paiement,
                'client_secret': intent.client_secret,
                'stripe_publishable_key': settings.STRIPE_PUBLISHABLE_KEY,
                'reduction': reduction,
                'total_initial': total_initial,
                'total_apres_reduction': total_apres_reduction
            })
            
        except stripe.error.StripeError as e:
            messages.error(request, f"Erreur de paiement: {str(e)}")
            return redirect('voir_panier')
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
            return redirect('voir_panier')
    
    return render(request, 'stock/checkout.html', {
        'panier': panier_temp,
        'reduction': reduction,
        'total_initial': total_initial,
        'total_apres_reduction': total_apres_reduction,
        'code_promo_applique': 'code_promo' in request.session,
        'total_selectionne': total_selectionne,  # ✅ Utiliser le vrai total
    })    
# ==================== ALERTES ET STATISTIQUES ====================

@login_required
def alertes(request):
    produits_alertes = Produit.objects.filter(
        utilisateur=request.user, est_paye=True,
        date_expiration__lte=date.today() + timedelta(days=3)
    ).order_by('date_expiration')
    return render(request, 'stock/alertes.html', {'produits_alertes': produits_alertes})


@login_required
def statistiques(request):
    from datetime import date, timedelta
    from django.db.models import Count
    
    today = date.today()
    
    # Récupérer tous les produits payés de l'utilisateur
    produits = Produit.objects.filter(utilisateur=request.user, est_paye=True)
    
    # Statistiques de base
    total_produits = produits.count()
    produits_expires = produits.filter(date_expiration__lt=today).count()
    produits_proches = produits.filter(
        date_expiration__gte=today,
        date_expiration__lte=today + timedelta(days=3)
    ).count()
    produits_valides = total_produits - produits_expires - produits_proches
    
    # Taux de gaspillage
    taux_gaspillage = (produits_expires / total_produits * 100) if total_produits > 0 else 0
    
    # Données par catégorie
    categories_data = []
    categories = produits.values('categorie__categorie').annotate(
        count=Count('id')
    ).order_by('-count')
    
    for cat in categories:
        categorie_nom = dict(CategorieTarif.CATEGORIES).get(cat['categorie__categorie'], cat['categorie__categorie'])
        categories_data.append({
            'nom': categorie_nom,
            'count': cat['count']
        })
    
    context = {
        'total_produits': total_produits,
        'produits_valides': produits_valides,
        'produits_proches': produits_proches,
        'produits_expires': produits_expires,
        'taux_gaspillage': taux_gaspillage,
        'categories_data': categories_data,
    }
    return render(request, 'stock/statistiques.html', context)

@login_required
def produits_perissables(request):
    today = date.today()
    produits_expires = Produit.objects.filter(utilisateur=request.user, est_paye=True, date_expiration__lt=today)
    produits_proches = Produit.objects.filter(
        utilisateur=request.user, est_paye=True,
        date_expiration__gte=today,
        date_expiration__lte=today + timedelta(days=3)
    )
    return render(request, 'stock/produits_perissables.html', {
        'produits_expires': produits_expires,
        'produits_proches': produits_proches
    })


# ==================== ADMIN TARIFS ====================

@login_required
def gestion_tarifs(request):
    is_admin = request.user.is_superuser or request.user.is_staff
    
    if request.method == 'POST' and is_admin:
        categorie_id = request.POST.get('categorie_id')
        nouveau_prix = request.POST.get('prix_par_jour')
        try:
            tarif = get_object_or_404(CategorieTarif, id=categorie_id)
            tarif.prix_par_jour = nouveau_prix
            tarif.save()
            messages.success(request, f"Tarif mis a jour pour {tarif.get_categorie_display()}")
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
        return redirect('gestion_tarifs')
    
    tarifs = CategorieTarif.objects.all()
    return render(request, 'stock/gestion_tarifs.html', {
        'tarifs': tarifs,
        'is_admin': is_admin
    })


# ==================== API ADMIN ====================

@staff_member_required
def admin_stats(request):
    from django.db.models import Sum
    total_users = User.objects.count()
    total_products = Produit.objects.count()
    total_ca = Paiement.objects.filter(statut='paye').aggregate(Sum('montant'))['montant__sum'] or 0
    total_categories = CategorieTarif.objects.count()
    
    return JsonResponse({
        'total_users': total_users,
        'total_products': total_products,
        'total_ca': float(total_ca),
        'total_categories': total_categories,
    })

# ==================== GESTION DU PROFIL UTILISATEUR ====================

@login_required
def mon_profil(request):
    try:
        profil = request.user.profil
    except:
        profil = ProfilUtilisateur.objects.create(
            utilisateur=request.user,
            nom=request.user.last_name,
            prenom=request.user.first_name,
            cin='',
            telephone='',
            adresse='',
            secteur='particulier',
            type_produit_prefere='autres'
        )
    
    return render(request, 'stock/mon_profil.html', {'profil': profil})


@login_required
def modifier_profil(request):
    try:
        profil = request.user.profil
    except:
        profil = ProfilUtilisateur.objects.create(
            utilisateur=request.user,
            nom=request.user.last_name,
            prenom=request.user.first_name,
            cin='',
            telephone='',
            adresse='',
            secteur='particulier',
            type_produit_prefere='autres'
        )
    
    if request.method == 'POST':
        nom = request.POST.get('nom')
        prenom = request.POST.get('prenom')
        telephone = request.POST.get('telephone')
        adresse = request.POST.get('adresse')
        secteur = request.POST.get('secteur')
        type_produit_prefere = request.POST.get('type_produit_prefere')
        type_produit_manuel = request.POST.get('type_produit_manuel', '')
        
        profil.nom = nom
        profil.prenom = prenom
        profil.telephone = telephone
        profil.adresse = adresse
        profil.secteur = secteur
        profil.type_produit_prefere = type_produit_prefere
        if type_produit_prefere == 'autres':
            profil.type_produit_manuel = type_produit_manuel
        else:
            profil.type_produit_manuel = ''
        profil.save()
        
        request.user.first_name = prenom
        request.user.last_name = nom
        request.user.save()
        
        messages.success(request, "Votre profil a été modifié avec succès !")
        return redirect('mon_profil')
    
    return render(request, 'stock/modifier_profil.html', {'profil': profil})

import random
from django.core.mail import send_mail
from django.contrib.auth import update_session_auth_hash

reset_codes = {}

def mot_passe_oublie(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        try:
            user = User.objects.get(email=email)
            code = str(random.randint(100000, 999999))
            reset_codes[email] = {'code': code, 'user_id': user.id}
            
            try:
                send_mail(
                    'Réinitialisation de votre mot de passe - StockFlow',
                    f'Bonjour {user.username},\n\nVoici votre code : {code}\n\nValable 10 minutes.',
                    settings.DEFAULT_FROM_EMAIL,
                    [email],
                    fail_silently=False,
                )
                messages.success(request, f"Code envoyé à {email}")
                request.session['reset_email'] = email
                return redirect('verifier_code')
            except:
                messages.error(request, "Erreur d'envoi d'email")
        except User.DoesNotExist:
            messages.error(request, "Aucun compte associé à cet email")
    
    return render(request, 'stock/mot_passe_oublie.html')


def verifier_code(request):
    email = request.session.get('reset_email')
    if not email:
        return redirect('mot_passe_oublie')
    
    if request.method == 'POST':
        code_saisi = request.POST.get('code')
        if email in reset_codes and reset_codes[email]['code'] == code_saisi:
            request.session['code_verifie'] = True
            return redirect('reinitialiser_mot_passe')
        else:
            messages.error(request, "Code incorrect")
    
    return render(request, 'stock/verifier_code.html', {'email': email})


def reinitialiser_mot_passe(request):
    email = request.session.get('reset_email')
    if not email or not request.session.get('code_verifie'):
        return redirect('mot_passe_oublie')
    
    if request.method == 'POST':
        nouveau = request.POST.get('new_password')
        confirmer = request.POST.get('confirm_password')
        
        if nouveau != confirmer:
            messages.error(request, "Les mots de passe ne correspondent pas")
            return redirect('reinitialiser_mot_passe')
        
        if len(nouveau) < 6:
            messages.error(request, "Minimum 6 caractères")
            return redirect('reinitialiser_mot_passe')
        
        try:
            user = User.objects.get(email=email)
            user.set_password(nouveau)
            user.save()
            del reset_codes[email]
            request.session.flush()
            messages.success(request, "Mot de passe réinitialisé ! Connectez-vous.")
            return redirect('connexion')
        except:
            messages.error(request, "Erreur")
    
    return render(request, 'stock/reinitialiser_mot_passe.html')


# ==================== VÉRIFICATION ADMIN ====================

def is_admin(user):
    return user.is_superuser or user.is_staff


# ==================== DASHBOARD ADMIN ====================

@login_required
@user_passes_test(is_admin)
def admin_dashboard(request):
    total_users = User.objects.count()
    total_products = Produit.objects.count()
    total_paiements = Paiement.objects.filter(statut='paye').aggregate(Sum('montant'))['montant__sum'] or 0
    total_categories = CategorieTarif.objects.count()
    
    demandes_espace_attente = DemandeEspace.objects.filter(statut='en_attente').order_by('-date_demande')
    demandes_espace_traitees = DemandeEspace.objects.exclude(statut='en_attente').order_by('-date_traitement')
    
    context = {
        'total_users': total_users,
        'total_products': total_products,
        'total_paiements': total_paiements,
        'total_categories': total_categories,
        'derniers_utilisateurs': User.objects.order_by('-date_joined')[:5],
        'derniers_produits': Produit.objects.order_by('-date_creation')[:5],
        'derniers_paiements': Paiement.objects.filter(statut='paye').order_by('-date_paiement')[:5],
        'demandes_espace_attente': demandes_espace_attente,
        'demandes_espace_traitees': demandes_espace_traitees,
    }
    return render(request, 'admin/dashboard.html', context)

# ==================== GESTION UTILISATEURS (ADMIN) ====================

@login_required
@user_passes_test(is_admin)
def admin_utilisateurs(request):
    utilisateurs = User.objects.all().order_by('-date_joined')
    return render(request, 'admin/utilisateurs.html', {'utilisateurs': utilisateurs})


@login_required
@user_passes_test(is_admin)
def admin_utilisateur_detail(request, user_id):
    utilisateur = get_object_or_404(User, id=user_id)
    produits = Produit.objects.filter(utilisateur=utilisateur)
    paiements = Paiement.objects.filter(utilisateur=utilisateur)
    return render(request, 'admin/utilisateur_detail.html', {
        'utilisateur': utilisateur,
        'produits': produits,
        'paiements': paiements
    })


@login_required
@user_passes_test(is_admin)
def admin_supprimer_utilisateur(request, user_id):
    utilisateur = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        nom = utilisateur.username
        utilisateur.delete()
        messages.success(request, f"Utilisateur {nom} supprimé")
        return redirect('admin_utilisateurs')
    return render(request, 'admin/supprimer_utilisateur.html', {'utilisateur': utilisateur})


# ==================== GESTION PRODUITS (ADMIN) ====================

@login_required
@user_passes_test(is_admin)
def admin_produits(request):
    """Liste de tous les produits PAYÉS uniquement"""
    # Filtrer uniquement les produits payés
    produits = Produit.objects.filter(est_paye=True).order_by('-date_creation')
    
    # Afficher le nombre dans la console pour déboguer
    print(f"=== PRODUITS PAYÉS ===")
    print(f"Total: {produits.count()}")
    for p in produits:
        print(f"- {p.nom} (x{p.quantite}) - Utilisateur: {p.utilisateur.username} - Payé: {p.est_paye}")
    
    return render(request, 'admin/produits.html', {'produits': produits})

@login_required
@user_passes_test(is_admin)
def admin_supprimer_produit(request, produit_id):
    produit = get_object_or_404(Produit, id=produit_id)
    if request.method == 'POST':
        nom = produit.nom
        produit.delete()
        messages.success(request, f"Produit {nom} supprimé")
        return redirect('admin_produits')
    return render(request, 'admin/supprimer_produit.html', {'produit': produit})


# ==================== GESTION PAIEMENTS (ADMIN) ====================
@login_required
@user_passes_test(is_admin)
def admin_paiements(request):
    """Liste des paiements avec facture PDF et pagination"""
    paiements_list = Paiement.objects.all().order_by('-date_paiement')
    
    # Ajouter les infos de facture
    for p in paiements_list:
        try:
            facture = Facture.objects.get(paiement=p)
            p.facture_id = facture.id
            p.has_facture = True
        except Facture.DoesNotExist:
            p.has_facture = False
            p.facture_id = None
    
    # Calculer les vrais totaux
    total_encaisse = Paiement.objects.filter(statut='paye').aggregate(Sum('montant'))['montant__sum'] or 0
    total_paye_count = Paiement.objects.filter(statut='paye').count()
    total_factures = Facture.objects.count()
    total_paiements = paiements_list.count()
    total_en_attente = Paiement.objects.filter(statut='en_attente').count()
    
    # Pagination (10 éléments par page)
    paginator = Paginator(paiements_list, 10)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'admin/paiements.html', {
        'paiements': paiements_list,
        'page_obj': page_obj,
        'total_encaisse': total_encaisse,
        'total_paye_count': total_paye_count,
        'total_factures': total_factures,
        'total_paiements': total_paiements,
        'total_en_attente': total_en_attente,
    })

@user_passes_test(is_admin)
def admin_tarifs(request):
    """Gestion des tarifs par l'admin"""
    if request.method == 'POST':
        tarif_id = request.POST.get('tarif_id')
        nouveau_prix = request.POST.get('prix_par_jour')
        try:
            tarif = get_object_or_404(CategorieTarif, id=tarif_id)
            tarif.prix_par_jour = nouveau_prix
            tarif.save()
            messages.success(request, f"Tarif modifié pour {tarif.get_categorie_display()}")
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
        return redirect('admin_tarifs')
    
    tarifs = CategorieTarif.objects.all()
    return render(request, 'admin/tarifs.html', {'tarifs': tarifs})
@login_required
@user_passes_test(is_admin)
def admin_statistiques(request):
    """Statistiques avancées"""
    
    # Date du jour
    date_aujourdhui = date.today()
    
    # Statistiques générales
    total_users = User.objects.count()
    total_products = Produit.objects.filter(est_paye=True).count()
    total_paiements = Paiement.objects.filter(statut='paye').count()
    total_ca = Paiement.objects.filter(statut='paye').aggregate(Sum('montant'))['montant__sum'] or 0
    
    # Produits par catégorie (seulement les produits payés)
    produits_par_categorie = CategorieTarif.objects.annotate(
        total=Count('produit', filter=models.Q(produit__est_paye=True))
    ).filter(total__gt=0)
    
    # Chiffre d'affaires par mois
    ca_par_mois = Paiement.objects.filter(statut='paye').annotate(
        mois=TruncMonth('date_paiement')
    ).values('mois').annotate(
        total=Sum('montant')
    ).order_by('-mois')[:12]
    
    # Dernières factures
    dernieres_factures = Facture.objects.all().order_by('-date_creation')[:10]
    
    context = {
        'date_aujourdhui': date_aujourdhui,
        'total_users': total_users,
        'total_products': total_products,
        'total_paiements': total_paiements,
        'total_ca': total_ca,
        'produits_par_categorie': produits_par_categorie,
        'ca_par_mois': ca_par_mois,
        'dernieres_factures': dernieres_factures,
    }
    return render(request, 'admin/statistiques.html', context)
@login_required
@user_passes_test(is_admin)
def admin_mon_profil(request):
    """Afficher le profil de l'admin"""
    try:
        profil = request.user.profil
    except:
        profil = ProfilUtilisateur.objects.create(
            utilisateur=request.user,
            nom=request.user.last_name or request.user.username,
            prenom=request.user.first_name or request.user.username,
            cin='ADMIN001',
            telephone='',
            adresse='',
            secteur='particulier',
            type_produit_prefere='autres'
        )
    return render(request, 'admin/mon_profil.html', {'profil': profil, 'user': request.user})


@login_required
@user_passes_test(is_admin)
def admin_modifier_profil(request):
    """Modifier le profil de l'admin (sans secteur)"""
    try:
        profil = request.user.profil
    except:
        profil = ProfilUtilisateur.objects.create(
            utilisateur=request.user,
            nom=request.user.last_name or request.user.username,
            prenom=request.user.first_name or request.user.username,
            cin='ADMIN001',
            telephone='',
            adresse='',
            secteur='particulier',  # Valeur par défaut pour éviter l'erreur
            type_produit_prefere='autres'
        )
    
    if request.method == 'POST':
        nom = request.POST.get('nom', '')
        prenom = request.POST.get('prenom', '')
        telephone = request.POST.get('telephone', '')
        adresse = request.POST.get('adresse', '')
        
        profil.nom = nom
        profil.prenom = prenom
        profil.telephone = telephone
        profil.adresse = adresse
        # secteur garde sa valeur existante
        profil.save()
        
        request.user.first_name = prenom
        request.user.last_name = nom
        request.user.save()
        
        messages.success(request, "Votre profil a été modifié avec succès !")
        return redirect('admin_mon_profil')
    
    return render(request, 'admin/modifier_profil.html', {'profil': profil, 'user': request.user})

# ==================== GESTION DES CODES PROMO (ADMIN) ====================
# Ajoutez ces fonctions à la fin de votre views.py, avant la dernière ligne

@login_required
@user_passes_test(is_admin)
def admin_activer_desactiver_code_promo(request, code_id):
    """Activer/désactiver un code promo"""
    from .models import CodePromo
    
    code_promo = get_object_or_404(CodePromo, id=code_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'activer':
            code_promo.statut = 'actif'
            messages.success(request, f'Code promo "{code_promo.code}" activé')
        elif action == 'desactiver':
            code_promo.statut = 'inactif'
            messages.success(request, f'Code promo "{code_promo.code}" désactivé')
        code_promo.save()
    
    return redirect('admin_codes_promo')


@login_required
@user_passes_test(is_admin)
def admin_codes_promo(request):
    """Page d'administration des codes promo"""
    from django.core.paginator import Paginator
    from .models import CodePromo, UtilisationCodePromo
    from django.db.models import Q, Sum
    from django.utils import timezone  # ✅ Ajoute cet import
    
    # ✅ Met à jour les codes expirés automatiquement
    now = timezone.now()
    CodePromo.objects.filter(statut='actif', date_fin__lt=now).update(statut='expire')
    
    # Filtres
    statut_filter = request.GET.get('statut', '')
    recherche = request.GET.get('recherche', '')
    
    codes = CodePromo.objects.all()
    
    if statut_filter:
        codes = codes.filter(statut=statut_filter)
    
    if recherche:
        codes = codes.filter(
            Q(code__icontains=recherche) |
            Q(description__icontains=recherche)
        )
    
    # Pagination
    paginator = Paginator(codes, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Statistiques
    stats = {
        'total': CodePromo.objects.count(),
        'actifs': CodePromo.objects.filter(statut='actif').count(),
        'expires': CodePromo.objects.filter(statut='expire').count(),
        'epuises': CodePromo.objects.filter(statut='epuise').count(),
        'utilisations_total': UtilisationCodePromo.objects.count(),
        'reduction_total': UtilisationCodePromo.objects.aggregate(Sum('montant_reduction'))['montant_reduction__sum'] or 0,
    }
    
    context = {
        'codes': page_obj,
        'stats': stats,
        'statut_filter': statut_filter,
        'recherche': recherche,
    }
    return render(request, 'admin/codes_promo.html', context)
@login_required
@user_passes_test(is_admin)
def admin_ajouter_code_promo(request):
    """Ajouter un code promo"""
    from .models import CodePromo
    from datetime import datetime
    
    if request.method == 'POST':
        code = request.POST.get('code', '').upper().strip()
        description = request.POST.get('description', '')
        type_reduction = request.POST.get('type_reduction')
        valeur_reduction = request.POST.get('valeur_reduction')
        date_debut = request.POST.get('date_debut')
        date_fin = request.POST.get('date_fin')
        montant_minimum = request.POST.get('montant_minimum') or None
        montant_maximum_reduction = request.POST.get('montant_maximum_reduction') or None
        utilisation_max = request.POST.get('utilisation_max', 1)
        utilisation_par_utilisateur = request.POST.get('utilisation_par_utilisateur', 1)
        premier_achat = request.POST.get('premier_achat') == 'on'
        
        # Validations
        erreurs = []
        
        if not code:
            erreurs.append("Le code promo est requis")
        
        if CodePromo.objects.filter(code=code).exists():
            erreurs.append(f"Le code promo '{code}' existe déjà")
        
        if not valeur_reduction:
            erreurs.append("La valeur de réduction est requise")
        else:
            valeur_reduction = float(valeur_reduction)
            if type_reduction == 'pourcentage' and valeur_reduction > 100:
                erreurs.append("Le pourcentage ne peut pas dépasser 100%")
        
        if not date_debut or not date_fin:
            erreurs.append("Les dates de début et fin sont requises")
        else:
            date_debut = datetime.strptime(date_debut, '%Y-%m-%dT%H:%M')
            date_fin = datetime.strptime(date_fin, '%Y-%m-%dT%H:%M')
            if date_debut >= date_fin:
                erreurs.append("La date de fin doit être après la date de début")
        
        if erreurs:
            for erreur in erreurs:
                messages.error(request, erreur)
        else:
            code_promo = CodePromo.objects.create(
                code=code,
                description=description,
                type_reduction=type_reduction,
                valeur_reduction=valeur_reduction,
                date_debut=date_debut,
                date_fin=date_fin,
                montant_minimum=montant_minimum,
                montant_maximum_reduction=montant_maximum_reduction,
                utilisation_max=int(utilisation_max),
                utilisation_par_utilisateur=int(utilisation_par_utilisateur),
                premier_achat=premier_achat,
                cree_par=request.user
            )
            messages.success(request, f'Code promo "{code}" créé avec succès!')
            return redirect('admin_codes_promo')
    
    return render(request, 'admin/ajouter_code_promo.html')


@login_required
@user_passes_test(is_admin)
def admin_modifier_code_promo(request, code_id):
    """Modifier un code promo"""
    from .models import CodePromo
    from datetime import datetime
    
    code_promo = get_object_or_404(CodePromo, id=code_id)
    
    if request.method == 'POST':
        code = request.POST.get('code', '').upper().strip()
        description = request.POST.get('description', '')
        type_reduction = request.POST.get('type_reduction')
        valeur_reduction = request.POST.get('valeur_reduction')
        date_debut = request.POST.get('date_debut')
        date_fin = request.POST.get('date_fin')
        montant_minimum = request.POST.get('montant_minimum') or None
        montant_maximum_reduction = request.POST.get('montant_maximum_reduction') or None
        utilisation_max = request.POST.get('utilisation_max', 1)
        utilisation_par_utilisateur = request.POST.get('utilisation_par_utilisateur', 1)
        premier_achat = request.POST.get('premier_achat') == 'on'
        
        # Validations
        erreurs = []
        
        if not code:
            erreurs.append("Le code promo est requis")
        
        if CodePromo.objects.filter(code=code).exclude(id=code_id).exists():
            erreurs.append(f"Le code promo '{code}' existe déjà")
        
        if not valeur_reduction:
            erreurs.append("La valeur de réduction est requise")
        else:
            valeur_reduction = float(valeur_reduction)
            if type_reduction == 'pourcentage' and valeur_reduction > 100:
                erreurs.append("Le pourcentage ne peut pas dépasser 100%")
        
        if not date_debut or not date_fin:
            erreurs.append("Les dates de début et fin sont requises")
        else:
            date_debut = datetime.strptime(date_debut, '%Y-%m-%dT%H:%M')
            date_fin = datetime.strptime(date_fin, '%Y-%m-%dT%H:%M')
            if date_debut >= date_fin:
                erreurs.append("La date de fin doit être après la date de début")
        
        if erreurs:
            for erreur in erreurs:
                messages.error(request, erreur)
        else:
            code_promo.code = code
            code_promo.description = description
            code_promo.type_reduction = type_reduction
            code_promo.valeur_reduction = valeur_reduction
            code_promo.date_debut = date_debut
            code_promo.date_fin = date_fin
            code_promo.montant_minimum = montant_minimum
            code_promo.montant_maximum_reduction = montant_maximum_reduction
            code_promo.utilisation_max = int(utilisation_max)
            code_promo.utilisation_par_utilisateur = int(utilisation_par_utilisateur)
            code_promo.premier_achat = premier_achat
            code_promo.save()
            
            messages.success(request, f'Code promo "{code}" modifié avec succès!')
            return redirect('admin_codes_promo')
    
    # Formater les dates pour le formulaire HTML
    date_debut = code_promo.date_debut.strftime('%Y-%m-%dT%H:%M') if code_promo.date_debut else ''
    date_fin = code_promo.date_fin.strftime('%Y-%m-%dT%H:%M') if code_promo.date_fin else ''
    
    context = {
        'code_promo': code_promo,
        'date_debut': date_debut,
        'date_fin': date_fin,
    }
    return render(request, 'admin/modifier_code_promo.html', context)


@login_required
@user_passes_test(is_admin)
def admin_supprimer_code_promo(request, code_id):
    """Supprimer un code promo"""
    from .models import CodePromo
    
    code_promo = get_object_or_404(CodePromo, id=code_id)
    
    if request.method == 'POST':
        code = code_promo.code
        code_promo.delete()
        messages.success(request, f'Code promo "{code}" supprimé avec succès!')
        return redirect('admin_codes_promo')
    
    return render(request, 'admin/supprimer_code_promo.html', {'code_promo': code_promo})


@login_required
@user_passes_test(is_admin)
def admin_utilisations_code_promo(request, code_id):
    """Voir les utilisations d'un code promo"""
    from .models import CodePromo
    
    code_promo = get_object_or_404(CodePromo, id=code_id)
    utilisations = code_promo.utilisations.all().order_by('-date_utilisation')
    
    context = {
        'code_promo': code_promo,
        'utilisations': utilisations,
    }
    return render(request, 'admin/utilisations_code_promo.html', context)


# ==================== APPLIQUER CODE PROMO DANS LE PANIER ====================

@login_required
def appliquer_code_promo(request):
    """Appliquer un code promo au panier"""
    from .models import CodePromo, Panier
    
    if request.method == 'POST':
        code = request.POST.get('code', '').upper().strip()
        
        if not code:
            messages.error(request, "Veuillez entrer un code promo")
            return redirect('voir_panier')
        
        # Récupérer le panier
        panier = Panier.objects.filter(utilisateur=request.user, est_valide=True).first()
        if not panier or panier.items.count() == 0:
            messages.error(request, "Votre panier est vide")
            return redirect('voir_panier')
        
        # Chercher le code promo
        try:
            code_promo = CodePromo.objects.get(code=code)
            
            # Vérifier validité
            montant_total = panier.total()
            est_valide, message = code_promo.est_valide(request.user, montant_total)
            
            if est_valide:
                # Calculer la réduction
                reduction = code_promo.calculer_reduction(montant_total)
                
                # Sauvegarder dans la session
                request.session['code_promo'] = {
                    'id': code_promo.id,
                    'code': code_promo.code,
                    'reduction': float(reduction),
                    'type': code_promo.type_reduction,
                    'valeur': float(code_promo.valeur_reduction)
                }
                
                messages.success(request, f'Code promo "{code}" appliqué! Réduction de {reduction:.2f}€')
            else:
                messages.error(request, message)
                
        except CodePromo.DoesNotExist:
            messages.error(request, "Code promo invalide")
    
    return redirect('voir_panier')


@login_required
def retirer_code_promo(request):
    """Retirer le code promo du panier"""
    if 'code_promo' in request.session:
        del request.session['code_promo']
        messages.success(request, "Code promo retiré")
    return redirect('voir_panier')


def traiter_demande_espace(request):
    if request.method == 'POST':
        demande_id = request.POST.get('demande_id')
        action = request.POST.get('action')
        
        demande = DemandeEspace.objects.get(id=demande_id)
        
        if action == 'confirmer':
            demande.statut = 'confirmee'
            demande.date_traitement = timezone.now()
            
            # ✅ Récupère l'entrepôt de l'utilisateur
            entrepot, created = Entrepot.objects.get_or_create(
                utilisateur=demande.utilisateur,
                defaults={'capacite_max': 1000, 'nom': f"Entrepôt de {demande.utilisateur.username}"}
            )
            
            # Augmente la capacité
            ancienne_capacite = entrepot.capacite_max
            entrepot.capacite_max += demande.places_demandees
            entrepot.save()
            
            messages.success(
                request, 
                f"Demande confirmée pour {demande.utilisateur.username}. "
                f"Capacité: {ancienne_capacite} → {entrepot.capacite_max} places (+{demande.places_demandees})"
            )
            
        elif action == 'refuser':
            demande.statut = 'refusee'
            demande.date_traitement = timezone.now()
            messages.warning(request, f"Demande refusée pour {demande.utilisateur.username}")
        
        demande.save()
    
    return redirect('dashboard')
def demande_espace(request):
    if request.method == 'POST':
        places = request.POST.get('places_demandees')
        remarque = request.POST.get('remarque', '')
        
        # Vérifie que l'utilisateur est connecté
        if request.user.is_authenticated:
            demande = DemandeEspace.objects.create(
                utilisateur=request.user,
                places_demandees=places,
                remarque=remarque,
                statut='en_attente'
            )
            print(f"Demande créée : ID={demande.id}, User={demande.utilisateur.username}, Places={demande.places_demandees}")  # Debug
            messages.success(request, "Votre demande a été envoyée à l'administrateur.")
        else:
            messages.error(request, "Vous devez être connecté.")
    
    return redirect('dashboard')

@login_required
@user_passes_test(is_admin)
def admin_supprimer_utilisateur(request, user_id):
    utilisateur = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        nom = utilisateur.username
        utilisateur.delete()
        messages.success(request, f"Utilisateur {nom} supprimé avec succès")
        return redirect('admin_utilisateurs')
    
    # Si pas de POST, afficher la page de confirmation
    return render(request, 'admin/supprimer_utilisateur.html', {'utilisateur': utilisateur})