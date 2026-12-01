CREATE TABLE intake_registrations(code text PRIMARY KEY,
    status text NOT NULL DEFAULT 'open' CHECK(status IN ('open','suspended','claimed')),
    accession_code text REFERENCES disc_accessions(code),
    hold_reason text,
    claimed_at timestamptz,
    created_by text NOT NULL REFERENCES users(username),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK(status<>'claimed' OR (accession_code IS NOT NULL AND claimed_at IS NOT NULL)),
    CHECK(status='suspended' OR hold_reason IS NULL));
CREATE UNIQUE INDEX intake_single_claim ON intake_registrations(accession_code) WHERE status='claimed';
CREATE TABLE registration_label_photos(code text PRIMARY KEY,
    registration_code text NOT NULL REFERENCES intake_registrations(code),
    label_hex text NOT NULL CHECK(label_hex ~ '^[0-9a-f]{16}$'),
    radii jsonb NOT NULL CHECK(jsonb_array_length(radii)=6),
    optical_ref text NOT NULL UNIQUE,
    collected_by text NOT NULL REFERENCES users(username),
    taken_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX registration_label_photos_by_registration ON registration_label_photos(registration_code);
CREATE TABLE registration_ring_checks(code text PRIMARY KEY,
    registration_code text NOT NULL REFERENCES intake_registrations(code),
    physical_ring text NOT NULL,
    photo_ref text NOT NULL UNIQUE,
    checked_by text NOT NULL REFERENCES users(username),
    checked_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX registration_ring_checks_by_registration ON registration_ring_checks(registration_code);
CREATE TABLE registration_claims(registration_code text PRIMARY KEY REFERENCES intake_registrations(code),
    accession_code text UNIQUE NOT NULL REFERENCES disc_accessions(code),
    label_photo_code text NOT NULL REFERENCES registration_label_photos(code),
    ring_check_code text NOT NULL REFERENCES registration_ring_checks(code),
    orientation text NOT NULL CHECK(orientation IN ('face','mirrored')),
    score float NOT NULL, margin float NOT NULL,
    decided_by text NOT NULL REFERENCES users(username),
    decided_at timestamptz NOT NULL DEFAULT now());
