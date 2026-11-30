import os
import smtplib
from email.mime.text import MIMEText
from jobspy import scrape_jobs
from google import genai

# 1. Recherche des offres sur LinkedIn et Indeed à Nantes (dernières 24h)
jobs = scrape_jobs(
    site_name=["indeed", "linkedin"],
    search_term="alternance design graphique UX UI direction artistique",
    location="Nantes, France",
    results_wanted=20,
    hours_old=24,
    country_indeed="France"
)

if jobs.empty:
    print("Aucune nouvelle offre trouvée aujourd'hui.")
    exit()

# 2. Formatage des offres brutes
offres_texte = ""
for _, row in jobs.iterrows():
    offres_texte += (
        f"- Poste : {row['title']} | Entreprise : {row['company']} | Lieu : {row['location']}\n"
        f"  Lien : {row['job_url']}\n"
        f"  Extrait : {str(row['description'])[:700]}...\n\n"
    )

# 3. Tri et synthèse par Gemini
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = f"""Tu es un assistant spécialisé dans le recrutement créatif.
Analyse ces offres trouvées aujourd'hui et garde UNIQUEMENT les vraies alternances (contrat d'apprentissage ou de professionnalisation) en design graphique, direction artistique, communication visuelle ou UX/UI à Nantes et sa périphérie proche (niveau Bac+4 / Master).
Écarte impérativement les stages, les CDI, les CDD, les freelances et les postes purement développement web.

Pour chaque offre retenue, présente :
- Le titre du poste et l'entreprise
- Les missions principales en 2 lignes
- Ce qu'il faut mettre en avant dans un portfolio pour ce poste
- Le lien direct

Si aucune offre ne correspond vraiment, réponds exactement : AUCUNE_OFFRE.

Offres brutes :
{offres_texte}"""

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,
)

resultat = response.text.strip()

if "AUCUNE_OFFRE" in resultat:
    print("Aucune offre pertinente après filtrage IA.")
    exit()

# 4. Envoi par email
expediteur = os.environ["EMAIL_SENDER"]
mot_de_passe = os.environ["EMAIL_PASSWORD"]

msg = MIMEText(resultat, "plain", "utf-8")
msg["Subject"] = "🎨 Veille Alternance Design Nantes - Nouvelles offres"
msg["From"] = expediteur
msg["To"] = expediteur

with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
    server.login(expediteur, mot_de_passe)
    server.send_message(msg)

print("Email envoyé avec succès !")
