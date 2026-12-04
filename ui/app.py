""" Demo page: pick an upcoming Air France flight from CDG, get its delay
risk. Talks only to the API over HTTP (never to the database or MLflow),
like any other client would.

Run locally:  API_URL=http://localhost:8000 streamlit run ui/app.py
"""
import os
from datetime import datetime
from urllib.parse import quote

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

# A flight counts as delayed from this many minutes late (same threshold
# as is_delayed in transforms/models/staging/stg_flights.sql).
DELAY_THRESHOLD_MIN = 15

DESTINATIONS = {"NCE": "Nice", "LHR": "Londres Heathrow", "LIS": "Lisbonne"}
WEEKDAYS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]


def flight_label(flight: dict) -> str:
    """ e.g. "AF1234 · CDG → Nice · jeu. 04/12 à 14:00" """
    departure = datetime.fromisoformat(flight["scheduled_departure"])
    destination = DESTINATIONS.get(flight["destination"], flight["destination"])
    return (f"AF{flight['flight_number']} · CDG → {destination} · "
            f"{WEEKDAYS[departure.weekday()]} {departure:%d/%m} à {departure:%H:%M}")


def get_json(path: str):
    """ GET on the API; shows an error and stops the page if it fails. """
    try:
        response = requests.get(f"{API_URL}{path}", timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        st.error(f"L'API ne répond pas correctement ({error}). Réessayez dans un instant.")
        st.stop()


st.set_page_config(page_title="Retards Air France", page_icon="✈️")
st.title("✈️ Mon vol sera-t-il en retard ?")
st.caption("Vols Air France au départ de Paris-CDG vers Nice, Londres Heathrow "
           "et Lisbonne, dans les 3 prochains jours.")

flights = get_json("/flights/upcoming")
if not flights:
    st.info("Aucun vol à venir dans la base pour le moment.")
    st.stop()

# The list holds flight ids; each one is displayed with its readable label.
labels = {flight["id"]: flight_label(flight) for flight in flights}
flight_id = st.selectbox("Choisissez votre vol", list(labels), format_func=labels.get)

if st.button("Prédire le retard", type="primary"):
    # Flight ids contain "+" (e.g. 20261204+AF+1234): encode them for the URL.
    prediction = get_json(f"/predict/flight/{quote(flight_id, safe='')}")

    if prediction["is_delayed"]:
        st.warning(f"**Retard probable** ({DELAY_THRESHOLD_MIN} min ou plus)")
    else:
        st.success("**Plutôt à l'heure**")

    risk, minutes = st.columns(2)
    risk.metric(f"Risque de retard de {DELAY_THRESHOLD_MIN} min ou plus",
                f"{prediction['delay_probability']:.0%}")
    minutes.metric("Retard estimé", f"{prediction['predicted_delay_minutes']:.0f} min")

    weather = "prévision" if prediction["weather_source"] == "forecast" else "observée"
    st.caption(f"Météo utilisée à l'heure du départ : {weather}.")

    # Already flown: show the real outcome next to the prediction.
    if prediction["actual_delay_minutes"] is not None:
        st.info(f"Ce vol a déjà décollé : retard réel de "
                f"**{prediction['actual_delay_minutes']} min**.")

st.divider()
st.caption("Prédiction expérimentale, à prendre comme une indication : le modèle "
           "repère une partie des retards seulement, et l'estimation en minutes "
           "reste approximative.")
