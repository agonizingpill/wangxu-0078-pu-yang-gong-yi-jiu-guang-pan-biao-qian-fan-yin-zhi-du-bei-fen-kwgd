"""Expose donated-disc intake registrations, unordered evidence and claim review."""
from fastapi import APIRouter,Depends
from core.access import allow
from core.db import transaction
from domain import registrations

router=APIRouter(tags=["Donated disc intake"])


@router.post("/registrations",status_code=201)
def open_registration(form:registrations.RegistrationInput,actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return registrations.create(conn,form,actor["username"])


@router.get("/registrations/{code}")
def show(code:str,_actor=Depends(allow())):
    with transaction() as conn:
        return registrations.registration(conn,code)


@router.post("/registrations/{code}/labels",status_code=201)
def label(code:str,form:registrations.LabelPhotoInput,actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return registrations.add_label(conn,code,form,actor["username"])


@router.post("/registrations/{code}/ring-checks",status_code=201)
def ring(code:str,form:registrations.RingCheckInput,actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return registrations.add_ring(conn,code,form,actor["username"])


@router.post("/registrations/{code}/recheck")
def review(code:str,actor=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return registrations.recheck(conn,code,actor["username"])


@router.get("/registrations/{code}/claim")
def claim(code:str,_actor=Depends(allow())):
    with transaction() as conn:
        return registrations.claim_detail(conn,code)
