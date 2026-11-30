import os
import time
import smtplib
import pandas as pd
from email.mime.text import MIMEText
from jobspy import scrape_jobs
from google import genai

# 1. Configuration des recherches par ville (par ordre de priorité)
villes = [
    ("Nantes, France", "Priorité 1 - Nantes"),
    ("Rennes, France", "Priorité 2 - Rennes"),
    ("Angers, France", "Priorité 2 - Angers"),
    ("Paris, France", "Plan Z - Paris")
]

requetes = [
    "alternance design graphique direction artistique",
    "alternance UX UI designer",
    "alternance communication visuelle photo video"
]

toutes_offres = []

for ville, label_ville in villes:
    for req in requetes:
        try:
            jobs = scrape_jobs(
                site_name=["indeed"],
                search_term=req,
                location=ville,
                results_wanted=12,
                hours_old=48,
                country_indeed="France"
            )
            if not jobs.empty:
                jobs["priorite_ville"] = label_ville
                toutes_offres.append(jobs)
            time.sleep(1.5)
        except Exception as e:
            print(f"Erreur sur {ville} ({req}) : {e}")

if not toutes_offres:
    print("Aucune nouvelle offre trouvée aujourd'hui.")
    exit()

# Fusion et suppression des doublons
df_final = pd.concat(toutes_offres, ignore_index=True)
df_final = df_final.drop_duplicates(subset=["job_url"])

# 2. Formatage des offres brutes
offres_texte = ""
for _, row in df_final.iterrows():
    offres_texte += (
        f"- [{row['priorite_ville']}] Poste : {row['title']} | Entreprise : {row['company']} | Lieu : {row['location']}\n"
        f"  Lien : {row['job_url']}\n"
        f"  Extrait : {str(row['description'])[:650]}...\n\n"
    )

# 3. Tri intelligent avec découverte automatique des modèles disponibles et retries
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = f"""Tu es un recruteur expert spécialisé dans les métiers créatifs et digitaux.
Tu assistes Morgane Langlois dans sa recherche d'alternance pour son Mastère en Direction Artistique & Design Graphique (ECV Nantes).

PROFIL DE MORGANE (CV) :
- Contrat recherché : Alternance (apprentissage ou pro) de 1 à 2 ans, niveau Bac+4 / Master.
- Rythme : 4 jours en entreprise / 1 jour en formation (le jeudi).
- Compétences clés : Direction Artistique, Design Graphique, UX/UI Design (Figma, Adobe XD, refonte web, parcours utilisateurs), Communication visuelle, Photographie (prises de vue produits e-shop, Lightroom) et Vidéo / Motion (Premiere Pro, After Effects, C4D).
- Expériences à valoriser : Restoflash (refonte desktop, UX, vitrophanies, tutoriels), Curiosity Lab (visuels réseaux sociaux, calendrier éditorial, photo produits e-shop), Mapstr (workshop Product Designer, wireframing), Evendia (identité visuelle, tests utilisateurs).
- Localisations par ordre de préférence : 1. Nantes | 2. Rennes et Angers | 3. Paris (Plan Z, uniquement si très belle opportunité).

CONSIGNES DE TRI :
Analyse les offres ci-dessous et garde UNIQUEMENT les vraies alternances (niveau Bac+3/4/5) dans la communication, le graphisme, la DA, l'UX/UI, la photo ou la vidéo.
Écarte impérativement : les stages, les CDI, les CDD, les freelances, les postes purement développement web, et les offres exigeant un rythme incompatible (ex: 3 semaines entreprise / 1 semaine école).
Pour Paris (Plan Z), sois très sélectif : ne garde que les postes très qualitatifs en DA, UX/UI ou création visuelle.

FORMAT DE RÉPONSE :
Classe les offres retenues par ordre de priorité géographique (Nantes en premier, puis Rennes/Angers, puis Paris).
Pour chaque offre, affiche :
- **[Ville - Priorité] Titre du poste — Entreprise**
- **Ce qu'ils cherchent :** résumé en 2 lignes max.
- **L'angle d'attaque CV/Portfolio :** quelle expérience précise mettre en avant (Restoflash, Curiosity Lab, Mapstr ou Evendia) et quelles compétences (Figma, Suite Adobe, photo/vidéo).
- **Lien direct :** URL

Si aucune offre ne correspond vraiment, réponds exactement : AUCUNE_OFFRE.

Offres brutes à analyser :
{offres_texte}"""

# Récupération automatique de tous les modèles Flash/Pro actifs sur ta clé API
modeles_dispos = []
try:
    for m in client.models.list():
        nom = m.name.replace("models/", "")
        if "gemini" in nom and ("flash" in nom or "pro" in nom) and "image" not in nom and "audio" not in nom:
            modeles_dispos.append(nom)
except Exception as e:
    print(f"Impossible de lister les modèles : {e}")

if not modeles_dispos:
    modeles_dispos = ["gemini-3.8-flash"]

resultat = None

for modele in modeles_dispos:
    for tentative in range(1, 4): # Jusqu'à 3 essais par modèle si 503
        try:
            print(f"Tentative {tentative} avec {modele}...")
            response = client.models.generate_content(
                model=modele,
                contents=prompt,
            )
            resultat = response.text.strip()
            break
        except Exception as e:
            print(f"Échec sur {modele} (essai {tentative}) : {e}")
            if "503" in str(e) or "UNAVAILABLE" in str(e):
                time.sleep(15 * tentative) # Attend 15s puis 30s avant de réessayer
            else:
                break # Passe directement au modèle suivant si ce n'est pas une erreur 503
    if resultat:
        break

if not resultat:
    raise RuntimeError(f"Tous les modèles testés ont échoué : {modeles_dispos}")

if "AUCUNE_OFFRE" in resultat:
    print("Aucune offre pertinente après filtrage IA.")
    exit()

# 4. Envoi par email
expediteur = os.environ["EMAIL_SENDER"]
mot_de_passe = os.environ["EMAIL_PASSWORD"]

msg = MIMEText(resultat, "plain", "utf-8")
msg["Subject"] = "🎨 Veille Alternance (Nantes / Rennes / Angers / Paris) - Nouvelles offres"
msg["From"] = expediteur
msg["To"] = expediteur

with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
    server.login(expediteur, mot_de_passe)
    server.send_message(msg)

print("Email envoyé avec succès !")
