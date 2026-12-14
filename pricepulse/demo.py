"""Synthetic examples and an offline, rule-based stand-in for the two agents.

Demo mode lets judges and classmates try the full flow without an API key.
It is NOT AI: the UI and the trace label it clearly as a rule-based
simulation. All example businesses are fictional.
"""

from __future__ import annotations

from .data import DataSummary, open_example, summarize
from .estimates import segment_estimate
from .schemas import (
    AnalysisResult,
    BusinessInput,
    HumanDecision,
    ObjectionResponse,
    SegmentAnalysis,
    SegmentMessaging,
    StrategyResult,
)

# --------------------------------------------------------------------------- #
# Fictional example businesses (bilingual)
# --------------------------------------------------------------------------- #
EXAMPLES: dict[str, dict[str, dict]] = {
    "fitflow": {
        "es": {
            "label": "FitFlow · subida de precio (SaaS para gimnasios)",
            "service_name": "FitFlow",
            "value_proposition": "Software de reservas y pagos para gimnasios boutique y estudios de yoga. "
            "Reduce las ausencias un 30 % con recordatorios automáticos y cobra las cuotas sin trabajo manual.",
            "change_type": "increase",
            "currency": "EUR",
            "current_price": 29.0,
            "new_price": 35.0,
            "active_customers": 420,
            "gross_margin_pct": 78.0,
            "change_notes": "Llevamos 2 años sin subir precios y hemos añadido una app móvil para los socios.",
            "segments": [
                {"name": "Sensibles al precio", "share_pct": 40, "description": "Estudios pequeños de 1-2 salas, facturan poco y comparan con herramientas gratuitas."},
                {"name": "Enfocados en ROI", "share_pct": 45, "description": "Gimnasios medianos que miden ausencias y cobros; valoran el ahorro de tiempo."},
                {"name": "Clientes intensivos", "share_pct": 15, "description": "Cadenas con varias sedes, usan integraciones y la app a diario."},
            ],
        },
        "en": {
            "label": "FitFlow · price increase (gym SaaS)",
            "service_name": "FitFlow",
            "value_proposition": "Booking and payments software for boutique gyms and yoga studios. "
            "Cuts no-shows by 30% with automatic reminders and collects fees with no manual work.",
            "change_type": "increase",
            "currency": "EUR",
            "current_price": 29.0,
            "new_price": 35.0,
            "active_customers": 420,
            "gross_margin_pct": 78.0,
            "change_notes": "No price change in 2 years, and we added a mobile app for members.",
            "segments": [
                {"name": "Price-sensitive", "share_pct": 40, "description": "Small 1-2 room studios with low revenue, comparing us with free tools."},
                {"name": "ROI-focused", "share_pct": 45, "description": "Mid-size gyms that track no-shows and payments; they value time saved."},
                {"name": "Power users", "share_pct": 15, "description": "Multi-site chains using integrations and the app every day."},
            ],
        },
        "fr": {
            "label": "FitFlow · hausse de prix (logiciel pour salles de sport)",
            "service_name": "FitFlow",
            "value_proposition": "Logiciel de réservation et de paiement pour salles de sport indépendantes et studios de yoga. "
            "Réduit les absences de 30 % grâce aux rappels automatiques et encaisse les abonnements sans tâches manuelles.",
            "change_type": "increase",
            "currency": "EUR",
            "current_price": 29.0,
            "new_price": 35.0,
            "active_customers": 420,
            "gross_margin_pct": 78.0,
            "change_notes": "Les prix n’ont pas changé depuis 2 ans et nous avons ajouté une application mobile pour les adhérents.",
            "segments": [
                {"name": "Sensibles au prix", "share_pct": 40, "description": "Petits studios d’une ou deux salles, aux revenus modestes, qui comparent avec des outils gratuits."},
                {"name": "Axés sur le retour sur investissement", "share_pct": 45, "description": "Salles de taille moyenne qui suivent les absences et les paiements ; elles apprécient le temps gagné."},
                {"name": "Utilisateurs intensifs", "share_pct": 15, "description": "Réseaux de plusieurs salles qui utilisent les intégrations et l’application chaque jour."},
            ],
        },
    },
    "linguabox": {
        "es": {
            "label": "LinguaBox · bajada de precio (clases de idiomas)",
            "service_name": "LinguaBox",
            "value_proposition": "Suscripción mensual a clases de conversación en inglés en grupos de 4 personas, "
            "con profesores nativos y horarios flexibles.",
            "change_type": "decrease",
            "currency": "EUR",
            "current_price": 49.0,
            "new_price": 39.0,
            "active_customers": 260,
            "gross_margin_pct": 55.0,
            "change_notes": "Un competidor ha lanzado un plan a 35 €. Queremos frenar bajas y captar estudiantes.",
            "segments": [
                {"name": "Estudiantes", "share_pct": 50, "description": "Universitarios con presupuesto ajustado; se dan de baja en épocas de exámenes."},
                {"name": "Profesionales", "share_pct": 35, "description": "Necesitan inglés para el trabajo; a veces lo paga la empresa."},
                {"name": "Fieles", "share_pct": 15, "description": "Más de un año con nosotros; valoran a su profesor y su grupo."},
            ],
        },
        "en": {
            "label": "LinguaBox · price decrease (language classes)",
            "service_name": "LinguaBox",
            "value_proposition": "Monthly subscription to English conversation classes in groups of 4, "
            "with native teachers and flexible schedules.",
            "change_type": "decrease",
            "currency": "EUR",
            "current_price": 49.0,
            "new_price": 39.0,
            "active_customers": 260,
            "gross_margin_pct": 55.0,
            "change_notes": "A competitor launched a €35 plan. We want to stop churn and win students.",
            "segments": [
                {"name": "Students", "share_pct": 50, "description": "University students on tight budgets; they cancel during exam periods."},
                {"name": "Professionals", "share_pct": 35, "description": "Need English for work; sometimes their employer pays."},
                {"name": "Loyal members", "share_pct": 15, "description": "Over a year with us; attached to their teacher and group."},
            ],
        },
        "fr": {
            "label": "LinguaBox · baisse de prix (cours de langues)",
            "service_name": "LinguaBox",
            "value_proposition": "Abonnement mensuel à des cours de conversation en anglais par groupes de 4, "
            "avec des professeurs natifs et des horaires flexibles.",
            "change_type": "decrease",
            "currency": "EUR",
            "current_price": 49.0,
            "new_price": 39.0,
            "active_customers": 260,
            "gross_margin_pct": 55.0,
            "change_notes": "Un concurrent a lancé une offre à 35 €. Nous voulons limiter les résiliations et attirer des étudiants.",
            "segments": [
                {"name": "Étudiants", "share_pct": 50, "description": "Étudiants à petit budget ; ils résilient pendant les périodes d’examens."},
                {"name": "Professionnels", "share_pct": 35, "description": "Ont besoin de l’anglais au travail ; leur employeur paie parfois."},
                {"name": "Clients fidèles", "share_pct": 15, "description": "Avec nous depuis plus d’un an ; ils apprécient leur professeur et leur groupe."},
            ],
        },
    },
    "datanest": {
        "es": {
            "label": "DataNest · reestructuración de plan (analítica B2B)",
            "service_name": "DataNest",
            "value_proposition": "Panel de analítica para tiendas online que une ventas, anuncios e inventario. "
            "El nuevo plan único incluye informes semanales generados automáticamente.",
            "change_type": "restructure",
            "currency": "EUR",
            "current_price": 99.0,
            "new_price": 119.0,
            "active_customers": 120,
            "gross_margin_pct": 82.0,
            "change_notes": "Eliminamos el plan básico de 99 € y pasamos a un plan único de 119 € con informes automáticos.",
            "segments": [
                {"name": "Tiendas pequeñas", "share_pct": 35, "description": "Menos de 50 pedidos al día; solo usan el panel de ventas."},
                {"name": "Equipos de marketing", "share_pct": 50, "description": "Usan los informes de anuncios cada semana y los presentan a dirección."},
                {"name": "Agencias", "share_pct": 15, "description": "Gestionan varias tiendas de clientes y revenden los informes."},
            ],
        },
        "en": {
            "label": "DataNest · plan restructure (B2B analytics)",
            "service_name": "DataNest",
            "value_proposition": "Analytics dashboard for online shops that joins sales, ads and inventory. "
            "The new single plan includes automatically generated weekly reports.",
            "change_type": "restructure",
            "currency": "EUR",
            "current_price": 99.0,
            "new_price": 119.0,
            "active_customers": 120,
            "gross_margin_pct": 82.0,
            "change_notes": "We remove the €99 basic plan and move to one €119 plan with automatic reports.",
            "segments": [
                {"name": "Small shops", "share_pct": 35, "description": "Under 50 orders a day; they only use the sales panel."},
                {"name": "Marketing teams", "share_pct": 50, "description": "Use the ads reports every week and present them to management."},
                {"name": "Agencies", "share_pct": 15, "description": "Manage several client shops and resell the reports."},
            ],
        },
        "fr": {
            "label": "DataNest · restructuration d’offre (analytique B2B)",
            "service_name": "DataNest",
            "value_proposition": "Tableau de bord analytique pour boutiques en ligne, réunissant ventes, publicité et stocks. "
            "La nouvelle offre unique comprend des rapports hebdomadaires générés automatiquement.",
            "change_type": "restructure",
            "currency": "EUR",
            "current_price": 99.0,
            "new_price": 119.0,
            "active_customers": 120,
            "gross_margin_pct": 82.0,
            "change_notes": "Nous supprimons l’offre de base à 99 € et passons à une offre unique à 119 € avec des rapports automatiques.",
            "segments": [
                {"name": "Petites boutiques", "share_pct": 35, "description": "Moins de 50 commandes par jour ; elles utilisent uniquement le tableau des ventes."},
                {"name": "Équipes marketing", "share_pct": 50, "description": "Utilisent les rapports publicitaires chaque semaine et les présentent à la direction."},
                {"name": "Agences", "share_pct": 15, "description": "Gèrent plusieurs boutiques clientes et revendent les rapports."},
            ],
        },
    },
}


# Segment codes stored in each example database, in the same order as the
# example's segments (the database is language-neutral).
SEGMENT_CODES: dict[str, list[str]] = {
    "fitflow": ["price_sensitive", "roi_focused", "power_users"],
    "linguabox": ["students", "professionals", "loyal"],
    "datanest": ["small_shops", "marketing_teams", "agencies"],
}


def segment_labels(key: str, lang: str) -> dict[str, str]:
    names = [s["name"] for s in EXAMPLES[key][lang]["segments"]]
    return dict(zip(SEGMENT_CODES[key], names, strict=True))


def example_summary(key: str, lang: str) -> DataSummary:
    """Metrics of the example's synthetic database, with localized segment names."""
    return summarize(open_example(key), key, synthetic=True, segment_labels=segment_labels(key, lang))


def example_input(key: str, lang: str) -> BusinessInput:
    raw = {k: v for k, v in EXAMPLES[key][lang].items() if k != "label"}
    return BusinessInput.model_validate(raw)


# --------------------------------------------------------------------------- #
# Rule-based stand-in for the analyst agent
# --------------------------------------------------------------------------- #
_HIGH = ("precio", "price", "presupuesto", "budget", "barato", "cheap", "free", "gratuit", "pequeñ", "small", "estudiante", "student")
_LOW = ("intensiv", "power", "cadena", "chain", "agenc", "fiel", "loyal", "integracion", "integration", "diario", "every day", "varias", "several", "multi")


def _sensitivity(name: str, description: str) -> str:
    text = f"{name} {description}".lower()
    if any(w in text for w in _LOW):
        return "low"
    if any(w in text for w in _HIGH):
        return "high"
    return "medium"


_TXT = {
    "es": {
        "reaction": {
            ("increase", "high"): "Probable rechazo: buscarán alternativas más baratas o pedirán descuento.",
            ("increase", "medium"): "Aceptación condicionada a ver un beneficio claro por el precio extra.",
            ("increase", "low"): "Aceptación mayoritaria: el servicio está integrado en su día a día.",
            ("decrease", "high"): "Reacción positiva: el nuevo precio reduce su motivo principal de baja.",
            ("decrease", "medium"): "Reacción neutra o positiva; pueden dudar de si baja la calidad.",
            ("decrease", "low"): "Apenas cambia su comportamiento; ya estaban dispuestos a pagar más.",
        },
        "objections": {
            "high": ["«Es demasiado caro para lo que facturo.»", "«Hay opciones gratuitas que me sirven.»"],
            "medium": ["«¿Qué obtengo nuevo por pagar más?»", "«Necesito justificar el gasto.»"],
            "low": ["«Avisadme con tiempo para ajustar el presupuesto.»"],
            "decrease": ["«¿Bajar el precio significa peor servicio?»", "«¿Por qué he pagado más hasta ahora?»"],
        },
        "reasoning": "El cambio de precio es del {pct} %. La descripción del segmento («{desc}») indica una sensibilidad al precio {sens}.",
        "sens": {"high": "alta", "medium": "media", "low": "baja"},
        "assumptions": [
            "No se conocen los precios actuales de la competencia.",
            "No se sabe si hay contratos anuales que retrasen las bajas.",
            "La sensibilidad de cada segmento se ha inferido solo de su descripción.",
        ],
        "risk": "Simulación basada en reglas (modo demo, sin IA): úsala solo para probar el flujo.",
    },
    "en": {
        "reaction": {
            ("increase", "high"): "Likely pushback: they will look for cheaper options or ask for a discount.",
            ("increase", "medium"): "Acceptance depends on seeing clear value for the extra price.",
            ("increase", "low"): "Mostly accepted: the service is part of their daily work.",
            ("decrease", "high"): "Positive reaction: the new price removes their main reason to cancel.",
            ("decrease", "medium"): "Neutral to positive; some may wonder if quality drops.",
            ("decrease", "low"): "Little change in behaviour; they were already willing to pay more.",
        },
        "objections": {
            "high": ['"It is too expensive for what I earn."', '"There are free options that work for me."'],
            "medium": ['"What do I get for paying more?"', '"I need to justify the cost."'],
            "low": ['"Give me notice so I can adjust my budget."'],
            "decrease": ['"Does a lower price mean worse service?"', '"Why did I pay more until now?"'],
        },
        "reasoning": "The price changes by {pct}%. The segment description (\"{desc}\") suggests {sens} price sensitivity.",
        "sens": {"high": "high", "medium": "medium", "low": "low"},
        "assumptions": [
            "Competitor prices are unknown.",
            "It is unknown whether annual contracts delay cancellations.",
            "Each segment's sensitivity was inferred only from its description.",
        ],
        "risk": "Rule-based simulation (demo mode, no AI): use it only to try the flow.",
    },
    "fr": {
        "reaction": {
            ("increase", "high"): "Réaction probablement négative : ils chercheront des offres moins chères ou demanderont une remise.",
            ("increase", "medium"): "L’acceptation dépendra de la valeur clairement apportée par le prix supplémentaire.",
            ("increase", "low"): "La hausse sera probablement acceptée : le service fait partie de leur quotidien.",
            ("decrease", "high"): "Réaction positive : le nouveau prix réduit leur principale raison de résilier.",
            ("decrease", "medium"): "Réaction neutre ou positive ; certains pourraient craindre une baisse de qualité.",
            ("decrease", "low"): "Peu de changement : ils étaient déjà prêts à payer davantage.",
        },
        "objections": {
            "high": ["« C’est trop cher par rapport à mes revenus. »", "« Il existe des solutions gratuites qui me conviennent. »"],
            "medium": ["« Qu’est-ce que j’obtiens en plus pour ce prix ? »", "« Je dois justifier cette dépense. »"],
            "low": ["« Prévenez-moi à l’avance pour que je puisse adapter mon budget. »"],
            "decrease": ["« Un prix plus bas signifie-t-il un service de moins bonne qualité ? »", "« Pourquoi ai-je payé plus cher jusqu’ici ? »"],
        },
        "reasoning": "Le prix change de {pct} %. La description du segment (« {desc} ») suggère une sensibilité au prix {sens}.",
        "sens": {"high": "forte", "medium": "modérée", "low": "faible"},
        "assumptions": [
            "Les prix actuels des concurrents ne sont pas connus.",
            "On ignore si des contrats annuels retardent les résiliations.",
            "La sensibilité de chaque segment a été déduite uniquement de sa description.",
        ],
        "risk": "Simulation fondée sur des règles (mode démo, sans IA) : utilisez-la uniquement pour tester le parcours.",
    },
}

_K = {"high": 1.5, "medium": 0.8, "low": 0.35}


def _fmt(lang: str, signed: bool = False):
    """Number formatter for demo texts: 1 decimal, decimal comma in Spanish."""

    def f(v: float, d: int = 1) -> str:
        txt = f"{v:+.{d}f}" if signed else f"{v:.{d}f}"
        return txt.replace(".", ",") if lang in ("es", "fr") else txt

    return f


_DATA_TXT = {
    "es": {
        "reasoning": "Con un cambio del {pct} %, tus datos muestran en este segmento una baja mensual del "
        "{churn} %, una antigüedad media de {tenure} meses y un {annual} % de contratos anuales.",
        "reaction_hist": " Tras el cambio del {date} ({hpct} %) se fue el {left} % en 60 días (lo normal habría sido {base} %).",
        "ev_churn": "Baja mensual: {v} %",
        "ev_tenure": "Antigüedad media: {v} meses",
        "ev_nps": "NPS medio: {v}/10",
        "ev_annual": "Contratos anuales: {v} %",
        "ev_hist": "Cambio del {date} ({hpct} %): se fue el {left} % en 60 días",
        "assumptions": [
            "La reacción a la subida anterior se repetirá de forma parecida con el nuevo precio.",
            "Los contratos anuales retrasan la baja hasta la renovación: el efecto real puede tardar meses.",
            "La competencia no cambiará sus precios durante el lanzamiento.",
        ],
        "risk": "Simulación basada en reglas y en tu base de datos (modo demo, sin IA).",
    },
    "en": {
        "reasoning": "With a {pct}% change, your data shows this segment at {churn}% monthly churn, "
        "{tenure} months of average tenure and {annual}% annual contracts.",
        "reaction_hist": " After the {date} change ({hpct}%) {left}% left within 60 days (normally {base}%).",
        "ev_churn": "Monthly churn: {v}%",
        "ev_tenure": "Average tenure: {v} months",
        "ev_nps": "Average NPS: {v}/10",
        "ev_annual": "Annual contracts: {v}%",
        "ev_hist": "{date} change ({hpct}%): {left}% left within 60 days",
        "assumptions": [
            "The reaction to the previous increase will repeat in a similar way at the new price.",
            "Annual contracts delay cancellations until renewal: the real effect may take months.",
            "Competitors will not change their prices during the rollout.",
        ],
        "risk": "Rule-based simulation using your database (demo mode, no AI).",
    },
    "fr": {
        "reasoning": "Avec un changement de {pct} %, vos données indiquent pour ce segment {churn} % de résiliations mensuelles, "
        "{tenure} mois d’ancienneté moyenne et {annual} % de contrats annuels.",
        "reaction_hist": " Après le changement du {date} ({hpct} %), {left} % sont partis en 60 jours (contre {base} % habituellement).",
        "ev_churn": "Résiliations mensuelles : {v} %",
        "ev_tenure": "Ancienneté moyenne : {v} mois",
        "ev_nps": "NPS moyen : {v}/10",
        "ev_annual": "Contrats annuels : {v} %",
        "ev_hist": "Changement du {date} ({hpct} %) : {left} % sont partis en 60 jours",
        "assumptions": [
            "La réaction à la hausse précédente se répétera de façon similaire au nouveau prix.",
            "Les contrats annuels retardent les résiliations jusqu’au renouvellement : l’effet réel peut prendre plusieurs mois.",
            "Les concurrents ne modifieront pas leurs prix pendant le lancement.",
        ],
        "risk": "Simulation fondée sur des règles et votre base de données (mode démo, sans IA).",
    },
}


def demo_analysis(data: BusinessInput, lang: str, summary: DataSummary | None = None) -> AnalysisResult:
    t = _TXT[lang]
    dt = _DATA_TXT[lang]
    pct = data.price_change_pct
    direction = "decrease" if pct < 0 else "increase"
    segments = []
    used_data = False
    for seg in data.segments:
        stats = summary.segment(seg.name) if summary else None
        if stats is not None:
            used_data = True
            est = segment_estimate(stats, pct)
            if stats.monthly_churn_pct >= 3 or (est.sensitivity or 0) >= 0.5:
                sens = "high"
            elif stats.monthly_churn_pct <= 1 and (est.sensitivity or 0) <= 0.2:
                sens = "low"
            else:
                sens = "medium"
            n, sn = _fmt(lang), _fmt(lang, signed=True)

            reasoning = dt["reasoning"].format(
                pct=sn(pct), churn=n(stats.monthly_churn_pct), tenure=n(stats.avg_tenure_months, 0),
                annual=n(stats.annual_plan_pct, 0),
            )
            evidence = [
                dt["ev_churn"].format(v=n(stats.monthly_churn_pct)),
                dt["ev_tenure"].format(v=n(stats.avg_tenure_months, 0)),
                dt["ev_annual"].format(v=n(stats.annual_plan_pct, 0)),
            ]
            if stats.avg_nps is not None:
                evidence.append(dt["ev_nps"].format(v=n(stats.avg_nps)))
            if stats.price_reactions:
                r = stats.price_reactions[-1]
                reasoning += dt["reaction_hist"].format(
                    date=r.change_date, hpct=sn(r.price_change_pct), left=n(r.churn_pct), base=n(r.baseline_churn_pct)
                )
                evidence.append(dt["ev_hist"].format(date=r.change_date, hpct=sn(r.price_change_pct), left=n(r.churn_pct)))
            segments.append(
                SegmentAnalysis(
                    segment=seg.name,
                    likely_reaction=t["reaction"][(direction, sens)],
                    objections=t["objections"][sens] if direction == "increase" else t["objections"]["decrease"],
                    reasoning=reasoning,
                    evidence_from_input=evidence,
                    retention_low=round(est.low),
                    retention_high=round(est.high),
                    confidence=est.confidence,
                )
            )
            continue
        sens = _sensitivity(seg.name, seg.description)
        if direction == "increase":
            mid = 100 - _K[sens] * pct
            objections = t["objections"][sens]
        else:
            mid = 99 - _K[sens] * 0.5
            objections = t["objections"]["decrease"]
        mid = max(30.0, min(99.0, mid))
        spread = {"high": 10, "medium": 7, "low": 4}[sens]
        segments.append(
            SegmentAnalysis(
                segment=seg.name,
                likely_reaction=t["reaction"][(direction, sens)],
                objections=objections,
                reasoning=t["reasoning"].format(pct=_fmt(lang, signed=True)(pct), desc=seg.description[:90], sens=t["sens"][sens]),
                evidence_from_input=[
                    f"{data.current_price:g} → {data.new_price:g} {data.currency} ({_fmt(lang, signed=True)(pct)} %)",
                    seg.description[:120] or seg.name,
                ],
                retention_low=round(max(0.0, mid - spread)),
                retention_high=round(min(100.0, mid + spread / 2)),
                confidence="low",
            )
        )
    if used_data:
        return AnalysisResult(segments=segments, assumptions_to_verify=dt["assumptions"], overall_risk=dt["risk"])
    return AnalysisResult(segments=segments, assumptions_to_verify=t["assumptions"], overall_risk=t["risk"])


# --------------------------------------------------------------------------- #
# Rule-based stand-in for the strategist agent
# --------------------------------------------------------------------------- #
def demo_strategy(data: BusinessInput, decision: HumanDecision, lang: str) -> StrategyResult:
    es = lang == "es"
    fr = lang == "fr"
    up = data.new_price > data.current_price
    messaging = []
    for seg in decision.segments:
        key = (
            f"{data.service_name} sigue resolviendo lo mismo: {data.value_proposition[:110]}…"
            if es
            else             f"{data.service_name} continue de résoudre le même problème : {data.value_proposition[:110]}…"
            if fr
            else f"{data.service_name} keeps solving the same problem: {data.value_proposition[:110]}…"
        )
        responses = [
            ObjectionResponse(
                objection=o,
                response=(
                    "Te explicamos qué incluye el nuevo precio y te avisamos con 30 días de antelación."
                    if es
                    else "Nous vous expliquons ce que comprend le nouveau prix et vous prévenons 30 jours à l’avance."
                    if fr
                    else "We explain what the new price includes and give you 30 days' notice."
                ),
            )
            for o in seg.kept_objections[:3]
        ]
        messaging.append(SegmentMessaging(segment=seg.segment, key_message=key, objection_responses=responses))

    verb_es = "sube" if up else "baja"
    verb_en = "goes up" if up else "goes down"
    verb_fr = "augmente" if up else "baisse"
    if es:
        subject = f"Cambio en el precio de {data.service_name}"
        body = (
            "Hola [NOMBRE],\n\n"
            f"A partir del [FECHA DE EFECTO], el precio de {data.service_name} {verb_es} de "
            f"{data.current_price:g} a {data.new_price:g} {data.currency} al mes.\n\n"
            f"Por qué: {data.value_proposition}\n\n"
            "Si tienes dudas o quieres revisar tu plan, responde a este correo y lo vemos juntos.\n\n"
            "Gracias por confiar en nosotros,\n[TU NOMBRE]"
        )
        tips = [
            "Avisa con al menos 30 días de antelación.",
            "Habla primero con los clientes del segmento más sensible.",
            "Mide las bajas semanalmente durante los dos meses siguientes.",
        ]
    elif fr:
        subject = f"Évolution du tarif de {data.service_name}"
        body = (
            "Bonjour [NOM],\n\n"
            f"À partir du [DATE D’ENTRÉE EN VIGUEUR], le tarif de {data.service_name} {verb_fr} "
            f"de {data.current_price:g} à {data.new_price:g} {data.currency} par mois.\n\n"
            f"Pourquoi : {data.value_proposition}\n\n"
            "Si vous avez des questions ou souhaitez revoir votre offre, répondez à cet e-mail et nous en discuterons.\n\n"
            "Merci de votre confiance,\n[VOTRE NOM]"
        )
        tips = [
            "Prévenez les clients au moins 30 jours à l’avance.",
            "Contactez d’abord les clients du segment le plus sensible au prix.",
            "Suivez les résiliations chaque semaine pendant les deux mois suivants.",
        ]
    else:
        subject = f"A change to {data.service_name} pricing"
        body = (
            "Hi [NAME],\n\n"
            f"From [EFFECTIVE DATE], the price of {data.service_name} {verb_en} from "
            f"{data.current_price:g} to {data.new_price:g} {data.currency} per month.\n\n"
            f"Why: {data.value_proposition}\n\n"
            "If you have questions or want to review your plan, reply to this email and we will look at it together.\n\n"
            "Thank you for trusting us,\n[YOUR NAME]"
        )
        tips = [
            "Give at least 30 days' notice.",
            "Talk first to customers in the most price-sensitive segment.",
            "Track cancellations weekly for the next two months.",
        ]
    return StrategyResult(segment_messaging=messaging, email_subject=subject, email_body=body, rollout_tips=tips)


# --------------------------------------------------------------------------- #
# Rule-based stand-in for the data interpreter (phase 1)
# --------------------------------------------------------------------------- #
_INTERP_TXT = {
    "es": {
        "size": "{n} clientes activos ({share} %), con {tenure} meses de antigüedad media.",
        "dim": " {dim}{scope}: {vals}.",
        "scope_churned": " entre las bajas",
        "usage_hi": " Uso alto ({v} al mes).",
        "usage_lo": " Uso bajo ({v} al mes).",
        "nps_hi": " Muy satisfechos (NPS {v}).",
        "nps_lo": " Poco satisfechos (NPS {v}).",
        "annual": " Un {v} % con plan anual.",
        "churn_hi": " Se dan de baja más que la media ({v} % al mes).",
        "churn_lo": " Muy estables ({v} % de baja al mes).",
        "react_hi": " Muy sensibles al precio: tras el cambio del {date} se fue el {left} % (lo normal, {base} %).",
        "react_mid": " Algo sensibles al precio: tras el cambio del {date} se fue el {left} % (lo normal, {base} %).",
        "react_lo": " Apenas reaccionaron al cambio del {date} ({left} % frente a {base} % normal).",
        "notes": "Según tus datos: {n} clientes activos, baja mensual del {churn} % y {signups} altas al mes.",
        "notes_change": " Último cambio de precio: {date}, {old} → {new} ({pct} %).",
        "reason_yes": "Subir a {price} ({pct} %) mantendría una retención esperada del {ret} %, por encima del "
        "equilibrio ({be} %), y los ingresos de los clientes actuales cambiarían un {rev} % frente a no tocar el precio.",
        "reason_no_hist": "Sin cambios de precio anteriores no hay datos de cómo reaccionan tus clientes: elige tú el precio nuevo.",
        "reason_no_option": "Ninguna de las opciones calculadas mejora los ingresos con un margen claro sobre el equilibrio: elige tú el precio nuevo.",
        "w_no_name": "La base de datos no incluye el nombre del servicio ni la propuesta de valor: escríbelos tú (o añade la tabla «business»).",
        "w_small": "Segmentos con menos de 20 clientes activos, poco fiables: {names}.",
        "w_short": "Solo hay {m} meses de historial; las bajas mensuales pueden no ser representativas.",
        "w_no_changes": "No hay cambios de precio anteriores, así que la sensibilidad al precio no se puede medir.",
        "w_no_nps": "No hay datos de NPS.",
    },
    "en": {
        "size": "{n} active customers ({share}%), {tenure} months of average tenure.",
        "dim": " {dim}{scope}: {vals}.",
        "scope_churned": " among churned customers",
        "usage_hi": " High usage ({v} a month).",
        "usage_lo": " Low usage ({v} a month).",
        "nps_hi": " Very satisfied (NPS {v}).",
        "nps_lo": " Not very satisfied (NPS {v}).",
        "annual": " {v}% on an annual plan.",
        "churn_hi": " They cancel more than average ({v}% a month).",
        "churn_lo": " Very stable ({v}% monthly churn).",
        "react_hi": " Very price-sensitive: after the {date} change {left}% left (normally {base}%).",
        "react_mid": " Somewhat price-sensitive: after the {date} change {left}% left (normally {base}%).",
        "react_lo": " Barely reacted to the {date} change ({left}% vs {base}% normally).",
        "notes": "From your data: {n} active customers, {churn}% monthly churn and {signups} sign-ups a month.",
        "notes_change": " Last price change: {date}, {old} → {new} ({pct}%).",
        "reason_yes": "Raising to {price} ({pct}%) would keep an expected retention of {ret}%, above break-even "
        "({be}%), and revenue from current customers would change by {rev}% versus keeping today's price.",
        "reason_no_hist": "With no past price changes there is no data on how your customers react: choose the new price yourself.",
        "reason_no_option": "None of the computed options clearly improves revenue above break-even: choose the new price yourself.",
        "w_no_name": "The database has no service name or value proposition: write them yourself (or add the 'business' table).",
        "w_small": "Segments with fewer than 20 active customers, not reliable: {names}.",
        "w_short": "Only {m} months of history; monthly churn may not be representative.",
        "w_no_changes": "There are no past price changes, so price sensitivity cannot be measured.",
        "w_no_nps": "There is no NPS data.",
    },
    "fr": {
        "size": "{n} clients actifs ({share} %), ancienneté moyenne de {tenure} mois.",
        "dim": " {dim}{scope} : {vals}.",
        "scope_churned": " parmi les clients résiliés",
        "usage_hi": " Utilisation élevée ({v} par mois).",
        "usage_lo": " Utilisation faible ({v} par mois).",
        "nps_hi": " Très satisfaits (NPS {v}).",
        "nps_lo": " Peu satisfaits (NPS {v}).",
        "annual": " {v} % avec un forfait annuel.",
        "churn_hi": " Ils résilient plus que la moyenne ({v} % par mois).",
        "churn_lo": " Très fidèles ({v} % de résiliations mensuelles).",
        "react_hi": " Très sensibles au prix : après le changement du {date}, {left} % sont partis (contre {base} % habituellement).",
        "react_mid": " Assez sensibles au prix : après le changement du {date}, {left} % sont partis (contre {base} % habituellement).",
        "react_lo": " Peu de réaction au changement du {date} ({left} % contre {base} % habituellement).",
        "notes": "D’après vos données : {n} clients actifs, {churn} % de résiliations mensuelles et {signups} inscriptions par mois.",
        "notes_change": " Dernier changement de prix : {date}, {old} → {new} ({pct} %).",
        "reason_yes": "Un prix de {price} ({pct} %) maintiendrait une rétention attendue de {ret} %, au-dessus du seuil "
        "de rentabilité ({be} %), et ferait évoluer le chiffre d’affaires des clients actuels de {rev} %.",
        "reason_no_hist": "Sans changement de prix antérieur, vos données ne montrent pas comment vos clients réagissent : choisissez vous-même le nouveau prix.",
        "reason_no_option": "Aucune option calculée n’améliore clairement le chiffre d’affaires au-delà du seuil de rentabilité : choisissez vous-même le nouveau prix.",
        "w_no_name": "La base ne contient ni nom de service ni proposition de valeur : saisissez-les ou ajoutez la table « business ».",
        "w_small": "Segments de moins de 20 clients actifs, peu fiables : {names}.",
        "w_short": "L’historique ne couvre que {m} mois ; les résiliations mensuelles peuvent ne pas être représentatives.",
        "w_no_changes": "Aucun changement de prix antérieur : la sensibilité au prix ne peut pas être mesurée.",
        "w_no_nps": "Aucune donnée NPS.",
    },
}


def data_warnings(summary: DataSummary, lang: str) -> list[str]:
    """Deterministic warnings about the data itself (shown in both modes)."""
    t = _INTERP_TXT[lang]
    out = []
    small = [s.name for s in summary.segments if s.active < 20]
    if small:
        out.append(t["w_small"].format(names=", ".join(small)))
    if summary.months_of_history < 6:
        out.append(t["w_short"].format(m=summary.months_of_history))
    if not summary.price_changes:
        out.append(t["w_no_changes"])
    if all(s.avg_nps is None for s in summary.segments):
        out.append(t["w_no_nps"])
    return out


def describe_segment(stats, summary: DataSummary, lang: str) -> str:
    t = _INTERP_TXT[lang]
    f = _fmt(lang)
    n = f"{stats.active:,}".replace(",", "." if lang == "es" else " " if lang == "fr" else ",")
    text = t["size"].format(n=n, share=f(stats.share_pct, 0), tenure=f(stats.avg_tenure_months, 0))
    usages = [s.avg_usage for s in summary.segments if s.avg_usage is not None]
    if stats.avg_usage is not None and len(usages) > 1:
        mean = sum(usages) / len(usages)
        if stats.avg_usage >= mean * 1.3:
            text += t["usage_hi"].format(v=f(stats.avg_usage))
        elif stats.avg_usage <= mean * 0.7:
            text += t["usage_lo"].format(v=f(stats.avg_usage))
    if stats.avg_nps is not None:
        if stats.avg_nps >= 8:
            text += t["nps_hi"].format(v=f(stats.avg_nps))
        elif stats.avg_nps <= 6:
            text += t["nps_lo"].format(v=f(stats.avg_nps))
    if stats.annual_plan_pct >= 40:
        text += t["annual"].format(v=f(stats.annual_plan_pct, 0))
    if stats.monthly_churn_pct >= summary.monthly_churn_pct * 1.5 and stats.monthly_churn_pct >= 1:
        text += t["churn_hi"].format(v=f(stats.monthly_churn_pct))
    elif stats.monthly_churn_pct <= summary.monthly_churn_pct * 0.5:
        text += t["churn_lo"].format(v=f(stats.monthly_churn_pct))
    ups = [r for r in stats.price_reactions if r.price_change_pct > 0]
    if ups:
        r = ups[-1]
        per_point = (r.churn_pct - r.baseline_churn_pct) / r.price_change_pct  # extra churn per +1 % price
        key = "react_hi" if per_point > 0.45 else "react_mid" if per_point > 0.1 else "react_lo"
        text += t[key].format(date=r.change_date, left=f(r.churn_pct), base=f(r.baseline_churn_pct))
    for dim, b in list(stats.breakdowns.items())[:2]:
        vals = ", ".join(f"{v} ({f(p, 0)} %)" if lang in ("es", "fr") else f"{v} ({f(p, 0)}%)" for v, p in b.top[:2])
        text += t["dim"].format(dim=dim, scope=t["scope_churned"] if b.scope == "churned" else "", vals=vals)
    return text[:400]


def demo_interpretation(summary: DataSummary, lang: str, margin_pct: float | None = None):
    """Rule-based draft of the phase-1 form from the database (demo mode, no AI)."""
    from .estimates import best_option, price_options
    from .schemas import DataInterpretation, SegmentDescription

    t = _INTERP_TXT[lang]
    f = _fmt(lang)
    fs = _fmt(lang, signed=True)
    biz = summary.business
    notes = t["notes"].format(
        n=f"{summary.active_customers:,}".replace(",", "." if lang == "es" else " " if lang == "fr" else ","),
        churn=f(summary.monthly_churn_pct), signups=f(summary.signups_per_month),
    )
    if summary.price_changes:
        c = summary.price_changes[-1]
        notes += t["notes_change"].format(date=c.change_date, old=_price(f, c.old_price), new=_price(f, c.new_price), pct=fs(c.price_change_pct))
    options = price_options(summary, margin_pct)
    best = best_option(options, summary)
    if best is not None:
        reason = t["reason_yes"].format(
            price=_price(f, best.new_price), pct=fs(best.change_pct), ret=f(best.expected_retention_pct),
            be=f(best.breakeven_retention_pct), rev=fs(best.expected_revenue_change_pct),
        )
    elif not any(c.price_change_pct > 0 for c in summary.price_changes):
        reason = t["reason_no_hist"]
    else:
        reason = t["reason_no_option"]
    warnings = []
    if not (biz and biz.service_name and biz.value_proposition):
        warnings.append(t["w_no_name"])
    return DataInterpretation(
        service_name=biz.service_name if biz else "",
        value_proposition=biz.value_proposition if biz else "",
        change_type="increase" if best is not None else None,
        chosen_change_pct=best.change_pct if best is not None else None,
        price_reason=reason,
        change_notes=notes,
        segments=[SegmentDescription(segment=s.name, description=describe_segment(s, summary, lang)) for s in summary.segments],
        data_warnings=warnings,
    )


def _price(f, value: float) -> str:
    return f(value, 0 if value == int(value) else 2)
