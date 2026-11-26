import re

import pytest

from raahi import create_app
from raahi.config import TestConfig
from raahi.seed import DEMO_EMAIL, DEMO_PASSWORD


@pytest.fixture()
def app():
    return create_app(TestConfig)


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf(client, path="/login"):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def login(client, email=DEMO_EMAIL, password=DEMO_PASSWORD):
    token = csrf(client)
    return client.post("/login", data={"email": email, "password": password, "_csrf": token}, follow_redirects=True)


def test_public_pages(client):
    for path in ["/", "/explore", "/packages", "/destination/1", "/package/1", "/feedback", "/healthz"]:
        assert client.get(path).status_code == 200, path
    assert client.get("/destination/9999").status_code == 404


def test_api_filters(client):
    data = client.get("/api/destinations?category=Beach").get_json()
    assert data["count"] > 0 and all(d["category"] == "Beach" for d in data["results"])
    data = client.get("/api/packages?max_price=15000").get_json()
    assert all(p["price"] <= 15000 for p in data["results"])


def test_guest_recommend_respects_interests(client):
    data = client.get("/api/recommend?interests=Wildlife&n=5").get_json()
    cats = [d["category"] for d in data["results"]]
    assert cats.count("Wildlife") >= 3


def test_similar_is_content_based(client):
    data = client.get("/api/similar/45").get_json()  # Jim Corbett
    assert data["results"][0]["category"] == "Wildlife"


def test_csrf_required(client):
    assert client.post("/login", data={"email": "x", "password": "y"}).status_code == 400


def test_register_login_rate_and_recommend(client):
    token = csrf(client, "/register")
    r = client.post("/register", data={"name": "Asha", "email": "asha@example.com", "password": "secret1",
                                       "confirm": "secret1", "interests": ["Beach"], "budget": "4000",
                                       "_csrf": token}, follow_redirects=True)
    assert "these are for you" in r.get_data(as_text=True)
    token = csrf(client, "/destination/17")
    r = client.post("/destination/17/rate", data={"rating": "5", "review": "Paradise", "_csrf": token},
                    follow_redirects=True)
    assert "Paradise" in r.get_data(as_text=True)
    assert client.get("/for-you").status_code == 200


def test_demo_login_and_booking(client):
    assert "Welcome back" in login(client).get_data(as_text=True)
    token = csrf(client, "/package/3")
    r = client.post("/package/3", data={"travel_date": "2099-01-10", "travellers": "2", "_csrf": token},
                    follow_redirects=True)
    assert "Goa Sun and Sand" in r.get_data(as_text=True)


def test_hybrid_uses_collaborative_after_ratings(app):
    with app.app_context():
        from raahi.services import recommender
        rec = recommender()
        assert rec.item_sim_cf is not None
        ratings = {24: 5, 53: 5, 54: 5, 56: 4, 30: 5}
        out = rec.recommend(ratings, ["Adventure"], budget=4000, n=6)
        assert all(r.destination_id not in ratings for r in out)
        assert any(r.collab_score > 0 for r in out)


def test_admin_hidden_for_non_admin(client):
    login(client)
    assert client.get("/admin/").status_code == 404
