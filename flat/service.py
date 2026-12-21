"""Household API. Shared, high-entropy access codes act as bearer credentials."""

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field

from .catalog import STOCK, catalog, store_items
from .engine import (
    Cents,
    Member,
    Model,
    Week,
    eligible,
    plan,
    preference,
    recommendations,
)
from .learning import scores
from .outlook import outlook

router = APIRouter(prefix="/flat", tags=["Shared flat"])
WEB = Path(__file__).parent / "web"


@router.get("/", include_in_schema=False)
def home():
    return FileResponse(WEB / "index.html")


@router.get("/assets/{filename}", include_in_schema=False)
def asset(filename: Literal["app.js", "style.css"]):
    return FileResponse(WEB / filename)


@router.get("/outlook")
def price_outlook():
    """Spanish food price movements and walk-forward errors in percentage points."""
    return outlook()


@router.get("/catalog")
def menu():
    return catalog()


@router.post("/plan")
def generate(week: Week):
    try:
        return plan(week)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/recommend")
def recommend(person: Member):
    """Solo suggestions; household feasibility is checked when building a week."""

    book = catalog()["recipes"]
    estimates = recommendations(person)
    ranked = sorted(
        (
            k
            for k, r in book.items()
            if k not in person.ratings and eligible(person, r, 0)
        ),
        key=lambda k: -estimates[k][0],
    )
    result = {
        "method": "Kernel ridge"
        if len(person.ratings) >= 4
        else (
            "Ingredient similarity"
            if person.ratings
            else "Unranked · rate a dish to personalise"
        ),
        "picks": [{"key": k, "reason": estimates[k][1]} for k in ranked[:3]],
        "audit": None,
    }
    # Each pair is predicted by a single fit that sees neither held-out label.
    if len(person.ratings) >= 6:
        wins = [0.0, 0.0]
        pairs = 0
        for a, v in person.ratings.items():
            for b, w in person.ratings.items():
                if v <= w:
                    continue
                remaining = {k: r for k, r in person.ratings.items() if k not in (a, b)}
                profile = person.model_copy(update={"ratings": remaining})
                ml = scores(remaining, catalog())
                for j, margin in enumerate(
                    [
                        ml[a] - ml[b],
                        preference(profile, a, book)[0]
                        - preference(profile, b, book)[0],
                    ]
                ):
                    wins[j] += 0.5 if abs(margin) < 1e-10 else float(margin > 0)
                pairs += 1
        if pairs:
            result["audit"] = {
                "learned": wins[0] / pairs,
                "ingredient": wins[1] / pairs,
                "pairs": pairs,
            }
    return result


def database():
    path = Path(
        os.environ.get("FLAT_DB", str(Path.home() / ".green-flat" / "flats.sqlite"))
    )
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE IF NOT EXISTS flats (id TEXT PRIMARY KEY, version INTEGER, body TEXT)"
    )
    return db


def digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


class Save(Model):
    version: int = Field(ge=0)
    state: dict


def body(state):
    raw = json.dumps(state, allow_nan=False)
    if len(raw) > 1000000:
        raise HTTPException(413, "Archive is full")
    return raw


@router.post("/create")
def create(state: dict):
    code = secrets.token_urlsafe(24)
    with closing(database()) as db, db:
        db.execute("INSERT INTO flats VALUES (?,0,?)", (digest(code), body(state)))
    return {"code": code, "version": 0}


@router.get("/state")
def read(authorization: Annotated[str, Header()]):
    with closing(database()) as db:
        row = db.execute(
            "SELECT version,body FROM flats WHERE id=?",
            (digest(authorization.removeprefix("Bearer ")),),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Unknown flat code")
    return {"version": row[0], "state": json.loads(row[1])}


@router.put("/state")
def update(change: Save, authorization: Annotated[str, Header()]):
    with closing(database()) as db, db:
        result = db.execute(
            "UPDATE flats SET body=?,version=version+1 WHERE id=? AND version=?",
            (
                body(change.state),
                digest(authorization.removeprefix("Bearer ")),
                change.version,
            ),
        )
        if not result.rowcount:
            raise HTTPException(
                409, "Flat changed on another device. Reload before editing."
            )
    return {"version": change.version + 1}


def divide(cents, weights):
    """Largest remainder, stable ties. No floating point money."""
    total = sum(weights)
    if not total:
        if cents:
            raise ValueError("Cannot distribute a receipt with no purchases")
        return [0] * len(weights)
    parts = [cents * w // total for w in weights]
    order = sorted(range(len(weights)), key=lambda i: -(cents * weights[i] % total))
    for i in order[: cents - sum(parts)]:
        parts[i] += 1
    return parts


def transfers(net):
    """Exhaustively settle the first outstanding balance against an opposite sign."""
    i = next((i for i, v in enumerate(net) if v), None)
    if i is None:
        return []
    best = None
    for j in range(i + 1, len(net)):
        if net[i] * net[j] >= 0:
            continue
        a, b = (i, j) if net[i] < 0 else (j, i)
        amount = min(-net[a], net[b])
        rest = net.copy()
        rest[a] += amount
        rest[b] -= amount
        # If i is still outstanding, try the other possible creditors/debtors too.
        candidate = [{"sender": a, "to": b, "cents": amount}] + transfers(rest)
        if best is None or len(candidate) < len(best):
            best = candidate
    return best


Index = Annotated[int, Field(ge=0, lt=6)]


class Lot(Model):
    grams: Annotated[int, Field(gt=0, le=1000000)]
    cents: Cents
    owner: Index


class Line(Model):
    name: str
    grams: list[Cents] = Field(min_length=2, max_length=6)
    cents: Cents
    packs: Annotated[int, Field(ge=0, le=1000)]


class Bill(Model):
    store: Literal["Research", "DIA", "Carrefour"] = "Research"
    payer: Index
    receipt: Cents
    paid_lines: dict[str, Cents] = Field(default_factory=dict, max_length=len(STOCK))
    mode: Literal["Usage", "Equal", "Half each"] = "Usage"
    lines: list[Line] = Field(max_length=len(STOCK), min_length=1)
    lots: dict[str, list[Lot]] = Field(default_factory=dict)
    adjustments: list[Annotated[int, Field(ge=-1000000, le=1000000)]] = Field(
        default_factory=list
    )


@router.post("/settle")
def settle(bill: Bill):
    items = store_items(bill.store)
    n = len(bill.lines[0].grams)
    payer = bill.payer
    if (
        payer >= n
        or bill.lots.keys() - STOCK.keys()
        or any(l.owner >= n for ls in bill.lots.values() for l in ls)
        or len({l.name for l in bill.lines}) != len(bill.lines)
        or any(
            l.name not in STOCK or len(l.grams) != n or bool(l.packs) != bool(l.cents)
            for l in bill.lines
        )
    ):
        raise HTTPException(422, "Invalid household, products or pack charges")
    if bill.adjustments and (len(bill.adjustments) != n or sum(bill.adjustments)):
        raise HTTPException(422, "Adjustments must add up to zero")
    known = bill.paid_lines
    if known.keys() - {l.name for l in bill.lines if l.packs}:
        raise HTTPException(422, "Enter prices only for purchased products")
    remaining = bill.receipt - sum(known.values())
    weights = [0 if l.name in known else l.cents for l in bill.lines]
    if remaining < 0 or (known and remaining and not sum(weights)):
        raise HTTPException(422, "Item totals do not reconcile with the receipt")
    try:
        remainder = divide(remaining, weights)
        actual = [known.get(l.name, amount) for l, amount in zip(bill.lines, remainder)]
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    lots = {k: list(v) for k, v in bill.lots.items()}
    credit = [0] * n
    used = [0] * n
    breakdown = []
    for line, paid in zip(bill.lines, actual):
        queue = lots.setdefault(line.name, [])
        if line.packs:
            queue.append(
                Lot(
                    grams=line.packs * items[line.name]["pack"], cents=paid, owner=payer
                )
            )
        grams = sum(line.grams)
        amount = 0
        while grams:
            if not queue:
                raise HTTPException(
                    422, "Pantry and packs do not cover the planned portions"
                )
            lot = queue.pop(0)
            take = min(grams, lot.grams)
            value = divide(lot.cents, [take, lot.grams - take])[0]
            credit[lot.owner] += value
            amount += value
            grams -= take
            if take < lot.grams:
                queue.insert(
                    0,
                    Lot(
                        grams=lot.grams - take, cents=lot.cents - value, owner=lot.owner
                    ),
                )
        shares = divide(amount, line.grams)
        breakdown.append({"name": line.name, "shares": shares})
        used = [a + b for a, b in zip(used, shares)]
    equal = divide(sum(used), [1] * n)
    weights = {
        "Usage": used,
        "Equal": equal,
        "Half each": [a + b for a, b in zip(used, equal)],
    }[bill.mode]
    due = divide(sum(used), weights)
    if bill.adjustments:
        due = [a + b for a, b in zip(due, bill.adjustments)]
        if min(due) < 0:
            raise HTTPException(422, "A charge cannot be negative")
    return {
        "audit": [
            {
                "name": l.name,
                "packs": l.packs,
                "pack_grams": items[l.name]["pack"],
                "estimate": l.cents,
                "paid": paid,
                "entered": l.name in known,
                "unit": (2 * paid + l.packs) // (2 * l.packs)
                if l.name in known
                else None,
            }
            for l, paid in zip(bill.lines, actual)
            if l.packs
        ],
        "lots": lots,
        "credit": credit,
        "due": due,
        "breakdown": breakdown,
        "transfers": transfers([a - b for a, b in zip(credit, due)]),
    }
