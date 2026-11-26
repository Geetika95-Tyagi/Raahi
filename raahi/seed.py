"""Bootstraps the database with a demo account and synthetic traveller ratings.

Collaborative filtering needs a rating history to learn from, so on first boot we
create persona-based synthetic travellers (clearly flagged with is_seed=True).
"""
import random

from .models import Rating, User, db

PERSONAS = {
    "Beach Bum": ["Beach", "Nature"],
    "Mountain Soul": ["Hill Station", "Adventure"],
    "History Buff": ["Heritage", "City"],
    "Pilgrim": ["Spiritual", "Heritage"],
    "Wildlife Lover": ["Wildlife", "Nature"],
    "Thrill Seeker": ["Adventure", "Hill Station"],
    "Culture Vulture": ["City", "Heritage", "Beach"],
    "Nature Nomad": ["Nature", "Wildlife", "Hill Station"],
}

DEMO_EMAIL = "demo@raahi.app"
DEMO_PASSWORD = "raahi123"


def seed_database(catalog, n_users: int = 64, rng_seed: int = 42):
    if User.query.first() is not None:
        return False
    rng = random.Random(rng_seed)
    dests = catalog.destinations[["id", "category", "rating"]].to_dict("records")
    persona_names = list(PERSONAS)

    for k in range(n_users):
        persona = persona_names[k % len(persona_names)]
        likes = PERSONAS[persona]
        user = User(
            name=f"{persona} #{k + 1}",
            email=f"seed{k + 1}@raahi.local",
            interests=",".join(likes),
            budget=rng.choice([2500, 3500, 5000, 7000]),
            is_seed=True,
            password_hash="!seed-account-no-login",  # can never log in
        )
        db.session.add(user)
        db.session.flush()

        liked_pool = [d for d in dests if d["category"] in likes]
        other_pool = [d for d in dests if d["category"] not in likes]
        picks = rng.sample(liked_pool, min(len(liked_pool), rng.randint(5, 9)))
        picks += rng.sample(other_pool, rng.randint(2, 4))
        for d in picks:
            base = 4.4 if d["category"] in likes else 2.6
            r = round(base + (d["rating"] - 4.5) + rng.gauss(0, 0.6))
            db.session.add(Rating(user_id=user.id, destination_id=int(d["id"]), rating=max(1, min(5, r))))

    demo = User(name="Demo Traveller", email=DEMO_EMAIL, interests="Hill Station,Adventure,Nature", budget=4000)
    demo.set_password(DEMO_PASSWORD)
    db.session.add(demo)
    db.session.flush()
    for dest_id, r in [(24, 5), (53, 5), (27, 4), (1, 3)]:
        db.session.add(Rating(user_id=demo.id, destination_id=dest_id, rating=r,
                              review="Loved it!" if r == 5 else ""))
    db.session.commit()
    return True
