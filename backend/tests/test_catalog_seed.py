"""Tests for the catalog seeder.

Verifies that the seeded catalog includes globally-scoped treatments (cleaning,
whitening, whole-arch prosthesis, etc.) and that every seeded item uses one of
the four valid `treatment_scope` values.
"""

from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import Clinic
from app.modules.catalog.models import TreatmentCatalogItem, TreatmentCategory
from app.modules.catalog.seed import CATEGORIES, TREATMENTS, VAT_PRESETS, seed_catalog

VALID_SCOPES = {"tooth", "multi_tooth", "global_mouth", "global_arch"}


@pytest.fixture
async def seeded_clinic(db_session: AsyncSession) -> Clinic:
    clinic = Clinic(
        id=uuid4(),
        name="Seed Clinic",
        tax_id="B44444444",
        address={"street": "x", "city": "y"},
        settings={"slot_duration_min": 15},
    )
    db_session.add(clinic)
    await db_session.flush()
    await seed_catalog(db_session, clinic.id)
    await db_session.commit()
    return clinic


@pytest.mark.asyncio
async def test_seed_creates_global_mouth_items(
    db_session: AsyncSession, seeded_clinic: Clinic
) -> None:
    result = await db_session.execute(
        select(TreatmentCatalogItem).where(
            TreatmentCatalogItem.clinic_id == seeded_clinic.id,
            TreatmentCatalogItem.treatment_scope == "global_mouth",
        )
    )
    items = list(result.scalars().all())
    codes = {i.internal_code for i in items}

    # Essential globals that should always be seeded.
    assert "PREV-CLEAN" in codes
    assert "PREV-FLUOR" in codes
    assert "PREV-CHECKUP" in codes
    assert any(c.startswith("EST-BLAN") for c in codes), (
        "At least one whitening item should be global_mouth"
    )


@pytest.mark.asyncio
async def test_seed_creates_global_arch_items(
    db_session: AsyncSession, seeded_clinic: Clinic
) -> None:
    result = await db_session.execute(
        select(TreatmentCatalogItem).where(
            TreatmentCatalogItem.clinic_id == seeded_clinic.id,
            TreatmentCatalogItem.treatment_scope == "global_arch",
        )
    )
    items = list(result.scalars().all())
    codes = {i.internal_code for i in items}

    assert "REST-SPLINT-OCC" in codes
    assert "PROT-FULL-SUP" in codes
    assert "PROT-FULL-INF" in codes


@pytest.mark.asyncio
async def test_seed_creates_multi_tooth_items(
    db_session: AsyncSession, seeded_clinic: Clinic
) -> None:
    result = await db_session.execute(
        select(TreatmentCatalogItem).where(
            TreatmentCatalogItem.clinic_id == seeded_clinic.id,
            TreatmentCatalogItem.treatment_scope == "multi_tooth",
        )
    )
    items = list(result.scalars().all())
    codes = {i.internal_code for i in items}

    # All bridges must be multi_tooth.
    assert "REST-BRIDGE-MC" in codes
    assert "REST-BRIDGE-ZIR" in codes


@pytest.mark.asyncio
async def test_seed_items_have_valid_scope(db_session: AsyncSession, seeded_clinic: Clinic) -> None:
    result = await db_session.execute(
        select(TreatmentCatalogItem).where(
            TreatmentCatalogItem.clinic_id == seeded_clinic.id,
        )
    )
    items = list(result.scalars().all())
    assert items, "Seeder should create items"
    for item in items:
        assert item.treatment_scope in VALID_SCOPES, (
            f"{item.internal_code} has invalid scope {item.treatment_scope}"
        )


@pytest.mark.asyncio
async def test_seed_endpoint_is_idempotent_repair_path(
    client, auth_headers: dict, test_clinic: Clinic, db_session: AsyncSession
) -> None:
    """``POST /catalog/seed`` fills an empty clinic and is a no-op afterwards."""
    from app.modules.catalog.models import TreatmentCategory

    r = await client.post("/api/v1/catalog/seed", headers=auth_headers)
    assert r.status_code == 200, r.text
    first = r.json()["data"]
    assert first["categories"] > 0 and first["items"] > 100 and first["vat_types"] >= 1
    assert first["vat_types"] == 1  # test_clinic has no country → generic preset (exempt only)

    cats = await db_session.scalar(
        select(func.count())
        .select_from(TreatmentCategory)
        .where(TreatmentCategory.clinic_id == test_clinic.id)
    )
    assert cats == first["categories"]

    r = await client.post("/api/v1/catalog/seed", headers=auth_headers)
    assert r.status_code == 200
    second = r.json()["data"]
    assert second == {"categories": 0, "items": 0, "vat_types": 0}


@pytest.mark.asyncio
async def test_seed_endpoint_tolerates_a_clinic_type_at_a_preset_rate(
    client, auth_headers: dict, test_clinic: Clinic, db_session: AsyncSession
) -> None:
    """A clinic's own 0% type next to the seeded exempt one made the repair
    path 500 with ``MultipleResultsFound``; the seed now reuses the system
    row and creates nothing."""
    from app.modules.catalog.models import VatType

    r = await client.post("/api/v1/catalog/seed", headers=auth_headers)
    assert r.status_code == 200, r.text
    system = await db_session.scalar(
        select(VatType).where(VatType.clinic_id == test_clinic.id, VatType.is_system.is_(True))
    )
    own = VatType(clinic_id=test_clinic.id, names={"es": "No sujeto"}, rate=system.rate)
    db_session.add(own)
    await db_session.commit()

    r = await client.post("/api/v1/catalog/seed", headers=auth_headers)
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"categories": 0, "items": 0, "vat_types": 0}


def test_every_seeded_name_ships_vietnamese() -> None:
    """Each seeded name/description/session label carries a ``vi`` entry."""
    dicts: list[tuple[str, dict]] = []
    for preset in VAT_PRESETS.values():
        dicts += [(f"vat:{v['key']}", v["names"]) for v in preset]
    for cat in CATEGORIES:
        dicts.append((f"cat:{cat['key']}", cat["names"]))
        dicts.append((f"cat:{cat['key']}:desc", cat["descriptions"]))
    for items in TREATMENTS.values():
        for item in items:
            dicts.append((item["internal_code"], item["names"]))
            if item.get("descriptions"):
                dicts.append((f"{item['internal_code']}:desc", item["descriptions"]))
            for session in item.get("sessions") or []:
                dicts.append((f"{item['internal_code']}:session", session["labels"]))

    missing = [label for label, names in dicts if not names.get("vi", "").strip()]
    assert not missing, f"no Vietnamese text for: {missing[:10]}"


@pytest.mark.asyncio
async def test_seed_backfills_missing_locale_without_overwriting(
    db_session: AsyncSession, seeded_clinic: Clinic
) -> None:
    """A clinic seeded before ``vi`` shipped gets it back on the next seed run.

    Only missing keys are added: a name the clinic edited is kept as is.
    """
    category = (
        await db_session.execute(
            select(TreatmentCategory).where(
                TreatmentCategory.clinic_id == seeded_clinic.id,
                TreatmentCategory.key == "diagnostico",
            )
        )
    ).scalar_one()
    cleaning = (
        await db_session.execute(
            select(TreatmentCatalogItem).where(
                TreatmentCatalogItem.clinic_id == seeded_clinic.id,
                TreatmentCatalogItem.internal_code == "PREV-CLEAN",
            )
        )
    ).scalar_one()
    fluoride = (
        await db_session.execute(
            select(TreatmentCatalogItem).where(
                TreatmentCatalogItem.clinic_id == seeded_clinic.id,
                TreatmentCatalogItem.internal_code == "PREV-FLUOR",
            )
        )
    ).scalar_one()

    # Simulate a pre-``vi`` clinic: drop vi, and customise two names.
    category.names = {k: v for k, v in category.names.items() if k != "vi"}
    cleaning.names = {**{k: v for k, v in cleaning.names.items() if k != "vi"}, "es": "Mi limpieza"}
    fluoride.names = {**fluoride.names, "vi": "Tên do phòng khám đặt"}
    await db_session.commit()

    result = await seed_catalog(db_session, seeded_clinic.id)
    await db_session.commit()
    assert result["items"] == 0 and result["categories"] == 0

    await db_session.refresh(category)
    await db_session.refresh(cleaning)
    await db_session.refresh(fluoride)
    assert category.names["vi"] == "Chẩn đoán"
    assert cleaning.names["vi"] and cleaning.names["es"] == "Mi limpieza"
    assert fluoride.names["vi"] == "Tên do phòng khám đặt"
