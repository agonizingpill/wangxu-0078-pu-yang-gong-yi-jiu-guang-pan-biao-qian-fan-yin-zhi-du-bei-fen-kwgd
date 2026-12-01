"""Register donated discs of uncertain identity and claim them by matched evidence."""
from pydantic import BaseModel,Field
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.catalog import Hash16,Radius,Ref,accession
from domain.label_metric import closest

MAX_SCORE=.20
MIN_MARGIN=.055


class RegistrationInput(BaseModel):
    code:Ref


class LabelPhotoInput(BaseModel):
    code:Ref
    label_hex:Hash16
    radii:list[Radius]=Field(min_length=6,max_length=6)
    optical_ref:Ref


class RingCheckInput(BaseModel):
    code:Ref
    physical_ring:Ref
    photo_ref:Ref


def evaluate(best,margin,ring,target,taken):
    """Decide a recheck from the latest evidence: claimable or the reason to hold."""
    if best["distance"]>MAX_SCORE or margin<MIN_MARGIN:
        return "label_uncertain"
    if taken:
        return "accession_claimed"
    if ring["physical_ring"]!=target["physical_ring"]:
        return "ring_mismatch"
    return "claimed"


def registration(conn,code,*,lock=False):
    query="SELECT * FROM intake_registrations WHERE code=%s"
    row=conn.execute(query+(" FOR UPDATE" if lock else ""),(code,)).fetchone()
    if row is None:
        raise DomainError(404,"Intake registration not found")
    return row


def create(conn,form,actor):
    return conn.execute("INSERT INTO intake_registrations(code,created_by) VALUES (%s,%s) RETURNING *",
                        (form.code,actor)).fetchone()


def open_for_evidence(conn,code):
    reg=registration(conn,code,lock=True)
    if reg["status"]=="claimed":
        raise DomainError(409,"Evidence of a claimed registration is sealed")
    return reg


def add_label(conn,code,form,actor):
    open_for_evidence(conn,code)
    return conn.execute("INSERT INTO registration_label_photos(code,registration_code,label_hex,radii,optical_ref,collected_by)"
                        " VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
                        (form.code,code,form.label_hex,Jsonb(form.radii),form.optical_ref,actor)).fetchone()


def add_ring(conn,code,form,actor):
    open_for_evidence(conn,code)
    return conn.execute("INSERT INTO registration_ring_checks(code,registration_code,physical_ring,photo_ref,checked_by)"
                        " VALUES (%s,%s,%s,%s,%s) RETURNING *",
                        (form.code,code,form.physical_ring,form.photo_ref,actor)).fetchone()


def latest_label(conn,code):
    return conn.execute("SELECT * FROM registration_label_photos WHERE registration_code=%s"
                        " ORDER BY taken_at DESC,code DESC LIMIT 1",(code,)).fetchone()


def latest_ring(conn,code):
    return conn.execute("SELECT * FROM registration_ring_checks WHERE registration_code=%s"
                        " ORDER BY checked_at DESC,code DESC LIMIT 1",(code,)).fetchone()


def claim_of(conn,code):
    return conn.execute("SELECT * FROM registration_claims WHERE registration_code=%s",(code,)).fetchone()


def claim_detail(conn,code):
    row=conn.execute("SELECT c.*,l.optical_ref AS label_optical_ref,r.physical_ring AS checked_ring,"
                     " r.photo_ref AS ring_photo_ref FROM registration_claims c"
                     " JOIN registration_label_photos l ON l.code=c.label_photo_code"
                     " JOIN registration_ring_checks r ON r.code=c.ring_check_code"
                     " WHERE c.registration_code=%s",(code,)).fetchone()
    if row is None:
        raise DomainError(404,"Registration has no claim yet")
    return row


def suspend(conn,code,reason):
    updated=conn.execute("UPDATE intake_registrations SET status='suspended',hold_reason=%s"
                         " WHERE code=%s RETURNING *",(reason,code)).fetchone()
    return {"registration":updated,"claim":None}


def promote(conn,label,ring,best,margin,candidates,digest):
    """Promote the winning evidence so only this registration enters read-only verification."""
    conn.execute("INSERT INTO label_inspections VALUES (%s,%s,%s,%s,%s,%s)",
                 (label["code"],best["code"],label["label_hex"],Jsonb(label["radii"]),label["optical_ref"],label["collected_by"]))
    conn.execute("INSERT INTO label_predictions VALUES (%s,%s,%s,%s,%s,%s,%s)",
                 (label["code"],best["code"],best["orientation"],best["distance"],margin,Jsonb(candidates),digest))
    conn.execute("INSERT INTO reverse_side_witnesses VALUES (%s,%s,%s,%s)",
                 (label["code"],ring["physical_ring"],ring["photo_ref"],ring["checked_by"]))


def recheck(conn,code,actor):
    reg=registration(conn,code,lock=True)
    if reg["status"]=="claimed":
        return {"registration":reg,"claim":claim_of(conn,code)}
    label=latest_label(conn,code)
    ring=latest_ring(conn,code)
    if label is None or ring is None:
        raise DomainError(409,"Label photo and ring check are both required before review")
    candidates,digest=closest(conn,label)
    best=candidates[0]
    margin=candidates[1]["distance"]-best["distance"]
    target=accession(conn,best["code"],lock=True)
    taken=conn.execute("SELECT * FROM registration_claims WHERE accession_code=%s AND registration_code<>%s",
                       (best["code"],code)).fetchone()
    verdict=evaluate(best,margin,ring,target,taken)
    if verdict!="claimed":
        return suspend(conn,code,verdict)
    claim=conn.execute("INSERT INTO registration_claims(registration_code,accession_code,label_photo_code,ring_check_code,"
                       " orientation,score,margin,decided_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
                       (code,target["code"],label["code"],ring["code"],best["orientation"],best["distance"],margin,actor)).fetchone()
    promote(conn,label,ring,best,margin,candidates,digest)
    reg=conn.execute("UPDATE intake_registrations SET status='claimed',accession_code=%s,hold_reason=NULL,claimed_at=now()"
                     " WHERE code=%s RETURNING *",(target["code"],code)).fetchone()
    return {"registration":reg,"claim":claim}
